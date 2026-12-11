from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.categories.models import Category
from apps.income.models import Income

User = get_user_model()


class IncomeViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="a@example.com", password="Strong-password-1!")
        self.salary = Category.objects.get(
            user__isnull=True, name="Salary", kind=Category.Kind.INCOME
        )
        self.freelance = Category.objects.get(
            user__isnull=True, name="Freelance", kind=Category.Kind.INCOME
        )

    def test_anonymous_user_is_redirected(self):
        for name in ("income:list", "income:add", "income:export"):
            response = self.client.get(reverse(name))
            self.assertRedirects(response, f"{reverse('login')}?next={reverse(name)}")

    def test_create_update_and_delete_income(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse("income:add"),
            {
                "amount": "75000.00",
                "description": "Monthly Salary",
                "category": self.salary.pk,
                "date": timezone.localdate().isoformat(),
                "payment_method": Income.PaymentMethod.BANK_TRANSFER,
                "notes": "Direct deposit",
            },
        )
        self.assertRedirects(response, reverse("income:list"))
        entry = Income.objects.get(user=self.user, description="Monthly Salary")
        self.assertEqual(entry.amount, Decimal("75000.00"))

        response = self.client.post(
            reverse("income:edit", args=[entry.pk]),
            {
                "amount": "80000.00",
                "description": "Revised Salary",
                "category": self.salary.pk,
                "date": timezone.localdate().isoformat(),
                "payment_method": Income.PaymentMethod.BANK_TRANSFER,
                "notes": "",
            },
        )
        self.assertRedirects(response, reverse("income:list"))
        entry.refresh_from_db()
        self.assertEqual(entry.amount, Decimal("80000.00"))

        response = self.client.post(reverse("income:delete", args=[entry.pk]))
        self.assertRedirects(response, reverse("income:list"))
        self.assertFalse(Income.objects.filter(pk=entry.pk).exists())

    def test_rejects_future_date_and_expense_category(self):
        self.client.force_login(self.user)
        food = Category.objects.get(user__isnull=True, name="Food & Dining")
        tomorrow = (timezone.localdate() + timedelta(days=1)).isoformat()

        response = self.client.post(
            reverse("income:add"),
            {
                "amount": "100.00",
                "description": "Invalid",
                "category": food.pk,
                "date": tomorrow,
                "payment_method": Income.PaymentMethod.UPI,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Income.objects.exists())

    def test_filters_and_csv_export_safe_cells(self):
        self.client.force_login(self.user)
        today = timezone.localdate()
        Income.objects.create(
            user=self.user,
            category=self.salary,
            amount=Decimal("5000.00"),
            description="=CMD()",
            date=today,
            payment_method=Income.PaymentMethod.BANK_TRANSFER,
        )
        Income.objects.create(
            user=self.user,
            category=self.freelance,
            amount=Decimal("1200.00"),
            description="Design gig",
            date=today - timedelta(days=5),
            payment_method=Income.PaymentMethod.UPI,
        )

        response = self.client.get(
            reverse("income:list"),
            {"q": "Design", "category": self.freelance.pk},
        )
        self.assertEqual(response.context["total"], Decimal("1200.00"))

        csv_response = self.client.get(reverse("income:export"))
        self.assertEqual(csv_response.status_code, 200)
        body = csv_response.content.decode("utf-8")
        self.assertIn("'=CMD()", body)
        self.assertIn("Design gig", body)

    def test_htmx_quick_add_saves_and_returns_to_current_page(self):
        self.client.force_login(self.user)
        add_url = reverse("income:add")
        data = {
            "amount": "45.00",
            "description": "Quick freelance payment",
            "category": self.freelance.pk,
            "date": timezone.localdate().isoformat(),
            "payment_method": Income.PaymentMethod.UPI,
            "notes": "",
        }

        response = self.client.post(
            f"{add_url}?quick=1&return_to=%2Fincome%2F",
            data,
            HTTP_HX_REQUEST="true",
        )

        self.assertEqual(response.status_code, 204)
        self.assertEqual(response["HX-Redirect"], "/income/")
        self.assertTrue(
            Income.objects.filter(user=self.user, description="Quick freelance payment").exists()
        )
