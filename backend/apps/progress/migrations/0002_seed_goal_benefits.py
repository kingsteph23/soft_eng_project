"""UC10: why each goal matters. One is shown at random on the goals page.

Each text summarises guidance from a public health source (linked in source_url), in our own
words. Administrators can add or edit them in the Django admin panel.
"""

from django.db import migrations

CDC_WEIGHT = "https://www.cdc.gov/healthy-weight-growth/losing-weight/index.html"
ISSN_PROTEIN = "https://www.ncbi.nlm.nih.gov/pmc/articles/PMC5477153/"
DIETARY_GUIDELINES = "https://www.dietaryguidelines.gov/"
# Dietary Guidelines: nutritional needs should be met primarily from foods and beverages.
ODS = DIETARY_GUIDELINES

BENEFITS = [
    (
        "weight_change",
        "People who lose weight gradually, about 1 to 2 pounds (0.5 to 0.9 kg) a week, are more "
        "likely to keep it off than people who lose it quickly.",
        CDC_WEIGHT,
    ),
    (
        "weight_change",
        "If you are not at a healthy weight, even a modest loss, such as 5% of your body weight, "
        "can help improve blood pressure, cholesterol and blood sugar levels.",
        CDC_WEIGHT,
    ),
    (
        "muscle_change",
        "For people who exercise, eating about 1.4 to 2.0 g of protein per kg of body weight each "
        "day is enough to build and keep muscle, according to the International Society of "
        "Sports Nutrition.",
        ISSN_PROTEIN,
    ),
    (
        "daily_protein",
        "Spreading protein across your meals during the day, rather than eating it all at once, "
        "helps your body use it to build and repair muscle.",
        ISSN_PROTEIN,
    ),
    (
        "daily_vitamins",
        "Vitamins and minerals are best obtained from a varied diet of foods; supplements can "
        "help with specific needs but do not replace healthy eating.",
        ODS,
    ),
    (
        "new_foods",
        "Eating a variety of foods from every food group helps you get the full range of "
        "nutrients your body needs.",
        DIETARY_GUIDELINES,
    ),
    (
        "taste",
        "The Dietary Guidelines for Americans encourage choosing healthy foods you enjoy, that "
        "fit your culture and your budget: a plan you like is a plan you can keep.",
        DIETARY_GUIDELINES,
    ),
    (
        "daily_calories",
        "Keeping track of what you eat and drink, even for a few days, helps you see your habits "
        "and choose small changes to make.",
        CDC_WEIGHT,
    ),
]


def seed(apps, schema_editor):
    GoalBenefit = apps.get_model("progress", "GoalBenefit")
    for goal_type, text, url in BENEFITS:
        GoalBenefit.objects.get_or_create(goal_type=goal_type, text=text, defaults={"source_url": url})


def unseed(apps, schema_editor):
    GoalBenefit = apps.get_model("progress", "GoalBenefit")
    GoalBenefit.objects.filter(text__in=[text for _, text, _ in BENEFITS]).delete()


class Migration(migrations.Migration):
    dependencies = [("progress", "0001_initial")]
    operations = [migrations.RunPython(seed, unseed)]
