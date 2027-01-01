"""Convert Enable Banking records into the app's separate imported feed."""

import hashlib
import json
from datetime import date
from decimal import Decimal, InvalidOperation

from django.utils import timezone

from .enable_banking import fetch_transactions
from .models import BankConnection, BankTransaction


def _description(raw):
    lines = raw.get("remittance_information") or []
    if isinstance(lines, str):
        lines = [lines]
    description = " ".join(str(line).strip() for line in lines if line)
    if not description:
        description = str(raw.get("note") or "")
    return description[:255]


def _external_id(raw, *, amount, currency, direction, booked_on, description):
    reference = raw.get("entry_reference")
    if reference:
        return str(reference)[:255]
    # Some banks omit an immutable reference. A stable digest makes re-syncs
    # idempotent without retaining the raw provider response.
    # Fixed decimal places keep "5" and "5.00" from producing two records.
    fields = [f"{amount:.4f}", currency, direction, booked_on.isoformat(), description]
    digest = hashlib.sha256(
        json.dumps(fields, ensure_ascii=True, separators=(",", ":")).encode()
    ).hexdigest()
    return f"derived-{digest}"


def _convert_transaction(raw):
    if raw.get("status") != "BOOK":
        return None
    direction = raw.get("credit_debit_indicator")
    if direction not in BankTransaction.Direction.values:
        return None

    amount_data = raw.get("transaction_amount") or {}
    currency = str(amount_data.get("currency") or "").upper()
    if len(currency) != 3:
        return None
    try:
        amount = abs(Decimal(str(amount_data.get("amount"))))
        if not amount.is_finite():
            return None
        booked_on = date.fromisoformat(
            str(raw.get("booking_date") or raw.get("value_date") or raw.get("transaction_date"))[:10]
        )
    except (InvalidOperation, TypeError, ValueError):
        return None

    description = _description(raw)
    return {
        "external_id": _external_id(
            raw,
            amount=amount,
            currency=currency,
            direction=direction,
            booked_on=booked_on,
            description=description,
        ),
        "amount": amount,
        "currency": currency,
        "direction": direction,
        "booked_on": booked_on,
        "description": description,
    }


def sync_connection(connection: BankConnection):
    """Fetch and upsert available booked transactions for each bank account."""
    created = 0
    updated = 0
    for account in connection.accounts.all():
        for raw in fetch_transactions(account.account_uid):
            values = _convert_transaction(raw)
            if values is None:
                continue
            external_id = values.pop("external_id")
            _, was_created = BankTransaction.objects.update_or_create(
                account=account,
                external_id=external_id,
                defaults=values,
            )
            if was_created:
                created += 1
            else:
                updated += 1
    connection.last_synced_at = timezone.now()
    connection.save(update_fields=["last_synced_at"])
    return created, updated
