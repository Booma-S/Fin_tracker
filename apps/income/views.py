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

from apps.expenses.utils import safe_csv_cell, transaction_results_context

from .forms import IncomeFilterForm, IncomeForm
from .models import Income


def _is_htmx(request):
    return request.headers.get("HX-Request") == "true"


class OwnedIncomeMixin(LoginRequiredMixin):
    """Scope all income queries strictly to the logged-in user."""

    def get_queryset(self):
        return Income.objects.for_user(self.request.user).select_related("category")


class IncomeListView(OwnedIncomeMixin, ListView):
    template_name = "income/income_list.html"
    context_object_name = "incomes"
    paginate_by = 15

    def get_template_names(self):
        if _is_htmx(self.request):
            return ["components/transaction_results.html"]
        return [self.template_name]

    def get_queryset(self):
        self.filter_form = IncomeFilterForm(self.request.GET, user=self.request.user)
        self.filtered_queryset = self.filter_form.filter(super().get_queryset())
        return self.filtered_queryset

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        params = self.request.GET.copy()
        params.pop("page", None)
        ctx["filter_form"] = self.filter_form
        ctx["querystring"] = params.urlencode()
        ctx["total"] = self.filtered_queryset.total()
        ctx["records"] = ctx["incomes"]
        ctx["transaction_kind"] = "income"
        return ctx


class IncomeFormMixin(OwnedIncomeMixin):
    form_class = IncomeForm
    template_name = "income/income_form.html"
    success_url = reverse_lazy("income:list")

    def get_template_names(self):
        if _is_htmx(self.request) and self.request.GET.get("quick") == "1":
            return ["components/quick_add_form.html"]
        return [self.template_name]

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["quick_add_kind"] = "income"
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


class IncomeCreateView(IncomeFormMixin, SuccessMessageMixin, CreateView):
    success_message = "Income added."

    def form_valid(self, form):
        form.instance.user = self.request.user
        return self.quick_add_response(super().form_valid(form))


class IncomeUpdateView(IncomeFormMixin, SuccessMessageMixin, UpdateView):
    success_message = "Income updated."


class IncomeDeleteView(OwnedIncomeMixin, DeleteView):
    template_name = "income/income_confirm_delete.html"
    success_url = reverse_lazy("income:list")

    def form_valid(self, form):
        response = super().form_valid(form)
        if _is_htmx(self.request):
            results = transaction_results_context(self.request, Income, IncomeFilterForm)
            response = render(self.request, "components/transaction_results.html", results)
            response["HX-Trigger"] = json.dumps(
                {"fintrack-toast": {"message": "Income entry deleted.", "level": "success"}}
            )
            return response
        messages.success(self.request, "Income deleted.")
        return response


@login_required
def export_csv(request):
    form = IncomeFilterForm(request.GET, user=request.user)
    qs = form.filter(Income.objects.for_user(request.user).select_related("category"))
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="fintrack-income.csv"'
    writer = csv.writer(response)
    writer.writerow(["Date", "Description", "Category", "Amount", "Currency", "Method", "Notes"])
    for entry in qs.iterator(chunk_size=500):
        writer.writerow(
            [
                entry.date.isoformat(),
                safe_csv_cell(entry.description),
                safe_csv_cell(entry.category.name) if entry.category else "",
                entry.amount,
                request.user.currency,
                entry.get_payment_method_display(),
                safe_csv_cell(entry.notes),
            ]
        )
    return response
