"""Shared email OTP issuing and verification logic for web and mobile clients."""

import secrets
from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac

from .models import EmailOTP


def issue_email_otp(user):
    code = f"{secrets.randbelow(1_000_000):06d}"
    digest = salted_hmac(
        "core.email_otp",
        f"{user.pk}:{code}",
        secret=settings.SECRET_KEY,
        algorithm="sha256",
    ).hexdigest()
    now = timezone.now()
    otp, _ = EmailOTP.objects.update_or_create(
        user=user,
        defaults={
            "code_digest": digest,
            "expires_at": now + timedelta(minutes=10),
            "sent_at": now,
            "attempts": 0,
        },
    )
    try:
        send_mail(
            subject="Your Fintrack verification code",
            message=(
                f"Your Fintrack verification code is {code}. "
                "It expires in 10 minutes and can only be used once."
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            fail_silently=False,
        )
    except Exception:
        otp.delete()
        raise


def verify_email_otp(user, code):
    """Return a stable result string and activate the user on success."""
    otp = EmailOTP.objects.filter(user=user).first()
    now = timezone.now()
    if otp is None:
        return "missing"
    if otp.attempts >= 5:
        return "locked"
    if otp.expires_at <= now:
        return "expired"

    submitted_digest = salted_hmac(
        "core.email_otp",
        f"{user.pk}:{code}",
        secret=settings.SECRET_KEY,
        algorithm="sha256",
    ).hexdigest()
    if not constant_time_compare(otp.code_digest, submitted_digest):
        otp.attempts += 1
        otp.save(update_fields=["attempts"])
        return "invalid"

    user.is_active = True
    user.save(update_fields=["is_active"])
    otp.delete()
    return "verified"
