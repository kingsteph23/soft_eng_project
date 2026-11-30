"""Daily vitamin and mineral targets for adults (the "daily vitamins" goal, UC10/UC13).

Copied from the "Recommended Dietary Allowances" (or "Adequate Intakes") table of each NIH
Office of Dietary Supplements health-professional fact sheet (checked 2026-11-30; URL in
source_url). The app serves adults 18+, and NIH groups 18-year-olds with 14-18, so age 18 has
its own row. Pregnancy and lactation values are stored as NIH gives them.

Units match USDA's values for the same nutrient (vitamin A as RAE, folate as DFE, mcg = µg).
Saturated fat and cholesterol are also tracked from USDA but have no RDA, so no target.
Upper limits (ULs) are not entered yet (upper_limit stays empty).
"""

from decimal import Decimal

from django.db import migrations

ODS = "https://ods.od.nih.gov/factsheets/{}-HealthProfessional/"

# usda_id: (name, unit, kind, fact sheet, rows)
# row: (age_min, age_max or None, male, female, pregnancy or None, lactation or None)
TARGETS = {
    1106: ("Vitamin A, RAE", "µg", "rda", "VitaminA", [
        (18, 18, 900, 700, 750, 1200),
        (19, 50, 900, 700, 770, 1300),
        (51, None, 900, 700, None, None),
    ]),
    1162: ("Vitamin C", "mg", "rda", "VitaminC", [
        (18, 18, 75, 65, 80, 115),
        (19, None, 90, 75, 85, 120),
    ]),
    1114: ("Vitamin D", "µg", "rda", "VitaminD", [
        (18, 18, 15, 15, 15, 15),
        (19, 50, 15, 15, 15, 15),
        (51, 70, 15, 15, None, None),
        (71, None, 20, 20, None, None),
    ]),
    1109: ("Vitamin E, alpha-tocopherol", "mg", "rda", "VitaminE", [
        (18, 18, 15, 15, 15, 19),
        (19, None, 15, 15, 15, 19),
    ]),
    1185: ("Vitamin K", "µg", "ai", "VitaminK", [
        (18, 18, 75, 75, 75, 75),
        (19, None, 120, 90, 90, 90),
    ]),
    1165: ("Thiamin", "mg", "rda", "Thiamin", [
        (18, 18, "1.2", "1.0", "1.4", "1.4"),
        (19, 50, "1.2", "1.1", "1.4", "1.4"),
        (51, None, "1.2", "1.1", None, None),
    ]),
    1166: ("Riboflavin", "mg", "rda", "Riboflavin", [
        (18, 18, "1.3", "1.0", "1.4", "1.6"),
        (19, 50, "1.3", "1.1", "1.4", "1.6"),
        (51, None, "1.3", "1.1", None, None),
    ]),
    1167: ("Niacin", "mg", "rda", "Niacin", [
        (18, 18, 16, 14, 18, 17),
        (19, None, 16, 14, 18, 17),
    ]),
    1175: ("Vitamin B6", "mg", "rda", "VitaminB6", [
        (18, 18, "1.3", "1.2", "1.9", "2.0"),
        (19, 50, "1.3", "1.3", "1.9", "2.0"),
        (51, None, "1.7", "1.5", None, None),
    ]),
    1190: ("Folate, DFE", "µg", "rda", "Folate", [
        (18, 18, 400, 400, 600, 500),
        (19, None, 400, 400, 600, 500),
    ]),
    1178: ("Vitamin B12", "µg", "rda", "VitaminB12", [
        (18, 18, "2.4", "2.4", "2.6", "2.8"),
        (19, None, "2.4", "2.4", "2.6", "2.8"),
    ]),
    1087: ("Calcium", "mg", "rda", "Calcium", [
        (18, 18, 1300, 1300, 1300, 1300),
        (19, 50, 1000, 1000, 1000, 1000),
        (51, 70, 1000, 1200, None, None),
        (71, None, 1200, 1200, None, None),
    ]),
    1089: ("Iron", "mg", "rda", "Iron", [
        (18, 18, 11, 15, 27, 10),
        (19, 50, 8, 18, 27, 9),
        (51, None, 8, 8, None, None),
    ]),
    1090: ("Magnesium", "mg", "rda", "Magnesium", [
        (18, 18, 410, 360, 400, 360),
        (19, 30, 400, 310, 350, 310),
        (31, 50, 420, 320, 360, 320),
        (51, None, 420, 320, None, None),
    ]),
    1092: ("Potassium", "mg", "ai", "Potassium", [
        (18, 18, 3000, 2300, 2600, 2500),
        (19, 50, 3400, 2600, 2900, 2800),
        (51, None, 3400, 2600, None, None),
    ]),
    1095: ("Zinc", "mg", "rda", "Zinc", [
        (18, 18, 11, 9, 12, 13),
        (19, None, 11, 8, 11, 12),
    ]),
}
NOTES = {
    1167: "RDA is in niacin equivalents (NE); USDA food values count preformed niacin only.",
}


def seed(apps, schema_editor):
    NutrientTarget = apps.get_model("progress", "NutrientTarget")
    rows = []
    for usda_id, (name, unit, kind, sheet, groups) in TARGETS.items():
        common = {
            "nutrient_usda_id": usda_id,
            "nutrient_name": name,
            "unit": unit,
            "target_kind": kind,
            "notes": NOTES.get(usda_id, ""),
            "source_url": ODS.format(sheet),
        }
        for age_min, age_max, male, female, pregnancy, lactation in groups:
            ages = {"age_min": age_min, "age_max": age_max}
            for sex, stage, value in (
                ("male", "general", male),
                ("female", "general", female),
                ("female", "pregnant", pregnancy),
                ("female", "lactating", lactation),
            ):
                if value is not None:
                    rows.append(
                        NutrientTarget(
                            **common, **ages, sex=sex, life_stage=stage,
                            daily_target=Decimal(str(value)),
                        )
                    )
    NutrientTarget.objects.bulk_create(rows, ignore_conflicts=True)


def unseed(apps, schema_editor):
    apps.get_model("progress", "NutrientTarget").objects.filter(
        nutrient_usda_id__in=TARGETS
    ).delete()


class Migration(migrations.Migration):
    dependencies = [("progress", "0003_goal_is_custom_target")]
    operations = [migrations.RunPython(seed, unseed)]
