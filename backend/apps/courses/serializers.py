"""
Course serializers for CRUD operations.
"""
from decimal import Decimal
from django.contrib.auth import get_user_model
from rest_framework import serializers
from apps.core.validators import (
    ALLOWED_IMAGE_EXTENSIONS,
    MAX_COURSE_IMAGE_BYTES,
    StrictFieldsMixin,
    validate_uploaded_file,
)
from .models import Course, CourseReview

User = get_user_model()


class CourseReviewSerializer(StrictFieldsMixin, serializers.ModelSerializer):
    rating = serializers.IntegerField(min_value=1, max_value=5)
    comment = serializers.CharField(required=False, allow_blank=True, max_length=2000)
    student_name = serializers.CharField(source='student.name', read_only=True)
    course_name = serializers.CharField(source='course.title', read_only=True)

    class Meta:
        model = CourseReview
        fields = ['id', 'course', 'course_name', 'student', 'student_name', 'rating', 'comment', 'created_at']
        read_only_fields = ['id', 'course', 'student', 'student_name', 'course_name', 'created_at']

    def create(self, validated_data):
        validated_data['student'] = self.context['request'].user
        return super().create(validated_data)


class CourseListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for course listings."""
    teacher_name = serializers.CharField(source='teacher.name', read_only=True)
    student_count = serializers.ReadOnlyField()
    lesson_count = serializers.ReadOnlyField()
    quiz_count = serializers.ReadOnlyField()

    class Meta:
        model = Course
        fields = [
            'id', 'title', 'description', 'category', 'level',
            'cover_image', 'duration', 'teacher_name',
            'is_published', 'is_free', 'price', 'grade_level',
            'student_count', 'lesson_count', 'quiz_count',
            'created_at', 'updated_at',
        ]


class CourseDetailSerializer(serializers.ModelSerializer):
    """Full course detail with teacher info and counts."""
    teacher_name = serializers.CharField(source='teacher.name', read_only=True)
    teacher_id = serializers.UUIDField(source='teacher.id', read_only=True)
    student_count = serializers.ReadOnlyField()
    lesson_count = serializers.ReadOnlyField()
    quiz_count = serializers.ReadOnlyField()

    class Meta:
        model = Course
        fields = [
            'id', 'title', 'description', 'category', 'level',
            'cover_image', 'duration', 'teacher_id', 'teacher_name',
            'is_published', 'is_featured', 'is_free', 'price', 'grade_level',
            'student_count', 'lesson_count', 'quiz_count',
            'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'teacher_id', 'teacher_name', 'created_at', 'updated_at']


class CourseCreateSerializer(StrictFieldsMixin, serializers.ModelSerializer):
    """Serializer for creating a new course (teacher only)."""
    description = serializers.CharField(required=False, allow_blank=True, max_length=5000)
    duration = serializers.CharField(required=False, allow_blank=True, max_length=50)
    price = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal('0'), max_value=Decimal('100000'), required=False)

    class Meta:
        model = Course
        fields = [
            'title', 'description', 'category', 'level',
            'cover_image', 'duration', 'is_published',
            'is_free', 'price', 'grade_level',
        ]

    def validate_cover_image(self, value):
        if not value:
            return value
        return validate_uploaded_file(
            value,
            ALLOWED_IMAGE_EXTENSIONS,
            MAX_COURSE_IMAGE_BYTES,
            kind='image',
            label='cover image',
        )

    def validate_title(self, value):
        if len(value.strip()) < 3:
            raise serializers.ValidationError('Title must be at least 3 characters.')
        return value.strip()

    def create(self, validated_data):
        validated_data['teacher'] = self.context['request'].user
        return super().create(validated_data)


class CourseUpdateSerializer(StrictFieldsMixin, serializers.ModelSerializer):
    """Serializer for updating a course."""
    description = serializers.CharField(required=False, allow_blank=True, max_length=5000)
    duration = serializers.CharField(required=False, allow_blank=True, max_length=50)
    price = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal('0'), max_value=Decimal('100000'), required=False)

    def validate_cover_image(self, value):
        if not value:
            return value
        return validate_uploaded_file(
            value,
            ALLOWED_IMAGE_EXTENSIONS,
            MAX_COURSE_IMAGE_BYTES,
            kind='image',
            label='cover image',
        )

    class Meta:
        model = Course
        fields = [
            'title', 'description', 'category', 'level',
            'cover_image', 'duration', 'is_published',
            'is_free', 'price', 'grade_level',
        ]
