from django import forms
from django.db.models import Q
from django.utils import timezone

from apps.categories.models import Category

from .models import Expense


class ExpenseForm(forms.ModelForm):
    class Meta:
        model = Expense
        fields = ["amount", "description", "category", "date", "payment_method", "notes"]
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "notes": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        # Users can only pick system or custom expense categories.
        self.fields["category"].queryset = Category.objects.available_to(user).expenses()
        self.fields["category"].empty_label = "Uncategorized"

    def clean_date(self):
        value = self.cleaned_data["date"]
        if value > timezone.localdate():
            raise forms.ValidationError("Date cannot be in the future.")
        return value


class ExpenseFilterForm(forms.Form):
    q = forms.CharField(required=False, label="Search")
    category = forms.ModelChoiceField(queryset=Category.objects.none(), required=False)
    payment_method = forms.ChoiceField(
        choices=[("", "All methods"), *Expense.PaymentMethod.choices],
        required=False,
    )
    date_from = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )
    date_to = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = Category.objects.available_to(user).expenses()
        self.fields["category"].empty_label = "All categories"

    def filter(self, qs):
        if not self.is_valid():
            return qs
        cd = self.cleaned_data
        if cd["q"]:
            query = cd["q"].strip()
            if query:
                qs = qs.filter(Q(description__icontains=query) | Q(notes__icontains=query))
        if cd["category"]:
            qs = qs.filter(category=cd["category"])
        if cd["payment_method"]:
            qs = qs.filter(payment_method=cd["payment_method"])
        if cd["date_from"]:
            qs = qs.filter(date__gte=cd["date_from"])
        if cd["date_to"]:
            qs = qs.filter(date__lte=cd["date_to"])
        return qs
