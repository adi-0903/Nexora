"""
Quiz serializers.
"""
from rest_framework import serializers
from apps.core.validators import StrictFieldsMixin
from .models import Quiz, QuizAttempt, QuizQuestion


class QuizQuestionSerializer(serializers.ModelSerializer):
    """Question with options (hides correct answer for students)."""
    options = serializers.ReadOnlyField()

    class Meta:
        model = QuizQuestion
        fields = [
            'id', 'question_text', 'option_a', 'option_b',
            'option_c', 'option_d', 'sequence_number', 'options',
        ]


class QuizQuestionWithAnswerSerializer(serializers.ModelSerializer):
    """Question with correct answer and explanation (for teachers and results)."""
    options = serializers.ReadOnlyField()

    class Meta:
        model = QuizQuestion
        fields = [
            'id', 'question_text', 'option_a', 'option_b',
            'option_c', 'option_d', 'correct_answer',
            'sequence_number', 'explanation', 'options',
        ]


class QuizQuestionCreateSerializer(StrictFieldsMixin, serializers.ModelSerializer):
    """Create/update a quiz question."""
    quiz = serializers.PrimaryKeyRelatedField(queryset=Quiz.objects.all(), required=False)
    question_text = serializers.CharField(min_length=2, max_length=2000)
    option_a = serializers.CharField(min_length=1, max_length=500)
    option_b = serializers.CharField(min_length=1, max_length=500)
    option_c = serializers.CharField(min_length=1, max_length=500)
    option_d = serializers.CharField(min_length=1, max_length=500)
    explanation = serializers.CharField(required=False, allow_blank=True, max_length=2000)
    sequence_number = serializers.IntegerField(required=False, min_value=0, max_value=1000)

    class Meta:
        model = QuizQuestion
        fields = [
            'quiz', 'question_text', 'option_a', 'option_b',
            'option_c', 'option_d', 'correct_answer',
            'sequence_number', 'explanation',
        ]


class QuizListSerializer(serializers.ModelSerializer):
    """Quiz listing with basic info and per-student attempt summary."""
    course_title = serializers.CharField(source='course.title', read_only=True)
    question_count = serializers.SerializerMethodField()
    total_marks = serializers.SerializerMethodField()
    attempts_count = serializers.SerializerMethodField()
    best_score = serializers.SerializerMethodField()
    is_completed = serializers.SerializerMethodField()

    class Meta:
        model = Quiz
        fields = [
            'id', 'title', 'description', 'course', 'course_title',
            'duration', 'passing_score', 'is_published',
            'question_count', 'total_marks', 'attempts_count',
            'best_score', 'is_completed', 'max_attempts', 'created_at',
        ]

    def get_question_count(self, obj):
        annotated = getattr(obj, '_question_count', None)
        return annotated if annotated is not None else obj.question_count

    def get_total_marks(self, obj):
        return self.get_question_count(obj)

    def _get_attempt_stats(self, obj):
        stats_map = self.context.get('attempt_stats_map') or {}
        return stats_map.get(obj.id, {})

    def get_attempts_count(self, obj):
        return self._get_attempt_stats(obj).get('attempts_count', 0)

    def get_best_score(self, obj):
        return self._get_attempt_stats(obj).get('best_score')

    def get_is_completed(self, obj):
        return self.get_attempts_count(obj) > 0


class QuizDetailSerializer(serializers.ModelSerializer):
    """Full quiz with questions (for taking the quiz)."""
    course_title = serializers.CharField(source='course.title', read_only=True)
    questions = QuizQuestionSerializer(many=True, read_only=True)
    question_count = serializers.ReadOnlyField()

    class Meta:
        model = Quiz
        fields = [
            'id', 'title', 'description', 'course', 'course_title',
            'duration', 'passing_score', 'is_published',
            'question_count', 'max_attempts', 'questions',
            'created_at', 'updated_at',
        ]


class QuizTeacherDetailSerializer(QuizDetailSerializer):
    """Full quiz including correct answers & explanations for the owning teacher/admin."""
    questions = QuizQuestionWithAnswerSerializer(many=True, read_only=True)


