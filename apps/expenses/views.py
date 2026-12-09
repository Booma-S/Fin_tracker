import csv

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.http import HttpResponse
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from .forms import ExpenseFilterForm, ExpenseForm
from .models import Expense


class OwnedExpenseMixin(LoginRequiredMixin):
    """All queries go through here, so users only ever see their own rows."""

    def get_queryset(self):
        return Expense.objects.for_user(self.request.user).select_related("category")


class ExpenseListView(OwnedExpenseMixin, ListView):
    template_name = "expenses/expense_list.html"
    context_object_name = "expenses"
    paginate_by = 15

    def get_queryset(self):
        self.filter_form = ExpenseFilterForm(self.request.GET, user=self.request.user)
        self.filtered_queryset = self.filter_form.filter(super().get_queryset())
        return self.filtered_queryset

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        params = self.request.GET.copy()
        params.pop("page", None)
        ctx["filter_form"] = self.filter_form
        ctx["querystring"] = params.urlencode()
        ctx["total"] = self.filtered_queryset.total()
        return ctx


class ExpenseFormMixin(OwnedExpenseMixin):
    form_class = ExpenseForm
    template_name = "expenses/expense_form.html"
    success_url = reverse_lazy("expenses:list")

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs


class ExpenseCreateView(ExpenseFormMixin, SuccessMessageMixin, CreateView):
    success_message = "Expense added."

    def form_valid(self, form):
        form.instance.user = self.request.user
        return super().form_valid(form)


class ExpenseUpdateView(ExpenseFormMixin, SuccessMessageMixin, UpdateView):
    success_message = "Expense updated."


class ExpenseDeleteView(OwnedExpenseMixin, DeleteView):
    template_name = "expenses/expense_confirm_delete.html"
    success_url = reverse_lazy("expenses:list")

    def form_valid(self, form):
        messages.success(self.request, "Expense deleted.")
        return super().form_valid(form)


def _safe_cell(value):
    """Stop spreadsheet formula injection when users open the CSV in Excel."""
    text = str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


@login_required
def export_csv(request):
    form = ExpenseFilterForm(request.GET, user=request.user)
    qs = form.filter(Expense.objects.for_user(request.user).select_related("category"))
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="fintrack-expenses.csv"'
    writer = csv.writer(response)
    writer.writerow(["Date", "Description", "Category", "Amount", "Method", "Notes"])
    for expense in qs.iterator(chunk_size=500):
        writer.writerow(
            [
                expense.date.isoformat(),
                _safe_cell(expense.description),
                _safe_cell(expense.category.name) if expense.category else "",
                expense.amount,
                expense.get_payment_method_display(),
                _safe_cell(expense.notes),
            ]
        )
    return response
