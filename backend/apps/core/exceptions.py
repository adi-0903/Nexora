"""
Custom exception handler, Django HTTP error views, and safe exceptions for NEXORA API.
Provides consistent JSON error responses without leaking internals.
"""
import logging
import uuid

from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import JsonResponse
from django.shortcuts import render
from rest_framework import status
from rest_framework.exceptions import APIException, Throttled, ValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler

from .logging_filters import redact_text

logger = logging.getLogger(__name__)


def make_reference_id() -> str:
    """Short opaque correlation ID users can share with support."""
    return f"ERR-{uuid.uuid4().hex[:8].upper()}"


def custom_exception_handler(exc, context):
    """
    Custom exception handler returning consistent JSON error responses.
    Format: { "success": false, "error": { "code": str, "message": str, "details": dict, "reference_id"?: str } }
    """
    response = exception_handler(exc, context)

    if isinstance(exc, DjangoValidationError):
        exc = ValidationError(detail=exc.messages)
        response = exception_handler(exc, context)

    if response is not None:
        if isinstance(exc, Throttled):
            request = context.get('request') if isinstance(context, dict) else None
            view = context.get('view') if isinstance(context, dict) else None
            user = getattr(request, 'user', None)
            user_ident = str(user.id) if (user and getattr(user, 'is_authenticated', False)) else 'anon'
            client_ip = (
                request.META.get('HTTP_X_FORWARDED_FOR', '').split(',')[0].strip()
                or request.META.get('REMOTE_ADDR', 'unknown')
            ) if request else 'unknown'
            wait_secs = int(exc.wait) + 1 if exc.wait is not None else None
            logger.warning(
                "Rate limit exceeded | path=%s method=%s ip=%s user=%s view=%s wait=%ss",
                getattr(request, 'path', 'unknown'),
                getattr(request, 'method', 'unknown'),
                client_ip,
                user_ident,
                view.__class__.__name__ if view else 'unknown',
                wait_secs,
            )
            response.data = {
                'success': False,
                'error': {
                    'code': 'TOO_MANY_REQUESTS',
                    'message': 'Too many requests. Please wait a moment and try again.',
                    'details': {'retry_after_seconds': wait_secs} if wait_secs is not None else {},
                }
            }
            return response

        error_payload = {
            'success': False,
            'error': {
                'code': _get_error_code(response.status_code),
                'message': _get_error_message(exc),
                'details': _get_error_details(response.data),
            }
        }
        response.data = error_payload
    else:
        ref_id = make_reference_id()
        request = context.get('request') if isinstance(context, dict) else None
        logger.error(
            "Unhandled API exception | ref=%s path=%s method=%s error_type=%s detail=%s",
            ref_id,
            getattr(request, 'path', 'unknown'),
            getattr(request, 'method', 'unknown'),
            exc.__class__.__name__,
            redact_text(str(exc)),
            exc_info=exc,
        )
        response = Response(
            {
                'success': False,
                'error': {
                    'code': 'INTERNAL_SERVER_ERROR',
                    'message': f'Something went wrong on our side. Please try again later. (Reference: {ref_id})',
                    'reference_id': ref_id,
                    'details': {},
                }
            },
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    return response


def _get_error_code(status_code):
    codes = {
        400: 'BAD_REQUEST',
        401: 'UNAUTHORIZED',
        403: 'FORBIDDEN',
        404: 'NOT_FOUND',
        405: 'METHOD_NOT_ALLOWED',
        409: 'CONFLICT',
        429: 'TOO_MANY_REQUESTS',
        500: 'INTERNAL_SERVER_ERROR',
    }
    return codes.get(status_code, 'ERROR')


def _get_error_message(exc):
    if hasattr(exc, 'detail'):
        if isinstance(exc.detail, str):
            return exc.detail
        if isinstance(exc.detail, list):
            return exc.detail[0] if exc.detail else 'Please check your input and try again.'
        if isinstance(exc.detail, dict):
            first_key = next(iter(exc.detail), None)
            if first_key:
                val = exc.detail[first_key]
                if isinstance(val, list):
                    return f"{first_key}: {val[0]}"
                return f"{first_key}: {val}"
    return 'Request could not be processed.'


def _get_error_details(data):
    if isinstance(data, dict):
        return {k: v[0] if isinstance(v, list) and len(v) == 1 else v for k, v in data.items()}
    if isinstance(data, list):
        return {'errors': data}
    return {}


# ─── Django HTTP Error Handlers (used when DEBUG=False) ───────────

def _wants_json(request) -> bool:
    accept = request.headers.get('Accept', '') if hasattr(request, 'headers') else ''
    return request.path.startswith('/api/') or 'application/json' in accept.lower()


def _error_response(request, status_code: int, code: str, title: str, message: str, template: str, ref_id: str | None = None):
    if _wants_json(request):
        err = {'code': code, 'message': message, 'details': {}}
        if ref_id:
            err['reference_id'] = ref_id
        return JsonResponse({'success': False, 'error': err}, status=status_code)
    return render(
        request,
        template,
        {
            'status_code': status_code,
            'title': title,
            'message': message,
            'reference_id': ref_id,
        },
        status=status_code,
    )


def custom_400_view(request, exception=None):
    return _error_response(
        request, 400, 'BAD_REQUEST', 'Invalid Request',
        'We could not understand that request. Please check your input and try again.',
        '400.html',
    )


def custom_403_view(request, exception=None):
    return _error_response(
        request, 403, 'FORBIDDEN', 'Access Denied',
        'You do not have permission to access this page.',
        '403.html',
    )


def custom_404_view(request, exception=None):
    return _error_response(
        request, 404, 'NOT_FOUND', 'Page Not Found',
        'We could not find the page or resource you were looking for.',
        '404.html',
    )


def custom_500_view(request):
    ref_id = make_reference_id()
    logger.error("Unhandled server error | ref=%s path=%s method=%s", ref_id, request.path, request.method)
    return _error_response(
        request, 500, 'INTERNAL_SERVER_ERROR', 'Something Went Wrong',
        f'We hit an unexpected issue while handling your request. Please try again shortly. (Reference: {ref_id})',
        '500.html',
        ref_id=ref_id,
    )


# Custom Exceptions
class ConflictError(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = 'Resource conflict.'
    default_code = 'conflict'


class BusinessLogicError(APIException):
    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    default_detail = 'Business rule violation.'
    default_code = 'business_logic_error'


class PaymentError(APIException):
    status_code = status.HTTP_402_PAYMENT_REQUIRED
    default_detail = 'Payment required.'
    default_code = 'payment_required'


class QuotaExceededError(APIException):
    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    default_detail = 'Quota exceeded.'
    default_code = 'quota_exceeded'
