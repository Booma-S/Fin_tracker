from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.budgets.models import Budget
from apps.categories.models import Category
from apps.expenses.models import Expense

User = get_user_model()


class BudgetIsolationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="a@example.com", password="Strong-password-1!")
        self.other_user = User.objects.create_user(
            email="b@example.com", password="Strong-password-1!"
        )
        self.food = Category.objects.get(user__isnull=True, name="Food & Dining")
        today = timezone.localdate()
        self.my_budget = Budget.objects.create(
            user=self.user,
            category=self.food,
            amount=Decimal("500.00"),
            year=today.year,
            month=today.month,
        )
        self.their_budget = Budget.objects.create(
            user=self.other_user,
            category=self.food,
            amount=Decimal("500.00"),
            year=today.year,
            month=today.month,
        )

    def test_cannot_view_edit_or_delete_another_users_budget(self):
        self.client.force_login(self.user)
        edit_url = reverse("budgets:edit", args=[self.their_budget.pk])
        delete_url = reverse("budgets:delete", args=[self.their_budget.pk])

        self.assertEqual(self.client.get(edit_url).status_code, 404)
        self.assertEqual(self.client.post(delete_url).status_code, 404)
        self.assertTrue(Budget.objects.filter(pk=self.their_budget.pk).exists())

    def test_other_users_expenses_do_not_affect_my_budget_spent(self):
        today = timezone.localdate()
        Expense.objects.create(
            user=self.other_user,
            category=self.food,
            amount=Decimal("999.00"),
            description="Their big expense",
            date=today,
        )

        self.client.force_login(self.user)
        response = self.client.get(reverse("budgets:list"))
        items = response.context["budget_items"]
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].spent, Decimal("0.00"))
        self.assertEqual(items[0].status, "ok")
