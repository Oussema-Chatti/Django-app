"""Template helpers for showing financial data."""

from django import template

from core.currencies import currency_for

register = template.Library()

# Material Symbols names for the starter categories.
CATEGORY_ICONS = {
    "Salary": "work",
    "Other income": "payments",
    "Housing": "apartment",
    "Food": "restaurant",
    "Transport": "directions_car",
    "Utilities": "bolt",
    "Health": "favorite",
    "Shopping": "shopping_bag",
    "Other expense": "receipt_long",
}


@register.filter
def category_icon(name):
    return CATEGORY_ICONS.get(name, "sell")


@register.simple_tag(takes_context=True)
def money(context, value):
    """Format an amount in the signed-in user's currency."""
    request = context["request"]
    if not hasattr(request, "currency"):
        request.currency = currency_for(request.user)
    return request.currency.format(value)
