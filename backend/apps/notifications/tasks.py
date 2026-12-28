"""
Celery tasks for sending push notifications via FCM.
"""
from celery import shared_task
import logging
from django.conf import settings

logger = logging.getLogger(__name__)


def create_notification(user, title, body, notification_type='system', data=None):
    """Create an in-app notification and queue FCM push."""
    from .models import Notification
    notif = Notification.objects.create(
        user=user,
        title=title,
        body=body,
        notification_type=notification_type,
        data=data or {},
    )
    # Queue push notification
    if user.fcm_token:
        send_push_notification.delay(str(user.id), title, body, data or {})
    return notif
def bulk_create_notifications(users, title, body, notification_type='system', data=None):
    """Create notifications for multiple users."""
    from .models import Notification
    notifications = [
        Notification(
            user=user,
            title=title,
            body=body,
            notification_type=notification_type,
            data=data or {},
        )
        for user in users
    ]
    Notification.objects.bulk_create(notifications)


@shared_task
def send_push_notification(user_id, title, body, data):
    """Send FCM push notification via Firebase Admin SDK."""
    try:
        from django.contrib.auth import get_user_model
        User = get_user_model()
        user = User.objects.get(id=user_id)

        if not user.fcm_token:
            return

        # FCM push (requires firebase-admin SDK)
        try:
            import firebase_admin
            from firebase_admin import messaging, credentials
            import os

            if not firebase_admin._apps:
                import json
                cred_json = getattr(settings, 'FIREBASE_CREDENTIALS_JSON', '')
                cred_path = str(getattr(settings, 'FIREBASE_CREDENTIALS_PATH', '') or '')
                if cred_json:
                    cred = credentials.Certificate(json.loads(cred_json))
                    firebase_admin.initialize_app(cred)
                elif cred_path and os.path.exists(cred_path):
                    cred = credentials.Certificate(cred_path)
                    firebase_admin.initialize_app(cred)
                else:
                    logger.warning("Firebase credentials env var/file not configured, using default initialization.")
                    firebase_admin.initialize_app()

            message = messaging.Message(
                notification=messaging.Notification(title=title, body=body),
                data={k: str(v) for k, v in data.items()},
                token=user.fcm_token,
                # Add Android/iOS specific config for better "app-closed" reliability
                android=messaging.AndroidConfig(
                    priority='high',
                    notification=messaging.AndroidNotification(
                        sound='default',
                        tag=user_id
                    )
                ),
                apns=messaging.APNSConfig(
                    payload=messaging.APNSPayload(
                        aps=messaging.Aps(sound='default', badge=1)
                    )
                )
            )
            messaging.send(message)
            logger.info("Push notification sent | user_id=%s", user.id)
        except ImportError:
            logger.warning("firebase-admin not installed, skipping FCM push.")
        except Exception as e:
            logger.error("FCM push failed | user_id=%s error_type=%s", user.id, e.__class__.__name__)

    except Exception as e:
        logger.error(f"Push notification task error: {e}")
