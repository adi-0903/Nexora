"""Tests for apps.core.cache_utils and Celery beat schedule consolidation."""
from unittest.mock import patch

from django.core.cache import cache
from django.test import SimpleTestCase, override_settings

from apps.core.cache_utils import (
    build_cache_key,
    bump_namespace_version,
    get_namespace_version,
    safe_cache_get,
    safe_cache_set,
)
from config.celery import app as celery_app


@override_settings(
    CACHES={
        'default': {
            'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
            'LOCATION': 'test-cache-utils',
        }
    }
)
class CacheUtilsTests(SimpleTestCase):
    def setUp(self):
        cache.clear()

    def test_namespace_version_bump_changes_keys(self):
        self.assertEqual(get_namespace_version('courses'), 1)
        k1 = build_cache_key('courses', 'list', 'student:10', 'page=1')
        k1_same = build_cache_key('courses', 'list', 'student:10', 'page=1')
        self.assertEqual(k1, k1_same)

        new_ver = bump_namespace_version('courses')
        self.assertGreater(new_ver, 1)

        k2 = build_cache_key('courses', 'list', 'student:10', 'page=1')
        self.assertNotEqual(k1, k2)

    def test_safe_cache_handles_backend_errors(self):
        with patch('apps.core.cache_utils.cache.get', side_effect=RuntimeError('redis down')):
            self.assertIsNone(safe_cache_get('any-key'))
            self.assertEqual(safe_cache_get('any-key', default='fallback'), 'fallback')

        with patch('apps.core.cache_utils.cache.set', side_effect=RuntimeError('redis down')):
            # Must not raise
            safe_cache_set('any-key', {'ok': True}, timeout=60)

    def test_celery_beat_schedule_includes_all_tasks(self):
        schedule = celery_app.conf.beat_schedule
        expected = {
            'cleanup-expired-tokens',
            'generate-daily-analytics',
            'cleanup-stale-live-classes',
            'weekly-progress-reminders',
            'sync-gmail-inbox',
        }
        self.assertTrue(expected.issubset(set(schedule.keys())))

    def test_course_search_returns_none_when_elasticsearch_disabled(self):
        from apps.courses.search import search_course_ids

        with override_settings(USE_ELASTICSEARCH=False):
            self.assertIsNone(search_course_ids('python'))
