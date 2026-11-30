from django.db import migrations, models

import apps.accounts.models


def normalize_and_validate_emails(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    manager = User.objects.using(schema_editor.connection.alias)
    users = list(manager.order_by("pk").values_list("pk", "email"))
    normalized = {}

    for user_id, existing_email in users:
        email = (existing_email or "").strip().lower()
        if not email:
            raise RuntimeError(
                "Cannot make account email addresses unique: an existing account has no email. "
                "Assign a unique email to every account, then rerun migrations."
            )
        if email in normalized:
            raise RuntimeError(
                "Cannot make account email addresses unique: multiple accounts share "
                f"{email!r} (ignoring letter case). Resolve the duplicate, then rerun migrations."
            )
        normalized[email] = user_id

    for user_id, existing_email in users:
        email = (existing_email or "").strip().lower()
        if email != existing_email:
            manager.filter(pk=user_id).update(email=email)


class Migration(migrations.Migration):
    dependencies = [("accounts", "0001_initial")]

    operations = [
        migrations.RunPython(normalize_and_validate_emails, migrations.RunPython.noop),
        migrations.RemoveField(model_name="user", name="username"),
        migrations.AlterField(
            model_name="user",
            name="email",
            field=models.EmailField(max_length=254, unique=True, verbose_name="email address"),
        ),
        migrations.AddField(
            model_name="user",
            name="currency",
            field=models.CharField(
                choices=[
                    ("INR", "Indian Rupee (INR)"),
                    ("USD", "US Dollar (USD)"),
                    ("EUR", "Euro (EUR)"),
                    ("GBP", "British Pound (GBP)"),
                    ("CAD", "Canadian Dollar (CAD)"),
                    ("AUD", "Australian Dollar (AUD)"),
                    ("JPY", "Japanese Yen (JPY)"),
                ],
                default="INR",
                max_length=3,
            ),
        ),
        migrations.AlterModelManagers(
            name="user",
            managers=[("objects", apps.accounts.models.UserManager())],
        ),
    ]
