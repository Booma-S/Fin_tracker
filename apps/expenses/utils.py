from django.core.paginator import Paginator


def group_transactions_by_month(records):
    """Group ordered transactions by month for history-style lists."""
    groups = []
    for record in records:
        month = record.date.strftime("%B, %Y")
        if not groups or groups[-1]["label"] != month:
            groups.append({"label": month, "records": []})
        groups[-1]["records"].append(record)
    return groups


def safe_csv_cell(value):
    """Stop spreadsheet formula injection when users open exported CSVs in Excel."""
    text = str(value)
    formula_prefix = text.lstrip().startswith(("=", "+", "-", "@"))
    control_prefix = text[:1] in ("\t", "\r", "\n")
    return "'" + text if formula_prefix or control_prefix else text


def transaction_results_context(request, model, filter_form_class, page_size=15):
    """Build the same user-scoped, filtered result context for pages and HTMX refreshes."""
    filter_form = filter_form_class(request.GET, user=request.user)
    queryset = filter_form.filter(model.objects.for_user(request.user).select_related("category"))
    paginator = Paginator(queryset, page_size)
    page_obj = paginator.get_page(request.GET.get("page", 1))

    # Deleting the only row on the last page should leave the user on the previous page.
    if not page_obj.object_list and page_obj.number > 1:
        page_obj = paginator.page(page_obj.number - 1)

    params = request.GET.copy()
    params.pop("page", None)
    return {
        "filter_form": filter_form,
        "records": page_obj.object_list,
        "month_groups": group_transactions_by_month(page_obj.object_list),
        "total": queryset.total(),
        "paginator": paginator,
        "page_obj": page_obj,
        "is_paginated": paginator.num_pages > 1,
        "querystring": params.urlencode(),
        "transaction_kind": model._meta.model_name,
    }
