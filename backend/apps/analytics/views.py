"""
Analytics views - Platform and course analytics (teacher/admin only).
"""
import logging

from django.db.models import Avg, Sum
from rest_framework import generics, serializers
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.cache_utils import build_cache_key, safe_cache_get, safe_cache_set
from apps.core.permissions import IsTeacher
from apps.core.validators import StrictFieldsMixin, validate_strict_query
from apps.courses.models import Course

from .models import CourseAnalytics, DailyAnalytics, UserActivityLog
from .serializers import CourseAnalyticsSerializer, DailyAnalyticsSerializer, UserActivityLogSerializer

logger = logging.getLogger(__name__)

_MAX_DAYS = 365
_DEFAULT_DAYS = 30


class _DaysQuerySerializer(StrictFieldsMixin, serializers.Serializer):
    days = serializers.IntegerField(min_value=1, max_value=_MAX_DAYS, required=False, default=_DEFAULT_DAYS)


def _parse_days(params, default=_DEFAULT_DAYS):
    """Strictly validate 'days' query param (1 – MAX_DAYS) and reject invalid/extra keys."""
    ser = _DaysQuerySerializer(data=params.dict() if hasattr(params, 'dict') else dict(params))
    ser.is_valid(raise_exception=True)
    return ser.validated_data.get('days', default)


class PlatformAnalyticsView(APIView):
    """
    GET /api/v1/analytics/platform/
    Returns the latest platform-wide analytics snapshot.
    Admin or teacher only.
    """
    permission_classes = [IsAuthenticated, IsTeacher]

    def get(self, request):
        cache_key = build_cache_key('analytics', 'platform', 'latest')
        cached = safe_cache_get(cache_key)
        if cached is not None:
            return Response({'success': True, 'data': cached})

        latest = DailyAnalytics.objects.first()
        if not latest:
            return Response({'success': True, 'data': None})
        data = DailyAnalyticsSerializer(latest).data
        safe_cache_set(cache_key, data, timeout=300)
        return Response({
            'success': True,
            'data': data,
        })


class PlatformAnalyticsHistoryView(generics.ListAPIView):
    """
    GET /api/v1/analytics/platform/history/?days=30
    Returns daily analytics for the last N days (max 365).
    Admin or teacher only.
    """
    serializer_class = DailyAnalyticsSerializer
    permission_classes = [IsAuthenticated, IsTeacher]

    def get_queryset(self):
        days = _parse_days(self.request.query_params)
        return DailyAnalytics.objects.all()[:days]


class CourseAnalyticsView(APIView):
    """
    GET /api/v1/analytics/course/<course_id>/
    Returns analytics for a specific course.
    Only the owning teacher or an admin may access this.
    """
    permission_classes = [IsAuthenticated, IsTeacher]

    def get(self, request, course_id):
        # ── SECURITY: teacher may only view their own course's analytics ──
        if request.user.role == 'teacher':
            if not Course.objects.filter(
                id=course_id,
                teacher=request.user,
                is_deleted=False,
            ).exists():
                return Response(
                    {'success': False, 'error': {'message': 'Course not found or not yours.'}},
                    status=404,
                )

        days = _parse_days(request.query_params)
        cache_key = build_cache_key('analytics', 'course', course_id, days)
        cached = safe_cache_get(cache_key)
        if cached is not None:
            return Response({'success': True, 'data': cached})

        analytics = CourseAnalytics.objects.filter(
            course_id=course_id
        ).order_by('-date')[:days]

        # Aggregates
        totals = CourseAnalytics.objects.filter(course_id=course_id).aggregate(
            total_views=Sum('views'),
            total_enrollments=Sum('enrollments'),
            total_completions=Sum('completions'),
            avg_progress=Avg('avg_progress'),
            avg_quiz_score=Avg('avg_quiz_score'),
            total_revenue=Sum('revenue'),
        )

        payload = {
            'history': CourseAnalyticsSerializer(analytics, many=True).data,
            'totals': totals,
        }
        safe_cache_set(cache_key, payload, timeout=300)
        return Response({
            'success': True,
            'data': payload,
        })


class UserActivityLogView(APIView):
    """
    View to record and fetch user activity sessions.
    GET: Get own activity logs.
    POST: Start a new activity session.
    PATCH: Update/End an existing activity session.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        logs = UserActivityLog.objects.filter(user=request.user)[:50]
        return Response({
            'success': True,
            'data': UserActivityLogSerializer(logs, many=True).data
        })

    def post(self, request):
        from rest_framework import serializers as drf_serializers
        from apps.core.validators import StrictFieldsMixin

        class _ActivityCreateSerializer(StrictFieldsMixin, drf_serializers.Serializer):
            device_info = drf_serializers.CharField(required=False, allow_blank=True, max_length=255, default='')

        in_ser = _ActivityCreateSerializer(data=request.data)
        in_ser.is_valid(raise_exception=True)
        device_info = in_ser.validated_data.get('device_info', '')
        log = UserActivityLog.objects.create(
            user=request.user,
            device_info=device_info
        )
        return Response({
            'success': True,
            'data': UserActivityLogSerializer(log).data
        })

    def patch(self, request):
        from rest_framework import serializers as drf_serializers
        from apps.core.validators import StrictFieldsMixin

        class _ActivityUpdateSerializer(StrictFieldsMixin, drf_serializers.Serializer):
            log_id = drf_serializers.UUIDField(required=True)
            duration_seconds = drf_serializers.IntegerField(required=False, min_value=0, max_value=86400)
            is_ending = drf_serializers.BooleanField(required=False, default=False)

        in_ser = _ActivityUpdateSerializer(data=request.data)
        in_ser.is_valid(raise_exception=True)
        log_id = in_ser.validated_data['log_id']
        duration = in_ser.validated_data.get('duration_seconds')

        try:
            log = UserActivityLog.objects.get(id=log_id, user=request.user)
            if duration is not None:
                try:
                    log.duration_seconds = int(duration)
                except (TypeError, ValueError):
                    return Response(
                        {'success': False, 'message': 'duration_seconds must be an integer'},
                        status=400,
                    )

            # If they pass is_ending, set end_time
            if in_ser.validated_data.get('is_ending'):
                from django.utils import timezone
                log.end_time = timezone.now()

            log.save()
            return Response({
                'success': True,
                'data': UserActivityLogSerializer(log).data
            })
        except UserActivityLog.DoesNotExist:
            return Response({'success': False, 'message': 'Log not found'}, status=404)

