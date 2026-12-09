import django.db.models.functions.text
from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("user_app", "0002_profile_validation"),
    ]

    operations = [
        migrations.AlterModelOptions(
            name="skill",
            options={
                "ordering": [django.db.models.functions.text.Lower("name"), "name"],
                "verbose_name": "навык",
                "verbose_name_plural": "навыки",
            },
        ),
    ]
