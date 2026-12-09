from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.test import TestCase

from apps.categories.models import Category

User = get_user_model()


class CategoryModelTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="a@example.com", password="Strong-password-1!")
        self.other_user = User.objects.create_user(
            email="b@example.com", password="Strong-password-1!"
        )

    def test_default_system_categories_seeded(self):
        self.assertGreaterEqual(Category.objects.filter(user__isnull=True).expenses().count(), 10)
        self.assertGreaterEqual(Category.objects.filter(user__isnull=True).income().count(), 5)
        self.assertTrue(
            Category.objects.filter(
                user__isnull=True, name="Food & Dining", kind=Category.Kind.EXPENSE
            ).exists()
        )
        self.assertTrue(
            Category.objects.filter(
                user__isnull=True, name="Salary", kind=Category.Kind.INCOME
            ).exists()
        )

    def test_available_to_and_for_user_querysets(self):
        mine = Category.objects.create(user=self.user, name="Subscriptions")
        theirs = Category.objects.create(user=self.other_user, name="Secret")

        available = Category.objects.available_to(self.user)
        owned = Category.objects.for_user(self.user)

        self.assertIn(mine, available)
        self.assertNotIn(theirs, available)
        self.assertTrue(available.filter(user__isnull=True, name="Groceries").exists())

        self.assertEqual(list(owned), [mine])

    def test_unique_category_name_and_kind_per_user(self):
        Category.objects.create(user=self.user, name="Custom", kind=Category.Kind.EXPENSE)
        # Same name with a different kind is allowed for the same user.
        Category.objects.create(user=self.user, name="Custom", kind=Category.Kind.INCOME)
        # Another user can create a category with the same name and kind.
        Category.objects.create(user=self.other_user, name="Custom", kind=Category.Kind.EXPENSE)

        with self.assertRaises(IntegrityError):
            Category.objects.create(user=self.user, name="Custom", kind=Category.Kind.EXPENSE)

    def test_unique_system_category_name(self):
        with self.assertRaises(IntegrityError):
            Category.objects.create(user=None, name="Food & Dining", kind=Category.Kind.EXPENSE)
