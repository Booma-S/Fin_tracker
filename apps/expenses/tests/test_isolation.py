from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.categories.models import Category
from apps.expenses.models import Expense

User = get_user_model()


class ExpenseIsolationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="a@example.com", password="Strong-password-1!")
        self.other_user = User.objects.create_user(
            email="b@example.com", password="Strong-password-1!"
        )
        self.category = Category.objects.get(user__isnull=True, name="Food & Dining")
        self.mine = Expense.objects.create(
            user=self.user,
            category=self.category,
            amount=Decimal("120.00"),
            description="My lunch",
        )
        self.theirs = Expense.objects.create(
            user=self.other_user,
            category=self.category,
            amount=Decimal("999.00"),
            description="Their dinner",
        )

    def test_list_shows_only_own_expenses(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("expenses:list"))
        shown = list(response.context["expenses"])

        self.assertIn(self.mine, shown)
        self.assertNotIn(self.theirs, shown)
        self.assertEqual(response.context["total"], Decimal("120.00"))

    def test_cannot_edit_another_users_expense(self):
        self.client.force_login(self.user)
        url = reverse("expenses:edit", args=[self.theirs.pk])

        self.assertEqual(self.client.get(url).status_code, 404)
        response = self.client.post(
            url,
            {
                "amount": "1.00",
                "description": "Hacked",
                "category": self.category.pk,
                "date": timezone.localdate().isoformat(),
                "payment_method": Expense.PaymentMethod.CASH,
            },
        )
        self.assertEqual(response.status_code, 404)
        self.theirs.refresh_from_db()
        self.assertEqual(self.theirs.description, "Their dinner")

    def test_cannot_delete_another_users_expense(self):
        self.client.force_login(self.user)
        url = reverse("expenses:delete", args=[self.theirs.pk])

        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(url).status_code, 404)
        self.assertTrue(Expense.objects.filter(pk=self.theirs.pk).exists())

    def test_cannot_use_another_users_private_category(self):
        private_category = Category.objects.create(user=self.other_user, name="Private")
        self.client.force_login(self.user)

        response = self.client.post(
            reverse("expenses:add"),
            {
                "amount": "10.00",
                "description": "Attempted leak",
                "category": private_category.pk,
                "date": timezone.localdate().isoformat(),
                "payment_method": Expense.PaymentMethod.CASH,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(
            Expense.objects.filter(user=self.user, description="Attempted leak").exists()
        )

    def test_csv_export_contains_only_own_rows(self):
        self.client.force_login(self.user)
        body = self.client.get(reverse("expenses:export")).content.decode("utf-8")

        self.assertIn("My lunch", body)
        self.assertNotIn("Their dinner", body)
