"""
Elasticsearch document definitions for Course search.

Only registered when settings.USE_ELASTICSEARCH is enabled so local dev and
tests without an Elasticsearch service never fail on startup or model saves.
"""
from django.conf import settings

if getattr(settings, 'USE_ELASTICSEARCH', False):
    from django_elasticsearch_dsl import Document, fields
    from django_elasticsearch_dsl.registries import registry

    from .models import Course

    @registry.register_document
    class CourseDocument(Document):
        title = fields.TextField(
            attr='title',
            fields={
                'raw': fields.KeywordField(),
                'suggest': fields.CompletionField(),
            },
        )
        description = fields.TextField(attr='description')
        category = fields.KeywordField(attr='category')
        level = fields.KeywordField(attr='level')
        grade_level = fields.KeywordField(attr='grade_level')
        is_published = fields.BooleanField(attr='is_published')
        is_deleted = fields.BooleanField(attr='is_deleted')
        created_at = fields.DateField(attr='created_at')

        class Index:
            name = 'courses'
            settings = {
                'number_of_shards': 1,
                'number_of_replicas': 0,
            }

        class Django:
            model = Course
            fields = ['id']
