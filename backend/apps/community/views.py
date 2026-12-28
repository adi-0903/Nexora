from django.db.models import Count, F
from rest_framework import generics, serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.throttling import UserRateThrottle
from apps.core.throttles import CommunityPostWriteThrottle, CommunityReplyThrottle
from apps.core.validators import StrictFieldsMixin, validate_strict_query
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.payments.entitlements import require_feature_response
from .models import (
    CommunityPost,
    CommunityPostLike,
    CommunityReply,
    StudyGroup,
    StudyGroupMembership,
)
from .serializers import (
    CommunityPostSerializer,
    CommunityReplySerializer,
    StudyGroupSerializer,
)


class CommunityPostListCreateView(generics.ListCreateAPIView):
    """
    GET  /api/v1/community/posts/?tab=discussions|trending
    POST /api/v1/community/posts/
    """
    serializer_class = CommunityPostSerializer
    permission_classes = [IsAuthenticated]
    throttle_classes = [UserRateThrottle, CommunityPostWriteThrottle]
    pagination_class = None

    def get_queryset(self):
        qs = (
            CommunityPost.objects.select_related('author', 'group')
            .prefetch_related('replies__author')
            .annotate(
                likes_count=Count('likes', distinct=True),
                replies_count=Count('replies', distinct=True),
            )
        )
        class _CommunityTabQuerySerializer(StrictFieldsMixin, serializers.Serializer):
            tab = serializers.ChoiceField(
                choices=['discussions', 'trending', 'questions', 'notes', 'recent', 'all'],
                required=False,
                default='discussions',
            )

        params = validate_strict_query(self.request, _CommunityTabQuerySerializer)
        tab = params.get('tab', 'discussions')
        if tab == 'trending':
            return qs.order_by(-(F('likes_count') + F('replies_count')), '-created_at')
        return qs.order_by('-created_at')

    def list(self, request, *args, **kwargs):
        blocked = require_feature_response(request.user, 'community_access')
        if blocked:
            return blocked
        posts = list(self.get_queryset()[:50])
        post_ids = [p.id for p in posts]
        liked_ids = set(
            CommunityPostLike.objects.filter(user=request.user, post_id__in=post_ids)
            .values_list('post_id', flat=True)
        ) if post_ids else set()
        serializer = self.get_serializer(
            posts,
            many=True,
            context={**self.get_serializer_context(), 'liked_post_ids': liked_ids},
        )
        return Response({'success': True, 'data': serializer.data})

    def create(self, request, *args, **kwargs):
        blocked = require_feature_response(request.user, 'community_access')
        if blocked:
            return blocked
        from rest_framework import serializers as drf_serializers
        from apps.core.validators import StrictFieldsMixin

        class _PostCreateSerializer(StrictFieldsMixin, drf_serializers.Serializer):
            content = drf_serializers.CharField(required=True, min_length=1, max_length=3000)
            group = drf_serializers.UUIDField(required=False, allow_null=True)

        in_ser = _PostCreateSerializer(data=request.data)
        in_ser.is_valid(raise_exception=True)
        content = in_ser.validated_data['content'].strip()
        group_id = in_ser.validated_data.get('group')
        group = None
        if group_id:
            group = StudyGroup.objects.filter(id=group_id).first()
        post = CommunityPost.objects.create(author=request.user, group=group, content=content)
        post = (
            CommunityPost.objects.select_related('author', 'group')
            .prefetch_related('replies__author')
            .annotate(likes_count=Count('likes', distinct=True))
            .get(id=post.id)
        )
        serializer = self.get_serializer(
            post,
            context={**self.get_serializer_context(), 'liked_post_ids': set()},
        )
        return Response({'success': True, 'data': serializer.data}, status=status.HTTP_201_CREATED)


class CommunityPostLikeToggleView(APIView):
    """POST /api/v1/community/posts/<uuid:post_id>/like/"""
    permission_classes = [IsAuthenticated]

    def post(self, request, post_id):
        blocked = require_feature_response(request.user, 'community_access')
        if blocked:
            return blocked
        post = CommunityPost.objects.filter(id=post_id).first()
        if not post:
            return Response({'success': False, 'error': {'message': 'Post not found.'}}, status=status.HTTP_404_NOT_FOUND)
        like, created = CommunityPostLike.objects.get_or_create(post=post, user=request.user)
        if not created:
            like.delete()
            liked = False
        else:
            liked = True
        likes_count = CommunityPostLike.objects.filter(post=post).count()
        return Response({'success': True, 'data': {'liked_by_me': liked, 'likes_count': likes_count}})


