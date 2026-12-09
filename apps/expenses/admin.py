from django.contrib import admin

from .models import Expense


@admin.register(Expense)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = ("description", "amount", "category", "payment_method", "user", "date")
    list_filter = ("payment_method", "category", "date")
    search_fields = ("description", "notes", "user__email")
    date_hierarchy = "date"
    list_select_related = ("category", "user")
