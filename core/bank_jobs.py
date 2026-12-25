"""Background bank syncs, queued in the database and run by a worker.

Each BankConnection row is its own job, so queued syncs survive a restart and
one connection can never be queued twice. Run the worker with
"python manage.py sync_banks".
"""

import logging
from datetime import timedelta

from django.db.models import F, Q
from django.utils import timezone

from .bank_sync import sync_connection
from .enable_banking import EnableBankingError
from .models import BankConnection

logger = logging.getLogger(__name__)

# Waits before the second, third, and fourth attempts.
RETRY_DELAYS = (timedelta(minutes=1), timedelta(minutes=5), timedelta(minutes=15))
MAX_ATTEMPTS = len(RETRY_DELAYS) + 1
# A sync still running after this long belongs to a worker that died.
LEASE = timedelta(minutes=30)
UNEXPECTED_ERROR = "Something went wrong while importing."

SyncState = BankConnection.SyncState


def request_sync(connection):
    """Queue a sync now. Return False if one is already running."""
    return bool(
        BankConnection.objects.filter(
            pk=connection.pk, status=BankConnection.Status.ACTIVE
        )
        .exclude(sync_state=SyncState.RUNNING)
        .update(
            sync_state=SyncState.QUEUED,
            next_sync_at=timezone.now(),
            sync_attempts=0,
            sync_error="",
        )
    )


def _claim_next():
    """Take the next due sync. Safe with several workers running."""
    while True:
        now = timezone.now()
        job = (
            BankConnection.objects.filter(status=BankConnection.Status.ACTIVE)
            .filter(
                Q(sync_state=SyncState.QUEUED, next_sync_at__lte=now)
                | Q(sync_state=SyncState.RUNNING, sync_started_at__lte=now - LEASE)
            )
            .order_by("next_sync_at")
            .first()
        )
        if job is None:
            return None
        # Only one worker can change the row from the state it was read in.
        claimed = BankConnection.objects.filter(
            pk=job.pk,
            status=BankConnection.Status.ACTIVE,
            sync_state=job.sync_state,
            sync_started_at=job.sync_started_at,
        ).update(
            sync_state=SyncState.RUNNING,
            sync_started_at=now,
            sync_attempts=F("sync_attempts") + 1,
        )
        if claimed:
            job.refresh_from_db()
            return job


def _finish(job, **changes):
    # Skipped if the user disconnected the bank or another worker took over.
    BankConnection.objects.filter(
        pk=job.pk,
        sync_state=SyncState.RUNNING,
        sync_started_at=job.sync_started_at,
    ).update(**changes)


def _fail(job, message, *, retry):
    if retry and job.sync_attempts < MAX_ATTEMPTS:
        _finish(
            job,
            sync_state=SyncState.QUEUED,
            next_sync_at=timezone.now() + RETRY_DELAYS[job.sync_attempts - 1],
            sync_error=message[:255],
        )
    else:
        _finish(
            job,
            sync_state=SyncState.FAILED,
            next_sync_at=None,
            sync_error=message[:255],
        )


def run_next_sync():
    """Run one due sync. Return False if there was nothing to do."""
    job = _claim_next()
    if job is None:
        return False
    if job.sync_attempts > MAX_ATTEMPTS:
        # Every attempt killed its worker, so stop trying.
        logger.error("Bank sync %s never finished; giving up", job.pk)
        _fail(job, UNEXPECTED_ERROR, retry=False)
        return True
    try:
        sync_connection(job)
    except EnableBankingError as exc:
        logger.warning(
            "Bank sync %s failed on attempt %s: %s", job.pk, job.sync_attempts, exc
        )
        _fail(job, str(exc), retry=exc.retryable)
    except Exception:
        logger.exception("Bank sync %s crashed", job.pk)
        _fail(job, UNEXPECTED_ERROR, retry=True)
    else:
        _finish(job, sync_state=SyncState.IDLE, next_sync_at=None, sync_error="")
    return True
