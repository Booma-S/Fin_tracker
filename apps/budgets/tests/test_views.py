from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.budgets.models import Budget
from apps.categories.models import Category
from apps.expenses.models import Expense

User = get_user_model()


class BudgetViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="a@example.com", password="Strong-password-1!")
        self.food = Category.objects.get(user__isnull=True, name="Food & Dining")
        self.salary = Category.objects.get(
            user__isnull=True, name="Salary", kind=Category.Kind.INCOME
        )

    def test_anonymous_user_is_redirected(self):
        for name in ("budgets:list", "budgets:add"):
            response = self.client.get(reverse(name))
            self.assertRedirects(response, f"{reverse('login')}?next={reverse(name)}")

    def test_create_update_delete_and_duplicate_validation(self):
        self.client.force_login(self.user)
        today = timezone.localdate()

        # Create overall budget
        response = self.client.post(
            reverse("budgets:add"),
            {
                "category": "",
                "amount": "5000.00",
                "month": str(today.month),
                "year": str(today.year),
                "alert_threshold": "80",
            },
        )
        self.assertRedirects(response, reverse("budgets:list"))
        budget = Budget.objects.get(user=self.user, category__isnull=True)

        # Duplicate overall budget in same month is rejected cleanly
        dup_response = self.client.post(
            reverse("budgets:add"),
            {
                "category": "",
                "amount": "6000.00",
                "month": str(today.month),
                "year": str(today.year),
                "alert_threshold": "80",
            },
        )
        self.assertEqual(dup_response.status_code, 200)
        self.assertContains(dup_response, "already exists")

        # Update
        response = self.client.post(
            reverse("budgets:edit", args=[budget.pk]),
            {
                "category": "",
                "amount": "7500.00",
                "month": str(today.month),
                "year": str(today.year),
                "alert_threshold": "75",
            },
        )
        self.assertRedirects(response, reverse("budgets:list"))
        budget.refresh_from_db()
        self.assertEqual(budget.amount, Decimal("7500.00"))

        # Delete
        response = self.client.post(reverse("budgets:delete", args=[budget.pk]))
        self.assertRedirects(response, reverse("budgets:list"))
        self.assertFalse(Budget.objects.filter(pk=budget.pk).exists())

    def test_rejects_income_category_and_shows_alerts_on_list(self):
        self.client.force_login(self.user)
        today = timezone.localdate()

        bad_resp = self.client.post(
            reverse("budgets:add"),
            {
                "category": self.salary.pk,
                "amount": "1000.00",
                "month": str(today.month),
                "year": str(today.year),
                "alert_threshold": "80",
            },
        )
        self.assertEqual(bad_resp.status_code, 200)
        self.assertFalse(Budget.objects.exists())

        Budget.objects.create(
            user=self.user,
            category=self.food,
            amount=Decimal("100.00"),
            year=today.year,
            month=today.month,
            alert_threshold=80,
        )
        Expense.objects.create(
            user=self.user,
            category=self.food,
            amount=Decimal("120.00"),
            description="Over limit dinner",
            date=today,
        )

        list_resp = self.client.get(reverse("budgets:list"))
        self.assertEqual(len(list_resp.context["alerts"]), 1)
        self.assertEqual(list_resp.context["budget_items"][0].label, "Food & Dining")
        self.assertContains(list_resp, "Exceeded by")
