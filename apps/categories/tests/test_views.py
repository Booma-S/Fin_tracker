from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.categories.models import Category

User = get_user_model()


class CategoryViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="a@example.com", password="Strong-password-1!")
        self.other_user = User.objects.create_user(
            email="b@example.com", password="Strong-password-1!"
        )
        self.system_category = Category.objects.get(
            user__isnull=True, name="Food & Dining", kind=Category.Kind.EXPENSE
        )

    def test_anonymous_user_redirected(self):
        for name in ("categories:list", "categories:add"):
            response = self.client.get(reverse(name))
            self.assertRedirects(response, f"{reverse('login')}?next={reverse(name)}")

    def test_create_edit_and_delete_custom_category(self):
        self.client.force_login(self.user)

        # Create
        response = self.client.post(
            reverse("categories:add"),
            {
                "name": "Subscriptions",
                "kind": Category.Kind.EXPENSE,
                "icon": "📺",
                "color": "#ec4899",
            },
        )
        self.assertRedirects(response, reverse("categories:list"))
        cat = Category.objects.get(user=self.user, name="Subscriptions")
        self.assertEqual(cat.icon, "📺")
        self.assertEqual(cat.color, "#ec4899")

        # Update
        response = self.client.post(
            reverse("categories:edit", args=[cat.pk]),
            {
                "name": "Streaming",
                "kind": Category.Kind.EXPENSE,
                "icon": "🎬",
                "color": "#6366f1",
            },
        )
        self.assertRedirects(response, reverse("categories:list"))
        cat.refresh_from_db()
        self.assertEqual(cat.name, "Streaming")

        # Delete
        response = self.client.post(reverse("categories:delete", args=[cat.pk]))
        self.assertRedirects(response, reverse("categories:list"))
        self.assertFalse(Category.objects.filter(pk=cat.pk).exists())

    def test_rejects_duplicate_system_category_name_and_invalid_color(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse("categories:add"),
            {
                "name": "food & dining",
                "kind": Category.Kind.EXPENSE,
                "icon": "🍔",
                "color": "not-a-hex",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Category.objects.for_user(self.user).exists())

    def test_cannot_edit_or_delete_system_or_other_users_category(self):
        other_cat = Category.objects.create(user=self.other_user, name="Other Private")
        self.client.force_login(self.user)

        for target in (self.system_category, other_cat):
            self.assertEqual(
                self.client.get(reverse("categories:edit", args=[target.pk])).status_code, 404
            )
            self.assertEqual(
                self.client.post(reverse("categories:delete", args=[target.pk])).status_code, 404
            )
        self.assertTrue(Category.objects.filter(pk=self.system_category.pk).exists())
        self.assertTrue(Category.objects.filter(pk=other_cat.pk).exists())
