"""
Email API Views
Endpoints for contact forms, inbox reading, and campaign management.
"""
import logging
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle, UserRateThrottle
from rest_framework.views import APIView

from apps.core.permissions import IsStaff
from apps.core.throttles import (
    ContactFormIPThrottle,
    ContactFormUserThrottle,
    EmailCampaignSendThrottle,
    EmailInboxSyncThrottle,
    EmailJSConfigThrottle,
)

from apps.core.validators import validate_strict_query
from .models import ContactMessage, EmailCampaign, EmailLog, InboxEmail
from .serializers import (
    ContactMessageSerializer, EmailCampaignSerializer,
    EmailLogQuerySerializer, EmailLogSerializer, InboxEmailSerializer,
)

logger = logging.getLogger(__name__)


# ─── Contact Form (Public) ────────────────────────────────────────

class ContactFormView(APIView):
    """
    POST /api/v1/emails/contact/
    Anyone (logged in or not) can submit a contact form.
    Saves to DB and notifies admin via email.
    """
    permission_classes = [AllowAny]
    throttle_classes = [AnonRateThrottle, UserRateThrottle, ContactFormIPThrottle, ContactFormUserThrottle]

    def post(self, request):
        payload = request.data.copy() if hasattr(request.data, 'copy') else dict(request.data)
        # Allow frontend aliases `name`, `email`, `is_priority` without allowing arbitrary extra keys
        if 'is_priority' in payload:
            raw_priority = payload.pop('is_priority')
            if isinstance(raw_priority, list):
                raw_priority = raw_priority[0] if raw_priority else False
            if raw_priority not in (True, False, 'true', 'false', 'True', 'False', '1', '0', 1, 0):
                return Response(
                    {'success': False, 'errors': {'is_priority': ['Must be a valid boolean.']}},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            is_priority = raw_priority in (True, 'true', 'True', '1', 1)
        else:
            is_priority = False
        if 'name' in payload:
            name_val = payload.pop('name')
            if not payload.get('sender_name'):
                payload['sender_name'] = name_val
        if 'email' in payload:
            email_val = payload.pop('email')
            if not payload.get('sender_email'):
                payload['sender_email'] = email_val

        if is_priority:
            if not request.user or not request.user.is_authenticated:
                return Response(
                    {'success': False, 'error': {'message': 'Authentication required for Priority Support.'}},
                    status=status.HTTP_401_UNAUTHORIZED,
                )
            from apps.payments.entitlements import require_feature_response
            blocked = require_feature_response(request.user, 'priority_support')
            if blocked:
                return blocked

        serializer = ContactMessageSerializer(data=payload)
        if not serializer.is_valid():
            return Response(
                {'success': False, 'errors': serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        extra = {'user': request.user if request.user.is_authenticated else None}
        if is_priority:
            subj = serializer.validated_data.get('subject', '')
            if not subj.startswith('[PRIORITY 24/7]'):
                extra['subject'] = f"[PRIORITY 24/7] {subj}".strip()
        contact = serializer.save(**extra)

        # Notify admin + send professional acknowledgement to user
        try:
            from .email_utils import notify_admin_of_contact, send_contact_acknowledgement
            notify_admin_of_contact(contact)
            send_contact_acknowledgement(contact)
        except Exception as e:
            logger.warning(f"Email notification failed: {e}")

        return Response(
            {
                'success': True,
                'message': (
                    'Your Priority 24/7 Support request has been escalated!'
                    if is_priority
                    else "Your message has been sent. We'll get back to you shortly!"
                ),
                'data': {'id': str(contact.id), 'is_priority': is_priority},
            },
            status=status.HTTP_201_CREATED,
        )


# ─── My Contact Messages (Authenticated) ─────────────────────────

class MyContactMessagesView(generics.ListAPIView):
    """GET /api/v1/emails/contact/mine/ — List logged-in user's submitted messages."""
    serializer_class = ContactMessageSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return ContactMessage.objects.filter(user=self.request.user)

    def list(self, request, *args, **kwargs):
        qs = self.get_queryset()
        serializer = self.get_serializer(qs, many=True)
        return Response({'success': True, 'data': serializer.data})


# ─── Email Campaigns (Staff) ──────────────────────────────────────

class EmailCampaignListCreateView(generics.ListCreateAPIView):
    """
    GET  /api/v1/emails/campaigns/  — List campaigns
    POST /api/v1/emails/campaigns/  — Create campaign
    """
    serializer_class = EmailCampaignSerializer
    permission_classes = [IsStaff]
    queryset = EmailCampaign.objects.all()

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    def list(self, request, *args, **kwargs):
        qs = self.get_queryset()
        serializer = self.get_serializer(qs, many=True)
        return Response({'success': True, 'data': serializer.data})

    def create(self, request, *args, **kwargs):
        response = super().create(request, *args, **kwargs)
        return Response({'success': True, 'data': response.data}, status=status.HTTP_201_CREATED)


class SendCampaignView(APIView):
    """POST /api/v1/emails/campaigns/<id>/send/ — Fire off a campaign via Celery."""
    permission_classes = [IsStaff]
    throttle_classes = [UserRateThrottle, EmailCampaignSendThrottle]

    def post(self, request, id):
        try:
            campaign = EmailCampaign.objects.get(id=id)
        except EmailCampaign.DoesNotExist:
            return Response(
                {'success': False, 'error': {'message': 'Campaign not found.'}},
                status=status.HTTP_404_NOT_FOUND,
            )

        if campaign.status not in [
            EmailCampaign.StatusChoices.DRAFT,
            EmailCampaign.StatusChoices.SCHEDULED,
        ]:
            return Response(
                {'success': False, 'error': {'message': f"Campaign is already {campaign.status}."}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        from .tasks import send_campaign_task
        send_campaign_task.delay(campaign.id)

        return Response({
            'success': True,
            'message': f"Campaign '{campaign.title}' is being sent to {campaign.audience} users.",
            'data': {'campaign_id': str(campaign.id)},
        })


# ─── Email Logs (Admin) ───────────────────────────────────────────

class EmailLogListView(generics.ListAPIView):
    """GET /api/v1/emails/logs/ — View all sent email logs (admin)."""
    serializer_class = EmailLogSerializer
    permission_classes = [IsStaff]
    queryset = EmailLog.objects.all()

    def list(self, request, *args, **kwargs):
        params = validate_strict_query(request, EmailLogQuerySerializer)
        qs = self.get_queryset()
        email_type = params.get('type')
        status_filter = params.get('status')
        if email_type:
            qs = qs.filter(email_type=email_type)
        if status_filter:
            qs = qs.filter(status=status_filter)
        serializer = self.get_serializer(qs[:200], many=True)
        return Response({'success': True, 'data': serializer.data})


# ─── Inbox / Received Emails (Admin) ─────────────────────────────

class InboxEmailListView(generics.ListAPIView):
    """GET /api/v1/emails/inbox/ — List emails received in Gmail inbox."""
    serializer_class = InboxEmailSerializer
    permission_classes = [IsStaff]
    queryset = InboxEmail.objects.all()

    def list(self, request, *args, **kwargs):
        qs = self.get_queryset()
        serializer = self.get_serializer(qs[:100], many=True)
        return Response({'success': True, 'data': serializer.data})


class SyncInboxView(APIView):
    """POST /api/v1/emails/inbox/sync/ — Pull latest emails from Gmail IMAP."""
    permission_classes = [IsStaff]
    throttle_classes = [UserRateThrottle, EmailInboxSyncThrottle]

    def post(self, request):
        try:
            from .tasks import fetch_inbox_task
            fetch_inbox_task.delay()
            return Response({
                'success': True,
                'message': 'Inbox sync started. Check /inbox/ in a moment.',
            })
        except Exception as e:
            # Fallback: run synchronously
            try:
                from .imap_reader import fetch_inbox_emails
                result = fetch_inbox_emails(limit=50)
                return Response({'success': True, 'data': result})
            except Exception as e2:
                from apps.core.exceptions import make_reference_id
                ref_id = make_reference_id()
                logger.error("Inbox sync failed | ref=%s error_type=%s", ref_id, e2.__class__.__name__, exc_info=e2)
                return Response(
                    {
                        'success': False,
                        'error': {
                            'code': 'INTERNAL_SERVER_ERROR',
                            'message': f'Unable to sync inbox right now. Please try again later. (Reference: {ref_id})',
                            'reference_id': ref_id,
                            'details': {},
                        },
                    },
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )


class MarkInboxReadView(APIView):
    """PATCH /api/v1/emails/inbox/<id>/read/"""
    permission_classes = [IsStaff]

    def patch(self, request, id):
        try:
            inbox_email = InboxEmail.objects.get(id=id)
            inbox_email.is_read = True
            inbox_email.save(update_fields=['is_read'])
            return Response({'success': True, 'message': 'Marked as read.'})
        except InboxEmail.DoesNotExist:
            return Response(
                {'success': False, 'error': {'message': 'Email not found.'}},
                status=status.HTTP_404_NOT_FOUND,
            )


# ─── EmailJS Config (for frontend) ───────────────────────────────

class EmailJSConfigView(APIView):
    """GET /api/v1/emails/emailjs-config/ — Return public EmailJS keys to frontend."""
    permission_classes = [IsAuthenticated]
    throttle_classes = [UserRateThrottle, EmailJSConfigThrottle]

    def get(self, request):
        from django.conf import settings
        return Response({
            'success': True,
            'data': {
                'service_id': settings.EMAILJS_SERVICE_ID,
                'template_id': settings.EMAILJS_TEMPLATE_ID,
                'public_key': settings.EMAILJS_PUBLIC_KEY,
            },
        })
