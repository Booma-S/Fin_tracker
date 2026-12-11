import re

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse

User = get_user_model()


class AuthenticationFlowTests(TestCase):
    def setUp(self):
        self.password = "Strong-password-908!"
        self.user = User.objects.create_user(
            email="person@example.com",
            password=self.password,
            first_name="Test",
        )

    def test_signup_creates_account_and_redirects_to_login(self):
        response = self.client.post(
            reverse("accounts:signup"),
            {
                "email": " New.Person@Example.com ",
                "first_name": "New",
                "last_name": "Person",
                "password1": self.password,
                "password2": self.password,
            },
        )

        self.assertRedirects(response, reverse("login"))
        self.assertTrue(User.objects.filter(email="new.person@example.com").exists())

    def test_signup_rejects_duplicate_email_case_insensitively(self):
        response = self.client.post(
            reverse("accounts:signup"),
            {
                "email": "PERSON@example.com",
                "first_name": "Another",
                "last_name": "Person",
                "password1": self.password,
                "password2": self.password,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "already exists")
        self.assertEqual(User.objects.count(), 1)

    def test_email_login_redirects_to_dashboard(self):
        response = self.client.post(
            reverse("login"),
            {"username": self.user.email, "password": self.password},
        )

        self.assertRedirects(response, reverse("dashboard:home"))
        self.assertEqual(int(self.client.session["_auth_user_id"]), self.user.pk)

    @override_settings(AXES_FAILURE_LIMIT=2, AXES_COOLOFF_TIME=None)
    def test_axes_locks_out_repeated_failed_logins(self):
        login_data = {"username": self.user.email, "password": "incorrect-password"}

        for _ in range(3):
            response = self.client.post(reverse("login"), login_data)

        self.assertIn(response.status_code, (403, 429))

    def test_profile_requires_authentication(self):
        response = self.client.get(reverse("accounts:profile"))

        self.assertRedirects(
            response,
            f"{reverse('login')}?next={reverse('accounts:profile')}",
        )

    def test_profile_updates_name_and_currency(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse("accounts:profile"),
            {"first_name": "Updated", "last_name": "Name", "currency": "USD"},
        )

        self.assertRedirects(response, reverse("accounts:profile"))
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, "Updated")
        self.assertEqual(self.user.last_name, "Name")
        self.assertEqual(self.user.currency, "USD")

    def test_logout_uses_post_and_redirects(self):
        self.client.force_login(self.user)

        response = self.client.post(reverse("logout"))

        self.assertRedirects(response, reverse("login"))
        self.assertNotIn("_auth_user_id", self.client.session)

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_password_reset_completes_and_new_password_works(self):
        response = self.client.post(
            reverse("password_reset"),
            {"email": self.user.email},
        )
        self.assertRedirects(response, reverse("password_reset_done"))
        self.assertEqual(len(mail.outbox), 1)

        match = re.search(r"/accounts/reset/(\S+)", mail.outbox[0].body)
        self.assertIsNotNone(match)
        uidb64, token = match.group(1).rstrip("/").split("/")
        confirm_url = reverse(
            "password_reset_confirm",
            kwargs={"uidb64": uidb64, "token": token},
        )
        password_data = {
            "new_password1": "A-new-strong-password-231!",
            "new_password2": "A-new-strong-password-231!",
        }
        response = self.client.post(confirm_url, password_data)
        confirm_url_without_token = reverse(
            "password_reset_confirm",
            kwargs={"uidb64": uidb64, "token": "set-password"},
        )
        self.assertRedirects(response, confirm_url_without_token)

        response = self.client.post(confirm_url_without_token, password_data)
        self.assertRedirects(response, reverse("password_reset_complete"))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("A-new-strong-password-231!"))
