from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from apps.categories.models import Category
from apps.expenses.models import Expense

User = get_user_model()


class ExpenseModelTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="a@example.com", password="Strong-password-1!")
        self.other_user = User.objects.create_user(
            email="b@example.com", password="Strong-password-1!"
        )
        self.category = Category.objects.filter(user__isnull=True).first()

    def test_for_user_and_total_aggregation(self):
        Expense.objects.create(
            user=self.user,
            category=self.category,
            amount=Decimal("100.50"),
            description="Groceries",
        )
        Expense.objects.create(
            user=self.user,
            category=self.category,
            amount=Decimal("49.50"),
            description="Coffee",
        )
        Expense.objects.create(
            user=self.other_user,
            category=self.category,
            amount=Decimal("999.00"),
            description="Other",
        )

        qs = Expense.objects.for_user(self.user)
        self.assertEqual(qs.count(), 2)
        self.assertEqual(qs.total(), Decimal("150.00"))

    def test_empty_queryset_total_is_zero(self):
        self.assertEqual(Expense.objects.for_user(self.user).total(), Decimal("0.00"))

    def test_amount_must_be_positive(self):
        expense = Expense(
            user=self.user,
            category=self.category,
            amount=Decimal("0.00"),
            description="Invalid",
            date=timezone.localdate(),
        )
        with self.assertRaises(ValidationError):
            expense.full_clean()
