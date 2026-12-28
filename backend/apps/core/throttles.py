"""
Shared DRF rate-limiting throttle classes for NEXORA API.

All classes use DRF's configured cache backend (`settings.CACHES['default']`),
so counters are automatically shared across Gunicorn workers / instances
when `REDIS_URL` is configured with `USE_REMOTE_REDIS=True`.
"""
from rest_framework.throttling import SimpleRateThrottle


class IPRateThrottle(SimpleRateThrottle):
    """Per-IP throttle with properly scoped cache keys."""
    scope = None

    def get_cache_key(self, request, view):
        ident = self.get_ident(request)
        if not ident:
            return None
        return self.cache_format % {
            'scope': self.scope,
            'ident': ident,
        }


class UserOrIPRateThrottle(SimpleRateThrottle):
    """Per-authenticated-user throttle; falls back to client IP for anonymous requests."""
    scope = None

    def get_cache_key(self, request, view):
        if request.user and request.user.is_authenticated:
            ident = f"user:{request.user.pk}"
        else:
            ident = f"ip:{self.get_ident(request)}"
        return self.cache_format % {
            'scope': self.scope,
            'ident': ident,
        }


class WriteOnlyUserOrIPThrottle(UserOrIPRateThrottle):
    """Only counts unsafe HTTP methods (POST/PUT/PATCH/DELETE), keeping GET reads relaxed."""
    write_methods = ('POST', 'PUT', 'PATCH', 'DELETE')

    def allow_request(self, request, view):
        if request.method not in self.write_methods:
            return True
        return super().allow_request(request, view)


class WriteOnlyIPThrottle(IPRateThrottle):
    """Per-IP limit applied only to unsafe HTTP methods."""
    write_methods = ('POST', 'PUT', 'PATCH', 'DELETE')

    def allow_request(self, request, view):
        if request.method not in self.write_methods:
            return True
        return super().allow_request(request, view)


class FileUploadThrottle(UserOrIPRateThrottle):
    """Applies only when multipart/form-data file(s) are uploaded in the request."""
    scope = 'file_upload'

    def allow_request(self, request, view):
        if request.method not in ('POST', 'PUT', 'PATCH'):
            return True
        if not getattr(request, 'FILES', None):
            return True
        return super().allow_request(request, view)


# ── Authentication / Identity / OTP ──────────────────────────────
class LoginRateThrottle(IPRateThrottle):
    scope = 'login'


class RegisterRateThrottle(IPRateThrottle):
    scope = 'register'


class TokenRefreshRateThrottle(IPRateThrottle):
    scope = 'token_refresh'


class LogoutRateThrottle(UserOrIPRateThrottle):
    scope = 'logout'


class ChangePasswordUserThrottle(UserOrIPRateThrottle):
    scope = 'change_password_user'


class ChangePasswordIPThrottle(IPRateThrottle):
    scope = 'change_password_ip'


class FCMTokenRateThrottle(UserOrIPRateThrottle):
    scope = 'fcm_token'


class OTPRequestBurstThrottle(UserOrIPRateThrottle):
    scope = 'otp_request_burst'


class OTPRequestSustainedThrottle(UserOrIPRateThrottle):
    scope = 'otp_request_sustained'


class OTPVerifyRateThrottle(UserOrIPRateThrottle):
    scope = 'otp_verify'


class PasswordResetRequestBurstThrottle(IPRateThrottle):
    scope = 'password_reset_request'


class PasswordResetRequestSustainedThrottle(IPRateThrottle):
    scope = 'password_reset_request_sustained'


class PasswordResetVerifyRateThrottle(IPRateThrottle):
    scope = 'password_reset_verify'


class ProfileWriteThrottle(WriteOnlyUserOrIPThrottle):
    scope = 'profile_write'


# ── AI Tutor / LLM Calls ─────────────────────────────────────────
class AIAskBurstThrottle(UserOrIPRateThrottle):
    scope = 'ai_ask_burst'


class AIAskSustainedThrottle(UserOrIPRateThrottle):
    scope = 'ai_ask_sustained'


class AIGenerateBurstThrottle(UserOrIPRateThrottle):
    scope = 'ai_generate_burst'


class AIGenerateSustainedThrottle(UserOrIPRateThrottle):
    scope = 'ai_generate_sustained'


class AIPlanBurstThrottle(UserOrIPRateThrottle):
    scope = 'ai_plan_burst'


class AIPlanSustainedThrottle(UserOrIPRateThrottle):
    scope = 'ai_plan_sustained'


class AIInteractionThrottle(UserOrIPRateThrottle):
    scope = 'ai_interaction'


# ── Emails / External Comms ──────────────────────────────────────
class ContactFormIPThrottle(IPRateThrottle):
    scope = 'contact_form_ip'


class ContactFormUserThrottle(UserOrIPRateThrottle):
    scope = 'contact_form_user'


class EmailCampaignSendThrottle(UserOrIPRateThrottle):
    scope = 'email_campaign_send'


class EmailInboxSyncThrottle(UserOrIPRateThrottle):
    scope = 'email_inbox_sync'


class EmailJSConfigThrottle(IPRateThrottle):
    scope = 'emailjs_config'


# ── File Uploads / Live Classes / Payments ───────────────────────
class RecordingUploadThrottle(UserOrIPRateThrottle):
    scope = 'recording_upload'


class LiveClassWriteThrottle(WriteOnlyUserOrIPThrottle):
    scope = 'live_class_write'


class LiveClassJoinThrottle(UserOrIPRateThrottle):
    scope = 'live_class_join'


class LiveClassChatWriteThrottle(WriteOnlyUserOrIPThrottle):
    scope = 'live_class_chat'


class PaymentWriteThrottle(UserOrIPRateThrottle):
    scope = 'payment_write'


# ── Standard Mutations / Anti-Spam ───────────────────────────────
class QuizSubmitThrottle(UserOrIPRateThrottle):
    scope = 'quiz_submit'


class AssignmentSubmitThrottle(UserOrIPRateThrottle):
    scope = 'assignment_submit'


class BadgeEarnThrottle(UserOrIPRateThrottle):
    scope = 'badge_earn'


class CommunityPostWriteThrottle(WriteOnlyUserOrIPThrottle):
    scope = 'community_post_write'


class CommunityReplyThrottle(UserOrIPRateThrottle):
    scope = 'community_reply'


class StudentMessageThrottle(UserOrIPRateThrottle):
    scope = 'student_message'
