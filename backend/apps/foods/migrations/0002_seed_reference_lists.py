"""Fill the survey's reference lists (UC4).

Allergens: the 9 major food allergens recognised in the US (FDA; sesame added in 2023).
Diets: common restrictions. The matching keywords are intentionally left empty: the plan
generator's owner fills them in (Django admin), and the app tells users that allergen
filtering of generic foods is best effort.
"""

from django.db import migrations

ALLERGENS = [
    ("milk", "Milk"),
    ("eggs", "Eggs"),
    ("fish", "Fish"),
    ("crustacean-shellfish", "Crustacean shellfish"),
    ("tree-nuts", "Tree nuts"),
    ("peanuts", "Peanuts"),
    ("wheat", "Wheat"),
    ("soybeans", "Soybeans"),
    ("sesame", "Sesame"),
]

DIETS = [
    ("vegetarian", "Vegetarian"),
    ("vegan", "Vegan"),
    ("pescatarian", "Pescatarian"),
    ("gluten-free", "Gluten-free"),
    ("dairy-free", "Dairy-free"),
    ("halal", "Halal"),
    ("kosher", "Kosher"),
]


def seed(apps, schema_editor):
    Allergen = apps.get_model("foods", "Allergen")
    DietaryRestriction = apps.get_model("foods", "DietaryRestriction")
    for code, name in ALLERGENS:
        Allergen.objects.get_or_create(code=code, defaults={"name": name})
    for code, name in DIETS:
        DietaryRestriction.objects.get_or_create(code=code, defaults={"name": name})


def unseed(apps, schema_editor):
    apps.get_model("foods", "Allergen").objects.filter(code__in=[c for c, _ in ALLERGENS]).delete()
    apps.get_model("foods", "DietaryRestriction").objects.filter(
        code__in=[c for c, _ in DIETS]
    ).delete()


class Migration(migrations.Migration):
    dependencies = [("foods", "0001_initial")]

    operations = [migrations.RunPython(seed, unseed)]
