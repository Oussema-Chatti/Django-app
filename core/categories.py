"""The starter categories every account has."""

from .models import Category

DEFAULT_CATEGORIES = (
    (Category.Type.INCOME, "Salary"),
    (Category.Type.INCOME, "Other income"),
    (Category.Type.EXPENSE, "Housing"),
    (Category.Type.EXPENSE, "Food"),
    (Category.Type.EXPENSE, "Transport"),
    (Category.Type.EXPENSE, "Utilities"),
    (Category.Type.EXPENSE, "Health"),
    (Category.Type.EXPENSE, "Shopping"),
    (Category.Type.EXPENSE, "Other expense"),
)


def ensure_default_categories(user):
    """Add the starter categories that are missing from a user's account."""
    existing = set(
        Category.objects.filter(user=user).values_list("type", "name")
    )
    missing = [
        Category(user=user, type=category_type, name=name)
        for category_type, name in DEFAULT_CATEGORIES
        if (category_type, name) not in existing
    ]
    Category.objects.bulk_create(missing, ignore_conflicts=True)


def is_default_category(category):
    return (category.type, category.name) in DEFAULT_CATEGORIES
