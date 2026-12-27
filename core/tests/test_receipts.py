"""Tests for reading receipts and answering the app in its language."""

import base64
import subprocess
from datetime import date, timedelta
from decimal import Decimal
from unittest import mock

from django.test import SimpleTestCase
from django.utils import timezone

from core import receipts
from core.categories import ensure_default_categories
from core.currencies import set_currency
from core.models import Transaction
from core.tests.test_accounts import photo
from core.tests.test_critical_regressions import BaseTestCase

YESTERDAY = timezone.localdate() - timedelta(days=1)


class ReadTextTests(SimpleTestCase):
    def test_totals(self):
        for text, decimals, expected in (
            ("Cafe\nLatte 4.50\nSubtotal 9.00\nTax 0.72\nTOTAL $9.72\nCash 20.00\nChange 10.28", 2, "9.72"),
            ("SOUS-TOTAL 40,00\nTVA 7,60\nTOTAL TTC 47,60 EUR\nESPECES 50,00", 2, "47.60"),
            ("Total articles 3\nTOTAL 12,500\nNET A PAYER 11,250 DT", 3, "11.250"),
            ("TOTAL TTC\n1 234,50 €", 2, "1234.50"),
            ("TOTAL 1,234.50", 2, "1234.50"),
            ("TOTAL 1.234", 2, "1234"),
            ("المجموع: ١٢٫٥٠٠", 3, "12.500"),
            ("TOTAL HT 100.00\nTOTAL TTC 119.00", 2, "119.00"),
            ("Total 15", 2, "15"),
        ):
            with self.subTest(text=text):
                result = receipts.read_text(text, decimals)
                self.assertEqual(result["amount"], Decimal(expected))
                self.assertTrue(result["sure"])

    def test_without_a_label_the_largest_price_is_a_guess(self):
        result = receipts.read_text("Shop\nTel 71.234.567\nBread 1.20\nCheese 8.40\nCash 20.00")
        self.assertEqual((result["amount"], result["sure"]), (Decimal("8.40"), False))
        self.assertIsNone(receipts.read_text("nothing here")["amount"])
        self.assertIsNone(receipts.read_text("")["amount"])

    def test_details(self):
        result = receipts.read_text(f"*** CAFE DES ARTS ***\n{YESTERDAY:%d/%m/%Y} 10:42\nTOTAL 5.00")
        self.assertEqual(result["merchant"], "CAFE DES ARTS")
        self.assertEqual(result["category"], "Food")
        self.assertEqual(result["date"], YESTERDAY)

    def test_impossible_dates_are_ignored(self):
        future = timezone.localdate() + timedelta(days=40)
        for text in ("99/99/2025", "01/02/1999", f"{future:%Y-%m-%d}", "12.50.30"):
            with self.subTest(text=text):
                self.assertIsNone(receipts.parse_date(text))
        self.assertEqual(receipts.parse_date("25/12/25"), date(2025, 12, 25))


class ReadCodeTests(SimpleTestCase):
    def test_codes_with_a_total(self):
        fields = ("Coffee Shop", "300000000000003", f"{YESTERDAY}T15:30:00Z", "115.00", "15.00")
        saudi = b"".join(bytes([tag, len(v)]) + v.encode() for tag, v in enumerate(fields, 1))
        compact = f"{YESTERDAY:%Y%m%d}"
        for code, amount in (
            (base64.b64encode(saudi).decode(), "115.00"),
            (f"A:500000000*B:999999990*D:FS*F:{compact}*G:FS 1/2*N:1.20*O:12.34*Q:abcd", "12.34"),
            (f"t={compact}T1230&s=499.90&fn=1&i=2&fp=3&n=1", "499.90"),
            (f"https://example.com/verify/#/verify?iic=A&tin=B&crtd={YESTERDAY}T10:00:00&prc=7.500", "7.5"),
        ):
            with self.subTest(code=code):
                result = receipts.read_code(code)
                self.assertEqual(result["amount"], Decimal(amount))
                self.assertEqual(result["date"], YESTERDAY)

    def test_codes_without_a_total(self):
        for code in ("6191234567890", "https://shop.example/r/12.50?total=9", "TICKET-000123", "A:1*O:", "dGVzdA==", "[::1"):
            with self.subTest(code=code):
                self.assertIsNone(receipts.read_code(code)["amount"])


class ReceiptApiTests(BaseTestCase):
    url = "/api/v1/receipts/read/"

    def setUp(self):
        super().setUp()
        ensure_default_categories(self.user)
        self.api.force_authenticate(self.user)

    def test_photo(self):
        set_currency(self.user, "TND")
        output = "CAFE DU LAC\nTOTAL 7,5\n".encode()
        with mock.patch.object(receipts.subprocess, "run", return_value=mock.Mock(stdout=output)):
            response = self.api.post(self.url, {"image": photo()}, format="json")
        self.assertEqual(
            response.json(),
            {"amount": "7.500", "date": None, "merchant": "CAFE DU LAC", "category": self.food.pk, "sure": True},
        )
        self.assertFalse(Transaction.objects.exists())

    def test_photo_is_read_again_when_the_total_is_unclear(self):
        outputs = [mock.Mock(stdout=text.encode()) for text in ("abc 9.750\n", "مقهى السلام\nالمجموع\n9.750\n")]
        with mock.patch.object(receipts.subprocess, "run", side_effect=outputs) as run:
            result = receipts.read_photo(photo(), 3)
        self.assertEqual(run.call_count, 2)
        self.assertEqual((result["amount"], result["merchant"], result["sure"]), (Decimal("9.750"), "مقهى السلام", True))

    def test_reader_problems(self):
        for error in (FileNotFoundError(), subprocess.TimeoutExpired("tesseract", 1)):
            with (
                self.subTest(error=error),
                self.assertLogs("core.api.views", "ERROR"),
                mock.patch.object(receipts.subprocess, "run", side_effect=error),
            ):
                self.assertEqual(self.api.post(self.url, {"image": photo()}, format="json").status_code, 503)

    def test_invalid_input(self):
        for data in ({}, {"image": "nope"}, {"code": "x", "image": photo()}, {"code": ""}):
            with self.subTest(data=list(data)):
                self.assertEqual(self.api.post(self.url, data, format="json").status_code, 400)
        self.assertEqual(self.client.post(self.url, {"code": "x"}).status_code, 401)


class LanguageTests(BaseTestCase):
    def test_api_answers_in_the_requested_language(self):
        def error(language):
            response = self.client.post("/api/v1/auth/token/", {}, headers={"accept-language": language})
            return response.json()["username"][0]

        self.assertEqual(error("en"), "This field is required.")
        self.assertEqual(error("fr"), "Ce champ est obligatoire.")
        self.assertNotEqual(error("ar"), error("en"))
        self.assertEqual(error("de"), error("en"))

    def test_website_stays_in_english(self):
        page = self.client.post("/signup/", {"username": "x"}, headers={"accept-language": "fr"})
        self.assertContains(page, "This field is required.")
