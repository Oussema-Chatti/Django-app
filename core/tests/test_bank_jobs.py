"""Tests for background bank syncs."""

from datetime import timedelta
from io import StringIO
from unittest import mock

import requests
from django.core.management import call_command
from django.test import SimpleTestCase, override_settings
from django.utils import timezone

from core import enable_banking
from core.bank_jobs import (
    LEASE,
    MAX_ATTEMPTS,
    UNEXPECTED_ERROR,
    _claim_next,
    request_sync,
    run_next_sync,
)
from core.enable_banking import EnableBankingError
from core.models import BankAccount, BankConnection, BankTransaction
from core.tests.test_critical_regressions import BaseTestCase, User

SYNC = "core.bank_jobs.sync_connection"
FETCH = "core.bank_sync.fetch_transactions"
ROW = {
    "status": "BOOK",
    "entry_reference": "ref-1",
    "credit_debit_indicator": "DBIT",
    "transaction_amount": {"currency": "EUR", "amount": "12.50"},
    "booking_date": "2026-01-01",
    "remittance_information": ["Corner shop"],
}
State = BankConnection.SyncState


class BankJobTestCase(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.user)
        self.bank = BankConnection.objects.create(
            user=self.user, session_id="s", bank_name="Mock Bank", country="FI"
        )
        BankAccount.objects.create(connection=self.bank, account_uid="a")

    def update(self, **values):
        BankConnection.objects.filter(pk=self.bank.pk).update(**values)

    def assertState(self, state, **values):
        self.bank.refresh_from_db()
        self.assertEqual(self.bank.sync_state, state)
        for name, value in values.items():
            self.assertEqual(getattr(self.bank, name), value, name)


class WorkerTests(BankJobTestCase):
    def test_success_imports_and_clears_the_job(self):
        request_sync(self.bank)
        with mock.patch(FETCH, return_value=[ROW]):
            call_command("sync_banks", "--once", stdout=StringIO())
        self.assertState(State.IDLE, next_sync_at=None, sync_error="")
        self.assertIsNotNone(self.bank.last_synced_at)
        self.assertEqual(BankTransaction.objects.count(), 1)

    def test_nothing_runs_unless_requested(self):
        with mock.patch(SYNC) as sync:
            self.assertFalse(run_next_sync())
        sync.assert_not_called()

    def test_temporary_errors_are_retried_then_give_up(self):
        request_sync(self.bank)
        error = EnableBankingError("Try later", retryable=True)
        with mock.patch(SYNC, side_effect=error), self.assertLogs("core.bank_jobs"):
            for _ in range(MAX_ATTEMPTS - 1):
                self.assertTrue(run_next_sync())
                self.assertState(State.QUEUED, sync_error="Try later")
                self.assertGreater(self.bank.next_sync_at, timezone.now())
                self.assertFalse(run_next_sync())  # Not due yet.
                self.update(next_sync_at=timezone.now())
            self.assertTrue(run_next_sync())
        self.assertState(State.FAILED, sync_error="Try later", next_sync_at=None)

    def test_permanent_errors_are_not_retried(self):
        request_sync(self.bank)
        with (
            mock.patch(SYNC, side_effect=EnableBankingError("Rejected")),
            self.assertLogs("core.bank_jobs"),
        ):
            run_next_sync()
        self.assertState(State.FAILED, sync_error="Rejected")

    def test_crash_details_are_not_shown_to_the_user(self):
        request_sync(self.bank)
        with (
            mock.patch(SYNC, side_effect=RuntimeError("secret")),
            self.assertLogs("core.bank_jobs", "ERROR"),
        ):
            run_next_sync()
        self.assertState(State.QUEUED, sync_error=UNEXPECTED_ERROR)

    def test_sync_is_taken_over_only_after_its_worker_died(self):
        request_sync(self.bank)
        self.assertIsNotNone(_claim_next())
        self.assertIsNone(_claim_next())
        self.update(sync_started_at=timezone.now() - LEASE - timedelta(seconds=1))
        self.assertEqual(_claim_next().sync_attempts, 2)

    def test_sync_that_keeps_killing_workers_is_stopped(self):
        self.update(
            sync_state=State.RUNNING,
            sync_attempts=MAX_ATTEMPTS,
            sync_started_at=timezone.now() - LEASE - timedelta(seconds=1),
        )
        with mock.patch(SYNC) as sync, self.assertLogs("core.bank_jobs", "ERROR"):
            run_next_sync()
        sync.assert_not_called()
        self.assertState(State.FAILED)

    def test_disconnecting_during_a_sync_wins(self):
        request_sync(self.bank)

        def disconnect(job):
            with mock.patch("core.views.delete_session"):
                self.client.post(f"/banks/{job.pk}/disconnect/")
            raise EnableBankingError("Session closed", retryable=True)

        with (
            mock.patch(SYNC, side_effect=disconnect),
            self.assertLogs("core.bank_jobs"),
        ):
            run_next_sync()
        self.assertState(State.IDLE, status="disconnected")
        self.assertFalse(request_sync(self.bank))


