"""Deleting budgets and transactions."""

from datetime import date

from django.contrib.auth import get_user_model

from core.models import Budget, Category, Transaction
from core.tests.test_critical_regressions import BaseTestCase


class DeletingTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.api.force_authenticate(self.user)
        self.other_user = get_user_model().objects.create_user("someone-else", password="x")
        self.budget = Budget.objects.create(category=self.food, monthly_limit=100, month=date(2026, 1, 1))
        self.spending = Transaction.objects.create(
            user=self.user, category=self.food, amount=5, date=date(2026, 1, 2)
        )

    def test_app_deletes_a_budget_and_keeps_its_spending(self):
        rows = self.api.get("/api/v1/dashboard/?month=1&year=2026").json()["budgets"]
        self.assertEqual(rows[0]["id"], self.budget.pk)
        self.assertEqual(self.api.delete(f"/api/v1/budgets/{self.budget.pk}/").status_code, 204)
        self.assertFalse(Budget.objects.exists())
        self.assertTrue(Transaction.objects.exists())

    def test_app_deletes_a_transaction(self):
        self.assertEqual(self.api.delete(f"/api/v1/transactions/{self.spending.pk}/").status_code, 204)
        self.assertFalse(Transaction.objects.exists())
        self.assertTrue(Budget.objects.exists())

    def test_website_deletes_a_budget(self):
        self.client.force_login(self.user)
        url = f"/budgets/{self.budget.pk}/delete/"
        self.assertContains(self.client.get("/budgets/"), url)
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertRedirects(self.client.post(url), "/budgets/")
        self.assertFalse(Budget.objects.exists())
        self.assertTrue(Transaction.objects.exists())

    def test_other_users_rows_are_out_of_reach(self):
        category = Category.objects.create(user=self.other_user, name="Theirs", type=Category.Type.EXPENSE)
        budget = Budget.objects.create(category=category, monthly_limit=1, month=date(2026, 1, 1))
        spending = Transaction.objects.create(
            user=self.other_user, category=category, amount=1, date=date(2026, 1, 1)
        )
        self.client.force_login(self.user)
        self.assertEqual(self.api.delete(f"/api/v1/budgets/{budget.pk}/").status_code, 404)
        self.assertEqual(self.api.delete(f"/api/v1/transactions/{spending.pk}/").status_code, 404)
        self.assertEqual(self.client.post(f"/budgets/{budget.pk}/delete/").status_code, 404)
        self.assertEqual((Budget.objects.count(), Transaction.objects.count()), (2, 2))
