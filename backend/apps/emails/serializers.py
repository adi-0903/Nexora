"""
Email Serializers
"""
from rest_framework import serializers
from apps.core.validators import StrictFieldsMixin
from .models import ContactMessage, EmailCampaign, EmailLog, InboxEmail


class ContactMessageSerializer(StrictFieldsMixin, serializers.ModelSerializer):
    sender_name = serializers.CharField(required=True, min_length=2, max_length=120)
    sender_email = serializers.EmailField(required=True, max_length=254)
    subject = serializers.CharField(required=True, min_length=2, max_length=200)
    message = serializers.CharField(required=True, min_length=5, max_length=5000)

    class Meta:
        model = ContactMessage
        fields = [
            'id', 'sender_name', 'sender_email', 'subject',
            'message', 'status', 'reply_text', 'replied_at', 'created_at',
        ]
        read_only_fields = ['id', 'status', 'reply_text', 'replied_at', 'created_at']


class EmailLogQuerySerializer(StrictFieldsMixin, serializers.Serializer):
    type = serializers.ChoiceField(choices=EmailLog.TypeChoices.values, required=False)
    status = serializers.ChoiceField(choices=EmailLog.StatusChoices.values, required=False)


class EmailCampaignSerializer(StrictFieldsMixin, serializers.ModelSerializer):
    title = serializers.CharField(min_length=2, max_length=200)
    subject = serializers.CharField(min_length=2, max_length=255)
    body_html = serializers.CharField(min_length=1, max_length=50000)
    body_text = serializers.CharField(required=False, allow_blank=True, max_length=50000)

    class Meta:
        model = EmailCampaign
        fields = [
            'id', 'title', 'subject', 'body_html', 'body_text',
            'audience', 'status', 'scheduled_at', 'sent_at',
            'total_recipients', 'sent_count', 'failed_count', 'created_at',
        ]
        read_only_fields = [
            'id', 'status', 'sent_at',
            'total_recipients', 'sent_count', 'failed_count', 'created_at',
        ]


class EmailLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = EmailLog
        fields = [
            'id', 'recipient_email', 'recipient_name', 'subject',
            'email_type', 'status', 'error_message', 'created_at',
        ]
        read_only_fields = fields


class InboxEmailSerializer(serializers.ModelSerializer):
    class Meta:
        model = InboxEmail
        fields = [
            'id', 'sender_email', 'sender_name', 'subject',
            'body', 'received_at', 'is_read', 'created_at',
        ]
        read_only_fields = fields
