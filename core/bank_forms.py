from django import forms


class BankConnectForm(forms.Form):
    country = forms.CharField(
        max_length=2,
        min_length=2,
        initial="FI",
        widget=forms.TextInput(
            attrs={"class": "field", "placeholder": "FI", "autocomplete": "country"}
        ),
    )
    bank_name = forms.CharField(
        max_length=150,
        widget=forms.Select(attrs={"class": "field"}),
    )

    def clean_country(self):
        country = self.cleaned_data["country"].strip().upper()
        if not country.isascii() or not country.isalpha():
            raise forms.ValidationError("Enter a two-letter country code, such as FI.")
        return country
