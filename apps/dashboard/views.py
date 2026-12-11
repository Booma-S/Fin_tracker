import calendar
from datetime import date
from decimal import Decimal

from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Count, Q, Sum
from django.db.models.functions import Coalesce, TruncMonth
from django.utils import timezone
from django.views.generic import TemplateView

from apps.budgets.models import Budget, build_budget_progress
from apps.expenses.models import Expense
from apps.income.models import Income

PAYMENT_METHOD_COLORS = {
    Expense.PaymentMethod.UPI: "#6366f1",
    Expense.PaymentMethod.CARD: "#0ea5e9",
    Expense.PaymentMethod.CASH: "#10b981",
    Expense.PaymentMethod.NET_BANKING: "#f59e0b",
    Expense.PaymentMethod.OTHER: "#64748b",
}


def month_start(d: date, back: int = 0) -> date:
    """Return the first day of the month, `back` months before `d`."""
    year, month = d.year, d.month - back
    while month <= 0:
        month += 12
        year -= 1
    return date(year, month, 1)


def _build_category_insights(this_month_rows, last_month_rows):
    """Compute top month-over-month category changes sorted by absolute delta."""
    current_map = {}
    for row in this_month_rows:
        key = row["category_id"]
        current_map[key] = {
            "name": row["category__name"] or "Uncategorized",
            "color": row.get("category__color") or "#94a3b8",
            "amount": row["total"] or Decimal("0.00"),
        }

    previous_map = {}
    for row in last_month_rows:
        key = row["category_id"]
        previous_map[key] = {
            "name": row["category__name"] or "Uncategorized",
            "color": row.get("category__color") or "#94a3b8",
            "amount": row["total"] or Decimal("0.00"),
        }

    insights = []
    for key in set(current_map) | set(previous_map):
        curr_entry = current_map.get(key)
        prev_entry = previous_map.get(key)
        curr_amt = curr_entry["amount"] if curr_entry else Decimal("0.00")
        prev_amt = prev_entry["amount"] if prev_entry else Decimal("0.00")
        delta = curr_amt - prev_amt
        if delta == 0:
            continue
        meta = curr_entry or prev_entry
        pct_change = round(float(delta / prev_amt * 100), 1) if prev_amt > 0 else None
        insights.append(
            {
                "name": meta["name"],
                "color": meta["color"],
                "current": curr_amt,
                "previous": prev_amt,
                "delta": delta,
                "abs_delta": abs(delta),
                "pct_change": pct_change,
                "direction": "up" if delta > 0 else "down",
            }
        )

    insights.sort(key=lambda item: item["abs_delta"], reverse=True)
    return insights[:4]


def _build_payment_breakdown(method_rows, month_total: Decimal):
    """Enrich payment-method GROUP BY rows with display labels, share %, and colors."""
    labels_map = dict(Expense.PaymentMethod.choices)
    breakdown = []
    for row in method_rows:
        code = row["payment_method"]
        total = row["total"] or Decimal("0.00")
        percent = round(float(total / month_total * 100), 1) if month_total > 0 else 0.0
        breakdown.append(
            {
                "code": code,
                "label": labels_map.get(code, code.title()),
                "total": total,
                "count": row["count"],
                "percent": percent,
                "color": PAYMENT_METHOD_COLORS.get(code, "#64748b"),
            }
        )
    return breakdown


class DashboardView(LoginRequiredMixin, TemplateView):
    template_name = "dashboard/home.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        today = timezone.localdate()
        this_month = month_start(today)
        last_month = month_start(today, 1)
        six_months_start = month_start(today, 5)

        expense_qs = Expense.objects.for_user(self.request.user)
        income_qs = Income.objects.for_user(self.request.user)
        month_qs = expense_qs.filter(date__gte=this_month, date__lte=today)
        last_month_qs = expense_qs.filter(date__gte=last_month, date__lt=this_month)

        totals = expense_qs.filter(date__gte=last_month, date__lte=today).aggregate(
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

        income_totals = income_qs.filter(date__gte=last_month, date__lte=today).aggregate(
            month_income=Coalesce(
                Sum("amount", filter=Q(date__gte=this_month)),
                Decimal("0.00"),
            ),
            last_income=Coalesce(
                Sum("amount", filter=Q(date__lt=this_month)),
                Decimal("0.00"),
            ),
        )
        month_income = income_totals["month_income"]
        last_income = income_totals["last_income"]
        net_balance = month_income - month_total
        savings_rate = (
            round(float(net_balance / month_income * 100), 1) if month_income > 0 else None
        )

        change = None
        if last_total > 0:
            change = round(float((month_total - last_total) / last_total * 100), 1)

        by_category = list(
            month_qs.values("category_id", "category__name", "category__color")
            .annotate(total=Sum("amount"))
            .order_by("-total")
        )
        last_by_category = list(
            last_month_qs.values("category_id", "category__name", "category__color").annotate(
                total=Sum("amount")
            )
        )

        # Build budgets from already-fetched category totals (zero extra expense queries)
        spent_by_category = {
            row["category_id"]: row["total"]
            for row in by_category
            if row["category_id"] is not None
        }
        month_budgets = list(
            Budget.objects.for_user(self.request.user)
            .for_period(today.year, today.month)
            .select_related("category")
        )
        budget_items = build_budget_progress(
            month_budgets,
            spent_total=month_total,
            spent_by_category=spent_by_category,
        )
        budget_alerts = [item for item in budget_items if item.needs_alert]
        dashboard_budget_items = [item for item in budget_items if item.budget.category_id is None]
        dashboard_budget_alerts = [
            item for item in budget_alerts if item.budget.category_id is None
        ]

        # Month-over-month insights
        days_in_this_month = calendar.monthrange(today.year, today.month)[1]
        days_in_last_month = calendar.monthrange(last_month.year, last_month.month)[1]
        avg_daily_spend = (month_total / Decimal(today.day)).quantize(Decimal("0.01"))
        last_avg_daily = (last_total / Decimal(days_in_last_month)).quantize(Decimal("0.01"))
        projected_month_spend = (avg_daily_spend * Decimal(days_in_this_month)).quantize(
            Decimal("0.01")
        )
        category_insights = _build_category_insights(by_category, last_by_category)

        # Payment method breakdown
        method_rows = list(
            month_qs.values("payment_method")
            .annotate(total=Sum("amount"), count=Count("id"))
            .order_by("-total")
        )
        payment_breakdown = _build_payment_breakdown(method_rows, month_total)

        monthly_rows = (
            expense_qs.filter(date__gte=six_months_start, date__lte=today)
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

        recent = list(expense_qs.select_related("category")[:4])

        ctx.update(
            month_total=month_total,
            last_total=last_total,
            today_total=today_total,
            month_income=month_income,
            last_income=last_income,
            net_balance=net_balance,
            savings_rate=savings_rate,
            change=change,
            top_category=top_category,
            avg_daily_spend=avg_daily_spend,
            last_avg_daily=last_avg_daily,
            projected_month_spend=projected_month_spend,
            category_insights=category_insights,
            payment_breakdown=payment_breakdown,
            budget_items=budget_items,
            budget_alerts=budget_alerts,
            dashboard_budget_items=dashboard_budget_items,
            dashboard_budget_alerts=dashboard_budget_alerts,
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
                "payment_method": {
                    "labels": [item["label"] for item in payment_breakdown],
                    "values": [float(item["total"]) for item in payment_breakdown],
                    "colors": [item["color"] for item in payment_breakdown],
                },
            },
        )
        return ctx
