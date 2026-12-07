"""The profile counts dishes of 5 portions (1 or 2 a week) instead of meals (1 to 14)."""
import django.core.validators
from django.db import migrations, models


def meals_to_dishes(apps, schema_editor):
    StudentProfile = apps.get_model("accounts", "StudentProfile")
    for profile in StudentProfile.objects.all():
        # 1 to 7 meals -> 1 dish (5 meals); 8 meals or more -> 2 dishes (10 meals).
        profile.dishes_per_week = 1 if profile.dishes_per_week <= 7 else 2
        profile.save(update_fields=["dishes_per_week"])


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0002_initial"),
    ]

    operations = [
        migrations.RenameField(
            model_name="studentprofile",
            old_name="meals_per_week",
            new_name="dishes_per_week",
        ),
        migrations.RunPython(meals_to_dishes, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="studentprofile",
            name="dishes_per_week",
            field=models.PositiveSmallIntegerField(
                default=2,
                help_text="1 ou 2 plats de 5 portions, soit 5 ou 10 repas.",
                validators=[
                    django.core.validators.MinValueValidator(1),
                    django.core.validators.MaxValueValidator(2),
                ],
                verbose_name="plats Cabas par semaine",
            ),
        ),
    ]
