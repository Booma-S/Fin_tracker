from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.categories.models import Category
from apps.income.models import Income

User = get_user_model()


class IncomeIsolationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="a@example.com", password="Strong-password-1!")
        self.other_user = User.objects.create_user(
            email="b@example.com", password="Strong-password-1!"
        )
        self.salary = Category.objects.get(
            user__isnull=True, name="Salary", kind=Category.Kind.INCOME
        )
        self.mine = Income.objects.create(
            user=self.user,
            category=self.salary,
            amount=Decimal("1000.00"),
            description="My salary",
        )
        self.theirs = Income.objects.create(
            user=self.other_user,
            category=self.salary,
            amount=Decimal("9000.00"),
            description="Their salary",
        )

    def test_list_and_export_show_only_own_income(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("income:list"))
        shown = list(response.context["incomes"])
        self.assertEqual(shown, [self.mine])
        self.assertEqual(response.context["total"], Decimal("1000.00"))

        csv_body = self.client.get(reverse("income:export")).content.decode("utf-8")
        self.assertIn("My salary", csv_body)
        self.assertNotIn("Their salary", csv_body)

    def test_cannot_edit_or_delete_another_users_income(self):
        self.client.force_login(self.user)
        edit_url = reverse("income:edit", args=[self.theirs.pk])
        delete_url = reverse("income:delete", args=[self.theirs.pk])

        self.assertEqual(self.client.get(edit_url).status_code, 404)
        self.assertEqual(
            self.client.post(
                edit_url,
                {
                    "amount": "1.00",
                    "description": "Hacked",
                    "category": self.salary.pk,
                    "date": timezone.localdate().isoformat(),
                    "payment_method": Income.PaymentMethod.UPI,
                },
            ).status_code,
            404,
        )
        self.assertEqual(self.client.post(delete_url).status_code, 404)
        self.assertTrue(Income.objects.filter(pk=self.theirs.pk).exists())
