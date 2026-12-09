from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Sum
from django.utils import timezone


class ExpenseQuerySet(models.QuerySet):
    def for_user(self, user):
        """Scope expenses strictly to the owning user."""
        return self.filter(user=user)

    def total(self):
        """Return total amount across the queryset, defaulting to Decimal('0.00')."""
        return self.aggregate(t=Sum("amount"))["t"] or Decimal("0.00")


class Expense(models.Model):
    class PaymentMethod(models.TextChoices):
        CASH = "cash", "Cash"
        CARD = "card", "Card"
        UPI = "upi", "UPI"
        NET_BANKING = "netbanking", "Net banking"
        OTHER = "other", "Other"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="expenses",
    )
    category = models.ForeignKey(
        "categories.Category",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="expenses",
    )
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    description = models.CharField(max_length=255)
    date = models.DateField(default=timezone.localdate)
    payment_method = models.CharField(
        max_length=12,
        choices=PaymentMethod.choices,
        default=PaymentMethod.UPI,
    )
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = ExpenseQuerySet.as_manager()

    class Meta:
        ordering = ["-date", "-created_at"]
        indexes = [
            models.Index(fields=["user", "-date"], name="idx_expense_user_date"),
            models.Index(fields=["user", "category"], name="idx_expense_user_category"),
        ]

    def __str__(self):
        return f"{self.description} ({self.amount})"
