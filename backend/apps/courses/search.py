"""
Course search service backed by Elasticsearch with graceful PostgreSQL fallback.
"""
import logging

from django.conf import settings

logger = logging.getLogger(__name__)


def search_course_ids(query: str, *, category=None, level=None, grade_level=None, limit: int = 200):
    """
    Search published courses in Elasticsearch and return matching course IDs.

    Returns ``None`` when Elasticsearch is disabled or unreachable so the caller
    can transparently fall back to PostgreSQL filtering.
    """
    if not query or not getattr(settings, 'USE_ELASTICSEARCH', False):
        return None

    try:
        from elasticsearch_dsl import Q as ESQ

        from .documents import CourseDocument

        must = [
            ESQ(
                'multi_match',
                query=query,
                fields=['title^3', 'description', 'category'],
                fuzziness='AUTO',
            )
        ]
        filters = [
            ESQ('term', is_deleted=False),
            ESQ('term', is_published=True),
        ]
        if category:
            filters.append(ESQ('term', category=category))
        if level:
            filters.append(ESQ('term', level=level))
        if grade_level:
            filters.append(ESQ('term', grade_level=grade_level))

        search = (
            CourseDocument.search()
            .query('bool', must=must, filter=filters)[:limit]
            .source(['id'])
        )
        return [str(hit.meta.id) for hit in search.execute()]
    except Exception as exc:
        logger.warning('Elasticsearch query failed, falling back to PostgreSQL: %s', exc)
        return None
