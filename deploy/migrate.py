"""Apply Django migrations once at a time across Kubernetes replicas."""

import os
import sys
from pathlib import Path

import django
from django.core.management import call_command
from django.db import connection


# Running this file directly puts /app/deploy on sys.path. Django's project
# package lives in /app, so add the project root before django.setup().
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "finance_tracker.settings")
django.setup()

# PostgreSQL session-level advisory locks serialize migration attempts when
# several Django pods start together during a rollout.
MIGRATION_LOCK_ID = 912_450_731

with connection.cursor() as cursor:
    cursor.execute("SELECT pg_advisory_lock(%s)", [MIGRATION_LOCK_ID])
    try:
        call_command("migrate", interactive=False)
    finally:
        cursor.execute("SELECT pg_advisory_unlock(%s)", [MIGRATION_LOCK_ID])
