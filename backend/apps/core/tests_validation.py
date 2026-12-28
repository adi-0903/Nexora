"""Tests for strict server-side input validation, URL checks, and HTML email escaping."""
from django.test import SimpleTestCase
from rest_framework import serializers
from rest_framework.test import APIRequestFactory

from apps.core.validators import (
    StrictFieldsMixin,
    validate_http_url,
    validate_strict_query,
)
from apps.ai_tutor.serializers import (
    AIAskSerializer,
    AIGenerateFlashcardsSerializer,
    AIGeneratePlanSerializer,
    CognitiveHistoryQuerySerializer,
)
from apps.emails.email_utils import (
    admin_contact_notification_html,
    contact_acknowledgement_html,
    contact_reply_html,
    welcome_email_html,
)
from apps.analytics.views import _parse_days
from apps.announcements.serializers import AnnouncementCreateSerializer
from apps.assignments.serializers import AssignmentSerializer
from apps.attendance.serializers import AttendanceBulkCreateSerializer
from apps.courses.serializers import CourseCreateSerializer, CourseReviewSerializer
from apps.emails.serializers import ContactMessageSerializer, EmailCampaignSerializer, EmailLogQuerySerializer
from apps.enrollments.serializers import EnrollSerializer
from apps.lessons.serializers import LessonCreateSerializer
from apps.live_classes.serializers import LiveClassCreateSerializer
from apps.notifications.serializers import NotificationSettingSerializer
from apps.offline.serializers import BulkSyncSerializer, SyncProgressSerializer
from apps.payments.serializers import CreateCheckoutSerializer
from apps.progress.serializers import BadgeTradeSerializer, MarkLessonCompleteSerializer
from apps.quizzes.serializers import QuizCreateSerializer, QuizQuestionInlineSerializer, QuizSubmitSerializer
from apps.students.serializers import MentorMessageSerializer, StudentSessionBookingSerializer
from apps.teachers.serializers import TeacherSessionBookingSerializer
from apps.users.serializers import (
    CustomTokenObtainPairSerializer,
    ForgotPasswordVerifySerializer,
    RegisterSerializer,
)


class _SampleStrictSerializer(StrictFieldsMixin, serializers.Serializer):
    name = serializers.CharField(max_length=20)
    age = serializers.IntegerField(min_value=0, max_value=120)


