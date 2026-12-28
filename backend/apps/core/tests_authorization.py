"""Cross-user authorization & IDOR regression tests (User A vs User B)."""
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase
from rest_framework import serializers
from rest_framework.test import APIRequestFactory, force_authenticate

from apps.announcements.serializers import AnnouncementCreateSerializer
from apps.live_classes.serializers import LiveClassCreateSerializer
from apps.live_classes.views import (
    LiveClassAttendanceView,
    LiveClassChatView,
    LiveClassParticipantsView,
    _can_access_live_class,
)
from apps.progress.serializers import LeaderboardEntrySerializer
from apps.students.serializers import MentorMessageSerializer, StudentSessionBookingSerializer
from apps.teachers.views import TeacherStudentDetailView


class CrossUserAuthorizationTests(SimpleTestCase):
    def setUp(self):
        self.factory = APIRequestFactory()
        self.student_a = SimpleNamespace(
            is_authenticated=True, role='student',
            id='00000000-0000-0000-0000-0000000000a1',
            pk='00000000-0000-0000-0000-0000000000a1',
            name='Student A', email='a@example.com',
        )
        self.student_b = SimpleNamespace(
            is_authenticated=True, role='student',
            id='00000000-0000-0000-0000-0000000000a2',
            pk='00000000-0000-0000-0000-0000000000a2',
            name='Student B', email='b@secret.com',
        )
        self.teacher_a = SimpleNamespace(
            is_authenticated=True, role='teacher',
            id='00000000-0000-0000-0000-0000000000b1',
            pk='00000000-0000-0000-0000-0000000000b1',
            name='Teacher A',
        )
        self.teacher_b = SimpleNamespace(
            is_authenticated=True, role='teacher',
            id='00000000-0000-0000-0000-0000000000b2',
            pk='00000000-0000-0000-0000-0000000000b2',
            name='Teacher B',
        )
        self.course_b = SimpleNamespace(
            id='11111111-1111-1111-1111-111111111111',
            teacher_id=self.teacher_b.id,
        )
        self.live_class_b = SimpleNamespace(
            id='22222222-2222-2222-2222-222222222222',
            teacher_id=self.teacher_b.id,
            course_id=self.course_b.id,
        )

    def test_unenrolled_student_blocked_from_live_class_participants_and_chat(self):
        with patch('apps.live_classes.views.LiveClass.objects.select_related') as ml, \
             patch('apps.live_classes.views.Enrollment.objects.filter') as me:
            ml.return_value.get.return_value = self.live_class_b
            me.return_value.exists.return_value = False

            req_p = self.factory.get(f'/api/v1/live-classes/{self.live_class_b.id}/participants/')
            force_authenticate(req_p, user=self.student_a)
            self.assertEqual(LiveClassParticipantsView.as_view()(req_p, id=self.live_class_b.id).status_code, 403)

            req_cg = self.factory.get(f'/api/v1/live-classes/{self.live_class_b.id}/chat/')
            force_authenticate(req_cg, user=self.student_a)
            self.assertEqual(LiveClassChatView.as_view()(req_cg, id=self.live_class_b.id).status_code, 403)

            req_cp = self.factory.post(f'/api/v1/live-classes/{self.live_class_b.id}/chat/', {'message': 'hi'}, format='json')
            force_authenticate(req_cp, user=self.student_a)
            self.assertEqual(LiveClassChatView.as_view()(req_cp, id=self.live_class_b.id).status_code, 403)

    def test_enrolled_student_and_owner_can_access_live_class(self):
        with patch('apps.live_classes.views.Enrollment.objects.filter') as me:
            me.return_value.exists.return_value = True
            self.assertTrue(_can_access_live_class(self.student_a, self.live_class_b))
            self.assertTrue(_can_access_live_class(self.teacher_b, self.live_class_b))
            self.assertFalse(_can_access_live_class(self.teacher_a, self.live_class_b))

    def test_teacher_cannot_read_unenrolled_student_details(self):
        with patch('apps.teachers.views.User.objects.get', return_value=self.student_b), \
             patch('apps.teachers.views.Course.objects.filter', return_value=MagicMock()), \
             patch('apps.teachers.views.Enrollment.objects.filter') as me:
            qs = MagicMock()
            qs.exists.return_value = False
            me.return_value.select_related.return_value = qs

            req = self.factory.get(f'/api/v1/teachers/students/{self.student_b.id}/')
            force_authenticate(req, user=self.teacher_a)
            res = TeacherStudentDetailView.as_view()(req, student_id=self.student_b.id)
            self.assertEqual(res.status_code, 404)
            self.assertNotIn('b@secret.com', str(res.data))

    def test_teacher_cannot_mark_attendance_for_unenrolled_student(self):
        with patch('apps.live_classes.views.LiveClass.objects.get', return_value=self.live_class_b), \
             patch('apps.live_classes.views.Enrollment.objects.filter') as me:
            me.return_value.values_list.return_value = []
            req = self.factory.post(
                f'/api/v1/live-classes/{self.live_class_b.id}/attendance/',
                {'attendance': [{'student_id': self.student_a.id, 'is_present': True}]},
                format='json',
            )
            force_authenticate(req, user=self.teacher_b)
            res = LiveClassAttendanceView.as_view()(req, id=self.live_class_b.id)
            self.assertEqual(res.status_code, 403)

    def test_teacher_cannot_post_announcement_or_live_class_to_other_teachers_course(self):
        req = SimpleNamespace(user=self.teacher_a)
        ann = AnnouncementCreateSerializer(context={'request': req})
        with self.assertRaises(serializers.ValidationError):
            ann.validate_course(self.course_b)

        lc = LiveClassCreateSerializer(context={'request': req})
        with self.assertRaises(serializers.ValidationError):
            lc.validate_course(self.course_b)

        # Owning teacher succeeds
        req_b = SimpleNamespace(user=self.teacher_b)
        self.assertEqual(AnnouncementCreateSerializer(context={'request': req_b}).validate_course(self.course_b), self.course_b)
        self.assertEqual(LiveClassCreateSerializer(context={'request': req_b}).validate_course(self.course_b), self.course_b)

    def test_student_cannot_book_or_message_another_student(self):
        booking_ser = StudentSessionBookingSerializer()
        with self.assertRaises(serializers.ValidationError):
            booking_ser.validate_teacher(self.student_b)
        self.assertEqual(booking_ser.validate_teacher(self.teacher_a), self.teacher_a)

        msg_ser = MentorMessageSerializer()
        with self.assertRaises(serializers.ValidationError):
            msg_ser.validate_receiver(self.student_b)
        self.assertEqual(msg_ser.validate_receiver(self.teacher_a), self.teacher_a)

    def test_leaderboard_does_not_expose_student_email(self):
        fields = LeaderboardEntrySerializer().fields
        self.assertNotIn('student_email', fields)
        self.assertIn('student_name', fields)
