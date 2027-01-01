from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from core.accounts import avatar_data_uri
from core.categories import is_default_category
from core.currencies import CURRENCIES, amount_error, currency_for, set_currency
from core.models import Budget, Category, Transaction

User = get_user_model()


class SignUpSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    password_confirm = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate_username(self, value):
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError("This username is already taken.")
        return value

    def validate_email(self, value):
        value = value.strip().lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("This email already has an account.")
        return value

    def validate(self, attrs):
        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError({"password_confirm": "Passwords do not match."})
        candidate = User(username=attrs.get("username"), email=attrs.get("email"))
        validate_password(attrs["password"], user=candidate)
        return attrs

    def create(self, validated_data):
        validated_data.pop("password_confirm")
        password = validated_data.pop("password")
        return User.objects.create_user(
            **validated_data,
            password=password,
            is_active=False,
        )


class EmailOTPSerializer(serializers.Serializer):
    email = serializers.EmailField()
    code = serializers.RegexField(r"^\d{6}$", min_length=6, max_length=6)


class EmailSerializer(serializers.Serializer):
    email = serializers.EmailField()


class UserSerializer(serializers.ModelSerializer):
    avatar = serializers.SerializerMethodField()
    currency = serializers.ChoiceField(
        choices=list(CURRENCIES), required=False, write_only=True
    )

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "date_joined",
            "avatar",
            "currency",
        ]
        # Changing the email address would need a new verification code.
        read_only_fields = ["id", "email", "date_joined"]

    def get_avatar(self, user):
        return avatar_data_uri(user)

    def update(self, user, validated_data):
        currency = validated_data.pop("currency", None)
        if currency:
            set_currency(user, currency)
        return super().update(user, validated_data)

    def to_representation(self, user):
        return {
            **super().to_representation(user),
            "currency": currency_for(user).code,
        }

    def validate_username(self, value):
        taken = User.objects.filter(username__iexact=value)
        if self.instance:
            taken = taken.exclude(pk=self.instance.pk)
        if taken.exists():
            raise serializers.ValidationError("This username is already taken.")
        return value


class AvatarSerializer(serializers.Serializer):
    # Base64 of up to about 3 MB. The app sends far less.
    image = serializers.CharField(max_length=4_000_000)


class ReceiptSerializer(serializers.Serializer):
    """Either the text of a scanned code or a base64 photo."""

    code = serializers.CharField(max_length=5000, required=False)
    image = serializers.CharField(max_length=4_000_000, required=False)

    def validate(self, attrs):
        if len(attrs) != 1:
            raise serializers.ValidationError("Send either a code or a photo.")
        return attrs


class CurrentPasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate_current_password(self, value):
        if not self.context["request"].user.check_password(value):
            raise serializers.ValidationError("Your current password is incorrect.")
        return value


class ChangePasswordSerializer(CurrentPasswordSerializer):
    new_password = serializers.CharField(write_only=True, trim_whitespace=False)
    new_password_confirm = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate(self, attrs):
        if attrs["new_password"] != attrs["new_password_confirm"]:
            raise serializers.ValidationError(
                {"new_password_confirm": "Passwords do not match."}
            )
        try:
            validate_password(attrs["new_password"], user=self.context["request"].user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"new_password": exc.messages}) from exc
        return attrs


class CategorySerializer(serializers.ModelSerializer):
    # False for the starter categories, which cannot be deleted.
    custom = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = ["id", "name", "type", "custom"]
        extra_kwargs = {"name": {"max_length": 40}}

    def get_custom(self, category):
        return not is_default_category(category)

    def validate(self, attrs):
        if Category.objects.filter(
            user=self.context["request"].user,
            type=attrs["type"],
            name__iexact=attrs["name"],
        ).exists():
            raise serializers.ValidationError(
                {"name": "You already have a category with this name."}
            )
        return attrs

    def create(self, validated_data):
        return Category.objects.create(
            user=self.context["request"].user, **validated_data
        )


class TransactionSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    category_type = serializers.CharField(source="category.type", read_only=True)
    category = serializers.PrimaryKeyRelatedField(queryset=Category.objects.none())

    class Meta:
        model = Transaction
        fields = ["id", "category", "category_name", "category_type", "amount", "date", "description"]
        read_only_fields = ["id", "category_name", "category_type"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            self.fields["category"].queryset = Category.objects.filter(user=request.user)

    def validate_amount(self, value):
        if error := amount_error(self.context["request"].user, value):
            raise serializers.ValidationError(error)
        return value

    def create(self, validated_data):
        return Transaction.objects.create(user=self.context["request"].user, **validated_data)


class SheetItemSerializer(serializers.Serializer):
    category = serializers.IntegerField()
    amount = serializers.DecimalField(max_digits=11, decimal_places=3, min_value=0, allow_null=True)


class SheetSerializer(serializers.Serializer):
    items = SheetItemSerializer(many=True)

    def validate_items(self, items):
        user = self.context["request"].user
        amounts = {item["category"]: item["amount"] for item in items}
        owned = Category.objects.filter(user=user, type=Category.Type.EXPENSE, pk__in=amounts)
        if owned.count() != len(items):
            raise serializers.ValidationError("Choose each of your own expense categories once.")
        for amount in amounts.values():
            if amount and (error := amount_error(user, amount)):
                raise serializers.ValidationError(error)
        return amounts


class BudgetSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    category = serializers.PrimaryKeyRelatedField(queryset=Category.objects.none())
    spent = serializers.DecimalField(max_digits=16, decimal_places=3, read_only=True)
    percentage = serializers.DecimalField(max_digits=8, decimal_places=1, read_only=True)

    class Meta:
        model = Budget
        fields = ["id", "category", "category_name", "monthly_limit", "month", "spent", "percentage"]
        read_only_fields = ["id", "category_name", "spent", "percentage"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            self.fields["category"].queryset = Category.objects.filter(
                user=request.user,
                type=Category.Type.EXPENSE,
            )

    def validate_month(self, value):
        if value.day != 1:
            raise serializers.ValidationError("Budget month must be the first day of the month.")
        return value

    def validate_monthly_limit(self, value):
        if value <= 0:
            raise serializers.ValidationError("Monthly limit must be greater than zero.")
        if error := amount_error(self.context["request"].user, value):
            raise serializers.ValidationError(error)
        return value

    def validate(self, attrs):
        category = attrs.get("category", getattr(self.instance, "category", None))
        month = attrs.get("month", getattr(self.instance, "month", None))
        if category and category.type != Category.Type.EXPENSE:
            raise serializers.ValidationError({"category": "Budgets need an expense category."})
        existing = Budget.objects.filter(category=category, month=month)
        if self.instance:
            existing = existing.exclude(pk=self.instance.pk)
        if category and month and existing.exists():
            raise serializers.ValidationError({"category": "A budget already exists for this category and month."})
        return attrs

    def create(self, validated_data):
        return Budget.objects.create(**validated_data)

    def to_representation(self, instance):
        data = super().to_representation(instance)
        from django.db.models import Sum

        from core.models import Transaction

        spent = Transaction.objects.filter(
            user=instance.category.user,
            category=instance.category,
            date__year=instance.month.year,
            date__month=instance.month.month,
        ).aggregate(total=Sum("amount"))["total"] or 0
        data["spent"] = str(spent)
        data["percentage"] = instance.percentage_used(spent)
        return data
