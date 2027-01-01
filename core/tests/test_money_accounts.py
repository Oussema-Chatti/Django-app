"""Tests for the accounts that users keep track of by hand."""

from datetime import timedelta
from decimal import Decimal

from django.utils import timezone

from core.accounts import delete_account
from core.balances import accounts_with_balances
from core.currencies import set_currency
from core.models import Category, MoneyAccount, Transaction
from core.tests.test_critical_regressions import PASSWORD, BaseTestCase, User


class MoneyAccountTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.user)
        self.today = timezone.localdate()
        self.salary = Category.objects.create(user=self.user, name="Salary", type="INCOME")
        self.bob = User.objects.create_user("bob", "bob@example.com", PASSWORD)

    def add(self, name="Everyday", balance="100", **data):
        return self.client.post(
            "/accounts/",
            {"name": name, "kind": "checking", "bank_name": "", "starting_balance": balance, **data},
        )

    def record(self, amount, category=None, account="", day=None):
        return self.client.post(
            "/transactions/",
            {
                "category": (category or self.food).pk,
                "account": account,
                "amount": amount,
                "date": day or self.today,
            },
        )

    def balance(self):
        return accounts_with_balances(self.user)[0].balance

    def test_add_an_account_and_see_the_total(self):
        self.assertRedirects(self.add(bank_name="My Bank"), "/accounts/")
        self.add("Card", "-30.50")
        response = self.client.get("/accounts/")
        self.assertContains(response, "My Bank")
        self.assertContains(response, "$69.50")
        self.assertEqual(MoneyAccount.objects.filter(user=self.user).count(), 2)

    def test_invalid_accounts_are_rejected(self):
        self.add()
        for name, balance in (("everyday", "1"), ("  ", "1"), ("New", "1.234"), ("New", "")):
            with self.subTest(name=name, balance=balance):
                self.assertEqual(self.add(name, balance).status_code, 200)
        self.assertEqual(MoneyAccount.objects.count(), 1)

    def test_balances_use_the_decimals_of_the_currency(self):
        set_currency(self.user, "TND")
        self.assertEqual(self.add(balance="1.234").status_code, 302)
        self.assertContains(self.client.get("/accounts/"), "1.234 TND")

    def test_transactions_change_the_balance(self):
        self.add()
        account = MoneyAccount.objects.get()
        self.assertContains(self.record("30", account=account.pk), "Everyday")
        self.record("50", self.salary, account.pk)
        self.record("7")
        self.record("9", account=account.pk, day=self.today + timedelta(days=1))
        self.assertEqual(self.balance(), Decimal("120"))

        Transaction.objects.get(amount=30).delete()
        self.assertEqual(self.balance(), Decimal("150"))

    def test_income_page_saves_the_account(self):
        self.add()
        account = MoneyAccount.objects.get()
        self.client.post(
            "/transactions/income/",
            {"category": self.salary.pk, "account": account.pk, "amount": "5", "date": self.today},
        )
        self.assertEqual(self.balance(), Decimal("105"))

    def test_account_field_is_hidden_without_accounts(self):
        self.assertNotContains(self.client.get("/dashboard/"), 'name="account"')
        self.assertEqual(self.record("5").status_code, 200)
        self.add()
        self.assertContains(self.client.get("/dashboard/"), 'name="account"')

    def test_edit_an_account(self):
        self.add()
        url = f"/accounts/{MoneyAccount.objects.get().pk}/"
        self.assertContains(self.client.get(url), 'value="100.00"')
        self.client.post(url, {"name": "Everyday", "kind": "savings", "starting_balance": "20"})
        account = MoneyAccount.objects.get()
        self.assertEqual((account.kind, account.starting_balance), ("savings", 20))

    def test_deleting_an_account_keeps_its_transactions(self):
        self.add()
        account = MoneyAccount.objects.get()
        self.record("5", account=account.pk)
        self.client.post(f"/accounts/{account.pk}/delete/")
        self.assertFalse(MoneyAccount.objects.exists())
        self.assertIsNone(Transaction.objects.get().account)

    def test_accounts_of_other_users_are_out_of_reach(self):
        self.add()
        other = MoneyAccount.objects.create(user=self.bob, name="Bob's savings")
        self.assertNotContains(self.client.get("/accounts/"), "Bob")
        self.assertEqual(self.client.get(f"/accounts/{other.pk}/").status_code, 404)
        self.assertEqual(self.client.post(f"/accounts/{other.pk}/").status_code, 404)
        self.assertEqual(self.client.post(f"/accounts/{other.pk}/delete/").status_code, 404)
        self.assertEqual(self.record("5", account=other.pk).status_code, 400)

    def test_login_is_required(self):
        self.client.logout()
        self.assertRedirects(self.client.get("/accounts/"), "/accounts/login/?next=/accounts/")

    def test_csv_export_names_the_account(self):
        self.add()
        self.record("5", account=MoneyAccount.objects.get().pk)
        self.assertContains(self.client.get("/transactions/export/"), ",5.00,,Everyday")

    def test_deleting_the_user_deletes_their_accounts(self):
        self.add()
        self.record("5", account=MoneyAccount.objects.get().pk)
        delete_account(self.user)
        self.assertFalse(MoneyAccount.objects.exists())
