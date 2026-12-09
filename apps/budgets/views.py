import calendar

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from apps.expenses.models import Expense

from .forms import MONTH_CHOICES, BudgetForm
from .models import Budget, build_budget_progress, summarize_period_spending


class OwnedBudgetMixin(LoginRequiredMixin):
    """Ensure users can only view, edit, or delete their own budgets."""

    def get_queryset(self):
        return Budget.objects.for_user(self.request.user).select_related("category")


class BudgetListView(OwnedBudgetMixin, ListView):
    template_name = "budgets/budget_list.html"
    context_object_name = "budgets"

    def _get_period(self):
        today = timezone.localdate()
        try:
            year = int(self.request.GET.get("year", today.year))
        except (TypeError, ValueError):
            year = today.year
        try:
            month = int(self.request.GET.get("month", today.month))
            if not 1 <= month <= 12:
                month = today.month
        except (TypeError, ValueError):
            month = today.month
        return year, month

    def get_queryset(self):
        self.year, self.month = self._get_period()
        return super().get_queryset().for_period(self.year, self.month)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        period_expenses = Expense.objects.for_user(self.request.user).filter(
            date__year=self.year,
            date__month=self.month,
        )
        spent_total, spent_by_category = summarize_period_spending(period_expenses)
        budget_items = build_budget_progress(
            ctx["budgets"],
            spent_total=spent_total,
            spent_by_category=spent_by_category,
        )
        ctx.update(
            year=self.year,
            month=self.month,
            month_name=calendar.month_name[self.month],
            month_choices=MONTH_CHOICES,
            spent_total=spent_total,
            budget_items=budget_items,
            alerts=[item for item in budget_items if item.needs_alert],
        )
        return ctx


class BudgetFormMixin(OwnedBudgetMixin):
    form_class = BudgetForm
    template_name = "budgets/budget_form.html"
    success_url = reverse_lazy("budgets:list")

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs


class BudgetCreateView(BudgetFormMixin, SuccessMessageMixin, CreateView):
    success_message = "Budget saved."

    def get_initial(self):
        initial = super().get_initial()
        today = timezone.localdate()
        initial.setdefault("year", today.year)
        initial.setdefault("month", today.month)
        return initial

    def form_valid(self, form):
        form.instance.user = self.request.user
        return super().form_valid(form)


class BudgetUpdateView(BudgetFormMixin, SuccessMessageMixin, UpdateView):
    success_message = "Budget updated."


class BudgetDeleteView(OwnedBudgetMixin, DeleteView):
    template_name = "budgets/budget_confirm_delete.html"
    success_url = reverse_lazy("budgets:list")

    def form_valid(self, form):
        messages.success(self.request, "Budget deleted.")
        return super().form_valid(form)
