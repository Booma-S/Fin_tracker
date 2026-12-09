from django.contrib import admin

from .models import Category


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "kind", "icon", "color", "user", "created_at")
    list_filter = ("kind", "user")
    search_fields = ("name", "user__email")
