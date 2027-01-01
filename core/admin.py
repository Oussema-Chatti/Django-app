from django.contrib import admin

from .models import (
    BankAccount,
    BankConnection,
    BankTransaction,
    Budget,
    Category,
    MoneyAccount,
    PlannedAmount,
    Transaction,
)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "type", "user")
    list_filter = ("type",)
    search_fields = ("name", "user__username", "user__email")


@admin.register(Budget)
class BudgetAdmin(admin.ModelAdmin):
    list_display = ("category", "monthly_limit", "month")
    list_filter = ("month", "category__type")
    search_fields = ("category__name",)
    date_hierarchy = "month"


@admin.register(PlannedAmount)
class PlannedAmountAdmin(admin.ModelAdmin):
    list_display = ("category", "amount", "starts")
    search_fields = ("category__name", "category__user__username")


@admin.register(MoneyAccount)
class MoneyAccountAdmin(admin.ModelAdmin):
    list_display = ("name", "user", "kind", "bank_name", "starting_balance")
    list_filter = ("kind",)
    search_fields = ("name", "user__username")


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ("date", "user", "category", "amount", "description")
    list_filter = ("date", "category__type", "category")
    search_fields = ("description", "category__name", "user__username")
    date_hierarchy = "date"
    list_select_related = ("user", "category")


@admin.register(BankConnection)
class BankConnectionAdmin(admin.ModelAdmin):
    list_display = ("bank_name", "country", "user", "status", "sync_state", "created_at", "last_synced_at")
    list_filter = ("status", "sync_state", "country")
    search_fields = ("bank_name", "user__username")
    list_select_related = ("user",)
    readonly_fields = ("session_id",)


@admin.register(BankAccount)
class BankAccountAdmin(admin.ModelAdmin):
    list_display = ("name", "connection", "currency")
    search_fields = ("name", "connection__bank_name", "connection__user__username")
    list_select_related = ("connection", "connection__user")
    readonly_fields = ("account_uid", "identification_hash")


@admin.register(BankTransaction)
class BankTransactionAdmin(admin.ModelAdmin):
    list_display = ("booked_on", "account", "direction", "amount", "currency", "description")
    list_filter = ("direction", "currency", "booked_on")
    search_fields = ("description", "account__name", "account__connection__bank_name")
    date_hierarchy = "booked_on"
    list_select_related = ("account", "account__connection")
    readonly_fields = ("external_id",)
