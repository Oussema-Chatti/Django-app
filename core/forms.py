from datetime import date

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from .currencies import amount_error, currency_for
from .models import Budget, Category, MoneyAccount, Transaction


def use_currency(field, user):
    """Label an amount field with the user's currency and allow its decimals."""
    currency = currency_for(user)
    field.label = f"{field.label} ({currency.code})"
    field.widget.attrs["step"] = str(currency.smallest)


def clean_amount(user, value):
    if error := amount_error(user, value):
        raise forms.ValidationError(error)
    return value


class StyledAuthenticationForm(AuthenticationForm):
    username = forms.CharField(
        widget=forms.TextInput(
            attrs={
                "class": "field",
                "autofocus": True,
                "autocomplete": "username",
                "placeholder": "Your username",
            }
        )
    )
    password = forms.CharField(
        widget=forms.PasswordInput(
            attrs={
                "class": "field",
                "autocomplete": "current-password",
                "placeholder": "Your password",
            }
        )
    )


class SignUpForm(UserCreationForm):
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(
            attrs={"class": "field", "placeholder": "you@example.com"}
        ),
    )

    class Meta(UserCreationForm.Meta):
        model = get_user_model()
        fields = ("username", "email")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.update({"class": "field"})

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if get_user_model().objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account already uses this email address.")
        return email


class EmailOTPForm(forms.Form):
    code = forms.CharField(
        label="Verification code",
        min_length=6,
        max_length=6,
        widget=forms.TextInput(
            attrs={
                "class": "field text-center text-xl tracking-[0.4em]",
                "inputmode": "numeric",
                "autocomplete": "one-time-code",
                "placeholder": "000000",
                "autofocus": True,
            }
        ),
    )

    def clean_code(self):
        code = self.cleaned_data["code"]
        if not code.isascii() or not code.isdigit():
            raise forms.ValidationError("Enter the six-digit code from your email.")
        return code


class BudgetForm(forms.ModelForm):
    month = forms.CharField(
        label="Budget month",
        widget=forms.TextInput(attrs={"class": "field", "type": "month"}),
    )

    class Meta:
        model = Budget
        fields = ["category", "monthly_limit", "month"]
        widgets = {
            "monthly_limit": forms.NumberInput(
                attrs={
                    "class": "field",
                    "step": "0.01",
                    "min": "0.01",
                    "placeholder": "e.g. 500.00",
                }
            )
        }
        labels = {
            "category": "Expense category",
            "monthly_limit": "Monthly limit",
        }

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        use_currency(self.fields["monthly_limit"], user)
        self.fields["category"].queryset = Category.objects.filter(user=user, type=Category.Type.EXPENSE)
        self.fields["category"].widget.attrs["class"] = "field"
        initial_month = self.initial.get("month") or date.today().replace(day=1)
        self.initial["month"] = initial_month.strftime("%Y-%m")

    def clean_monthly_limit(self):
        return clean_amount(self.user, self.cleaned_data["monthly_limit"])

    def clean_month(self):
        value = self.cleaned_data["month"]
        try:
            year, month = map(int, value.split("-"))
            return date(year, month, 1)
        except (ValueError, AttributeError):
            raise forms.ValidationError("Choose a valid budget month.") from None


class SheetForm(forms.Form):
    """The monthly sheet, with one optional amount per expense category."""

    def __init__(self, *args, user, rows, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        currency = currency_for(user)
        for category, amount in rows:
            self.fields[str(category.pk)] = forms.DecimalField(
                label=category.name,
                required=False,
                min_value=0,
                max_digits=11,
                decimal_places=currency.decimals,
                initial=None if amount is None else currency.round(amount),
                widget=forms.NumberInput(
                    attrs={"class": "field sheet-amount text-right", "placeholder": "No limit"}
                ),
            )

    def amounts(self):
        return {int(name): value for name, value in self.cleaned_data.items()}


class MoneyAccountForm(forms.ModelForm):
    class Meta:
        model = MoneyAccount
        fields = ["name", "kind", "bank_name", "starting_balance"]
        labels = {"name": "Account name", "kind": "Type", "bank_name": "Bank (optional)"}
        help_texts = {
            "name": "A nickname, such as Everyday account. Do not enter card or account numbers.",
            "starting_balance": "The balance before the transactions you add to this account.",
        }
        widgets = {
            "name": forms.TextInput(attrs={"class": "field", "autocomplete": "off"}),
            "kind": forms.Select(attrs={"class": "field"}),
            "bank_name": forms.TextInput(attrs={"class": "field", "autocomplete": "off"}),
            "starting_balance": forms.NumberInput(attrs={"class": "field"}),
        }

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        use_currency(self.fields["starting_balance"], user)
        self.initial["starting_balance"] = currency_for(user).round(self.instance.starting_balance)

    def clean_name(self):
        name = self.cleaned_data["name"]
        others = MoneyAccount.objects.filter(user=self.user, name__iexact=name)
        if others.exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("You already have an account with this name.")
        return name

    def clean_starting_balance(self):
        return clean_amount(self.user, self.cleaned_data["starting_balance"])

    def save(self, commit=True):
        self.instance.user = self.user
        return super().save(commit)


class TransactionForm(forms.ModelForm):
    class Meta:
        model = Transaction
        fields = ["category", "account", "amount", "date", "description"]
        widgets = {
            "category": forms.Select(attrs={"class": "field"}),
            "account": forms.Select(attrs={"class": "field"}),
            "amount": forms.NumberInput(attrs={"class": "field", "step": "0.01", "min": "0.01"}),
            "date": forms.DateInput(attrs={"class": "field", "type": "date"}),
            "description": forms.TextInput(attrs={"class": "field", "placeholder": "Optional note"}),
        }

    def __init__(self, *args, user, category_type=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        use_currency(self.fields["amount"], user)
        self.fields["category"].queryset = Category.objects.filter(user=user)
        accounts = MoneyAccount.objects.filter(user=user)
        if accounts:
            self.fields["account"].queryset = accounts
            self.fields["account"].empty_label = "No account"
            if len(accounts) == 1:
                self.initial["account"] = accounts[0].pk
        else:
            del self.fields["account"]
        if category_type:
            self.fields["category"].queryset = self.fields["category"].queryset.filter(type=category_type)
            self.fields["category"].label = "Income category" if category_type == Category.Type.INCOME else "Expense category"

    def clean_amount(self):
        return clean_amount(self.user, self.cleaned_data["amount"])

    def save(self, commit=True):
        transaction = super().save(commit=False)
        transaction.user = self.user
        if commit:
            transaction.save()
        return transaction
