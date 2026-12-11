from decimal import Decimal

from django.test import SimpleTestCase

from apps.accounts.templatetags.fintrack import money


class CurrencyFormattingTests(SimpleTestCase):
    def test_formats_supported_currencies_without_converting_amount(self):
        amount = Decimal("12450.00")

        self.assertEqual(money(amount, "INR"), "₹12,450.00")
        self.assertEqual(money(amount, "USD"), "$12,450.00")
        self.assertEqual(money(amount, "EUR"), "€12,450.00")
        self.assertEqual(money(amount, "JPY"), "¥12,450")

    def test_unknown_currency_keeps_its_code_visible(self):
        self.assertEqual(money(Decimal("125.50"), "XYZ"), "XYZ 125.50")
