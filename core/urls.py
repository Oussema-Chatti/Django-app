from django.urls import path
from . import views

urlpatterns = [
    path("", views.landing_view, name="landing"),
    path("dashboard/", views.dashboard_view, name="dashboard"),
    path("budgets/", views.budgets_view, name="budgets"),
    path("transactions/income/", views.income_view, name="income_create"),
    path("signup/", views.signup_view, name="signup"),
    path("transactions/", views.create_transaction, name="transaction_create"),
    path("transactions/<int:pk>/delete/", views.delete_transaction, name="transaction_delete"),
    path("transactions/export/", views.export_transactions_csv, name="transaction_export"),
    path("health/", views.health_view, name="health"),
]
