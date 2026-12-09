from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from apps.budgets.models import Budget, build_budget_progress, summarize_period_spending
from apps.categories.models import Category
from apps.expenses.models import Expense

User = get_user_model()


class BudgetModelTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="a@example.com", password="Strong-password-1!")
        self.food = Category.objects.get(user__isnull=True, name="Food & Dining")
        self.transport = Category.objects.get(user__isnull=True, name="Transport")

    def test_unique_constraints_for_category_and_overall_budgets(self):
        Budget.objects.create(
            user=self.user, category=None, amount=Decimal("10000.00"), year=2026, month=12
        )
        with self.assertRaises(IntegrityError), transaction.atomic():
            Budget.objects.create(
                user=self.user, category=None, amount=Decimal("12000.00"), year=2026, month=12
            )

        Budget.objects.create(
            user=self.user, category=self.food, amount=Decimal("3000.00"), year=2026, month=12
        )
        with self.assertRaises(IntegrityError), transaction.atomic():
            Budget.objects.create(
                user=self.user, category=self.food, amount=Decimal("4000.00"), year=2026, month=12
            )

    def test_progress_statuses_ok_warning_exceeded(self):
        today = timezone.localdate()
        overall = Budget.objects.create(
            user=self.user,
            category=None,
            amount=Decimal("1000.00"),
            year=today.year,
            month=today.month,
            alert_threshold=80,
        )
        food_budget = Budget.objects.create(
            user=self.user,
            category=self.food,
            amount=Decimal("500.00"),
            year=today.year,
            month=today.month,
            alert_threshold=80,
        )
        transport_budget = Budget.objects.create(
            user=self.user,
            category=self.transport,
            amount=Decimal("400.00"),
            year=today.year,
            month=today.month,
            alert_threshold=80,
        )

        Expense.objects.create(
            user=self.user,
            category=self.food,
            amount=Decimal("600.00"),
            description="Feast",
            date=today,
        )
        Expense.objects.create(
            user=self.user,
            category=self.transport,
            amount=Decimal("320.00"),
            description="Train",
            date=today,
        )

        spent_total, spent_by_cat = summarize_period_spending(
            Expense.objects.for_user(self.user).filter(
                date__year=today.year, date__month=today.month
            )
        )
        items = {
            item.budget.pk: item
            for item in build_budget_progress(
                [overall, food_budget, transport_budget], spent_total, spent_by_cat
            )
        }

        self.assertEqual(items[overall.pk].status, "warning")
        self.assertEqual(items[overall.pk].percent_used, 92)
        self.assertEqual(items[overall.pk].remaining, Decimal("80.00"))

        self.assertEqual(items[food_budget.pk].status, "exceeded")
        self.assertEqual(items[food_budget.pk].bar_width, 100)
        self.assertEqual(items[food_budget.pk].over_by, Decimal("100.00"))

        self.assertEqual(items[transport_budget.pk].status, "warning")
        self.assertEqual(items[transport_budget.pk].percent_used, 80)
