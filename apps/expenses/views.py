import csv
import json

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.http import HttpResponse
from django.shortcuts import render
from django.urls import reverse_lazy
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from .forms import ExpenseFilterForm, ExpenseForm
from .models import Expense
from .utils import group_transactions_by_month, safe_csv_cell, transaction_results_context


def _is_htmx(request):
    return request.headers.get("HX-Request") == "true"


class OwnedExpenseMixin(LoginRequiredMixin):
    """All queries go through here, so users only ever see their own rows."""

    def get_queryset(self):
        return Expense.objects.for_user(self.request.user).select_related("category")


class ExpenseListView(OwnedExpenseMixin, ListView):
    template_name = "expenses/expense_list.html"
    context_object_name = "expenses"
    paginate_by = 15

    def get_template_names(self):
        if _is_htmx(self.request):
            return ["components/transaction_results.html"]
        return [self.template_name]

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
        ctx["records"] = ctx["expenses"]
        ctx["month_groups"] = group_transactions_by_month(ctx["records"])
        ctx["transaction_kind"] = "expense"
        return ctx


class ExpenseFormMixin(OwnedExpenseMixin):
    form_class = ExpenseForm
    template_name = "expenses/expense_form.html"
    success_url = reverse_lazy("expenses:list")

    def get_template_names(self):
        if _is_htmx(self.request) and self.request.GET.get("quick") == "1":
            return ["components/quick_add_form.html"]
        return [self.template_name]

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["quick_add_kind"] = "expense"
        ctx["return_to"] = self.request.GET.get("return_to", "")
        return ctx

    def quick_add_response(self, response):
        if not (_is_htmx(self.request) and self.request.GET.get("quick") == "1"):
            return response
        destination = self.request.GET.get("return_to", "")
        if not url_has_allowed_host_and_scheme(
            destination,
            allowed_hosts={self.request.get_host()},
            require_https=self.request.is_secure(),
        ):
            destination = str(self.success_url)
        return HttpResponse(status=204, headers={"HX-Redirect": destination})

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs


class ExpenseCreateView(ExpenseFormMixin, SuccessMessageMixin, CreateView):
    success_message = "Expense added."

    def form_valid(self, form):
        form.instance.user = self.request.user
        return self.quick_add_response(super().form_valid(form))


class ExpenseUpdateView(ExpenseFormMixin, SuccessMessageMixin, UpdateView):
    success_message = "Expense updated."


class ExpenseDeleteView(OwnedExpenseMixin, DeleteView):
    template_name = "expenses/expense_confirm_delete.html"
    success_url = reverse_lazy("expenses:list")

    def form_valid(self, form):
        response = super().form_valid(form)
        if _is_htmx(self.request):
            results = transaction_results_context(self.request, Expense, ExpenseFilterForm)
            response = render(self.request, "components/transaction_results.html", results)
            response["HX-Trigger"] = json.dumps(
                {"fintrack-toast": {"message": "Expense deleted.", "level": "success"}}
            )
            return response
        messages.success(self.request, "Expense deleted.")
        return response


@login_required
def export_csv(request):
    form = ExpenseFilterForm(request.GET, user=request.user)
    qs = form.filter(Expense.objects.for_user(request.user).select_related("category"))
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="fintrack-expenses.csv"'
    writer = csv.writer(response)
    writer.writerow(["Date", "Description", "Category", "Amount", "Currency", "Method", "Notes"])
    for expense in qs.iterator(chunk_size=500):
        writer.writerow(
            [
                expense.date.isoformat(),
                safe_csv_cell(expense.description),
                safe_csv_cell(expense.category.name) if expense.category else "",
                expense.amount,
                request.user.currency,
                expense.get_payment_method_display(),
                safe_csv_cell(expense.notes),
            ]
        )
    return response
