"""Page views for the public site and signed-in finance dashboard."""

import calendar
import csv
import hmac
import logging
import re
import secrets
from datetime import date, timedelta
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import DatabaseError, connection
from django.db import transaction as db_transaction
from django.db.models import Q, Sum
from django.http import HttpResponse, HttpResponseBadRequest, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .balances import accounts_with_balances
from .bank_forms import BankConnectForm
from .bank_jobs import request_sync
from .categories import ensure_default_categories
from .currencies import currency_for
from .enable_banking import (
    EnableBankingError,
    create_session,
    delete_session,
    is_configured,
    list_aspsps,
    start_authorization,
)
from .forms import (
    BudgetForm,
    EmailOTPForm,
    MoneyAccountForm,
    SheetForm,
    SignUpForm,
    TransactionForm,
)
from .models import (
    BankAccount,
    BankConnection,
    BankTransaction,
    Budget,
    Category,
    EmailOTP,
    MoneyAccount,
    Transaction,
)
from .otp_service import (
    issue_email_otp,
    users_awaiting_verification,
    verify_email_otp,
)
from .planning import has_sheet, month_budgets, save_sheet, sheet_rows

logger = logging.getLogger(__name__)


@require_GET
def health_view(request):
    try:
        connection.ensure_connection()
    except DatabaseError:
        return JsonResponse({"status": "unavailable"}, status=503)

    return JsonResponse({"status": "ok"})


@require_GET
def liveness_view(request):
    """Report that the Django process is responding without checking its DB."""
    return JsonResponse({"status": "alive"})


def landing_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    return render(request, "core/landing.html")


def _send_verification_code(request, user, success_message):
    """Email a code, telling the user to retry if the mail server fails."""
    try:
        issue_email_otp(user)
    except Exception:
        logger.exception("Could not send a verification email")
        messages.error(
            request,
            "We could not send your verification email. Please request a new code.",
        )
    else:
        messages.success(request, success_message)


def signup_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    form = SignUpForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save(commit=False)
        user.is_active = False
        user.save()
        request.session["pending_email_otp_user_id"] = user.pk
        _send_verification_code(
            request, user, "We sent a six-digit verification code to your email."
        )
        return redirect("verify_email")

    return render(request, "core/signup.html", {"form": form})


def _pending_email_user(request):
    user_id = request.session.get("pending_email_otp_user_id")
    if not user_id:
        return None
    return users_awaiting_verification().filter(pk=user_id).first()


def verify_email_view(request):
    user = _pending_email_user(request)
    if user is None:
        request.session.pop("pending_email_otp_user_id", None)
        messages.info(request, "Create an account first to verify an email address.")
        return redirect("signup")

    form = EmailOTPForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        result = verify_email_otp(user, form.cleaned_data["code"])
        if result == "missing":
            form.add_error(None, "Your code is no longer available. Request a new one.")
        elif result == "locked":
            form.add_error(None, "Too many incorrect attempts. Request a new code to continue.")
        elif result == "expired":
            form.add_error(None, "That code has expired. Request a new one.")
        elif result == "verified":
            request.session.pop("pending_email_otp_user_id", None)
            ensure_default_categories(user)
            messages.success(request, "Your email is verified. You can now log in.")
            return redirect("login")
        else:
            form.add_error("code", "That code is incorrect. Check your email and try again.")

    return render(
        request,
        "core/verify_email.html",
        {"form": form, "email": user.email},
    )


@require_POST
def resend_email_otp_view(request):
    user = _pending_email_user(request)
    if user is None:
        request.session.pop("pending_email_otp_user_id", None)
        messages.info(request, "Create an account first to request a verification code.")
        return redirect("signup")

    otp = EmailOTP.objects.filter(user=user).first()
    now = timezone.now()
    if otp and otp.sent_at + timedelta(seconds=60) > now:
        messages.warning(request, "Please wait a minute before requesting another code.")
        return redirect("verify_email")

    _send_verification_code(
        request, user, "A new verification code was sent to your email."
    )
    return redirect("verify_email")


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
    ).select_related("category", "account")


