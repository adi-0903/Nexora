from rest_framework import serializers
from apps.core.validators import (
    ALLOWED_DOCUMENT_EXTENSIONS,
    MAX_DOCUMENT_BYTES,
    StrictFieldsMixin,
    validate_uploaded_file,
)
from .models import Announcement


class AnnouncementListSerializer(serializers.ModelSerializer):
    teacher_name = serializers.CharField(source='teacher.name', read_only=True, default='Teacher')
    course_title = serializers.CharField(source='course.title', read_only=True, default=None)
    target_student_name = serializers.CharField(source='target_student.name', read_only=True, default=None)
    is_author = serializers.SerializerMethodField()

    class Meta:
        model = Announcement
        fields = [
            'id', 'title', 'content', 'priority', 'is_pinned',
            'teacher', 'teacher_name', 'course', 'course_title', 'attachment',
            'target_audience', 'target_student', 'target_student_name',
            'created_at', 'is_author'
        ]

    def get_is_author(self, obj):
        request = self.context.get('request')
        if request and hasattr(request, 'user'):
            return obj.teacher == request.user
        return False


class AnnouncementCreateSerializer(StrictFieldsMixin, serializers.ModelSerializer):
    title = serializers.CharField(min_length=2, max_length=200)
    content = serializers.CharField(min_length=2, max_length=5000)

    class Meta:
        model = Announcement
        fields = ['title', 'content', 'course', 'priority', 'is_pinned', 'attachment', 'target_audience']

    def validate_course(self, value):
        request = self.context.get('request')
        if value and request and value.teacher_id != request.user.id:
            raise serializers.ValidationError('You can only post announcements to your own courses.')
        return value

    def validate_attachment(self, value):
        if not value:
            return value
        return validate_uploaded_file(
            value, ALLOWED_DOCUMENT_EXTENSIONS, MAX_DOCUMENT_BYTES, kind='document', label='attachment'
        )

    def create(self, validated_data):
        validated_data['teacher'] = self.context['request'].user
        return super().create(validated_data)
