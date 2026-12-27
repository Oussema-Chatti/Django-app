"""The currency each user sees their amounts in.

A user has one currency for the whole account. Changing it relabels the amounts
and never converts them, because Fintrack has no exchange rates.
"""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from .models import UserProfile


@dataclass(frozen=True)
class Currency:
    code: str
    name: str
    symbol: str = ""
    decimals: int = 2

    @property
    def smallest(self):
        return Decimal(1).scaleb(-self.decimals)

    def round(self, value):
        return Decimal(value).quantize(self.smallest, rounding=ROUND_HALF_UP)

    def format(self, value):
        amount = self.round(value)
        digits = f"{abs(amount):,}"
        text = f"{self.symbol}{digits}" if self.symbol else f"{digits} {self.code}"
        return f"-{text}" if amount < 0 else text


# Keep this list the same as mobile/src/lib/currency.ts.
CURRENCIES = {
    currency.code: currency
    for currency in (
        Currency("USD", "US dollar", "$"),
        Currency("EUR", "Euro", "€"),
        Currency("GBP", "British pound", "£"),
        Currency("TND", "Tunisian dinar", decimals=3),
        Currency("DZD", "Algerian dinar"),
        Currency("LYD", "Libyan dinar", decimals=3),
        Currency("KWD", "Kuwaiti dinar", decimals=3),
        Currency("JOD", "Jordanian dinar", decimals=3),
        Currency("BHD", "Bahraini dinar", decimals=3),
        Currency("MAD", "Moroccan dirham"),
        Currency("AED", "UAE dirham"),
        Currency("SAR", "Saudi riyal"),
        Currency("QAR", "Qatari riyal"),
        Currency("EGP", "Egyptian pound"),
        Currency("TRY", "Turkish lira"),
        Currency("CHF", "Swiss franc"),
        Currency("CAD", "Canadian dollar"),
    )
}
DEFAULT_CURRENCY = "USD"


def currency_for(user):
    code = UserProfile.objects.filter(user=user).values_list("currency", flat=True).first()
    return CURRENCIES.get(code, CURRENCIES[DEFAULT_CURRENCY])


def set_currency(user, code):
    UserProfile.objects.update_or_create(user=user, defaults={"currency": code})


def amount_error(user, value):
    """Return a message if an amount has more decimals than the currency allows."""
    currency = currency_for(user)
    if value == currency.round(value):
        return None
    return f"Use at most {currency.decimals} decimal places for {currency.code}."
