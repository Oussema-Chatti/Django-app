from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from . import views

urlpatterns = [
    path("auth/signup/", views.SignupAPIView.as_view(), name="api_signup"),
    path("auth/verify-email/", views.VerifyEmailAPIView.as_view(), name="api_verify_email"),
    path("auth/resend-otp/", views.ResendEmailOTPAPIView.as_view(), name="api_resend_otp"),
    path("auth/token/", views.MobileTokenObtainPairView.as_view(), name="api_token_obtain_pair"),
    path("auth/token/refresh/", TokenRefreshView.as_view(), name="api_token_refresh"),
    path("me/", views.MeAPIView.as_view(), name="api_me"),
    path("me/avatar/", views.AvatarAPIView.as_view(), name="api_avatar"),
    path("me/password/", views.ChangePasswordAPIView.as_view(), name="api_change_password"),
    path("me/delete/", views.DeleteAccountAPIView.as_view(), name="api_delete_account"),
    path("categories/", views.CategoryListAPIView.as_view(), name="api_categories"),
    path("categories/<int:pk>/", views.CategoryDeleteAPIView.as_view(), name="api_category_delete"),
    path("statistics/", views.StatisticsAPIView.as_view(), name="api_statistics"),
    path("receipts/read/", views.ReceiptAPIView.as_view(), name="api_receipt_read"),
    path("dashboard/", views.DashboardAPIView.as_view(), name="api_dashboard"),
    path("transactions/", views.TransactionListCreateAPIView.as_view(), name="api_transactions"),
    path("transactions/<int:pk>/", views.TransactionDeleteAPIView.as_view(), name="api_transaction_delete"),
    path("budgets/", views.BudgetListCreateAPIView.as_view(), name="api_budgets"),
    path("sheet/", views.SheetAPIView.as_view(), name="api_sheet"),
    path("budgets/<int:pk>/", views.BudgetDeleteAPIView.as_view(), name="api_budget_delete"),
]
