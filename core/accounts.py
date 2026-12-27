"""Profile photos, password changes, and account deletion."""

import base64
import binascii
import io
import logging

from django.db import transaction
from PIL import Image, ImageOps
from rest_framework_simplejwt.token_blacklist.models import (
    BlacklistedToken,
    OutstandingToken,
)

from .enable_banking import EnableBankingError, delete_session, is_configured
from .models import BankConnection, Transaction, UserProfile

logger = logging.getLogger(__name__)

AVATAR_SIZE = 320
MAX_SOURCE_PIXELS = 25_000_000


def open_image(encoded):
    """Decode a base64 photo, turned upright. Raise ValueError if invalid."""
    try:
        source = io.BytesIO(base64.b64decode(encoded, validate=True))
        with Image.open(source, formats=("JPEG", "PNG", "WEBP")) as image:
            if image.width * image.height > MAX_SOURCE_PIXELS:
                raise ValueError("Image is too large.")
            return ImageOps.exif_transpose(image).convert("RGBA")
    except (binascii.Error, OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ValueError("Not a readable image.") from exc


def save_avatar(user, encoded):
    """Store a base64 image as a small square JPEG. Raise ValueError if invalid.

    Re-encoding also removes metadata such as the location the photo was taken.
    """
    square = ImageOps.fit(open_image(encoded), (AVATAR_SIZE, AVATAR_SIZE))
    canvas = Image.new("RGB", square.size, "white")
    canvas.paste(square, mask=square.getchannel("A"))
    output = io.BytesIO()
    canvas.save(output, "JPEG", quality=85)
    UserProfile.objects.update_or_create(
        user=user, defaults={"avatar": output.getvalue()}
    )


def delete_avatar(user):
    UserProfile.objects.filter(user=user).update(avatar=None)


def avatar_data_uri(user):
    profile = UserProfile.objects.filter(user=user).first()
    if profile is None or not profile.avatar:
        return None
    return "data:image/jpeg;base64," + base64.b64encode(profile.avatar).decode()


def revoke_tokens(user):
    """Sign the user out of the mobile app on every device."""
    BlacklistedToken.objects.bulk_create(
        [
            BlacklistedToken(token=token)
            for token in OutstandingToken.objects.filter(
                user=user, blacklistedtoken__isnull=True
            )
        ],
        ignore_conflicts=True,
    )


def change_password(user, password):
    with transaction.atomic():
        user.set_password(password)
        user.save(update_fields=["password"])
        revoke_tokens(user)


def delete_account(user):
    """Permanently delete a user and everything that belongs to them."""
    session_ids = list(
        BankConnection.objects.filter(
            user=user, status=BankConnection.Status.ACTIVE
        ).values_list("session_id", flat=True)
    )
    with transaction.atomic():
        revoke_tokens(user)
        # Categories cannot be deleted while transactions still use them.
        Transaction.objects.filter(category__user=user).delete()
        user.delete()

    if not is_configured():
        return
    for session_id in session_ids:
        try:
            delete_session(session_id)
        except EnableBankingError:
            logger.warning("Could not revoke a bank session of a deleted account")
