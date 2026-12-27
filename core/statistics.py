"""Income and spending totals across several months."""

from datetime import date
from decimal import Decimal

from django.db.models import Sum
from django.db.models.functions import TruncMonth

from .models import Category, Transaction

ZERO = Decimal("0")


def monthly_history(user, year, month, count):
    """Totals for `count` months ending with the given one, oldest first."""
    last = year * 12 + month - 1
    months = [
        date(index // 12, index % 12 + 1, 1)
        for index in range(max(12, last - count + 1), last + 1)
    ]
    end = date(year + month // 12, month % 12 + 1, 1) if year < 9999 else date.max
    rows = (
        Transaction.objects.filter(user=user, date__gte=months[0], date__lt=end)
        .annotate(period=TruncMonth("date"))
        .values("period", "category_id", "category__name", "category__type")
        .annotate(total=Sum("amount"))
        .order_by()
    )

    income = dict.fromkeys(months, ZERO)
    expenses = dict.fromkeys(months, ZERO)
    categories = {}
    for row in rows:
        if row["category__type"] == Category.Type.INCOME:
            income[row["period"]] += row["total"]
            continue
        expenses[row["period"]] += row["total"]
        category = categories.setdefault(
            row["category_id"],
            {
                "category_id": row["category_id"],
                "category": row["category__name"],
                "by_month": dict.fromkeys(months, ZERO),
            },
        )
        category["by_month"][row["period"]] += row["total"]

    return {
        "months": [
            {
                "year": item.year,
                "month": item.month,
                "income": income[item],
                "expenses": expenses[item],
                "net": income[item] - expenses[item],
            }
            for item in months
        ],
        "categories": sorted(
            (
                {
                    "category_id": item["category_id"],
                    "category": item["category"],
                    "monthly": list(item["by_month"].values()),
                    "total": sum(item["by_month"].values(), ZERO),
                }
                for item in categories.values()
            ),
            key=lambda item: (-item["total"], item["category"]),
        ),
    }
