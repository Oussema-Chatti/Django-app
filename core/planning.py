"""The monthly sheet: planned spending per category, repeated every month.

An amount applies from the month it was set until it is changed, so nothing has
to be copied each month and past months keep the limits they had. A Budget row
replaces the sheet's amount for one category in one month.
"""

from datetime import date

from django.db import transaction
from django.utils import timezone

from .models import Budget, Category, PlannedAmount


def this_month():
    return timezone.localdate().replace(day=1)


def has_sheet(user):
    return PlannedAmount.objects.filter(category__user=user).exists()


def sheet_amounts(user, month):
    """Return {category id: amount} for the sheet as it applies in a month."""
    rows = PlannedAmount.objects.filter(category__user=user, starts__lte=month).order_by("starts")
    latest = dict(rows.values_list("category_id", "amount"))
    return {category: amount for category, amount in latest.items() if amount is not None}


def month_budgets(user, year, month):
    """Every limit for a month. Those that come from the sheet have no pk."""
    first_day = date(year, month, 1)
    budgets = list(
        Budget.objects.filter(
            category__user=user, category__type=Category.Type.EXPENSE, month=first_day
        ).select_related("category")
    )
    amounts = sheet_amounts(user, first_day)
    for budget in budgets:
        amounts.pop(budget.category_id, None)
    budgets += [
        Budget(category=category, monthly_limit=amounts[category.pk], month=first_day)
        for category in Category.objects.filter(pk__in=amounts)
    ]
    return sorted(budgets, key=lambda budget: budget.category.name)


def sheet_rows(user):
    """Return (category, amount or None) for each expense category.

    Before the first save, this month's budgets are offered as a starting point.
    """
    month = this_month()
    amounts = sheet_amounts(user, month)
    if not has_sheet(user):
        amounts = dict(
            Budget.objects.filter(category__user=user, month=month).values_list("category_id", "monthly_limit")
        )
    categories = Category.objects.filter(user=user, type=Category.Type.EXPENSE).order_by("name")
    return [(category, amounts.get(category.pk)) for category in categories]


@transaction.atomic
def save_sheet(user, amounts):
    """Save {category id: amount or None} from this month on.

    A changed amount also replaces that category's one-month budget for this month.
    """
    month = this_month()
    current = sheet_amounts(user, month)
    for category_id, amount in amounts.items():
        amount = amount or None
        if amount == current.get(category_id):
            continue
        PlannedAmount.objects.update_or_create(
            category_id=category_id, starts=month, defaults={"amount": amount}
        )
        Budget.objects.filter(category_id=category_id, month=month).delete()
