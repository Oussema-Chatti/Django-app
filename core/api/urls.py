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
    path("categories/", views.CategoryListAPIView.as_view(), name="api_categories"),
    path("dashboard/", views.DashboardAPIView.as_view(), name="api_dashboard"),
    path("transactions/", views.TransactionListCreateAPIView.as_view(), name="api_transactions"),
    path("transactions/<int:pk>/", views.TransactionDeleteAPIView.as_view(), name="api_transaction_delete"),
    path("budgets/", views.BudgetListCreateAPIView.as_view(), name="api_budgets"),
]
