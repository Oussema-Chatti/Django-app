from django.urls import path

from . import views

urlpatterns = [
    path("", views.landing_view, name="landing"),
    path("dashboard/", views.dashboard_view, name="dashboard"),
    path("budgets/", views.budgets_view, name="budgets"),
    path("budgets/sheet/", views.sheet_view, name="sheet"),
    path("budgets/<int:pk>/delete/", views.delete_budget, name="budget_delete"),
    path("transactions/income/", views.income_view, name="income_create"),
    path("signup/", views.signup_view, name="signup"),
    path("verify-email/", views.verify_email_view, name="verify_email"),
    path("verify-email/resend/", views.resend_email_otp_view, name="resend_email_otp"),
    path("transactions/", views.create_transaction, name="transaction_create"),
    path("transactions/<int:pk>/delete/", views.delete_transaction, name="transaction_delete"),
    path("transactions/export/", views.export_transactions_csv, name="transaction_export"),
    path("accounts/", views.money_accounts_view, name="money_accounts"),
    path("accounts/<int:pk>/", views.edit_money_account, name="money_account_edit"),
    path("accounts/<int:pk>/delete/", views.delete_money_account, name="money_account_delete"),
    path("banks/", views.bank_connections_view, name="bank_connections"),
    path("banks/status/", views.bank_status_view, name="bank_status"),
    path("banks/connect/", views.bank_connect_view, name="bank_connect"),
    path("banks/callback/", views.bank_callback_view, name="bank_callback"),
    path("banks/<int:pk>/sync/", views.bank_sync_view, name="bank_sync"),
    path("banks/<int:pk>/disconnect/", views.bank_disconnect_view, name="bank_disconnect"),
    path("health/", views.health_view, name="health"),
    path("health/live/", views.liveness_view, name="health_live"),
]
