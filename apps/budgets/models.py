from dataclasses import dataclass
from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q, Sum
from django.utils import timezone


def current_year():
    return timezone.localdate().year


def current_month():
    return timezone.localdate().month


class BudgetQuerySet(models.QuerySet):
    def for_user(self, user):
        return self.filter(user=user)

    def for_period(self, year: int, month: int):
        return self.filter(year=year, month=month)


class Budget(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="budgets",
    )
    category = models.ForeignKey(
        "categories.Category",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="budgets",
    )
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    year = models.PositiveSmallIntegerField(default=current_year)
    month = models.PositiveSmallIntegerField(
        default=current_month,
        validators=[MinValueValidator(1), MaxValueValidator(12)],
    )
    alert_threshold = models.PositiveSmallIntegerField(
        default=80,
        validators=[MinValueValidator(1), MaxValueValidator(100)],
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = BudgetQuerySet.as_manager()

    class Meta:
        ordering = ["year", "month", "category__name"]
        indexes = [
            models.Index(fields=["user", "year", "month"], name="idx_budget_user_period"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "category", "year", "month"],
                name="uniq_budget_per_period",
            ),
            models.UniqueConstraint(
                fields=["user", "year", "month"],
                condition=Q(category__isnull=True),
                name="uniq_overall_budget_per_period",
            ),
        ]

    @property
    def label(self) -> str:
        if self.category:
            return f"{self.category.icon} {self.category.name}"
        return "Overall Monthly Budget"

    def __str__(self):
        return f"{self.label} ({self.month:02d}/{self.year}): {self.amount}"


@dataclass(frozen=True)
class BudgetProgress:
    budget: Budget
    label: str
    spent: Decimal
    remaining: Decimal
    over_by: Decimal
    percent_used: int
    bar_width: int
    status: str  # "ok" | "warning" | "exceeded"

    @property
    def needs_alert(self) -> bool:
        return self.status in ("warning", "exceeded")


def summarize_period_spending(expense_qs):
    """Compute overall spend and per-category spend dict in a single SQL GROUP BY."""
    rows = list(expense_qs.values("category_id").annotate(total=Sum("amount")))
    spent_by_category = {}
    spent_total = Decimal("0.00")
    for row in rows:
        amt = row["total"] or Decimal("0.00")
        spent_total += amt
        if row["category_id"] is not None:
            spent_by_category[row["category_id"]] = amt
    return spent_total, spent_by_category


def build_budget_progress(budgets, spent_total: Decimal, spent_by_category: dict[int, Decimal]):
    """Build BudgetProgress items without issuing per-budget queries."""
    items = []
    for budget in budgets:
        if budget.category_id is None:
            spent = spent_total
        else:
            spent = spent_by_category.get(budget.category_id, Decimal("0.00"))

        percent_used = int(spent / budget.amount * 100) if budget.amount > 0 else 0
        bar_width = min(percent_used, 100)
        if spent > budget.amount:
            status = "exceeded"
        elif percent_used >= budget.alert_threshold:
            status = "warning"
        else:
            status = "ok"

        items.append(
            BudgetProgress(
                budget=budget,
                label=budget.label,
                spent=spent,
                remaining=max(Decimal("0.00"), budget.amount - spent),
                over_by=max(Decimal("0.00"), spent - budget.amount),
                percent_used=percent_used,
                bar_width=bar_width,
                status=status,
            )
        )

    # Sort overall budget first, then highest utilization first
    items.sort(key=lambda item: (item.budget.category_id is not None, -item.percent_used))
    return items
