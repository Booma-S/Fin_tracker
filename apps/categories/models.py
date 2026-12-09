from django.conf import settings
from django.db import models
from django.db.models import Q


class CategoryQuerySet(models.QuerySet):
    def available_to(self, user):
        """Return system categories (user is None) plus categories owned by `user`."""
        return self.filter(Q(user=user) | Q(user__isnull=True))

    def for_user(self, user):
        """Return only custom categories owned by `user`."""
        return self.filter(user=user)

    def expenses(self):
        """Filter to expense categories."""
        return self.filter(kind=Category.Kind.EXPENSE)

    def income(self):
        """Filter to income categories."""
        return self.filter(kind=Category.Kind.INCOME)


class Category(models.Model):
    class Kind(models.TextChoices):
        EXPENSE = "expense", "Expense"
        INCOME = "income", "Income"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="categories",
    )
    name = models.CharField(max_length=50)
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.EXPENSE)
    icon = models.CharField(max_length=8, default="💰")
    color = models.CharField(max_length=7, default="#6366f1")
    created_at = models.DateTimeField(auto_now_add=True)

    objects = CategoryQuerySet.as_manager()

    class Meta:
        verbose_name_plural = "categories"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "name", "kind"],
                name="uniq_category_per_user",
            ),
            models.UniqueConstraint(
                fields=["name", "kind"],
                condition=Q(user__isnull=True),
                name="uniq_system_category_name",
            ),
        ]

    def __str__(self):
        return f"{self.icon} {self.name}"
