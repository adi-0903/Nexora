"""Tests proving errors never leak stack traces, DB errors, versions, or secrets."""
import logging
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings
from rest_framework.test import APIRequestFactory

from apps.ai_tutor.services import QbitService
from apps.core.exceptions import custom_exception_handler
from apps.core.logging_filters import SensitiveDataFilter, redact_text
from apps.core.views import HealthCheckView


class SafeErrorHandlingTests(SimpleTestCase):
    def test_unhandled_500_returns_friendly_message_and_ref_id(self):
        factory = APIRequestFactory()
        req = factory.get('/api/v1/broken/')
        exc = RuntimeError('FATAL: password authentication failed for user "postgres" at /srv/app/db.py')
        with self.assertLogs('apps.core.exceptions', level='ERROR'):
            res = custom_exception_handler(exc, {'request': req})
        self.assertEqual(res.status_code, 500)
        self.assertFalse(res.data['success'])
        err = res.data['error']
        self.assertEqual(err['code'], 'INTERNAL_SERVER_ERROR')
        self.assertTrue(err['reference_id'].startswith('ERR-'))
        serialized = str(res.data)
        self.assertNotIn('postgres', serialized)
        self.assertNotIn('/srv/app', serialized)
        self.assertNotIn('Traceback', serialized)

    @override_settings(DEBUG=False, ALLOWED_HOSTS=['*'], SECURE_SSL_REDIRECT=False)
    def test_bad_api_url_returns_clean_json_404(self):
        res = self.client.get('/api/v1/does-not-exist-anywhere/')
        self.assertEqual(res.status_code, 404)
        self.assertEqual(res['Content-Type'], 'application/json')
        data = res.json()
        self.assertFalse(data['success'])
        self.assertEqual(data['error']['code'], 'NOT_FOUND')
        self.assertNotIn('urlpatterns', str(data))

    @override_settings(DEBUG=False, ALLOWED_HOSTS=['*'], SECURE_SSL_REDIRECT=False)
    def test_bad_browser_url_renders_nexora_404_page(self):
        res = self.client.get('/some/nonexistent/page/')
        self.assertEqual(res.status_code, 404)
        html = res.content.decode('utf-8')
        self.assertIn('NEXORA', html)
        self.assertIn('Page Not Found', html)
        self.assertNotIn('Traceback', html)
        self.assertNotIn('urlpatterns', html)

    def test_custom_500_view_returns_ref_id_without_internals(self):
        from apps.core.exceptions import custom_500_view
        factory = APIRequestFactory()
        req = factory.get('/api/v1/explode/')
        with self.assertLogs('apps.core.exceptions', level='ERROR'):
            res = custom_500_view(req)
        self.assertEqual(res.status_code, 500)
        self.assertIn(b'ERR-', res.content)
        self.assertNotIn(b'Traceback', res.content)

    def test_health_check_hides_raw_db_and_cache_errors(self):
        factory = APIRequestFactory()
        req = factory.get('/api/health/')
        with patch('apps.core.views.connection') as mock_conn, \
             patch('apps.core.views.cache.set', side_effect=RuntimeError('redis://secret@host:6379 down')), \
             self.assertLogs('apps.core.views', level='ERROR'):
            mock_conn.cursor.side_effect = RuntimeError('secret-db-host:5432 refused')
            res = HealthCheckView.as_view()(req)
        self.assertEqual(res.status_code, 503)
        self.assertNotIn('version', res.data)
        body = str(res.data)
        self.assertNotIn('secret-db-host', body)
        self.assertNotIn('redis://secret', body)
        self.assertNotIn('error', res.data['services']['database'])
        self.assertNotIn('error', res.data['services']['cache'])

    def test_ai_service_does_not_leak_debug_error_to_user(self):
        svc = QbitService()
        svc.api_key = 'fake-test-key'
        with patch('apps.ai_tutor.services._GROQ_HTTP_CLIENT.post', side_effect=RuntimeError('TLS cert path /etc/ssl/private.pem')), \
             self.assertLogs('apps.ai_tutor.services', level='WARNING'):
            reply = svc._call_ai([{'role': 'user', 'content': 'Hi'}])
        self.assertNotIn('Debug:', reply)
        self.assertNotIn('/etc/ssl/private.pem', reply)
        self.assertIn('temporarily unavailable', reply.lower())

    def test_sensitive_data_filter_redacts_secrets_and_emails(self):
        raw = 'Authorization: Bearer eyJhbGciOiJIUzI1NiJ9.abcdef123456 password=MySecret! otp_code=4821 user=alice@example.com'
        redacted = redact_text(raw)
        self.assertNotIn('eyJhbGciOiJIUzI1NiJ9', redacted)
        self.assertNotIn('MySecret!', redacted)
        self.assertNotIn('4821', redacted)
        self.assertNotIn('alice@example.com', redacted)
        self.assertIn('[REDACTED]', redacted)
        self.assertIn('a***@example.com', redacted)

        record = logging.LogRecord('test', logging.ERROR, __file__, 1, 'token=%s', ('super_secret_token_999',), None)
        SensitiveDataFilter().filter(record)
        self.assertNotIn('super_secret_token_999', record.getMessage())
        self.assertIn('[REDACTED]', record.getMessage())
