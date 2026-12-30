"""
Safe, invalidation-friendly cache helpers for hot read endpoints.

Uses O(1) namespace version bumping so invalidation works identically on
both Redis (production) and LocMemCache (local dev/tests) without requiring
key-scan commands. Any cache error falls back cleanly to the database.
"""
import hashlib
import logging

from django.core.cache import cache

logger = logging.getLogger(__name__)

_VERSION_KEY_PREFIX = 'mentiq:ns_ver:'
_VERSION_TTL = 60 * 60 * 24 * 30  # 30 days


def safe_cache_get(key, default=None):
    """Fetch from cache; return default on miss or backend error."""
    try:
        return cache.get(key, default)
    except Exception as exc:
        logger.debug('Cache GET failed for key %s: %s', key, exc)
        return default


def safe_cache_set(key, value, timeout=300):
    """Write to cache; ignore backend errors so requests stay healthy."""
    try:
        cache.set(key, value, timeout=timeout)
    except Exception as exc:
        logger.debug('Cache SET failed for key %s: %s', key, exc)


def get_namespace_version(namespace: str) -> int:
    """Return the current integer version for a cache namespace."""
    ver_key = f'{_VERSION_KEY_PREFIX}{namespace}'
    version = safe_cache_get(ver_key)
    if not isinstance(version, int) or version < 1:
        version = 1
        safe_cache_set(ver_key, version, timeout=_VERSION_TTL)
    return version


def bump_namespace_version(namespace: str) -> int:
    """Atomically bump a namespace version to invalidate all derived keys."""
    ver_key = f'{_VERSION_KEY_PREFIX}{namespace}'
    try:
        return cache.incr(ver_key)
    except ValueError:
        new_ver = 2
        safe_cache_set(ver_key, new_ver, timeout=_VERSION_TTL)
        return new_ver
    except Exception as exc:
        logger.debug('Cache INCR failed for namespace %s: %s', namespace, exc)
        return 1


def build_cache_key(namespace: str, *parts) -> str:
    """Build a deterministic, length-safe cache key scoped to a namespace version."""
    version = get_namespace_version(namespace)
    raw = '|'.join(str(part) for part in parts)
    digest = hashlib.sha256(raw.encode('utf-8')).hexdigest()[:32]
    return f'mentiq:{namespace}:v{version}:{digest}'
