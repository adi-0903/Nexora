"""
Regression tests for Analytics views.
Covers:
  - Teacher-only platform analytics access
  - Cross-teacher course IDOR blocked
  - Invalid 'days' query param rejected cleanly with 400 (not 500)
"""
from django.test import TestCase, override_settings
from rest_framework import status
from rest_framework.test import APIClient
from django.contrib.auth import get_user_model

User = get_user_model()


def _u(email, role='student', name='User'):
    return User.objects.create_user(email=email, password='TestPass123!', name=name, role=role)


def _course(teacher, title='AnalyticsCourse'):
    from apps.courses.models import Course
    return Course.objects.create(
        teacher=teacher,
        title=title,
        description='desc',
        category='mathematics',
        level='beginner',
        is_free=True,
        is_published=True,
        price=0.0,
    )


@override_settings(SECURE_SSL_REDIRECT=False, ALLOWED_HOSTS=['*'])
class AnalyticsPermissionTest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.teacher = _u('ana2_tc@mentiq.com', role='teacher', name='AnaTc2')
        self.teacher2 = _u('ana2_tc2@mentiq.com', role='teacher', name='AnaTc2b')
        self.student = _u('ana2_st@mentiq.com', role='student', name='AnaSt2')
        self.course = _course(self.teacher)

    def test_student_cannot_access_platform_analytics(self):
        self.client.force_authenticate(user=self.student)
        resp = self.client.get('/api/v1/analytics/platform/')
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)

    def test_teacher_can_access_platform_analytics(self):
        self.client.force_authenticate(user=self.teacher)
        resp = self.client.get('/api/v1/analytics/platform/')
        self.assertIn(resp.status_code, [status.HTTP_200_OK])

    def test_cross_teacher_course_analytics_blocked(self):
        """Regression for issue #3: teacher2 cannot see teacher1's course analytics."""
        self.client.force_authenticate(user=self.teacher2)
        resp = self.client.get(f'/api/v1/analytics/course/{self.course.id}/')
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)

    def test_owning_teacher_can_access_course_analytics(self):
        self.client.force_authenticate(user=self.teacher)
        resp = self.client.get(f'/api/v1/analytics/course/{self.course.id}/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)

    def test_invalid_days_returns_400(self):
        self.client.force_authenticate(user=self.teacher)
        resp = self.client.get('/api/v1/analytics/platform/history/?days=abc')
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_negative_days_returns_400(self):
        self.client.force_authenticate(user=self.teacher)
        resp = self.client.get('/api/v1/analytics/platform/history/?days=-5')
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_huge_days_returns_400(self):
        self.client.force_authenticate(user=self.teacher)
        resp = self.client.get('/api/v1/analytics/platform/history/?days=99999')
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
