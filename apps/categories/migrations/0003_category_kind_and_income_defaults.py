from django.db import migrations, models

INCOME_DEFAULTS = [
    ("Salary", "💼", "#10b981"),
    ("Freelance", "💻", "#06b6d4"),
    ("Investments", "📈", "#6366f1"),
    ("Refunds & Cashback", "↩️", "#8b5cf6"),
    ("Other Income", "💵", "#64748b"),
]


def seed_income_categories(apps, schema_editor):
    Category = apps.get_model("categories", "Category")
    db_alias = schema_editor.connection.alias
    for name, icon, color in INCOME_DEFAULTS:
        Category.objects.using(db_alias).get_or_create(
            user=None,
            name=name,
            kind="income",
            defaults={"icon": icon, "color": color},
        )


def unseed_income_categories(apps, schema_editor):
    Category = apps.get_model("categories", "Category")
    db_alias = schema_editor.connection.alias
    Category.objects.using(db_alias).filter(
        user=None,
        kind="income",
        name__in=[name for name, _, _ in INCOME_DEFAULTS],
    ).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("categories", "0002_seed_defaults"),
    ]

    operations = [
        migrations.RemoveConstraint(
            model_name="category",
            name="uniq_category_per_user",
        ),
        migrations.RemoveConstraint(
            model_name="category",
            name="uniq_system_category_name",
        ),
        migrations.AddField(
            model_name="category",
            name="kind",
            field=models.CharField(
                choices=[("expense", "Expense"), ("income", "Income")],
                default="expense",
                max_length=10,
            ),
        ),
        migrations.AddConstraint(
            model_name="category",
            constraint=models.UniqueConstraint(
                fields=("user", "name", "kind"),
                name="uniq_category_per_user",
            ),
        ),
        migrations.AddConstraint(
            model_name="category",
            constraint=models.UniqueConstraint(
                condition=models.Q(("user__isnull", True)),
                fields=("name", "kind"),
                name="uniq_system_category_name",
            ),
        ),
        migrations.RunPython(seed_income_categories, unseed_income_categories),
    ]
