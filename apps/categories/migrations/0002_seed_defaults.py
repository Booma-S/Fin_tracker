from django.db import migrations

DEFAULTS = [
    ("Food & Dining", "🍔", "#f97316"),
    ("Groceries", "🛒", "#22c55e"),
    ("Transport", "🚗", "#3b82f6"),
    ("Rent & Utilities", "🏠", "#8b5cf6"),
    ("Shopping", "🛍️", "#ec4899"),
    ("Entertainment", "🎬", "#eab308"),
    ("Health", "💊", "#ef4444"),
    ("Education", "📚", "#14b8a6"),
    ("Travel", "✈️", "#06b6d4"),
    ("Other", "💰", "#64748b"),
]


def seed_default_categories(apps, schema_editor):
    Category = apps.get_model("categories", "Category")
    db_alias = schema_editor.connection.alias
    for name, icon, color in DEFAULTS:
        Category.objects.using(db_alias).get_or_create(
            user=None,
            name=name,
            defaults={"icon": icon, "color": color},
        )


def unseed_default_categories(apps, schema_editor):
    Category = apps.get_model("categories", "Category")
    db_alias = schema_editor.connection.alias
    Category.objects.using(db_alias).filter(
        user=None,
        name__in=[name for name, _, _ in DEFAULTS],
    ).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("categories", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_default_categories, unseed_default_categories),
    ]
