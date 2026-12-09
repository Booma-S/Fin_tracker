from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.template.loader import render_to_string
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.categories.models import Category
from apps.dashboard.views import month_start
from apps.expenses.models import Expense

User = get_user_model()


class DashboardHelperTests(TestCase):
    def test_month_start_handles_year_rollover(self):
        self.assertEqual(month_start(date(2026, 1, 15), 0), date(2026, 1, 1))
        self.assertEqual(month_start(date(2026, 1, 15), 1), date(2025, 12, 1))
        self.assertEqual(month_start(date(2026, 3, 31), 5), date(2025, 10, 1))


class DashboardViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="a@example.com",
            password="Strong-password-1!",
            first_name="Aarav",
        )
        self.other_user = User.objects.create_user(
            email="b@example.com",
            password="Strong-password-1!",
        )
        self.food = Category.objects.get(user__isnull=True, name="Food & Dining")
        self.transport = Category.objects.get(user__isnull=True, name="Transport")

    def test_dashboard_requires_login(self):
        response = self.client.get(reverse("dashboard:home"))
        self.assertRedirects(response, f"{reverse('login')}?next={reverse('dashboard:home')}")

    def test_dashboard_renders_empty_state_with_no_expenses(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("dashboard:home"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["month_total"], Decimal("0.00"))
        self.assertEqual(response.context["last_total"], Decimal("0.00"))
        self.assertEqual(response.context["today_total"], Decimal("0.00"))
        self.assertIsNone(response.context["change"])
        self.assertIsNone(response.context["top_category"])
        self.assertContains(response, "No expenses yet")

    def test_dashboard_totals_and_charts_isolate_users(self):
        today = timezone.localdate()
        last_month_date = month_start(today, 1)

        # User's expenses this month (today) and last month
        Expense.objects.create(
            user=self.user,
            category=self.food,
            amount=Decimal("100.00"),
            description="Lunch",
            date=today,
        )
        Expense.objects.create(
            user=self.user,
            category=self.transport,
            amount=Decimal("50.00"),
            description="Metro",
            date=today,
        )
        Expense.objects.create(
            user=self.user,
            category=self.food,
            amount=Decimal("100.00"),
            description="Last month dinner",
            date=last_month_date,
        )

        # Other user's expense must never leak into totals or charts
        Expense.objects.create(
            user=self.other_user,
            category=self.food,
            amount=Decimal("9999.00"),
            description="Other user expense",
            date=today,
        )

        self.client.force_login(self.user)
        response = self.client.get(reverse("dashboard:home"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["month_total"], Decimal("150.00"))
        self.assertEqual(response.context["today_total"], Decimal("150.00"))
        self.assertEqual(response.context["last_total"], Decimal("100.00"))
        self.assertEqual(response.context["change"], 50.0)
        self.assertEqual(response.context["top_category"], "Food & Dining")

        chart_data = response.context["chart_data"]
        self.assertEqual(chart_data["category"]["labels"], ["Food & Dining", "Transport"])
        self.assertEqual(chart_data["category"]["values"], [100.0, 50.0])
        self.assertEqual(len(chart_data["monthly"]["labels"]), 6)
        self.assertEqual(chart_data["monthly"]["values"][-2:], [100.0, 150.0])
        self.assertEqual(chart_data["daily"]["values"], [150.0])

        self.assertNotContains(response, "Other user expense")
        self.assertContains(response, 'id="chart-data"')

    def test_dashboard_caps_recent_transactions_at_eight(self):
        today = timezone.localdate()
        for idx in range(10):
            Expense.objects.create(
                user=self.user,
                category=self.food,
                amount=Decimal("10.00"),
                description=f"Expense {idx}",
                date=today,
            )

        self.client.force_login(self.user)
        response = self.client.get(reverse("dashboard:home"))

        self.assertEqual(len(response.context["recent"]), 8)

    def test_uses_compiled_tailwind_css_instead_of_cdn(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("dashboard:home"))

        self.assertContains(response, "css/output.css")
        self.assertNotContains(response, "cdn.tailwindcss.com")

    def test_error_templates_render_cleanly(self):
        self.assertIn("Page not found", render_to_string("404.html"))
        self.assertIn("Access denied", render_to_string("403.html"))
        self.assertIn("Something went wrong", render_to_string("500.html"))
