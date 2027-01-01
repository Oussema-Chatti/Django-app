"""The monthly sheet and the budgets it creates."""

from datetime import date
from decimal import Decimal
from unittest import mock

from django.contrib.auth import get_user_model

from core import planning
from core.currencies import set_currency
from core.models import Budget, Category, PlannedAmount, Transaction
from core.tests.test_critical_regressions import BaseTestCase


class SheetTests(BaseTestCase):
    url = "/api/v1/sheet/"

    def setUp(self):
        super().setUp()
        self.api.force_authenticate(self.user)
        self.transport = Category.objects.create(user=self.user, name="Transport", type=Category.Type.EXPENSE)
        self.go_to(2026, 1)

    def go_to(self, year, month):
        patcher = mock.patch.object(planning, "this_month", return_value=date(year, month, 1))
        patcher.start()
        self.addCleanup(patcher.stop)

    def save(self, amounts):
        items = [{"category": category.pk, "amount": amount} for category, amount in amounts.items()]
        return self.api.put(self.url, {"items": items}, format="json")

    def limits(self, year, month):
        rows = self.api.get(f"/api/v1/dashboard/?month={month}&year={year}").json()["budgets"]
        return {row["category"]: (Decimal(row["limit"]), row["id"] is None) for row in rows}

    def test_repeats_every_month_and_keeps_the_past(self):
        response = self.save({self.food: "600", self.transport: "150"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["saved"])
        self.assertEqual(self.limits(2025, 12), {})
        self.assertEqual(self.limits(2026, 1), {"Food": (600, True), "Transport": (150, True)})
        self.assertEqual(self.limits(2027, 5), self.limits(2026, 1))

        self.go_to(2026, 3)
        self.save({self.food: "500", self.transport: None})
        self.assertEqual(self.limits(2026, 2), {"Food": (600, True), "Transport": (150, True)})
        self.assertEqual(self.limits(2026, 3), {"Food": (500, True)})
        self.assertEqual(self.limits(2026, 4), {"Food": (500, True)})

    def test_progress_uses_the_sheet(self):
        self.save({self.food: "200"})
        Transaction.objects.create(user=self.user, category=self.food, amount=50, date=date(2026, 2, 3))
        row = self.api.get("/api/v1/dashboard/?month=2&year=2026").json()["budgets"][0]
        self.assertEqual((Decimal(row["spent"]), row["percentage"]), (50, 25.0))

    def test_one_month_budget_wins_until_the_amount_changes(self):
        self.save({self.food: "600", self.transport: "150"})
        for month in (1, 2):
            Budget.objects.create(category=self.food, monthly_limit=900, month=date(2026, month, 1))
        self.assertEqual(self.limits(2026, 1)["Food"], (900, False))
        self.assertEqual(self.limits(2026, 3)["Food"], (600, True))
        self.save({self.food: "600", self.transport: "100"})
        self.assertEqual(self.limits(2026, 1)["Food"], (900, False))
        self.save({self.food: "700", self.transport: "100"})
        self.assertEqual(self.limits(2026, 1)["Food"], (700, True))
        self.assertEqual(self.limits(2026, 2)["Food"], (900, False))

    def test_starts_from_this_months_budgets(self):
        Budget.objects.create(category=self.food, monthly_limit=300, month=date(2026, 1, 1))
        body = self.api.get(self.url).json()
        amounts = {item["name"]: item["amount"] for item in body["items"]}
        self.assertFalse(body["saved"])
        self.assertEqual((amounts["Food"], amounts["Transport"], len(amounts)), ("300.00", None, 7))
        self.assertFalse(PlannedAmount.objects.exists())

    def test_rejects_bad_input(self):
        other = get_user_model().objects.create_user("someone-else", password="x")
        theirs = Category.objects.create(user=other, name="Theirs", type=Category.Type.EXPENSE)
        income = Category.objects.create(user=self.user, name="Pay", type=Category.Type.INCOME)
        for amounts in ({theirs: "5"}, {income: "5"}, {self.food: "-1"}, {self.food: "1.234"}, {self.food: "x"}):
            with self.subTest(amounts=amounts):
                self.assertEqual(self.save(amounts).status_code, 400)
        self.assertFalse(PlannedAmount.objects.exists())
        self.assertEqual(self.client.get(self.url).status_code, 401)

    def test_category_in_the_sheet_cannot_be_deleted(self):
        gym = Category.objects.create(user=self.user, name="Gym", type=Category.Type.EXPENSE)
        self.save({gym: "40"})
        self.assertEqual(self.api.delete(f"/api/v1/categories/{gym.pk}/").status_code, 400)
        self.save({gym: None})
        self.assertEqual(self.api.delete(f"/api/v1/categories/{gym.pk}/").status_code, 204)

    def test_website_sheet(self):
        set_currency(self.user, "TND")
        self.client.force_login(self.user)
        self.assertContains(self.client.get("/budgets/"), "Create sheet")
        self.assertEqual(self.client.get("/budgets/sheet/").status_code, 200)
        self.assertEqual(self.client.post("/budgets/sheet/", {str(self.food.pk): "-5"}).status_code, 200)
        self.assertFalse(PlannedAmount.objects.exists())
        response = self.client.post("/budgets/sheet/", {str(self.food.pk): "12.345"}, follow=True)
        self.assertRedirects(response, "/budgets/")
        self.assertContains(response, "Edit sheet")
        self.assertContains(self.client.get("/budgets/sheet/"), 'value="12.345"')
        self.assertContains(self.client.get("/dashboard/?month=6&year=2026"), "12.345 TND")
