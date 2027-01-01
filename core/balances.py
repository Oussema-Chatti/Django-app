"""Balances of the accounts that users keep track of by hand."""

from decimal import Decimal

from django.db.models import Q, Sum
from django.utils import timezone

from .models import Category, MoneyAccount


def accounts_with_balances(user):
    """Return the user's accounts, each with its balance as of today."""
    until_today = Q(transactions__date__lte=timezone.localdate())
    accounts = list(
        MoneyAccount.objects.filter(user=user).annotate(
            money_in=Sum(
                "transactions__amount",
                filter=until_today & Q(transactions__category__type=Category.Type.INCOME),
            ),
            money_out=Sum(
                "transactions__amount",
                filter=until_today & Q(transactions__category__type=Category.Type.EXPENSE),
            ),
        )
    )
    for account in accounts:
        account.balance = (
            account.starting_balance
            + (account.money_in or Decimal("0"))
            - (account.money_out or Decimal("0"))
        )
    return accounts
