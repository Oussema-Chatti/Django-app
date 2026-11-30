from django.contrib import admin
from .models import Budget, Category, Transaction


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


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ("date", "user", "category", "amount", "description")
    list_filter = ("date", "category__type", "category")
    search_fields = ("description", "category__name", "user__username")
    date_hierarchy = "date"
    list_select_related = ("user", "category")
