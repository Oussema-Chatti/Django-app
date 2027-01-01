"""Worker that runs queued bank syncs."""

import logging
import signal
import threading

from django.core.management.base import BaseCommand
from django.db import DatabaseError, InterfaceError, close_old_connections

from core.bank_jobs import run_next_sync

logger = logging.getLogger(__name__)

POLL_SECONDS = 2
DATABASE_RETRY_SECONDS = 10


class Command(BaseCommand):
    help = "Run queued bank syncs until stopped."

    def add_arguments(self, parser):
        parser.add_argument(
            "--once", action="store_true", help="Run the syncs that are due, then exit."
        )

    def handle(self, *args, once=False, **options):
        if once:
            while run_next_sync():
                pass
            return

        # On shutdown, finish the current sync instead of abandoning it.
        stop = threading.Event()
        for signum in (signal.SIGTERM, signal.SIGINT):
            signal.signal(signum, lambda *_: stop.set())

        self.stdout.write("Waiting for bank syncs.")
        while not stop.is_set():
            close_old_connections()
            try:
                busy = run_next_sync()
            except (DatabaseError, InterfaceError) as exc:
                # PostgreSQL is restarting, or migrations have not run yet.
                logger.warning("Database unavailable: %s", type(exc).__name__)
                stop.wait(DATABASE_RETRY_SECONDS)
                continue
            if not busy:
                stop.wait(POLL_SECONDS)
        self.stdout.write("Stopped.")
