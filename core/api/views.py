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

from core.accounts import change_password, delete_account, delete_avatar, save_avatar
from core.categories import ensure_default_categories, is_default_category
from core.currencies import currency_for
from core.models import Budget, Category, Transaction
from core.otp_service import (
    issue_email_otp,
    users_awaiting_verification,
    verify_email_otp,
)
from core.planning import (
    has_sheet,
    month_budgets,
    save_sheet,
    sheet_amounts,
    sheet_rows,
    this_month,
)
from core.receipts import ReceiptUnavailable, read_code, read_photo
from core.statistics import monthly_history
from core.throttling import LoginRateThrottle

from .serializers import (
    AvatarSerializer,
    BudgetSerializer,
    CategorySerializer,
    ChangePasswordSerializer,
    CurrentPasswordSerializer,
    EmailOTPSerializer,
    EmailSerializer,
    ReceiptSerializer,
    SheetSerializer,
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


class MeAPIView(generics.RetrieveUpdateAPIView):
    serializer_class = UserSerializer
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self):
        return self.request.user


class AvatarAPIView(APIView):
    def put(self, request):
        serializer = AvatarSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            save_avatar(request.user, serializer.validated_data["image"])
        except ValueError:
            raise ValidationError(
                {"image": "Choose a JPEG, PNG, or WebP photo."}
            ) from None
        return Response(UserSerializer(request.user).data)

    def delete(self, request):
        delete_avatar(request.user)
        return Response(UserSerializer(request.user).data)


class ChangePasswordAPIView(APIView):
    """Change the password, sign out other devices, and return new tokens."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "account_password"

    def post(self, request):
        serializer = ChangePasswordSerializer(
            data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        change_password(request.user, serializer.validated_data["new_password"])
        refresh = RefreshToken.for_user(request.user)
        return Response({"refresh": str(refresh), "access": str(refresh.access_token)})


class DeleteAccountAPIView(APIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "account_password"

    def post(self, request):
        serializer = CurrentPasswordSerializer(
            data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        delete_account(request.user)
        return Response({"detail": "Your account was deleted."})


class CategoryListAPIView(generics.ListCreateAPIView):
    serializer_class = CategorySerializer

    def get_queryset(self):
        return Category.objects.filter(user=self.request.user)


class CategoryDeleteAPIView(generics.DestroyAPIView):
    serializer_class = CategorySerializer

    def get_queryset(self):
        return Category.objects.filter(user=self.request.user)

    def perform_destroy(self, category):
        if is_default_category(category):
            raise ValidationError({"detail": "Starter categories can't be deleted."})
        if category.transactions.exists() or category.budgets.exists():
            raise ValidationError(
                {"detail": "This category is used by a transaction or budget."}
            )
        if category.pk in sheet_amounts(self.request.user, this_month()):
            raise ValidationError({"detail": "Remove this category from your monthly sheet first."})
        category.delete()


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
        for budget in month_budgets(request.user, year, month):
            spent = spending_map.get(budget.category_id, Decimal("0.00"))
            budgets.append({
                # Empty when the limit comes from the monthly sheet.
                "id": budget.pk,
                "category": budget.category.name,
                "spent": str(spent),
                "limit": str(budget.monthly_limit),
                "percentage": budget.percentage_used(spent),
            })

        return Response({
            "year": year,
            "month": month,
            "currency": currency_for(request.user).code,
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


class ReceiptAPIView(APIView):
    """Suggest an expense from a receipt. Nothing is saved."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "receipt"

    def post(self, request):
        serializer = ReceiptSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        currency = currency_for(request.user)
        try:
            if "code" in data:
                result = read_code(data["code"], currency.decimals)
            else:
                result = read_photo(data["image"], currency.decimals)
        except ValueError:
            raise ValidationError(
                {"image": "Choose a JPEG, PNG, or WebP photo."}
            ) from None
        except ReceiptUnavailable:
            logger.exception("Could not run text recognition")
            return Response(
                {"detail": "Receipt photos can't be read right now."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        if result["amount"] is not None:
            result["amount"] = str(currency.round(result["amount"]))
        category = Category.objects.filter(
            user=request.user, type=Category.Type.EXPENSE, name=result["category"]
        ).first()
        return Response({**result, "category": category.pk if category else None})


class StatisticsAPIView(APIView):
    """Monthly totals for the 3, 6, or 12 months ending with the chosen one."""

    def get(self, request):
        period = selected_month(request)
        if period is None:
            raise ValidationError({"detail": "Choose a valid month and year."})
        count = request.query_params.get("months", "6")
        if count not in {"3", "6", "12"}:
            raise ValidationError({"detail": "Choose 3, 6, or 12 months."})
        return Response(
            {
                "currency": currency_for(request.user).code,
                **monthly_history(request.user, *period, int(count)),
            }
        )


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


class SheetAPIView(APIView):
    """The planned spending that repeats every month."""

    def get(self, request):
        ensure_default_categories(request.user)
        currency = currency_for(request.user)
        return Response({
            "saved": has_sheet(request.user),
            "items": [
                {
                    "category": category.pk,
                    "name": category.name,
                    "custom": not is_default_category(category),
                    "amount": None if amount is None else str(currency.round(amount)),
                }
                for category, amount in sheet_rows(request.user)
            ],
        })

    def put(self, request):
        serializer = SheetSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        save_sheet(request.user, serializer.validated_data["items"])
        return self.get(request)


class BudgetDeleteAPIView(generics.DestroyAPIView):
    """Remove a spending limit. Its transactions stay."""

    serializer_class = BudgetSerializer

    def get_queryset(self):
        return Budget.objects.filter(category__user=self.request.user)


class BudgetListCreateAPIView(generics.ListCreateAPIView):
    serializer_class = BudgetSerializer

    def get_queryset(self):
        queryset = Budget.objects.filter(category__user=self.request.user).select_related("category")
        period = selected_month(self.request)
        if period is None:
            raise ValidationError("Choose a valid month and year.")
        year, month = period
        return queryset.filter(month=date(year, month, 1))
