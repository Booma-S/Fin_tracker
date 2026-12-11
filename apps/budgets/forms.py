import calendar

from django import forms

from apps.categories.models import Category

from .models import Budget

MONTH_CHOICES = [(m, calendar.month_name[m]) for m in range(1, 13)]


class BudgetCategoryChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return obj.name


class BudgetForm(forms.ModelForm):
    month = forms.TypedChoiceField(choices=MONTH_CHOICES, coerce=int)
    category = BudgetCategoryChoiceField(queryset=Category.objects.none(), required=False)

    class Meta:
        model = Budget
        fields = ["category", "amount", "month", "year", "alert_threshold"]
        widgets = {
            "amount": forms.NumberInput(attrs={"step": "0.01", "min": "0.01"}),
            "year": forms.NumberInput(attrs={"min": "2000", "max": "2100"}),
            "alert_threshold": forms.NumberInput(attrs={"min": "1", "max": "100"}),
        }
        help_texts = {
            "category": "Leave as overall budget to cap your total monthly spending.",
            "alert_threshold": "Show a warning alert once spending reaches this % of your budget.",
        }

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        self.fields["category"].help_text = (
            "Leave as overall budget to cap your total monthly spending."
        )
        self.fields["category"].queryset = Category.objects.available_to(user).expenses()
        self.fields["category"].empty_label = "Overall monthly budget (all categories)"

    def clean(self):
        cleaned = super().clean()
        category = cleaned.get("category")
        year = cleaned.get("year")
        month = cleaned.get("month")
        if year and month:
            qs = Budget.objects.for_user(self.user).for_period(year, month)
            if category is None:
                qs = qs.filter(category__isnull=True)
            else:
                qs = qs.filter(category=category)
            if self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                target = category.name if category else "Overall monthly budget"
                raise forms.ValidationError(
                    f"A budget for {target} in {calendar.month_name[month]} {year} already exists."
                )
        return cleaned
