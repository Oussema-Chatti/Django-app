import logging
from datetime import date, timedelta
from decimal import Decimal

from django.db.models import Q, Sum
from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView

from core.models import Budget, Category, Transaction
from core.otp_service import (
    issue_email_otp,
    users_awaiting_verification,
    verify_email_otp,
)
from core.throttling import LoginRateThrottle
from core.views import ensure_default_categories

from .serializers import (
    BudgetSerializer,
    CategorySerializer,
    EmailOTPSerializer,
    EmailSerializer,
    SignUpSerializer,
    TransactionSerializer,
    UserSerializer,
)

logger = logging.getLogger(__name__)


class MobileTokenObtainPairView(TokenObtainPairView):
    throttle_classes = [LoginRateThrottle]


class SignupAPIView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "signup"

    def post(self, request):
        serializer = SignUpSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        try:
            issue_email_otp(user)
        except Exception:
            logger.exception("Could not send a verification email")
            return Response(
                {
                    "detail": "Account created, but we could not send the verification email. Try resending the code.",
                    "resend_endpoint": "/api/v1/auth/resend-otp/",
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response(
            {"detail": "Check your email for a six-digit verification code.", "email": user.email},
            status=status.HTTP_201_CREATED,
        )


class VerifyEmailAPIView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "email_otp"

    def post(self, request):
        serializer = EmailOTPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = users_awaiting_verification().filter(
            email__iexact=serializer.validated_data["email"],
        ).first()
        if user is None:
            return Response({"detail": "Email or verification code is invalid."}, status=status.HTTP_400_BAD_REQUEST)

        result = verify_email_otp(user, serializer.validated_data["code"])
        errors = {
            "missing": "No active verification code. Request a new one.",
            "locked": "Too many attempts. Request a new code.",
            "expired": "The code expired. Request a new one.",
            "invalid": "Email or verification code is invalid.",
        }
        if result != "verified":
            return Response({"detail": errors[result]}, status=status.HTTP_400_BAD_REQUEST)

        ensure_default_categories(user)
        refresh = RefreshToken.for_user(user)
        return Response(
            {
                "detail": "Email verified.",
                "user": UserSerializer(user).data,
                "refresh": str(refresh),
                "access": str(refresh.access_token),
            },
            status=status.HTTP_200_OK,
        )


class ResendEmailOTPAPIView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "email_otp"

    def post(self, request):
        serializer = EmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = users_awaiting_verification().filter(
            email__iexact=serializer.validated_data["email"],
        ).first()
        generic_response = {"detail": "If that account needs verification, a code has been sent."}
        if user is None:
            return Response(generic_response, status=status.HTTP_200_OK)

        otp = getattr(user, "email_otp", None)
        if otp and otp.sent_at + timedelta(seconds=60) > timezone.now():
            return Response(
                {"detail": "Please wait before requesting another code."},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )
        try:
            issue_email_otp(user)
        except Exception:
            logger.exception("Could not send a verification email")
            return Response(
                {"detail": "We could not send the verification email. Check the mail configuration and try again."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response(generic_response, status=status.HTTP_200_OK)


class MeAPIView(generics.RetrieveAPIView):
    serializer_class = UserSerializer

    def get_object(self):
        return self.request.user


class CategoryListAPIView(generics.ListAPIView):
    serializer_class = CategorySerializer

    def get_queryset(self):
        return Category.objects.filter(user=self.request.user)


def selected_month(request):
    today = timezone.localdate()
    try:
        year = int(request.query_params.get("year", today.year))
        month = int(request.query_params.get("month", today.month))
        if 1 <= month <= 12 and 1 <= year <= 9999:
            return year, month
    except (TypeError, ValueError):
        pass
    return None


class DashboardAPIView(APIView):
    def get(self, request):
        period = selected_month(request)
        if period is None:
            return Response({"detail": "Choose a valid month and year."}, status=status.HTTP_400_BAD_REQUEST)
        year, month = period
        transactions = Transaction.objects.filter(
            user=request.user,
            date__year=year,
            date__month=month,
        ).select_related("category")
        totals = transactions.aggregate(
            income=Sum("amount", filter=Q(category__type=Category.Type.INCOME)),
            expenses=Sum("amount", filter=Q(category__type=Category.Type.EXPENSE)),
        )
        income = totals["income"] or Decimal("0.00")
        expenses = totals["expenses"] or Decimal("0.00")
        spending = list(
            transactions.filter(category__type=Category.Type.EXPENSE)
            .values("category_id", "category__name")
            .annotate(total=Sum("amount"))
            .order_by("category__name")
        )
        spending_map = {row["category_id"]: row["total"] for row in spending}

        budgets = []
        for budget in Budget.objects.filter(
            category__user=request.user,
            category__type=Category.Type.EXPENSE,
            month=date(year, month, 1),
        ).select_related("category"):
            spent = spending_map.get(budget.category_id, Decimal("0.00"))
            budgets.append({
                "category": budget.category.name,
                "spent": str(spent),
                "limit": str(budget.monthly_limit),
                "percentage": budget.percentage_used(spent),
            })

        return Response({
            "year": year,
            "month": month,
            "totals": {
                "income": str(income),
                "expenses": str(expenses),
                "net_balance": str(income - expenses),
            },
            "spending_by_category": [
                {"category_id": row["category_id"], "category": row["category__name"], "total": str(row["total"])}
                for row in spending
            ],
            "budgets": budgets,
        })


class TransactionListCreateAPIView(generics.ListCreateAPIView):
    serializer_class = TransactionSerializer

    def get_queryset(self):
        queryset = Transaction.objects.filter(user=self.request.user).select_related("category")
        period = selected_month(self.request)
        if period is None:
            raise ValidationError("Choose a valid month and year.")
        year, month = period
        return queryset.filter(date__year=year, date__month=month)


class TransactionDeleteAPIView(generics.DestroyAPIView):
    serializer_class = TransactionSerializer

    def get_queryset(self):
        return Transaction.objects.filter(user=self.request.user)


class BudgetListCreateAPIView(generics.ListCreateAPIView):
    serializer_class = BudgetSerializer

    def get_queryset(self):
        queryset = Budget.objects.filter(category__user=self.request.user).select_related("category")
        period = selected_month(self.request)
        if period is None:
            raise ValidationError("Choose a valid month and year.")
        year, month = period
        return queryset.filter(month=date(year, month, 1))
