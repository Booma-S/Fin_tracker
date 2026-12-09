from django.contrib import admin

from .models import Budget


@admin.register(Budget)
class BudgetAdmin(admin.ModelAdmin):
    list_display = ("label", "user", "amount", "month", "year", "alert_threshold")
    list_filter = ("year", "month")
    search_fields = ("user__email", "category__name")
    list_select_related = ("category", "user")
