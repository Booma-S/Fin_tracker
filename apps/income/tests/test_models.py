from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from apps.categories.models import Category
from apps.income.models import Income

User = get_user_model()


class IncomeModelTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="a@example.com", password="Strong-password-1!")
        self.other_user = User.objects.create_user(
            email="b@example.com", password="Strong-password-1!"
        )
        self.salary_cat = Category.objects.get(
            user__isnull=True, name="Salary", kind=Category.Kind.INCOME
        )

    def test_for_user_and_total(self):
        Income.objects.create(
            user=self.user,
            category=self.salary_cat,
            amount=Decimal("50000.00"),
            description="November Salary",
        )
        Income.objects.create(
            user=self.user,
            category=self.salary_cat,
            amount=Decimal("2500.00"),
            description="Bonus",
        )
        Income.objects.create(
            user=self.other_user,
            category=self.salary_cat,
            amount=Decimal("99999.00"),
            description="Other salary",
        )

        qs = Income.objects.for_user(self.user)
        self.assertEqual(qs.count(), 2)
        self.assertEqual(qs.total(), Decimal("52500.00"))

    def test_amount_must_be_positive(self):
        entry = Income(
            user=self.user,
            category=self.salary_cat,
            amount=Decimal("0.00"),
            description="Zero",
            date=timezone.localdate(),
        )
        with self.assertRaises(ValidationError):
            entry.full_clean()
