"""
Core views - Health check, API root info.
"""
import logging

from django.conf import settings
from django.db import connection
from django.core.cache import cache
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

logger = logging.getLogger(__name__)


class HealthCheckView(APIView):
    """System health check endpoint - checks DB, Redis, and Celery without leaking internals."""
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = []

    def get(self, request):
        health = {
            'status': 'healthy',
            'services': {}
        }

        # Check Database
        try:
            with connection.cursor() as cursor:
                cursor.execute('SELECT 1')
            health['services']['database'] = {'status': 'up'}
        except Exception as e:
            logger.error("Health check database failure: %s", e.__class__.__name__, exc_info=e)
            health['services']['database'] = {'status': 'down'}
            health['status'] = 'degraded'

        # Check Cache
        cache_backend = settings.CACHES.get('default', {}).get('BACKEND', '')
        cache_type = 'redis' if 'redis' in cache_backend.lower() else 'locmem'
        try:
            cache.set('health_check', 'ok', 10)
            result = cache.get('health_check')
            if result == 'ok':
                health['services']['cache'] = {'status': 'up', 'type': cache_type}
            else:
                health['services']['cache'] = {'status': 'degraded', 'type': cache_type}
                health['status'] = 'degraded'
        except Exception as e:
            logger.error("Health check cache failure: %s", e.__class__.__name__, exc_info=e)
            health['services']['cache'] = {'status': 'down', 'type': cache_type}
            health['status'] = 'degraded'

        # Check Celery (only when Redis broker is enabled in this environment)
        if getattr(settings, 'REDIS_URL', '') and getattr(settings, 'USE_REMOTE_REDIS', False):
            try:
                from config.celery import app as celery_app
                inspector = celery_app.control.inspect(timeout=1.0)
                active = inspector.active()
                if active is not None:
                    health['services']['celery'] = {'status': 'up', 'workers': len(active)}
                else:
                    health['services']['celery'] = {'status': 'down', 'workers': 0}
            except Exception:
                health['services']['celery'] = {'status': 'unknown'}
        else:
            health['services']['celery'] = {'status': 'disabled'}

        status_code = status.HTTP_200_OK if health['status'] == 'healthy' else status.HTTP_503_SERVICE_UNAVAILABLE
        return Response(health, status=status_code)


class SignedMediaDownloadView(APIView):
    """
    GET /api/v1/media/signed/<token>/
    Serves a private uploaded file using a short-lived HMAC-signed token.
    Never exposes raw storage paths or allows directory traversal.
    """
    permission_classes = [AllowAny]

    def get(self, request, token):
        import os
        from pathlib import Path
        from django.core import signing
        from django.http import FileResponse
        from apps.core.validators import DEFAULT_SIGNED_URL_TTL_SECONDS, verify_signed_file_token

        try:
            payload = verify_signed_file_token(token, max_age=DEFAULT_SIGNED_URL_TTL_SECONDS)
        except signing.SignatureExpired:
            return Response(
                {'success': False, 'error': {'code': 'FORBIDDEN', 'message': 'This download link has expired.'}},
                status=status.HTTP_403_FORBIDDEN,
            )
        except signing.BadSignature:
            return Response(
                {'success': False, 'error': {'code': 'FORBIDDEN', 'message': 'Invalid download link.'}},
                status=status.HTTP_403_FORBIDDEN,
            )

        bound_user = payload.get('u')
        if bound_user:
            if not request.user.is_authenticated or str(request.user.id) != str(bound_user):
                return Response(
                    {'success': False, 'error': {'code': 'FORBIDDEN', 'message': 'You do not have permission to access this file.'}},
                    status=status.HTTP_403_FORBIDDEN,
                )

        stored_path = (payload.get('p') or '').replace('\\', '/').lstrip('/')
        if not stored_path or '..' in stored_path.split('/'):
            return Response(
                {'success': False, 'error': {'code': 'FORBIDDEN', 'message': 'Invalid file reference.'}},
                status=status.HTTP_403_FORBIDDEN,
            )

        media_root = Path(settings.MEDIA_ROOT).resolve()
        candidate = (media_root / stored_path).resolve()
        if not str(candidate).startswith(str(media_root) + os.sep) or not candidate.is_file():
            return Response(
                {'success': False, 'error': {'code': 'NOT_FOUND', 'message': 'File not found.'}},
                status=status.HTTP_404_NOT_FOUND,
            )

        response = FileResponse(open(candidate, 'rb'), as_attachment=True, filename=candidate.name)
        response['X-Content-Type-Options'] = 'nosniff'
        response['Cache-Control'] = 'private, no-store'
        return response