class QuizQuestionInlineSerializer(StrictFieldsMixin, serializers.ModelSerializer):
    """Question serializer for nested creation inside a quiz (no quiz FK needed)."""
    question_text = serializers.CharField(min_length=2, max_length=2000)
    option_a = serializers.CharField(min_length=1, max_length=500)
    option_b = serializers.CharField(min_length=1, max_length=500)
    option_c = serializers.CharField(min_length=1, max_length=500)
    option_d = serializers.CharField(min_length=1, max_length=500)
    explanation = serializers.CharField(required=False, allow_blank=True, max_length=2000)
    sequence_number = serializers.IntegerField(required=False, min_value=0, max_value=1000)

    class Meta:
        model = QuizQuestion
        fields = [
            'question_text', 'option_a', 'option_b',
            'option_c', 'option_d', 'correct_answer',
            'sequence_number', 'explanation',
        ]


class QuizCreateSerializer(StrictFieldsMixin, serializers.ModelSerializer):
    """Create a quiz."""
    title = serializers.CharField(min_length=2, max_length=200)
    description = serializers.CharField(required=False, allow_blank=True, max_length=2000)
    duration = serializers.IntegerField(required=False, min_value=0, max_value=600)
    passing_score = serializers.IntegerField(required=False, min_value=0, max_value=100)
    max_attempts = serializers.IntegerField(required=False, min_value=0, max_value=100)
    questions = QuizQuestionInlineSerializer(many=True, required=False)

    def validate_questions(self, value):
        if len(value) > 200:
            raise serializers.ValidationError('Maximum 200 questions allowed per quiz.')
        return value

    class Meta:
        model = Quiz
        fields = [
            'course', 'title', 'description', 'duration',
            'passing_score', 'is_published', 'max_attempts', 'questions',
        ]

    def validate(self, attrs):
        course = attrs.get('course') or getattr(self.instance, 'course', None)
        request = self.context.get('request')
        if request and course and course.teacher != request.user:
            raise serializers.ValidationError('You can only add quizzes to your own courses.')
        return attrs

    def create(self, validated_data):
        questions_data = validated_data.pop('questions', [])
        quiz = Quiz.objects.create(**validated_data)
        for q_data in questions_data:
            q_data['quiz'] = quiz
            QuizQuestion.objects.create(**q_data)
        return quiz


class QuizSubmitSerializer(StrictFieldsMixin, serializers.Serializer):
    """Submit quiz answers for grading."""
    answers = serializers.DictField(
        child=serializers.CharField(max_length=16),
        help_text='{"question_id": "selected_answer_letter"}',
    )
    time_taken = serializers.IntegerField(required=False, min_value=0, max_value=86400, default=0)

    def validate_answers(self, value):
        if len(value) > 200:
            raise serializers.ValidationError('Maximum 200 answers allowed per submission.')
        return value


class QuizAttemptSerializer(serializers.ModelSerializer):
    """Quiz attempt result."""
    quiz_title = serializers.CharField(source='quiz.title', read_only=True)
    percentage = serializers.ReadOnlyField()
    passed = serializers.ReadOnlyField()

    class Meta:
        model = QuizAttempt
        fields = [
            'id', 'quiz', 'quiz_title', 'score', 'total_questions',
            'percentage', 'passed', 'time_taken', 'completed_at',
        ]


class QuizAttemptDetailSerializer(serializers.ModelSerializer):
    """Detailed attempt with answers and correct answers."""
    quiz_title = serializers.CharField(source='quiz.title', read_only=True)
    percentage = serializers.ReadOnlyField()
    passed = serializers.ReadOnlyField()
    questions = serializers.SerializerMethodField()

    class Meta:
        model = QuizAttempt
        fields = [
            'id', 'quiz', 'quiz_title', 'score', 'total_questions',
            'percentage', 'passed', 'answers', 'time_taken',
            'completed_at', 'questions',
        ]

    def get_questions(self, obj):
        questions = obj.quiz.questions.all()
        return QuizQuestionWithAnswerSerializer(questions, many=True).data
