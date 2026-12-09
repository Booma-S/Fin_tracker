import re

from django import forms

from .models import Category

HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ["name", "kind", "icon", "color"]
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "e.g. Subscriptions"}),
            "icon": forms.TextInput(attrs={"placeholder": "💰"}),
            "color": forms.TextInput(attrs={"type": "color", "class": "h-10 cursor-pointer p-1"}),
        }

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user

    def clean_name(self):
        return self.cleaned_data["name"].strip()

    def clean_icon(self):
        icon = self.cleaned_data["icon"].strip()
        return icon or "💰"

    def clean_color(self):
        color = self.cleaned_data["color"].strip()
        if not HEX_COLOR_RE.match(color):
            raise forms.ValidationError("Enter a valid hex color like #6366f1.")
        return color.lower()

    def clean(self):
        cleaned = super().clean()
        name = cleaned.get("name")
        kind = cleaned.get("kind")
        if name and kind:
            qs = Category.objects.available_to(self.user).filter(kind=kind, name__iexact=name)
            if self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                self.add_error(
                    "name",
                    f"A {kind} category named '{name}' already exists.",
                )
        return cleaned
