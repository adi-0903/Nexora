from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.throttling import UserRateThrottle
from apps.core.throttles import AssignmentSubmitThrottle
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.courses.models import Course
from apps.enrollments.models import Enrollment

from .models import Assignment, AssignmentSubmission
from .serializers import AssignmentSerializer


class AssignmentListCreateView(generics.ListCreateAPIView):
    """
    GET  /api/v1/assignments/  - List assignments for enrolled courses (or teacher's own courses)
    POST /api/v1/assignments/  - Teacher creates an assignment for a course
    """
    serializer_class = AssignmentSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = None

    def get_queryset(self):
        user = self.request.user
        base_qs = Assignment.objects.select_related('course')
        if getattr(user, 'role', None) == 'teacher':
            return base_qs.filter(course__teacher=user)
        enrolled_course_ids = Enrollment.objects.filter(
            student=user,
            is_active=True,
        ).values_list('course_id', flat=True)
        return base_qs.filter(course_id__in=enrolled_course_ids, is_published=True)

    def list(self, request, *args, **kwargs):
        if getattr(request.user, 'role', 'student') == 'student':
            from apps.payments.entitlements import require_feature_response
            denied = require_feature_response(request.user, 'assignments_access')
            if denied is not None:
                return denied

        assignments = list(self.get_queryset())
        assignment_ids = [a.id for a in assignments]
        submissions = (
            AssignmentSubmission.objects.filter(
                student=request.user,
                assignment_id__in=assignment_ids,
            )
            if assignment_ids
            else []
        )
        submission_map = {sub.assignment_id: sub for sub in submissions}
        serializer = self.get_serializer(
            assignments,
            many=True,
            context={**self.get_serializer_context(), 'submission_map': submission_map},
        )
        return Response({'success': True, 'data': serializer.data})

    def create(self, request, *args, **kwargs):
        user = request.user
        if getattr(user, 'role', None) != 'teacher':
            return Response(
                {'success': False, 'message': 'Only teachers can create assignments.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        course = serializer.validated_data['course']
        if getattr(course, 'is_deleted', False):
            return Response(
                {'success': False, 'message': 'Course not found.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        if getattr(user, 'role', None) == 'teacher' and course.teacher_id != user.id:
            return Response(
                {'success': False, 'message': 'You can only add assignments to your own courses.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        assignment = serializer.save(created_by=user)
        out = self.get_serializer(assignment, context={**self.get_serializer_context(), 'submission_map': {}})
        return Response({'success': True, 'data': out.data}, status=status.HTTP_201_CREATED)


class AssignmentSubmitView(APIView):
    """POST /api/v1/assignments/<uuid:pk>/submit/ - Submit or update student work."""
    permission_classes = [IsAuthenticated]
    throttle_classes = [UserRateThrottle, AssignmentSubmitThrottle]

    def post(self, request, pk):
        if getattr(request.user, 'role', 'student') == 'student':
            from apps.payments.entitlements import require_feature_response
            denied = require_feature_response(request.user, 'assignments_access')
            if denied is not None:
                return denied

        assignment = get_object_or_404(Assignment.objects.select_related('course'), id=pk, is_published=True)
        user = request.user

        is_enrolled = Enrollment.objects.filter(
            student=user,
            course=assignment.course,
            is_active=True,
        ).exists()
        if not is_enrolled and getattr(user, 'role', None) != 'teacher':
            return Response(
                {'success': False, 'message': 'You must be enrolled in this course to submit the assignment.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        from rest_framework import serializers as drf_serializers
        from apps.core.validators import StrictFieldsMixin, validate_http_url

        class _AssignmentSubmitSerializer(StrictFieldsMixin, drf_serializers.Serializer):
            content = drf_serializers.CharField(required=False, allow_blank=True, max_length=10000, default='')
            submission_url = drf_serializers.CharField(
                required=False, allow_blank=True, max_length=500, default='', validators=[validate_http_url]
            )

            def validate(self, attrs):
                if not attrs.get('content', '').strip() and not attrs.get('submission_url', '').strip():
                    raise drf_serializers.ValidationError('Provide a written answer or submission link.')
                return attrs

        sub_ser = _AssignmentSubmitSerializer(data=request.data)
        sub_ser.is_valid(raise_exception=True)
        content = sub_ser.validated_data.get('content', '').strip()
        submission_url = sub_ser.validated_data.get('submission_url', '').strip()

        submission, _ = AssignmentSubmission.objects.update_or_create(
            assignment=assignment,
            student=user,
            defaults={
                'content': content,
                'submission_url': submission_url,
                'status': AssignmentSubmission.StatusChoices.SUBMITTED,
            },
        )
        serializer = AssignmentSerializer(
            assignment,
            context={'request': request, 'submission_map': {assignment.id: submission}},
        )
        return Response({'success': True, 'data': serializer.data}, status=status.HTTP_200_OK)
