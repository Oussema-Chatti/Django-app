from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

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
    class Meta:
        model = User
        fields = ["id", "username", "email"]
        read_only_fields = fields


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name", "type"]
        read_only_fields = fields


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

    def create(self, validated_data):
        return Transaction.objects.create(user=self.context["request"].user, **validated_data)


class BudgetSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    category = serializers.PrimaryKeyRelatedField(queryset=Category.objects.none())
    spent = serializers.DecimalField(max_digits=16, decimal_places=2, read_only=True)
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
        data["percentage"] = round(float(spent / instance.monthly_limit * 100), 1)
        return data