class CommunityPostReplyCreateView(APIView):
    """POST /api/v1/community/posts/<uuid:post_id>/reply/"""
    permission_classes = [IsAuthenticated]
    throttle_classes = [UserRateThrottle, CommunityReplyThrottle]

    def post(self, request, post_id):
        blocked = require_feature_response(request.user, 'community_access')
        if blocked:
            return blocked
        post = CommunityPost.objects.filter(id=post_id).first()
        if not post:
            return Response({'success': False, 'error': {'message': 'Post not found.'}}, status=status.HTTP_404_NOT_FOUND)
        from rest_framework import serializers as drf_serializers
        from apps.core.validators import StrictFieldsMixin

        class _ReplyCreateSerializer(StrictFieldsMixin, drf_serializers.Serializer):
            content = drf_serializers.CharField(required=True, min_length=1, max_length=2000)

        in_ser = _ReplyCreateSerializer(data=request.data)
        in_ser.is_valid(raise_exception=True)
        content = in_ser.validated_data['content'].strip()
        reply = CommunityReply.objects.create(post=post, author=request.user, content=content)
        return Response({'success': True, 'data': CommunityReplySerializer(reply).data}, status=status.HTTP_201_CREATED)


class StudyGroupListCreateView(generics.ListCreateAPIView):
    """
    GET  /api/v1/community/groups/
    POST /api/v1/community/groups/
    """
    serializer_class = StudyGroupSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = None

    def get_queryset(self):
        return StudyGroup.objects.annotate(member_count=Count('memberships', distinct=True)).order_by('name')

    def list(self, request, *args, **kwargs):
        blocked = require_feature_response(request.user, 'community_access')
        if blocked:
            return blocked
        groups = list(self.get_queryset())
        group_ids = [g.id for g in groups]
        joined_ids = set(
            StudyGroupMembership.objects.filter(user=request.user, group_id__in=group_ids)
            .values_list('group_id', flat=True)
        ) if group_ids else set()
        serializer = self.get_serializer(
            groups,
            many=True,
            context={**self.get_serializer_context(), 'joined_group_ids': joined_ids},
        )
        return Response({'success': True, 'data': serializer.data})

    def create(self, request, *args, **kwargs):
        blocked = require_feature_response(request.user, 'community_access')
        if blocked:
            return blocked
        from rest_framework import serializers as drf_serializers
        from apps.core.validators import StrictFieldsMixin

        class _StudyGroupCreateSerializer(StrictFieldsMixin, drf_serializers.Serializer):
            name = drf_serializers.CharField(required=True, min_length=2, max_length=100)
            topic = drf_serializers.CharField(required=False, allow_blank=True, max_length=120, default='')

        in_ser = _StudyGroupCreateSerializer(data=request.data)
        in_ser.is_valid(raise_exception=True)
        name = in_ser.validated_data['name'].strip()
        topic = in_ser.validated_data.get('topic', '').strip()
        group, created = StudyGroup.objects.get_or_create(
            name=name,
            defaults={'topic': topic, 'created_by': request.user},
        )
        StudyGroupMembership.objects.get_or_create(group=group, user=request.user)
        group = self.get_queryset().get(id=group.id)
        serializer = self.get_serializer(
            group,
            context={**self.get_serializer_context(), 'joined_group_ids': {group.id}},
        )
        return Response(
            {'success': True, 'data': serializer.data},
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class StudyGroupJoinToggleView(APIView):
    """POST /api/v1/community/groups/<uuid:group_id>/join/"""
    permission_classes = [IsAuthenticated]

    def post(self, request, group_id):
        blocked = require_feature_response(request.user, 'community_access')
        if blocked:
            return blocked
        group = StudyGroup.objects.filter(id=group_id).first()
        if not group:
            return Response({'success': False, 'error': {'message': 'Study group not found.'}}, status=status.HTTP_404_NOT_FOUND)
        membership, created = StudyGroupMembership.objects.get_or_create(group=group, user=request.user)
        if not created:
            membership.delete()
            is_member = False
        else:
            is_member = True
        member_count = StudyGroupMembership.objects.filter(group=group).count()
        return Response({'success': True, 'data': {'is_member': is_member, 'member_count': member_count}})
