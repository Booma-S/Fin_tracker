from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.categories.models import Category
from apps.expenses.models import Expense

User = get_user_model()


class ExpenseViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="a@example.com", password="Strong-password-1!")
        self.food = Category.objects.get(user__isnull=True, name="Food & Dining")
        self.transport = Category.objects.get(user__isnull=True, name="Transport")

    def test_anonymous_user_is_redirected_to_login(self):
        for name in ("expenses:list", "expenses:add", "expenses:export"):
            response = self.client.get(reverse(name))
            self.assertRedirects(response, f"{reverse('login')}?next={reverse(name)}")

    def test_create_update_and_delete_expense(self):
        self.client.force_login(self.user)

        # Create
        response = self.client.post(
            reverse("expenses:add"),
            {
                "amount": "240.50",
                "description": "Team lunch",
                "category": self.food.pk,
                "date": timezone.localdate().isoformat(),
                "payment_method": Expense.PaymentMethod.UPI,
                "notes": "Paid via UPI",
            },
        )
        self.assertRedirects(response, reverse("expenses:list"))
        expense = Expense.objects.get(user=self.user, description="Team lunch")
        self.assertEqual(expense.amount, Decimal("240.50"))

        # Update
        response = self.client.post(
            reverse("expenses:edit", args=[expense.pk]),
            {
                "amount": "300.00",
                "description": "Team lunch updated",
                "category": self.food.pk,
                "date": timezone.localdate().isoformat(),
                "payment_method": Expense.PaymentMethod.CARD,
                "notes": "",
            },
        )
        self.assertRedirects(response, reverse("expenses:list"))
        expense.refresh_from_db()
        self.assertEqual(expense.description, "Team lunch updated")
        self.assertEqual(expense.amount, Decimal("300.00"))
        self.assertEqual(expense.payment_method, Expense.PaymentMethod.CARD)

        # Delete
        response = self.client.post(reverse("expenses:delete", args=[expense.pk]))
        self.assertRedirects(response, reverse("expenses:list"))
        self.assertFalse(Expense.objects.filter(pk=expense.pk).exists())

    def test_rejects_zero_amount_and_future_date(self):
        self.client.force_login(self.user)
        tomorrow = (timezone.localdate() + timedelta(days=1)).isoformat()

        response = self.client.post(
            reverse("expenses:add"),
            {
                "amount": "0",
                "description": "Invalid expense",
                "category": self.food.pk,
                "date": tomorrow,
                "payment_method": Expense.PaymentMethod.CASH,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Expense.objects.exists())

    def test_filters_and_pagination_compute_full_total(self):
        self.client.force_login(self.user)
        today = timezone.localdate()
        for idx in range(16):
            Expense.objects.create(
                user=self.user,
                category=self.food,
                amount=Decimal("10.00"),
                description=f"Coffee {idx}",
                date=today,
                payment_method=Expense.PaymentMethod.UPI,
            )
        Expense.objects.create(
            user=self.user,
            category=self.transport,
            amount=Decimal("500.00"),
            description="Cab ride",
            date=today - timedelta(days=10),
            payment_method=Expense.PaymentMethod.CARD,
        )

        # Unfiltered page 1 should paginate at 15 but total all 17 rows (160 + 500 = 660)
        response = self.client.get(reverse("expenses:list"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["expenses"]), 15)
        self.assertEqual(response.context["total"], Decimal("660.00"))

        # Filter by category & payment method & search query
        response = self.client.get(
            reverse("expenses:list"),
            {"q": "Cab", "category": self.transport.pk, "payment_method": "card"},
        )
        self.assertEqual(response.context["total"], Decimal("500.00"))
        self.assertEqual(list(response.context["expenses"])[0].description, "Cab ride")

        # Filter by date range
        response = self.client.get(
            reverse("expenses:list"),
            {"date_from": today.isoformat(), "date_to": today.isoformat()},
        )
        self.assertEqual(response.context["total"], Decimal("160.00"))

    def test_expenses_are_grouped_by_month(self):
        self.client.force_login(self.user)
        today = timezone.localdate()
        previous_month = today.replace(day=1) - timedelta(days=1)
        Expense.objects.create(
            user=self.user,
            category=self.food,
            amount=Decimal("12.00"),
            description="This month's expense",
            date=today,
        )
        Expense.objects.create(
            user=self.user,
            category=self.food,
            amount=Decimal("15.00"),
            description="Previous month's expense",
            date=previous_month,
        )

        response = self.client.get(reverse("expenses:list"))

        self.assertEqual(
            [group["label"] for group in response.context["month_groups"]],
            [today.strftime("%B, %Y"), previous_month.strftime("%B, %Y")],
        )
        self.assertLess(
            response.content.index(today.strftime("%B, %Y").encode()),
            response.content.index(previous_month.strftime("%B, %Y").encode()),
        )

    def test_csv_export_prevents_formula_injection(self):
        self.client.force_login(self.user)
        Expense.objects.create(
            user=self.user,
            category=None,
            amount=Decimal("25.00"),
            description="=CMD|'/C calc'!A0",
            notes="+1234",
        )

        response = self.client.get(reverse("expenses:export"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/csv; charset=utf-8")
        body = response.content.decode("utf-8")
        self.assertIn("'=CMD|'/C calc'!A0", body)
        self.assertIn("'+1234", body)
        self.assertIn("Amount,Currency,Method", body)
        self.assertIn(",INR,UPI,", body)

    def test_htmx_filter_returns_results_partial(self):
        self.client.force_login(self.user)
        Expense.objects.create(
            user=self.user,
            category=self.food,
            amount=Decimal("20.00"),
            description="Morning coffee",
        )

        response = self.client.get(
            reverse("expenses:list"),
            {"q": "coffee"},
            HTTP_HX_REQUEST="true",
        )

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "components/transaction_results.html")
        self.assertContains(response, "Morning coffee")
        self.assertNotContains(response, "<html")

    def test_htmx_delete_refreshes_scoped_results_and_total(self):
        self.client.force_login(self.user)
        expense = Expense.objects.create(
            user=self.user,
            category=self.food,
            amount=Decimal("20.00"),
            description="Remove me",
        )
        Expense.objects.create(
            user=self.user,
            category=self.food,
            amount=Decimal("30.00"),
            description="Keep me",
        )

        response = self.client.post(
            reverse("expenses:delete", args=[expense.pk]),
            HTTP_HX_REQUEST="true",
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Keep me")
        self.assertNotContains(response, "Remove me")
        self.assertContains(response, "₹30.00")
        self.assertIn("fintrack-toast", response["HX-Trigger"])

    def test_htmx_quick_add_saves_and_returns_to_current_page(self):
        self.client.force_login(self.user)
        add_url = reverse("expenses:add")
        query = {"quick": "1", "return_to": "/expenses/"}
        data = {
            "amount": "18.50",
            "description": "Quick lunch",
            "category": self.food.pk,
            "date": timezone.localdate().isoformat(),
            "payment_method": Expense.PaymentMethod.CASH,
            "notes": "",
        }

        form_response = self.client.get(add_url, query, HTTP_HX_REQUEST="true")
        self.assertEqual(form_response.status_code, 200)
        self.assertContains(form_response, "quick-add-title")

        response = self.client.post(
            f"{add_url}?quick=1&return_to=%2Fexpenses%2F",
            data,
            HTTP_HX_REQUEST="true",
        )

        self.assertEqual(response.status_code, 204)
        self.assertEqual(response["HX-Redirect"], "/expenses/")
        self.assertTrue(Expense.objects.filter(user=self.user, description="Quick lunch").exists())
