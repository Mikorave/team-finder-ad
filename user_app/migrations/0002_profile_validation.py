import re

from django.db import migrations, models

import user_app.validators


def normalize_existing_phones(apps, schema_editor):
    User = apps.get_model("user_app", "User")
    users = User.objects.using(schema_editor.connection.alias)
    phones = {}
    updates = []
    for user in users.exclude(phone="").iterator():
        phone = user.phone.strip()
        if not re.fullmatch(r"(?:8|\+7)[0-9]{10}", phone):
            raise ValueError(f"Исправьте телефон пользователя {user.pk} перед миграцией.")
        phone = "+7" + phone[-10:]
        if phone in phones:
            raise ValueError(
                f"Телефоны пользователей {phones[phone]} и {user.pk} совпадают. "
                "Исправьте их перед миграцией."
            )
        phones[phone] = user.pk
        updates.append((user.pk, phone))
    for pk, phone in updates:
        users.filter(pk=pk).update(phone=phone)


class Migration(migrations.Migration):
    dependencies = [
        ("auth", "0012_alter_user_first_name_max_length"),
        ("project_app", "0002_initial"),
        ("user_app", "0001_initial"),
    ]

    operations = [
        migrations.AlterField(
            model_name="user",
            name="github_url",
            field=models.URLField(
                blank=True,
                validators=[user_app.validators.validate_github_url],
                verbose_name="GitHub",
            ),
        ),
        migrations.AlterField(
            model_name="user",
            name="phone",
            field=models.CharField(
                blank=True,
                max_length=12,
                validators=[user_app.validators.validate_phone],
                verbose_name="Телефон",
            ),
        ),
        migrations.RunPython(normalize_existing_phones, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name="user",
            constraint=models.UniqueConstraint(
                condition=models.Q(("phone", ""), _negated=True),
                fields=("phone",),
                name="unique_user_phone",
            ),
        ),
    ]
