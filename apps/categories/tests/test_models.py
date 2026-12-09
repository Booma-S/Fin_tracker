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
        self.assertGreaterEqual(Category.objects.filter(user__isnull=True).count(), 10)
        self.assertTrue(Category.objects.filter(user__isnull=True, name="Food & Dining").exists())

    def test_available_to_returns_system_and_own_categories_only(self):
        mine = Category.objects.create(user=self.user, name="Freelance")
        theirs = Category.objects.create(user=self.other_user, name="Secret")

        available = Category.objects.available_to(self.user)

        self.assertIn(mine, available)
        self.assertNotIn(theirs, available)
        self.assertTrue(available.filter(user__isnull=True, name="Groceries").exists())

    def test_unique_category_name_per_user(self):
        Category.objects.create(user=self.user, name="Custom")
        # Another user can create a category with the same name.
        Category.objects.create(user=self.other_user, name="Custom")

        with self.assertRaises(IntegrityError):
            Category.objects.create(user=self.user, name="Custom")

    def test_unique_system_category_name(self):
        with self.assertRaises(IntegrityError):
            Category.objects.create(user=None, name="Food & Dining")
