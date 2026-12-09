import csv

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.http import HttpResponse
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from apps.expenses.utils import safe_csv_cell

from .forms import IncomeFilterForm, IncomeForm
from .models import Income


class OwnedIncomeMixin(LoginRequiredMixin):
    """Scope all income queries strictly to the logged-in user."""

    def get_queryset(self):
        return Income.objects.for_user(self.request.user).select_related("category")


class IncomeListView(OwnedIncomeMixin, ListView):
    template_name = "income/income_list.html"
    context_object_name = "incomes"
    paginate_by = 15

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
        return ctx


class IncomeFormMixin(OwnedIncomeMixin):
    form_class = IncomeForm
    template_name = "income/income_form.html"
    success_url = reverse_lazy("income:list")

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs


class IncomeCreateView(IncomeFormMixin, SuccessMessageMixin, CreateView):
    success_message = "Income added."

    def form_valid(self, form):
        form.instance.user = self.request.user
        return super().form_valid(form)


class IncomeUpdateView(IncomeFormMixin, SuccessMessageMixin, UpdateView):
    success_message = "Income updated."


class IncomeDeleteView(OwnedIncomeMixin, DeleteView):
    template_name = "income/income_confirm_delete.html"
    success_url = reverse_lazy("income:list")

    def form_valid(self, form):
        messages.success(self.request, "Income deleted.")
        return super().form_valid(form)


@login_required
def export_csv(request):
    form = IncomeFilterForm(request.GET, user=request.user)
    qs = form.filter(Income.objects.for_user(request.user).select_related("category"))
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="fintrack-income.csv"'
    writer = csv.writer(response)
    writer.writerow(["Date", "Description", "Category", "Amount", "Method", "Notes"])
    for entry in qs.iterator(chunk_size=500):
        writer.writerow(
            [
                entry.date.isoformat(),
                safe_csv_cell(entry.description),
                safe_csv_cell(entry.category.name) if entry.category else "",
                entry.amount,
                entry.get_payment_method_display(),
                safe_csv_cell(entry.notes),
            ]
        )
    return response
