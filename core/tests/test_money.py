"""Tests for custom categories, currencies, and monthly statistics."""

from datetime import date
from decimal import Decimal

from core.categories import DEFAULT_CATEGORIES, ensure_default_categories
from core.currencies import CURRENCIES, set_currency
from core.models import Budget, Category, Transaction
from core.tests.test_critical_regressions import PASSWORD, BaseTestCase, User


class MoneyTestCase(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.api.force_authenticate(self.user)
        self.bob = User.objects.create_user("bob", "bob@example.com", PASSWORD)

    def spend(self, amount, day, category=None, user=None):
        return Transaction.objects.create(
            user=user or self.user, category=category or self.food, amount=amount, date=day
        )


class CategoryTests(MoneyTestCase):
    def add(self, name, category_type="EXPENSE"):
        return self.api.post("/api/v1/categories/", {"name": name, "type": category_type})

    def test_add_and_use_a_category(self):
        response = self.add("  Gym ")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["name"], "Gym")
        self.assertTrue(response.json()["custom"])
        self.assertEqual(Category.objects.get(name="Gym").user, self.user)
        self.assertEqual(
            self.api.post(
                "/api/v1/transactions/",
                {"category": response.json()["id"], "amount": "5", "date": "2026-01-01"},
            ).status_code,
            201,
        )

    def test_invalid_categories_are_rejected(self):
        for name, category_type in (("food", "EXPENSE"), ("  ", "EXPENSE"), ("x" * 41, "EXPENSE"), ("Gym", "OTHER")):
            with self.subTest(name=name, category_type=category_type):
                self.assertEqual(self.add(name, category_type).status_code, 400)
        self.assertEqual(self.add("Food", "INCOME").status_code, 201)

    def test_only_unused_custom_categories_can_be_deleted(self):
        ensure_default_categories(self.user)
        url = "/api/v1/categories/{}/".format
        self.assertEqual(self.api.delete(url(self.food.pk)).status_code, 400)
        used = Category.objects.create(user=self.user, name="Used", type="EXPENSE")
        self.spend(5, date(2026, 1, 1), used)
        planned = Category.objects.create(user=self.user, name="Planned", type="EXPENSE")
        Budget.objects.create(category=planned, monthly_limit=5, month=date(2026, 1, 1))
        others = Category.objects.create(user=self.bob, name="Gym", type="EXPENSE")
        unused = Category.objects.create(user=self.user, name="Unused", type="EXPENSE")
        for category, status in ((used, 400), (planned, 400), (others, 404), (unused, 204)):
            with self.subTest(category=category.name):
                self.assertEqual(self.api.delete(url(category.pk)).status_code, status)
        self.assertEqual(
            Category.objects.filter(user=self.user).count(), len(DEFAULT_CATEGORIES) + 2
        )


class CurrencyTests(MoneyTestCase):
    def post_amount(self, amount):
        return self.api.post(
            "/api/v1/transactions/",
            {"category": self.food.pk, "amount": amount, "date": "2026-01-01"},
        )

    def test_choose_a_currency(self):
        self.assertEqual(self.api.get("/api/v1/me/").json()["currency"], "USD")
        response = self.api.patch("/api/v1/me/", {"currency": "TND"})
        self.assertEqual(response.json()["currency"], "TND")
        self.assertEqual(self.api.get("/api/v1/dashboard/").json()["currency"], "TND")
        self.assertEqual(self.api.patch("/api/v1/me/", {"currency": "XXX"}).status_code, 400)

    def test_decimal_places_follow_the_currency(self):
        self.assertEqual(self.post_amount("1.255").status_code, 400)
        set_currency(self.user, "TND")
        self.assertEqual(self.post_amount("1.255").status_code, 201)
        self.assertEqual(self.post_amount("1.2555").status_code, 400)
        self.assertEqual(Transaction.objects.get().amount, Decimal("1.255"))

    def test_formatting(self):
        for code, value, expected in (
            ("USD", "-1234.5", "-$1,234.50"),
            ("TND", "1234.5", "1,234.500 TND"),
            ("EUR", "0.005", "€0.01"),
        ):
            with self.subTest(code=code):
                self.assertEqual(CURRENCIES[code].format(Decimal(value)), expected)

    def test_website_uses_the_currency(self):
        set_currency(self.user, "TND")
        self.client.force_login(self.user)
        self.spend("1234.5", date(2026, 1, 1))
        Budget.objects.create(category=self.food, monthly_limit=2000, month=date(2026, 1, 1))
        page = self.client.get("/dashboard/?month=1&year=2026")
        self.assertContains(page, "1,234.500 TND")
        self.assertContains(page, "Amount (TND)")
        self.assertContains(self.client.get("/budgets/"), "2,000.000 TND")
        export = self.client.get("/transactions/export/?month=1&year=2026")
        self.assertContains(export, "Food,1234.500,")

    def test_website_forms_follow_the_currency(self):
        self.client.force_login(self.user)
        data = {"category": self.food.pk, "amount": "1.255", "date": "2026-01-01"}
        url = "/transactions/?month=1&year=2026"
        self.assertContains(
            self.client.post(url, data), "at most 2 decimal places", status_code=400
        )
        set_currency(self.user, "TND")
        self.assertEqual(self.client.post(url, data).status_code, 200)
        self.assertEqual(self.client.post(url, {**data, "amount": "x"}).status_code, 400)


class StatisticsTests(MoneyTestCase):
    def test_history_groups_by_month_and_category(self):
        rent = Category.objects.create(user=self.user, name="Rent", type="EXPENSE")
        salary = Category.objects.create(user=self.user, name="Salary", type="INCOME")
        self.spend(10, date(2025, 11, 30))  # before the window
        self.spend(20, date(2025, 12, 1))
        self.spend(5, date(2026, 2, 28))
        self.spend(7, date(2026, 2, 1))
        self.spend(100, date(2026, 2, 3), rent)
        self.spend(500, date(2026, 2, 3), salary)
        self.spend(9, date(2026, 3, 1))  # after the window
        self.spend(999, date(2026, 2, 1), Category.objects.create(user=self.bob, name="Food", type="EXPENSE"), self.bob)

        data = self.api.get("/api/v1/statistics/?months=3&month=2&year=2026").json()
        self.assertEqual(
            [(m["year"], m["month"], float(m["income"]), float(m["expenses"]), float(m["net"])) for m in data["months"]],
            [(2025, 12, 0, 20, -20), (2026, 1, 0, 0, 0), (2026, 2, 500, 112, 388)],
        )
        self.assertEqual(
            [(c["category"], [float(v) for v in c["monthly"]], float(c["total"])) for c in data["categories"]],
            [("Rent", [0, 0, 100], 100), ("Food", [20, 0, 12], 32)],
        )

    def test_edges_and_invalid_input(self):
        for query, status in (
            ("month=12&year=9999", 200), ("month=1&year=1", 200), ("months=12&month=12&year=2026", 200),
            ("months=5", 400), ("months=x", 400), ("month=13&year=2026", 400),
        ):
            with self.subTest(query=query):
                self.assertEqual(self.api.get(f"/api/v1/statistics/?{query}").status_code, status)
