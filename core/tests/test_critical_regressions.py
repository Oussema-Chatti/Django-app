"""Regression tests for bugs that broke core flows or weakened account security."""

import re
from datetime import date
from decimal import Decimal
from unittest import mock

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from core import views
from core.bank_sync import sync_connection
from core.models import (
    BankAccount,
    BankConnection,
    BankTransaction,
    Budget,
    Category,
    EmailOTP,
    Transaction,
)
from core.otp_service import issue_email_otp

User = get_user_model()
PASSWORD = "Str0ng-test-pass"
SEND_MAIL = "core.otp_service.send_mail"


def emailed_code():
    return re.search(r"\b\d{6}\b", mail.outbox[-1].body).group()


@override_settings(
    PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"]
)
class BaseTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("alice", "alice@example.com", PASSWORD)
        cls.food = Category.objects.create(
            user=cls.user, name="Food", type=Category.Type.EXPENSE
        )

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.api = APIClient()


class BankConnectTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.user)
        for name, value in {
            "is_configured": True,
            "list_aspsps": [{"name": "Mock Bank"}],
            "start_authorization": "https://bank.example/authorize",
            "create_session": {
                "session_id": "session-1",
                "accounts": [{"uid": "account-1", "currency": "EUR"}],
            },
            "sync_connection": (0, 0),
        }.items():
            patcher = mock.patch.object(views, name, return_value=value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def connect(self):
        return self.client.post(
            "/banks/connect/", {"country": "FI", "bank_name": "Mock Bank"}
        )

    def test_connect_and_callback_store_the_connection(self):
        response = self.connect()
        self.assertRedirects(
            response, "https://bank.example/authorize", fetch_redirect_response=False
        )

        state = self.client.session["enable_banking_pending"]["state"]
        self.client.get("/banks/callback/", {"state": state, "code": "abc"})
        self.assertTrue(
            BankConnection.objects.filter(
                user=self.user, session_id="session-1"
            ).exists()
        )

    def test_callback_rejects_a_wrong_state(self):
        self.connect()
        self.client.get("/banks/callback/", {"state": "wrong", "code": "abc"})
        self.assertFalse(BankConnection.objects.exists())


class BankSyncTests(BaseTestCase):
    def test_transaction_without_reference_syncs_once(self):
        connection = BankConnection.objects.create(
            user=self.user, session_id="s", bank_name="Mock Bank", country="FI"
        )
        BankAccount.objects.create(connection=connection, account_uid="a")

        def row(amount):
            return {
                "status": "BOOK",
                "credit_debit_indicator": "DBIT",
                "transaction_amount": {"currency": "EUR", "amount": amount},
                "booking_date": "2026-01-01",
            }

        # The same amount can be formatted differently between two syncs.
        for amount, expected in (("5", (1, 0)), ("5.00", (0, 1))):
            with mock.patch(
                "core.bank_sync.fetch_transactions", return_value=[row(amount)]
            ):
                self.assertEqual(sync_connection(connection), expected)
        self.assertEqual(BankTransaction.objects.get().amount, Decimal("5"))


class DeactivatedAccountTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        User.objects.filter(pk=self.user.pk).update(is_active=False)

    def test_deactivated_user_cannot_get_a_code_from_the_api(self):
        response = self.api.post(
            "/api/v1/auth/resend-otp/", {"email": self.user.email}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(mail.outbox, [])
        self.assertFalse(EmailOTP.objects.exists())

    def test_deactivated_user_cannot_use_an_old_signup_session(self):
        session = self.client.session
        session["pending_email_otp_user_id"] = self.user.pk
        session.save()
        self.client.post("/verify-email/resend/")
        self.assertEqual(mail.outbox, [])

    def test_new_user_can_still_verify(self):
        user = User.objects.create_user(
            "bob", "bob@example.com", PASSWORD, is_active=False
        )
        issue_email_otp(user)
        response = self.api.post(
            "/api/v1/auth/verify-email/",
            {"email": user.email, "code": emailed_code()},
        )
        self.assertEqual(response.status_code, 200)
        user.refresh_from_db()
        self.assertTrue(user.is_active)


class LoginRateLimitTests(BaseTestCase):
    credentials = {"username": "alice", "password": "wrong"}

    def api_login(self, **extra):
        return self.api.post("/api/v1/auth/token/", self.credentials, **extra)

    def test_web_login_is_limited(self):
        for _ in range(10):
            response = self.client.post("/accounts/login/", self.credentials)
            self.assertEqual(response.status_code, 200)
        response = self.client.post("/accounts/login/", self.credentials)
        self.assertEqual(response.status_code, 429)
        self.assertIn("Retry-After", response.headers)
        # Viewing the page is not an attempt.
        self.assertEqual(self.client.get("/accounts/login/").status_code, 200)

    def test_api_web_and_admin_share_one_limit(self):
        for _ in range(10):
            self.assertEqual(self.api_login().status_code, 401)
        for url in ("/accounts/login/", "/admin/login/"):
            response = self.client.post(url, self.credentials)
            self.assertEqual(response.status_code, 429, url)

    def test_forwarded_header_is_ignored_without_a_proxy(self):
        codes = [
            self.api_login(HTTP_X_FORWARDED_FOR=f"1.2.3.{i}").status_code
            for i in range(11)
        ]
        self.assertEqual(codes[-1], 429)

    def test_only_the_proxy_supplied_address_counts_behind_a_proxy(self):
        with mock.patch(
            "rest_framework.throttling.api_settings.NUM_PROXIES", 1
        ):
            codes = [
                self.api_login(
                    HTTP_X_FORWARDED_FOR=f"1.2.3.{i}, 9.9.9.9"
                ).status_code
                for i in range(11)
            ]
            other_client = self.api_login(HTTP_X_FORWARDED_FOR="8.8.8.8")
        self.assertEqual(codes[-1], 429)
        self.assertEqual(other_client.status_code, 401)


class SignupEmailFailureTests(BaseTestCase):
    def assert_can_finish_signup(self, email):
        self.api.post("/api/v1/auth/resend-otp/", {"email": email})
        response = self.api.post(
            "/api/v1/auth/verify-email/", {"email": email, "code": emailed_code()}
        )
        self.assertEqual(response.status_code, 200)

    def test_web_signup_recovers(self):
        data = {
            "username": "bob",
            "email": "bob@example.com",
            "password1": PASSWORD,
            "password2": PASSWORD,
        }
        with mock.patch(SEND_MAIL, side_effect=OSError("smtp down")), self.assertLogs(
            "core.views", "ERROR"
        ):
            response = self.client.post("/signup/", data)
            self.assertRedirects(response, "/verify-email/")
            # A resend that fails must not lose the account either.
            response = self.client.post("/verify-email/resend/")
            self.assertRedirects(response, "/verify-email/")

        self.client.post("/verify-email/resend/")
        response = self.client.post("/verify-email/", {"code": emailed_code()})
        self.assertRedirects(response, "/accounts/login/")
        self.assertTrue(User.objects.get(username="bob").is_active)

    def test_api_signup_recovers(self):
        data = {
            "username": "carol",
            "email": "carol@example.com",
            "password": PASSWORD,
            "password_confirm": PASSWORD,
        }
        with mock.patch(SEND_MAIL, side_effect=OSError("smtp down")):
            response = self.api.post("/api/v1/auth/signup/", data)
        self.assertEqual(response.status_code, 503)
        self.assert_can_finish_signup("carol@example.com")


class AmountValidationTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.api.force_authenticate(self.user)
        self.client.force_login(self.user)

    def test_api_rejects_non_positive_transaction_amounts(self):
        for amount in ("0", "-5"):
            with self.subTest(amount=amount):
                response = self.api.post(
                    "/api/v1/transactions/",
                    {"category": self.food.pk, "amount": amount, "date": "2026-01-02"},
                )
                self.assertEqual(response.status_code, 400)
                self.assertIn("amount", response.json())
        self.assertFalse(Transaction.objects.exists())

    def test_web_rejects_non_positive_budgets(self):
        for limit in ("0", "-5"):
            with self.subTest(limit=limit):
                response = self.client.post(
                    "/budgets/",
                    {"category": self.food.pk, "monthly_limit": limit, "month": "2026-01"},
                )
                self.assertIn("monthly_limit", response.context["form"].errors)
        self.assertFalse(Budget.objects.exists())

    def test_existing_zero_budget_does_not_break_the_api(self):
        Budget.objects.create(
            category=self.food, monthly_limit=0, month=date(2026, 1, 1)
        )
        for path in ("dashboard", "budgets"):
            with self.subTest(path=path):
                response = self.api.get(f"/api/v1/{path}/?month=1&year=2026")
                self.assertEqual(response.status_code, 200)
