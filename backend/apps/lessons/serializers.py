"""
Lesson serializers.
"""
from rest_framework import serializers
from apps.core.validators import (
    ALLOWED_DOCUMENT_EXTENSIONS,
    ALLOWED_RECORDING_EXTENSIONS,
    MAX_DOCUMENT_BYTES,
    MAX_VIDEO_BYTES,
    StrictFieldsMixin,
    validate_http_url,
    validate_uploaded_file,
)
from .models import Lesson


class LessonListSerializer(serializers.ModelSerializer):
    """Lightweight lesson listing."""
    class Meta:
        model = Lesson
        fields = [
            'id', 'title', 'description', 'sequence_number',
            'file_type', 'video_url', 'duration', 'created_at',
        ]


class LessonDetailSerializer(serializers.ModelSerializer):
    """Full lesson detail with all content and media."""
    course_title = serializers.CharField(source='course.title', read_only=True)

    class Meta:
        model = Lesson
        fields = [
            'id', 'course', 'course_title', 'title', 'description',
            'content', 'sequence_number', 'video_url', 'video_file',
            'attachment', 'file_type', 'duration',
            'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class LessonCreateSerializer(StrictFieldsMixin, serializers.ModelSerializer):
    """Create a new lesson (teacher only)."""
    sequence_number = serializers.IntegerField(required=False, default=None, min_value=0, max_value=10000)
    title = serializers.CharField(min_length=2, max_length=200)
    description = serializers.CharField(required=False, allow_blank=True, max_length=5000)
    content = serializers.CharField(required=False, allow_blank=True, max_length=50000)
    video_url = serializers.CharField(required=False, allow_blank=True, max_length=500, validators=[validate_http_url])
    duration = serializers.IntegerField(required=False, min_value=0, max_value=10080)

    class Meta:
        model = Lesson
        fields = [
            'course', 'title', 'description', 'content',
            'sequence_number', 'video_url', 'video_file',
            'attachment', 'file_type', 'duration',
        ]
        # Disable DRF's auto UniqueTogetherValidator — we handle it manually in validate()
        validators = []

    def validate_video_file(self, value):
        if not value:
            return value
        return validate_uploaded_file(
            value, ALLOWED_RECORDING_EXTENSIONS, MAX_VIDEO_BYTES, kind='video', label='video'
        )

    def validate_attachment(self, value):
        if not value:
            return value
        return validate_uploaded_file(
            value, ALLOWED_DOCUMENT_EXTENSIONS, MAX_DOCUMENT_BYTES, kind='document', label='attachment'
        )

    def validate(self, attrs):
        course = attrs.get('course')
        request = self.context.get('request')
        if request and course.teacher != request.user:
            raise serializers.ValidationError('You can only add lessons to your own courses.')

        # Auto-calculate sequence_number — always use max+1 from ALL lessons (including soft-deleted)
        from django.db.models import Max
        max_seq = Lesson.all_objects.filter(course=course).aggregate(
            max_seq=Max('sequence_number')
        )['max_seq'] or 0
        attrs['sequence_number'] = max_seq + 1

        return attrs


class LessonUpdateSerializer(StrictFieldsMixin, serializers.ModelSerializer):
    """Update a lesson."""
    title = serializers.CharField(required=False, min_length=2, max_length=200)
    description = serializers.CharField(required=False, allow_blank=True, max_length=5000)
    content = serializers.CharField(required=False, allow_blank=True, max_length=50000)
    video_url = serializers.CharField(required=False, allow_blank=True, max_length=500, validators=[validate_http_url])
    duration = serializers.IntegerField(required=False, min_value=0, max_value=10080)

    def validate_video_file(self, value):
        if not value:
            return value
        return validate_uploaded_file(
            value, ALLOWED_RECORDING_EXTENSIONS, MAX_VIDEO_BYTES, kind='video', label='video'
        )

    def validate_attachment(self, value):
        if not value:
            return value
        return validate_uploaded_file(
            value, ALLOWED_DOCUMENT_EXTENSIONS, MAX_DOCUMENT_BYTES, kind='document', label='attachment'
        )

    class Meta:
        model = Lesson
        fields = [
            'title', 'description', 'content', 'sequence_number',
            'video_url', 'video_file', 'attachment', 'file_type', 'duration',
        ]
