from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q


class Category(models.Model):
    class Type(models.TextChoices):
        INCOME = "INCOME", "Income"
        EXPENSE = "EXPENSE", "Expense"

    name = models.CharField(max_length=100)
    type = models.CharField(max_length=7, choices=Type.choices)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="categories")

    class Meta:
        ordering = ["type", "name"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "name", "type"],
                name="unique_user_category_type",
            )
        ]

    def __str__(self):
        return f"{self.name} ({self.get_type_display()})"


class Budget(models.Model):
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name="budgets")
    monthly_limit = models.DecimalField(
        max_digits=11,
        decimal_places=3,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    month = models.DateField(help_text="Use the first day of the month.")

    class Meta:
        ordering = ["-month", "category__name"]
        constraints = [
            models.UniqueConstraint(
                fields=["category", "month"],
                name="unique_category_month_budget",
            )
        ]

    def clean(self):
        super().clean()
        if self.month and self.month.day != 1:
            raise ValidationError({"month": "Budget month must be the first day of the month."})
        if self.month and self.category_id and self.category.type != Category.Type.EXPENSE:
            raise ValidationError({"category": "Budgets can only be assigned to expense categories."})

    def percentage_used(self, spent):
        """Return spending as a percentage, tolerating old zero-limit rows."""
        if self.monthly_limit <= 0:
            return 0.0
        return round(float(spent / self.monthly_limit * 100), 1)

    def __str__(self):
        return f"{self.category} — {self.month:%B %Y}"


class PlannedAmount(models.Model):
    """One category's amount in the monthly sheet, from a month onwards."""

    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name="planned_amounts")
    # Empty when the category was taken out of the sheet.
    amount = models.DecimalField(
        max_digits=11,
        decimal_places=3,
        null=True,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    starts = models.DateField(help_text="The first day of the first month it applies to.")

    class Meta:
        ordering = ["category__name", "starts"]
        constraints = [
            models.UniqueConstraint(fields=["category", "starts"], name="unique_planned_amount_start"),
        ]

    def __str__(self):
        return f"{self.category.name}: {self.amount} from {self.starts:%Y-%m}"


class MoneyAccount(models.Model):
    """A bank account, savings or cash that the user keeps track of by hand.

    It holds no account number, card number or password. Amounts are in the
    user's own currency, like all others.
    """

    class Kind(models.TextChoices):
        CHECKING = "checking", "Checking"
        SAVINGS = "savings", "Savings"
        CASH = "cash", "Cash"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="money_accounts")
    name = models.CharField(max_length=60)
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.CHECKING)
    bank_name = models.CharField(max_length=100, blank=True)
    # Negative for an overdrawn account.
    starting_balance = models.DecimalField(max_digits=11, decimal_places=3, default=Decimal("0"))

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["user", "name"], name="unique_user_money_account"),
        ]

    def __str__(self):
        return self.name


class Transaction(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="transactions")
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="transactions")
    account = models.ForeignKey(
        MoneyAccount,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="transactions",
    )
    amount = models.DecimalField(
        max_digits=11,
        decimal_places=3,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    date = models.DateField()
    description = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-date", "-pk"]
        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gt=0),
                name="transaction_amount_positive",
            )
        ]

    def clean(self):
        super().clean()
        if self.category_id and self.user_id and self.category.user_id != self.user_id:
            raise ValidationError({"category": "Choose one of your own categories."})
        if self.account_id and self.user_id and self.account.user_id != self.user_id:
            raise ValidationError({"account": "Choose one of your own accounts."})

    def __str__(self):
        return f"{self.date}: {self.category.name} {self.amount}"


class BankConnection(models.Model):
    """An Enable Banking account-information session owned by one user."""

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        DISCONNECTED = "disconnected", "Disconnected"

    class SyncState(models.TextChoices):
        IDLE = "idle", "Idle"
        QUEUED = "queued", "Queued"
        RUNNING = "running", "Running"
        FAILED = "failed", "Failed"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="bank_connections",
    )
    session_id = models.CharField(max_length=255, unique=True)
    bank_name = models.CharField(max_length=150)
    country = models.CharField(max_length=2)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    last_synced_at = models.DateTimeField(null=True, blank=True)
    # Background sync job, managed by core.bank_jobs.
    sync_state = models.CharField(
        max_length=10,
        choices=SyncState.choices,
        default=SyncState.IDLE,
    )
    next_sync_at = models.DateTimeField(null=True, blank=True)
    sync_started_at = models.DateTimeField(null=True, blank=True)
    sync_attempts = models.PositiveSmallIntegerField(default=0)
    sync_error = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.bank_name} ({self.country}) — {self.user}"

    @property
    def sync_pending(self):
        """True while a sync is running, queued, or waiting to be retried."""
        return self.status == self.Status.ACTIVE and self.sync_state in {
            self.SyncState.QUEUED,
            self.SyncState.RUNNING,
        }

    @property
    def sync_in_progress(self):
        """Like sync_pending, but False while waiting to retry after an error."""
        return self.sync_pending and not (
            self.sync_state == self.SyncState.QUEUED and self.sync_error
        )


class BankAccount(models.Model):
    """Minimal account reference needed to fetch transactions in the session."""

    connection = models.ForeignKey(
        BankConnection,
        on_delete=models.CASCADE,
        related_name="accounts",
    )
    account_uid = models.CharField(max_length=255)
    identification_hash = models.CharField(max_length=255, blank=True)
    name = models.CharField(max_length=150, blank=True)
    currency = models.CharField(max_length=3, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["connection", "account_uid"],
                name="unique_bank_account_per_connection",
            )
        ]

    def __str__(self):
        return self.name or f"Account {self.account_uid[:8]}"


class BankTransaction(models.Model):
    """Imported record kept separate from manually categorized transactions."""

    class Direction(models.TextChoices):
        CREDIT = "CRDT", "Credit"
        DEBIT = "DBIT", "Debit"

    account = models.ForeignKey(
        BankAccount,
        on_delete=models.CASCADE,
        related_name="transactions",
    )
    external_id = models.CharField(max_length=255)
    amount = models.DecimalField(max_digits=16, decimal_places=4)
    currency = models.CharField(max_length=3)
    direction = models.CharField(max_length=4, choices=Direction.choices)
    booked_on = models.DateField()
    description = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-booked_on", "-pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["account", "external_id"],
                name="unique_imported_transaction_per_account",
            )
        ]

    def __str__(self):
        return f"{self.booked_on}: {self.direction} {self.amount} {self.currency}"


class UserProfile(models.Model):
    """Optional profile details that Django's user model does not have."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
    )
    # A small JPEG made by core.accounts. Kept in the database so that every pod
    # can read it and the database backups include it.
    avatar = models.BinaryField(null=True, blank=True)
    # A code from core.currencies.
    currency = models.CharField(max_length=3, default="USD")

    def __str__(self):
        return f"Profile of {self.user}"


class EmailOTP(models.Model):
    """Short-lived, one-time email verification code for a new account."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="email_otp",
    )
    code_digest = models.CharField(max_length=64)
    expires_at = models.DateTimeField()
    sent_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)

    def __str__(self):
        return f"Email verification for {self.user}"
