"""Tests for the profile, password, and account deletion API."""

import base64
import io
from datetime import date
from unittest import mock

from PIL import Image

from core import accounts
from core.enable_banking import EnableBankingError
from core.models import BankConnection, Budget, Category, Transaction, UserProfile
from core.tests.test_critical_regressions import PASSWORD, BaseTestCase, User

NEW_PASSWORD = "An0ther-test-pass"


def photo(image_format="JPEG", size=(900, 600), mode="RGB", **options):
    output = io.BytesIO()
    Image.new(mode, size, "teal").save(output, image_format, **options)
    return base64.b64encode(output.getvalue()).decode()


class AccountTestCase(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.tokens = self.login(PASSWORD).json()
        self.api.credentials(HTTP_AUTHORIZATION=f"Bearer {self.tokens['access']}")

    def login(self, password):
        return self.client.post(
            "/api/v1/auth/token/", {"username": "alice", "password": password}
        )

    def refresh(self, token):
        return self.client.post("/api/v1/auth/token/refresh/", {"refresh": token})


class ProfileTests(AccountTestCase):
    def test_update_name_and_username(self):
        response = self.api.patch(
            "/api/v1/me/",
            {"username": "Alice", "first_name": "Alice", "last_name": "Jones"},
        )
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertEqual(self.user.username, "Alice")
        self.assertEqual(self.user.get_full_name(), "Alice Jones")

    def test_email_cannot_be_changed(self):
        self.api.patch("/api/v1/me/", {"email": "new@example.com"})
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "alice@example.com")

    def test_username_must_be_free_and_valid(self):
        User.objects.create_user("bob", "bob@example.com", PASSWORD)
        for username in ("BOB", "", "two words"):
            with self.subTest(username=username):
                response = self.api.patch("/api/v1/me/", {"username": username})
                self.assertEqual(response.status_code, 400)

    def test_profile_requires_login(self):
        self.assertEqual(self.client.get("/api/v1/me/").status_code, 401)


class AvatarTests(AccountTestCase):
    def upload(self, image):
        return self.api.put("/api/v1/me/avatar/", {"image": image}, format="json")

    def test_photo_is_stored_as_a_small_square_jpeg_without_metadata(self):
        exif = Image.Exif()
        exif[0x010E] = "secret place"
        response = self.upload(photo(exif=exif))
        self.assertEqual(response.status_code, 200)
        prefix, data = response.json()["avatar"].split(",")
        self.assertEqual(prefix, "data:image/jpeg;base64")
        with Image.open(io.BytesIO(base64.b64decode(data))) as image:
            self.assertEqual(image.size, (accounts.AVATAR_SIZE, accounts.AVATAR_SIZE))
            self.assertFalse(image.getexif())

    def test_transparent_png_and_webp_are_accepted(self):
        for image_format in ("PNG", "WEBP"):
            with self.subTest(image_format=image_format):
                response = self.upload(photo(image_format, mode="RGBA"))
                self.assertEqual(response.status_code, 200)

    def test_invalid_photos_are_rejected(self):
        truncated = base64.b64encode(base64.b64decode(photo())[:400]).decode()
        with mock.patch.object(accounts, "MAX_SOURCE_PIXELS", 1000):
            self.assertEqual(self.upload(photo()).status_code, 400)
        for image in ("not base64!", "aGVsbG8=", photo("GIF"), truncated, ""):
            with self.subTest(image=image[:20]):
                self.assertEqual(self.upload(image).status_code, 400)
        self.assertFalse(UserProfile.objects.exists())

    def test_photo_can_be_removed(self):
        self.upload(photo())
        self.assertIsNone(self.api.delete("/api/v1/me/avatar/").json()["avatar"])
        self.assertIsNone(self.api.get("/api/v1/me/").json()["avatar"])


class ChangePasswordTests(AccountTestCase):
    def change(self, **changes):
        return self.api.post(
            "/api/v1/me/password/",
            {
                "current_password": PASSWORD,
                "new_password": NEW_PASSWORD,
                "new_password_confirm": NEW_PASSWORD,
                **changes,
            },
        )

    def test_change_signs_out_other_devices_but_not_this_one(self):
        response = self.change()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.refresh(self.tokens["refresh"]).status_code, 401)
        self.assertEqual(self.refresh(response.json()["refresh"]).status_code, 200)
        self.assertEqual(self.login(PASSWORD).status_code, 401)
        self.assertEqual(self.login(NEW_PASSWORD).status_code, 200)

    def test_invalid_changes_are_rejected(self):
        for changes in (
            {"current_password": "wrong"},
            {"new_password_confirm": "different"},
            {"new_password": "123", "new_password_confirm": "123"},
        ):
            with self.subTest(changes=changes):
                self.assertEqual(self.change(**changes).status_code, 400)
        self.assertEqual(self.login(PASSWORD).status_code, 200)

    def test_password_guesses_are_limited(self):
        codes = [self.change(current_password="wrong").status_code for _ in range(11)]
        self.assertEqual(codes, [400] * 10 + [429])


class DeleteAccountTests(AccountTestCase):
    def setUp(self):
        super().setUp()
        self.bob = User.objects.create_user("bob", "bob@example.com", PASSWORD)
        rent = Category.objects.create(
            user=self.bob, name="Rent", type=Category.Type.EXPENSE
        )
        for user, category in ((self.user, self.food), (self.bob, rent)):
            Transaction.objects.create(
                user=user, category=category, amount=5, date=date(2026, 1, 1)
            )
            Budget.objects.create(
                category=category, monthly_limit=10, month=date(2026, 1, 1)
            )
        BankConnection.objects.create(
            user=self.user, session_id="session-1", bank_name="Mock", country="FI"
        )

    def delete(self, password=PASSWORD):
        return self.api.post("/api/v1/me/delete/", {"current_password": password})

    def test_wrong_password_deletes_nothing(self):
        self.assertEqual(self.delete("wrong").status_code, 400)
        self.assertTrue(User.objects.filter(pk=self.user.pk).exists())

    def test_delete_removes_only_this_users_data(self):
        with (
            mock.patch.object(accounts, "is_configured", return_value=True),
            mock.patch.object(accounts, "delete_session") as revoke,
        ):
            self.assertEqual(self.delete().status_code, 200)
        revoke.assert_called_once_with("session-1")
        self.assertEqual(list(User.objects.all()), [self.bob])
        self.assertEqual(Transaction.objects.get().user, self.bob)
        self.assertEqual(Budget.objects.get().category.user, self.bob)
        self.assertFalse(BankConnection.objects.exists())
        self.assertEqual(self.api.get("/api/v1/me/").status_code, 401)
        self.assertEqual(self.refresh(self.tokens["refresh"]).status_code, 401)

    def test_bank_error_does_not_stop_the_deletion(self):
        with (
            mock.patch.object(accounts, "is_configured", return_value=True),
            mock.patch.object(
                accounts, "delete_session", side_effect=EnableBankingError("down")
            ),
        ):
            self.assertEqual(self.delete().status_code, 200)
        self.assertFalse(User.objects.filter(pk=self.user.pk).exists())