def _dashboard_context(user, year, month):
    ensure_default_categories(user)
    currency = currency_for(user)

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
    for budget in month_budgets(user, year, month):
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

    budget_limit = sum((item["limit"] for item in budget_progress), Decimal("0"))
    budget_spent = sum((item["spent"] for item in budget_progress), Decimal("0"))
    budget_percentage = budget_spent / budget_limit * 100 if budget_limit else Decimal("0")
    largest_spend = max((row["total"] for row in spending_rows), default=Decimal("0"))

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
        "budget_total": {
            "limit": budget_limit,
            "spent": budget_spent,
            "left": budget_limit - budget_spent,
            "over": budget_spent - budget_limit,
            "percentage": round(budget_percentage),
            "bar_percentage": min(budget_percentage, Decimal("100")),
        },
        "transactions": transactions,
        "transaction_form": TransactionForm(
            user=user,
            initial={"date": date(year, month, 1)},
        ),
        "spending_by_category": [
            {
                "category": row["category__name"],
                "total": row["total"],
                "bar_percentage": row["total"] / largest_spend * 100,
            }
            for row in sorted(
                spending_rows, key=lambda row: row["total"], reverse=True
            )
        ],
        "trend_net": sum(income_values) - sum(expense_values),
        "trend_chart": {
            "labels": trend_labels,
            "income": income_values,
            "expenses": expense_values,
            "currency": {
                "code": currency.code,
                "symbol": currency.symbol,
                "decimals": currency.decimals,
            },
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

    # This month's limits include the ones from the monthly sheet.
    budgets = month_budgets(request.user, today.year, today.month) + list(
        Budget.objects.filter(category__user=request.user)
        .exclude(month=today.replace(day=1))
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
        {"form": form, "budgets": budgets, "has_sheet": has_sheet(request.user)},
    )


@login_required
def sheet_view(request):
    """Edit the planned spending that repeats every month."""
    ensure_default_categories(request.user)
    form = SheetForm(request.POST or None, user=request.user, rows=sheet_rows(request.user))
    if request.method == "POST" and form.is_valid():
        save_sheet(request.user, form.amounts())
        messages.success(request, "Your monthly sheet was saved.")
        return redirect("budgets")
    return render(request, "core/sheet.html", {"form": form, "currency": currency_for(request.user)})


@login_required
@require_http_methods(["POST"])
def delete_budget(request, pk):
    """Remove a spending limit. Its transactions stay."""
    get_object_or_404(Budget, pk=pk, category__user=request.user).delete()
    return redirect("budgets")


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

    currency = currency_for(request.user)
    year, month = period
    rows = _monthly_transactions(request.user, year, month).order_by(
        "date", "pk"
    )
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = (
        f'attachment; filename="transactions-{year}-{month:02d}.csv"'
    )
    writer = csv.writer(response)
    writer.writerow(["Date", "Type", "Category", "Amount", "Description", "Account"])
    for transaction in rows:
        writer.writerow(
            [
                transaction.date.isoformat(),
                transaction.category.get_type_display(),
                transaction.category.name,
                currency.round(transaction.amount),
                transaction.description,
                transaction.account.name if transaction.account else "",
            ]
        )
    return response


@login_required
def money_accounts_view(request):
    """List the accounts kept by hand, and add new ones."""
    form = MoneyAccountForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        account = form.save()
        messages.success(request, f"{account.name} was added.")
        return redirect("money_accounts")
    accounts = accounts_with_balances(request.user)
    return render(
        request,
        "core/accounts.html",
        {
            "form": form,
            "accounts": accounts,
            "total": sum((account.balance for account in accounts), Decimal("0")),
        },
    )


@login_required
def edit_money_account(request, pk):
    account = get_object_or_404(MoneyAccount, pk=pk, user=request.user)
    form = MoneyAccountForm(request.POST or None, instance=account, user=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Your changes were saved.")
        return redirect("money_accounts")
    return render(request, "core/account_edit.html", {"form": form})


@login_required
@require_POST
def delete_money_account(request, pk):
    """Remove an account. Its transactions stay, without an account."""
    get_object_or_404(MoneyAccount, pk=pk, user=request.user).delete()
    messages.success(request, "The account was deleted. Its transactions were kept.")
    return redirect("money_accounts")


def _bank_activity_context(user):
    connections = BankConnection.objects.filter(user=user).prefetch_related("accounts")
    return {
        "bank_connections": connections,
        "sync_pending": any(item.sync_pending for item in connections),
        "imported_transactions": BankTransaction.objects.filter(
            account__connection__user=user
        ).select_related("account", "account__connection")[:100],
    }


def _bank_page_context(user, *, country="FI", form=None, bank_error=""):
    context = {
        **_bank_activity_context(user),
        "bank_form": form or BankConnectForm(initial={"country": country}),
        "bank_api_configured": is_configured(),
        "aspsps": [],
        "bank_error": bank_error,
        "country": country,
    }
    if is_configured() and re.fullmatch(r"[A-Z]{2}", country):
        try:
            context["aspsps"] = list_aspsps(country)
        except EnableBankingError as exc:
            context["bank_error"] = str(exc)
    return context


@login_required
@require_GET
def bank_connections_view(request):
    country = request.GET.get("country", "FI").strip().upper()
    if not re.fullmatch(r"[A-Z]{2}", country):
        country = "FI"
    context = _bank_page_context(request.user, country=country)
    return render(request, "core/banks.html", context)


@login_required
@require_GET
def bank_status_view(request):
    """Fragment polled by the bank page while a sync is pending."""
    return render(
        request, "core/partials/bank_status.html", _bank_activity_context(request.user)
    )


@login_required
@require_POST
def bank_connect_view(request):
    if not is_configured():
        messages.error(request, "Configure the Enable Banking sandbox values in .env first.")
        return redirect("bank_connections")

    form = BankConnectForm(request.POST)
    country = request.POST.get("country", "FI").strip().upper()
    if not form.is_valid():
        return render(
            request,
            "core/banks.html",
            _bank_page_context(request.user, country=country, form=form),
            status=400,
        )

    country = form.cleaned_data["country"]
    bank_name = form.cleaned_data["bank_name"]
    try:
        banks = list_aspsps(country)
        selected = next(
            (bank for bank in banks if bank.get("name") == bank_name),
            None,
        )
        if selected is None:
            form.add_error("bank_name", "Choose a bank returned by the sandbox list.")
            return render(
                request,
                "core/banks.html",
                _bank_page_context(request.user, country=country, form=form),
                status=400,
            )

        state = secrets.token_urlsafe(32)
        request.session["enable_banking_pending"] = {
            "state": state,
            "bank_name": bank_name,
            "country": country,
        }
        authorization_url = start_authorization(
            bank_name=bank_name,
            country=country,
            state=state,
        )
    except EnableBankingError as exc:
        messages.error(request, str(exc))
        return redirect("bank_connections")

    return redirect(authorization_url)


@login_required
@require_GET
def bank_callback_view(request):
    pending = request.session.pop("enable_banking_pending", None)
    returned_state = request.GET.get("state", "")
    if (
        not pending
        or not returned_state
        or not hmac.compare_digest(pending.get("state", ""), returned_state)
    ):
        messages.error(request, "The bank authorization expired or could not be verified. Please try again.")
        return redirect("bank_connections")

    if request.GET.get("error"):
        messages.info(request, "Bank authorization was cancelled or declined.")
        return redirect("bank_connections")

    code = request.GET.get("code", "")
    if not code:
        messages.error(request, "Enable Banking did not return an authorization code.")
        return redirect("bank_connections")

    try:
        session_data = create_session(code)
        session_id = session_data.get("session_id")
        accounts = session_data.get("accounts") or []
        if not session_id or not accounts:
            raise EnableBankingError("The authorized session did not include an account.")

        with db_transaction.atomic():
            bank_connection = BankConnection.objects.create(
                user=request.user,
                session_id=session_id,
                bank_name=pending["bank_name"],
                country=pending["country"],
            )
            for account_data in accounts:
                account_name = account_data.get("name")
                if not isinstance(account_name, str):
                    account_name = ""
                currency = account_data.get("currency")
                if not isinstance(currency, str):
                    currency = ""
                identification_hash = account_data.get("identification_hash")
                if not isinstance(identification_hash, str):
                    identification_hash = ""
                uid = account_data.get("uid")
                if not uid:
                    continue
                BankAccount.objects.create(
                    connection=bank_connection,
                    account_uid=uid,
                    identification_hash=identification_hash[:255],
                    name=account_name[:150],
                    currency=currency[:3],
                )
            if not bank_connection.accounts.exists():
                raise EnableBankingError("The authorized session had no usable account identifiers.")
    except EnableBankingError as exc:
        messages.error(request, str(exc))
        return redirect("bank_connections")

    request_sync(bank_connection)
    messages.success(request, "Bank connected. Your transactions are being imported.")
    return redirect("bank_connections")


@login_required
@require_POST
def bank_sync_view(request, pk):
    bank_connection = get_object_or_404(
        BankConnection,
        pk=pk,
        user=request.user,
        status="active",
    )
    if not request_sync(bank_connection):
        messages.info(request, "This bank is already syncing.")
    return redirect("bank_connections")


@login_required
@require_POST
def bank_disconnect_view(request, pk):
    bank_connection = get_object_or_404(
        BankConnection,
        pk=pk,
        user=request.user,
        status="active",
    )
    try:
        delete_session(bank_connection.session_id)
    except EnableBankingError as exc:
        messages.warning(request, f"The local connection was closed; provider revocation returned an error: {exc}")
    bank_connection.status = "disconnected"
    bank_connection.sync_state = BankConnection.SyncState.IDLE
    bank_connection.save(update_fields=["status", "sync_state"])
    messages.info(request, "Bank connection closed. Previously imported transactions were kept.")
    return redirect("bank_connections")
