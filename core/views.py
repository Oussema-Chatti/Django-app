"""Page views for the public site and signed-in finance dashboard."""

import calendar
import csv
from datetime import date
from decimal import Decimal

from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.db import DatabaseError, connection
from django.db.models import Q, Sum
from django.http import HttpResponse, HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .forms import BudgetForm, SignUpForm, TransactionForm
from .models import Budget, Category, Transaction


@require_GET
def health_view(request):
    try:
        connection.ensure_connection()
    except DatabaseError:
        return JsonResponse({"status": "unavailable"}, status=503)

    return JsonResponse({"status": "ok"})

DEFAULT_CATEGORIES = (
    (Category.Type.INCOME, "Salary"),
    (Category.Type.INCOME, "Other income"),
    (Category.Type.EXPENSE, "Housing"),
    (Category.Type.EXPENSE, "Food"),
    (Category.Type.EXPENSE, "Transport"),
    (Category.Type.EXPENSE, "Utilities"),
    (Category.Type.EXPENSE, "Health"),
    (Category.Type.EXPENSE, "Shopping"),
    (Category.Type.EXPENSE, "Other expense"),
)


def ensure_default_categories(user):
    """Add the starter categories that are missing from a user's account."""
    existing = set(
        Category.objects.filter(user=user).values_list("type", "name")
    )
    missing = [
        Category(user=user, type=category_type, name=name)
        for category_type, name in DEFAULT_CATEGORIES
        if (category_type, name) not in existing
    ]
    Category.objects.bulk_create(missing, ignore_conflicts=True)


def landing_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    return render(request, "core/landing.html")


def signup_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    form = SignUpForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        ensure_default_categories(user)
        login(request, user)
        return redirect("dashboard")

    return render(request, "core/signup.html", {"form": form})


def selected_period(request):
    """Read a valid month/year pair from query parameters, defaulting to today."""
    today = timezone.localdate()
    try:
        year = int(request.GET.get("year", today.year))
        month = int(request.GET.get("month", today.month))
    except (TypeError, ValueError):
        return None

    if not 1 <= month <= 12 or not 1 <= year <= 9999:
        return None
    return year, month


def _monthly_transactions(user, year, month):
    return Transaction.objects.filter(
        user=user,
        date__year=year,
        date__month=month,
    ).select_related("category")


def _dashboard_context(user, year, month):
    ensure_default_categories(user)

    transactions = _monthly_transactions(user, year, month)
    totals = transactions.aggregate(
        total_income=Sum(
            "amount",
            filter=Q(category__type=Category.Type.INCOME),
        ),
        total_expenses=Sum(
            "amount",
            filter=Q(category__type=Category.Type.EXPENSE),
        ),
    )
    income = totals["total_income"] or Decimal("0.00")
    expenses = totals["total_expenses"] or Decimal("0.00")

    spending_rows = list(
        transactions.filter(category__type=Category.Type.EXPENSE)
        .values("category_id", "category__name")
        .annotate(total=Sum("amount"))
        .order_by("category__name")
    )
    spent_by_category = {
        row["category_id"]: row["total"] for row in spending_rows
    }

    budget_progress = []
    budgets = Budget.objects.filter(
        category__user=user,
        category__type=Category.Type.EXPENSE,
        month=date(year, month, 1),
    ).select_related("category")
    for budget in budgets:
        spent = spent_by_category.get(budget.category_id, Decimal("0.00"))
        percentage = (
            spent / budget.monthly_limit * 100
            if budget.monthly_limit
            else Decimal("0")
        )
        budget_progress.append(
            {
                "category": budget.category.name,
                "spent": spent,
                "limit": budget.monthly_limit,
                "percentage": round(percentage, 1),
                "bar_percentage": min(percentage, Decimal("100")),
                "tone": (
                    "red" if percentage >= 100
                    else "yellow" if percentage >= 75
                    else "green"
                ),
            }
        )

    trend_months = []
    current_month_index = (year - 1) * 12 + month - 1
    first_month_index = max(0, current_month_index - 5)
    for month_index in range(first_month_index, current_month_index + 1):
        trend_year, zero_based_month = divmod(month_index, 12)
        trend_months.append((trend_year + 1, zero_based_month + 1))

    trend_labels = []
    income_values = []
    expense_values = []
    for trend_year, trend_month in trend_months:
        monthly_totals = _monthly_transactions(
            user, trend_year, trend_month
        ).aggregate(
            income=Sum(
                "amount",
                filter=Q(category__type=Category.Type.INCOME),
            ),
            expenses=Sum(
                "amount",
                filter=Q(category__type=Category.Type.EXPENSE),
            ),
        )
        trend_labels.append(calendar.month_abbr[trend_month])
        income_values.append(float(monthly_totals["income"] or 0))
        expense_values.append(float(monthly_totals["expenses"] or 0))

    return {
        "year": year,
        "month": month,
        "month_name": calendar.month_name[month],
        "month_choices": [
            (number, calendar.month_name[number])
            for number in range(1, 13)
        ],
        "total_income": income,
        "total_expenses": expenses,
        "net_balance": income - expenses,
        "budget_progress": budget_progress,
        "transactions": transactions,
        "transaction_form": TransactionForm(
            user=user,
            initial={"date": date(year, month, 1)},
        ),
        "spending_chart": {
            "labels": [row["category__name"] for row in spending_rows],
            "values": [float(row["total"]) for row in spending_rows],
        },
        "trend_chart": {
            "labels": trend_labels,
            "income": income_values,
            "expenses": expense_values,
        },
    }


