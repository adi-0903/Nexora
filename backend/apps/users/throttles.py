"""
Custom throttles for user authentication and password reset endpoints.
Delegates to the properly scoped shared throttles in `apps.core.throttles`.
"""
from apps.core.throttles import (
    PasswordResetRequestBurstThrottle,
    PasswordResetRequestSustainedThrottle,
    PasswordResetVerifyRateThrottle,
)


class PasswordResetRequestThrottle(PasswordResetRequestBurstThrottle):
    """Backwards-compatible alias for requesting password reset OTP."""
    scope = 'password_reset_request'


class PasswordResetVerifyThrottle(PasswordResetVerifyRateThrottle):
    """Backwards-compatible alias for verifying password reset OTP."""
    scope = 'password_reset_verify'


__all__ = [
    'PasswordResetRequestThrottle',
    'PasswordResetRequestSustainedThrottle',
    'PasswordResetVerifyThrottle',
]
