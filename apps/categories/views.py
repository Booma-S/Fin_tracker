from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from .forms import CategoryForm
from .models import Category


class OwnedCategoryMixin(LoginRequiredMixin):
    """Ensure users can only edit or delete their own custom categories (not system ones)."""

    def get_queryset(self):
        return Category.objects.for_user(self.request.user)


class CategoryListView(LoginRequiredMixin, ListView):
    template_name = "categories/category_list.html"
    context_object_name = "custom_categories"

    def get_queryset(self):
        return Category.objects.for_user(self.request.user).order_by("kind", "name")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["system_categories"] = Category.objects.filter(user__isnull=True).order_by(
            "kind", "name"
        )
        return ctx


class CategoryFormMixin(OwnedCategoryMixin):
    form_class = CategoryForm
    template_name = "categories/category_form.html"
    success_url = reverse_lazy("categories:list")

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs


class CategoryCreateView(CategoryFormMixin, SuccessMessageMixin, CreateView):
    success_message = "Category created."

    def form_valid(self, form):
        form.instance.user = self.request.user
        return super().form_valid(form)


class CategoryUpdateView(CategoryFormMixin, SuccessMessageMixin, UpdateView):
    success_message = "Category updated."


class CategoryDeleteView(OwnedCategoryMixin, DeleteView):
    template_name = "categories/category_confirm_delete.html"
    success_url = reverse_lazy("categories:list")

    def form_valid(self, form):
        messages.success(self.request, "Category deleted.")
        return super().form_valid(form)
