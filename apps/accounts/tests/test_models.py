from django.contrib.auth import get_user_model
from django.test import TestCase

User = get_user_model()


class UserModelTests(TestCase):
    def test_create_user_normalizes_email_and_hashes_password(self):
        user = User.objects.create_user(
            email=" Test@Example.COM ",
            password="TestPassword123!",
        )

        self.assertEqual(user.email, "test@example.com")
        self.assertEqual(User.USERNAME_FIELD, "email")
        self.assertNotIn("username", [field.name for field in User._meta.fields])
        self.assertEqual(user.currency, "INR")
        self.assertTrue(user.check_password("TestPassword123!"))
        self.assertTrue(user.is_active)

    def test_create_user_requires_email(self):
        with self.assertRaisesMessage(ValueError, "An email address is required."):
            User.objects.create_user(email="", password="TestPassword123!")

    def test_create_superuser_sets_admin_flags(self):
        user = User.objects.create_superuser(
            email="admin@example.com",
            password="TestPassword123!",
        )

        self.assertTrue(user.is_staff)
        self.assertTrue(user.is_superuser)