class BankPageTests(BankJobTestCase):
    def test_sync_button_only_queues(self):
        with mock.patch(FETCH) as fetch:
            self.client.post(f"/banks/{self.bank.pk}/sync/")
        fetch.assert_not_called()
        self.assertState(State.QUEUED)

    def test_sync_button_does_not_disturb_a_running_sync(self):
        started = timezone.now()
        self.update(sync_state=State.RUNNING, sync_started_at=started)
        response = self.client.post(f"/banks/{self.bank.pk}/sync/", follow=True)
        self.assertContains(response, "already syncing")
        self.assertState(State.RUNNING, sync_started_at=started)

    def test_other_users_cannot_sync_or_see_it(self):
        self.client.force_login(User.objects.create_user("mallory", "m@example.com"))
        response = self.client.post(f"/banks/{self.bank.pk}/sync/")
        self.assertEqual(response.status_code, 404)
        self.assertNotContains(self.client.get("/banks/status/"), "Mock Bank")

    def test_status_polls_only_while_a_sync_is_pending(self):
        self.assertNotContains(self.client.get("/banks/status/"), "hx-get")
        request_sync(self.bank)
        response = self.client.get("/banks/status/")
        self.assertContains(response, "hx-get")
        self.assertContains(response, "Waiting to sync")
        self.assertNotContains(response, "Sync now")
        self.assertContains(response, 'hx-swap-oob="true"')

    def test_page_shows_retry_and_failure(self):
        self.update(
            sync_state=State.QUEUED, sync_error="Slow bank.", next_sync_at=timezone.now()
        )
        page = self.client.get("/banks/")
        self.assertContains(page, "Slow bank. Trying again at")
        self.assertContains(page, "Sync now")
        self.assertNotContains(page, "hx-swap-oob")
        self.update(sync_state=State.FAILED)
        self.assertContains(self.client.get("/banks/"), "Last sync failed: Slow bank.")


@override_settings(ENABLE_BANKING_APP_ID="x", ENABLE_BANKING_PRIVATE_KEY_B64="eA==")
class RetryableErrorTests(SimpleTestCase):
    def error_for(self, **response):
        with (
            mock.patch.object(enable_banking, "_headers", return_value={}),
            mock.patch("requests.request", **response),
            self.assertRaises(EnableBankingError) as caught,
        ):
            enable_banking.fetch_transactions("a")
        return caught.exception

    def test_only_temporary_http_errors_are_retryable(self):
        for status, expected in {401: False, 404: False, 429: True, 503: True}.items():
            response = requests.Response()
            response.status_code = status
            with self.subTest(status=status):
                self.assertEqual(
                    self.error_for(return_value=response).retryable, expected
                )

    def test_timeouts_are_retryable(self):
        self.assertTrue(self.error_for(side_effect=requests.Timeout).retryable)