@login_required
def dashboard_view(request):
    period = selected_period(request)
    if period is None:
        return HttpResponseBadRequest("Choose a valid month and year.")

    context = _dashboard_context(request.user, *period)
    template = (
        "core/partials/dashboard_content.html"
        if request.headers.get("HX-Request") == "true"
        else "core/dashboard.html"
    )
    return render(request, template, context)


@login_required
def budgets_view(request):
    today = timezone.localdate()
    ensure_default_categories(request.user)
    if request.method == "POST":
        form = BudgetForm(request.POST, user=request.user)
        if form.is_valid():
            budget = form.save(commit=False)
            already_exists = Budget.objects.filter(
                category=budget.category,
                month=budget.month,
            ).exists()
            if already_exists:
                form.add_error(
                    "category",
                    "A budget already exists for this category and month.",
                )
            else:
                budget.save()
                return redirect("budgets")
    else:
        form = BudgetForm(
            user=request.user,
            initial={"month": today.replace(day=1)},
        )

    budgets = list(
        Budget.objects.filter(category__user=request.user)
        .select_related("category")
        .order_by("-month", "category__name")
    )
    for budget in budgets:
        total_spent = Transaction.objects.filter(
            user=request.user,
            category=budget.category,
            date__year=budget.month.year,
            date__month=budget.month.month,
        ).aggregate(total=Sum("amount"))["total"]
        spent = total_spent or Decimal("0.00")
        percentage = (
            spent / budget.monthly_limit * 100
            if budget.monthly_limit
            else Decimal("0")
        )
        budget.spent = spent
        budget.percentage = round(percentage, 1)
        budget.bar_percentage = min(percentage, Decimal("100"))
        budget.tone = (
            "red" if percentage >= 100
            else "yellow" if percentage >= 75
            else "green"
        )

    return render(
        request,
        "core/budgets.html",
        {"form": form, "budgets": budgets},
    )


@login_required
def income_view(request):
    ensure_default_categories(request.user)
    if request.method == "POST":
        form = TransactionForm(
            request.POST,
            user=request.user,
            category_type=Category.Type.INCOME,
        )
        if form.is_valid():
            form.save()
            return redirect("dashboard")
    else:
        form = TransactionForm(
            user=request.user,
            category_type=Category.Type.INCOME,
            initial={"date": timezone.localdate()},
        )
    return render(request, "core/income.html", {"form": form})


@login_required
@require_POST
def create_transaction(request):
    period = selected_period(request)
    if period is None:
        return HttpResponseBadRequest("Choose a valid month and year.")

    year, month = period
    ensure_default_categories(request.user)
    form = TransactionForm(request.POST, user=request.user)
    if form.is_valid():
        form.save()
        context = _dashboard_context(request.user, year, month)
        response = render(
            request,
            "core/partials/dashboard_content.html",
            context,
        )
        response["HX-Trigger"] = "transactionSaved"
        return response

    context = _dashboard_context(request.user, year, month)
    context["transaction_form"] = form
    return render(
        request,
        "core/partials/dashboard_content.html",
        context,
        status=400,
    )


@login_required
@require_http_methods(["DELETE"])
def delete_transaction(request, pk):
    period = selected_period(request)
    if period is None:
        return HttpResponseBadRequest("Choose a valid month and year.")

    transaction = get_object_or_404(
        Transaction,
        pk=pk,
        user=request.user,
    )
    transaction.delete()
    context = _dashboard_context(request.user, *period)
    return render(
        request,
        "core/partials/dashboard_content.html",
        context,
    )


@login_required
def export_transactions_csv(request):
    period = selected_period(request)
    if period is None:
        return HttpResponseBadRequest("Choose a valid month and year.")

    year, month = period
    rows = _monthly_transactions(request.user, year, month).order_by(
        "date", "pk"
    )
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = (
        f'attachment; filename="transactions-{year}-{month:02d}.csv"'
    )
    writer = csv.writer(response)
    writer.writerow(["Date", "Type", "Category", "Amount", "Description"])
    for transaction in rows:
        writer.writerow(
            [
                transaction.date.isoformat(),
                transaction.category.get_type_display(),
                transaction.category.name,
                transaction.amount,
                transaction.description,
            ]
        )
    return response