class StrictValidationTests(SimpleTestCase):
    def test_extra_fields_rejected(self):
        ser = _SampleStrictSerializer(data={'name': 'Ada', 'age': 30, 'is_admin': True})
        self.assertFalse(ser.is_valid())
        self.assertIn('is_admin', str(ser.errors))

    def test_huge_text_and_wrong_type_rejected(self):
        ser = _SampleStrictSerializer(data={'name': 'A' * 500, 'age': 'not-an-int'})
        self.assertFalse(ser.is_valid())
        self.assertIn('name', ser.errors)
        self.assertIn('age', ser.errors)

    def test_login_serializer_rejects_extra_field(self):
        ser = CustomTokenObtainPairSerializer(
            data={'email': 'a@b.com', 'password': 'pw', 'role': 'admin'}
        )
        self.assertFalse(ser.is_valid())
        self.assertIn('role', str(ser.errors))

    def test_register_serializer_rejects_extra_field_and_huge_name(self):
        ser = RegisterSerializer(
            data={
                'email': 'test@example.com',
                'name': 'X' * 300,
                'password': 'StrongPassword123!',
                'password_confirm': 'StrongPassword123!',
                'role': 'student',
                'is_superuser': True,
            }
        )
        self.assertFalse(ser.is_valid())
        self.assertIn('is_superuser', str(ser.errors))

    def test_contact_serializer_rejects_huge_message_and_extra_field(self):
        ser = ContactMessageSerializer(
            data={
                'sender_name': 'Alice',
                'sender_email': 'alice@example.com',
                'subject': 'Hello',
                'message': 'M' * 6000,
                'status': 'resolved',
            }
        )
        self.assertFalse(ser.is_valid())
        self.assertIn('status', str(ser.errors))

    def test_forgot_password_verify_requires_4_digit_otp(self):
        ser = ForgotPasswordVerifySerializer(
            data={'identifier': 'alice@example.com', 'otp_code': 'abcd', 'new_password': 'StrongPassword123!'}
        )
        self.assertFalse(ser.is_valid())
        self.assertIn('otp_code', ser.errors)

    def test_ai_ask_rejects_huge_prompt_and_extra_field(self):
        ser = AIAskSerializer(data={'query': 'q' * 5000, 'system_override': 'hack'})
        self.assertFalse(ser.is_valid())
        self.assertIn('system_override', str(ser.errors))

    def test_ai_generate_plan_rejects_bad_hours_and_date(self):
        ser = AIGeneratePlanSerializer(data={'exam_date': 'not-a-date', 'hours_per_day': 99})
        self.assertFalse(ser.is_valid())
        self.assertIn('exam_date', ser.errors)
        self.assertIn('hours_per_day', ser.errors)

    def test_ai_flashcards_rejects_huge_topic(self):
        ser = AIGenerateFlashcardsSerializer(data={'topic': 'T' * 500})
        self.assertFalse(ser.is_valid())
        self.assertIn('topic', ser.errors)

    def test_strict_query_rejects_non_int_days(self):
        factory = APIRequestFactory()
        req = factory.get('/api/v1/ai/cognitive-state/history/?days=abc')
        with self.assertRaises(serializers.ValidationError):
            validate_strict_query(req, CognitiveHistoryQuerySerializer)

    def test_validate_http_url_blocks_unsafe_schemes(self):
        with self.assertRaises(serializers.ValidationError):
            validate_http_url('javascript:alert(1)')
        with self.assertRaises(serializers.ValidationError):
            validate_http_url('data:text/html,<script>alert(1)</script>')
        self.assertEqual(validate_http_url('https://example.com/work'), 'https://example.com/work')

    def test_email_templates_escape_html(self):
        evil = '<script>alert(1)</script><a href="https://evil.test">Click</a>'
        for html_out in (
            welcome_email_html(evil),
            contact_reply_html(evil, evil, evil),
            admin_contact_notification_html(evil, evil, evil, evil),
            contact_acknowledgement_html(evil, evil, evil, evil),
        ):
            self.assertNotIn('<script>', html_out)
            self.assertNotIn('<a href="https://evil.test">', html_out)
            self.assertIn('&lt;script&gt;', html_out)

    def test_email_log_query_serializer_rejects_invalid_values_and_extra_params(self):
        factory = APIRequestFactory()
        req_bad_status = factory.get('/api/v1/emails/logs/?status=hacked')
        with self.assertRaises(serializers.ValidationError):
            validate_strict_query(req_bad_status, EmailLogQuerySerializer)
        req_bad_type = factory.get('/api/v1/emails/logs/?type=bogus')
        with self.assertRaises(serializers.ValidationError):
            validate_strict_query(req_bad_type, EmailLogQuerySerializer)
        req_extra = factory.get('/api/v1/emails/logs/?status=sent&extra=1')
        with self.assertRaises(serializers.ValidationError):
            validate_strict_query(req_extra, EmailLogQuerySerializer)
        req_ok = factory.get('/api/v1/emails/logs/?status=sent&type=welcome')
        self.assertEqual(
            validate_strict_query(req_ok, EmailLogQuerySerializer),
            {'status': 'sent', 'type': 'welcome'},
        )

    def test_write_serializers_reject_extra_fields_and_invalid_bounds(self):
        cases = [
            (AnnouncementCreateSerializer, {'title': 'T' * 300, 'content': 'Hi', 'extra': 1}, 'extra'),
            (AssignmentSerializer, {'course': 'not-a-uuid', 'title': 'HW', 'max_points': 99999, 'status': 'graded'}, 'status'),
            (AttendanceBulkCreateSerializer, {'course_id': '11111111-1111-1111-1111-111111111111', 'start_time': '10:00', 'records': [], 'extra': True}, 'extra'),
            (CourseReviewSerializer, {'rating': 10, 'comment': 'C' * 3000, 'course': '11111111-1111-1111-1111-111111111111'}, 'course'),
            (CourseCreateSerializer, {'title': 'Course', 'price': -5, 'is_featured': True}, 'is_featured'),
            (EmailCampaignSerializer, {'title': 'Promo', 'subject': 'Sub', 'body_html': '<p>Hi</p>', 'sent_count': 999}, 'sent_count'),
            (EnrollSerializer, {'course_id': '11111111-1111-1111-1111-111111111111', 'is_free': True}, 'is_free'),
            (LessonCreateSerializer, {'title': 'Lesson', 'video_url': 'javascript:alert(1)', 'extra': 1}, 'extra'),
            (LiveClassCreateSerializer, {'title': 'Live', 'max_participants': 5000, 'channel_name': 'hack'}, 'channel_name'),
            (NotificationSettingSerializer, {'announcements': 'yes', 'extra': 1}, 'extra'),
            (SyncProgressSerializer, {'download_id': '11111111-1111-1111-1111-111111111111', 'progress_percentage': 150, 'last_position_seconds': -1, 'extra': 1}, 'extra'),
            (BulkSyncSerializer, {'items': [], 'extra': 1}, 'extra'),
            (CreateCheckoutSerializer, {'course_id': 'bad-uuid', 'amount': 0}, 'amount'),
            (BadgeTradeSerializer, {'badge_id': '11111111-1111-1111-1111-111111111111', 'asking_price': 0, 'extra': 1}, 'extra'),
            (MarkLessonCompleteSerializer, {'lesson_id': '11111111-1111-1111-1111-111111111111', 'time_spent': 999999, 'completed': True}, 'completed'),
            (QuizCreateSerializer, {'title': 'Quiz', 'passing_score': 200, 'extra': 1}, 'extra'),
            (QuizQuestionInlineSerializer, {'question_text': 'Q', 'option_a': 'A', 'option_b': 'B', 'option_c': 'C', 'option_d': 'D', 'quiz': 1}, 'quiz'),
            (QuizSubmitSerializer, {'answers': {'q1': 'A'}, 'time_taken': -10, 'score': 100}, 'score'),
            (StudentSessionBookingSerializer, {'topic': 'T' * 300, 'status': 'approved'}, 'status'),
            (MentorMessageSerializer, {'message': 'M' * 3000, 'is_read': True}, 'is_read'),
            (TeacherSessionBookingSerializer, {'status': 'confirmed', 'topic': 'hacked'}, 'topic'),
        ]
        for ser_cls, payload, expected_key in cases:
            ser = ser_cls(data=payload)
            self.assertFalse(ser.is_valid(), f"{ser_cls.__name__} unexpectedly accepted {payload}")
            self.assertIn(expected_key, str(ser.errors), f"{ser_cls.__name__} missing {expected_key} in {ser.errors}")

    def test_lesson_url_rejects_unsafe_scheme(self):
        ser = LessonCreateSerializer(data={'title': 'Safe', 'video_url': 'javascript:alert(1)'})
        self.assertFalse(ser.is_valid())
        self.assertIn('video_url', ser.errors)

    def test_analytics_parse_days_rejects_invalid_and_extra(self):
        with self.assertRaises(serializers.ValidationError):
            _parse_days({'days': 'abc'})
        with self.assertRaises(serializers.ValidationError):
            _parse_days({'days': '999'})
        with self.assertRaises(serializers.ValidationError):
            _parse_days({'days': '30', 'extra': '1'})
        self.assertEqual(_parse_days({'days': '14'}), 14)
