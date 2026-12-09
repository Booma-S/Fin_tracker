from datetime import date
from decimal import Decimal

from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Q, Sum
from django.db.models.functions import Coalesce, TruncMonth
from django.utils import timezone
from django.views.generic import TemplateView

from apps.expenses.models import Expense


def month_start(d: date, back: int = 0) -> date:
    """Return the first day of the month, `back` months before `d`."""
    year, month = d.year, d.month - back
    while month <= 0:
        month += 12
        year -= 1
    return date(year, month, 1)


class DashboardView(LoginRequiredMixin, TemplateView):
    template_name = "dashboard/home.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        today = timezone.localdate()
        this_month = month_start(today)
        last_month = month_start(today, 1)
        six_months_start = month_start(today, 5)

        qs = Expense.objects.for_user(self.request.user)
        month_qs = qs.filter(date__gte=this_month, date__lte=today)

        totals = qs.filter(date__gte=last_month, date__lte=today).aggregate(
            month_total=Coalesce(
                Sum("amount", filter=Q(date__gte=this_month)),
                Decimal("0.00"),
            ),
            last_total=Coalesce(
                Sum("amount", filter=Q(date__lt=this_month)),
                Decimal("0.00"),
            ),
            today_total=Coalesce(
                Sum("amount", filter=Q(date=today)),
                Decimal("0.00"),
            ),
        )
        month_total = totals["month_total"]
        last_total = totals["last_total"]
        today_total = totals["today_total"]

        change = None
        if last_total > 0:
            change = round(float((month_total - last_total) / last_total * 100), 1)

        by_category = list(
            month_qs.values("category__name", "category__color")
            .annotate(total=Sum("amount"))
            .order_by("-total")
        )

        monthly_rows = (
            qs.filter(date__gte=six_months_start, date__lte=today)
            .annotate(m=TruncMonth("date"))
            .values("m")
            .annotate(total=Sum("amount"))
            .order_by("m")
        )
        monthly = {
            (row["m"].date() if hasattr(row["m"], "date") else row["m"]): row["total"]
            for row in monthly_rows
        }
        starts = [month_start(today, i) for i in range(5, -1, -1)]

        daily = list(month_qs.values("date").annotate(total=Sum("amount")).order_by("date"))

        top_category = None
        if by_category:
            top_category = by_category[0]["category__name"] or "Uncategorized"

        recent = list(qs.select_related("category")[:8])

        ctx.update(
            month_total=month_total,
            last_total=last_total,
            today_total=today_total,
            change=change,
            top_category=top_category,
            recent=recent,
            chart_data={
                "category": {
                    "labels": [r["category__name"] or "Uncategorized" for r in by_category],
                    "values": [float(r["total"]) for r in by_category],
                    "colors": [r["category__color"] or "#94a3b8" for r in by_category],
                },
                "monthly": {
                    "labels": [s.strftime("%b %Y") for s in starts],
                    "values": [float(monthly.get(s, 0)) for s in starts],
                },
                "daily": {
                    "labels": [r["date"].strftime("%d %b") for r in daily],
                    "values": [float(r["total"]) for r in daily],
                },
            },
        )
        return ctx
