"""Import USDA FoodData Central CSV downloads into the foods tables.

Usage (inside Docker), with the downloaded .zip files (or extracted folders) in data/fdc/
(your computer's data/fdc/ folder is /data/fdc/ inside the container). Import SR Legacy first:
    docker compose exec backend python manage.py import_fdc /data/fdc/<sr legacy zip>
    docker compose exec backend python manage.py import_fdc /data/fdc/<fndds zip>

Downloads: https://fdc.nal.usda.gov/download-datasets (CSV versions). Public domain (CC0).

What is imported, and why (see ARCHITECTURE.md, "Data model"):
- SR Legacy (sr_legacy_food): about 7,800 generic foods and ingredients.
- FNDDS (survey_fndds_food): foods as eaten, including mixed dishes and their ingredient lists.
- Foundation is skipped by default (few foods, near-duplicates of SR Legacy names); add it with
  --data-types sr_legacy_food,survey_fndds_food,foundation_food if ever wanted.
Per food: the 7 main nutrients (columns on Food), the tracked vitamins and minerals
(FoodNutrient), household portions (FoodPortion), and for FNDDS dishes their ingredients
(FoodIngredient, linked to the ingredient's Food through USDA's NDB/food code).
Everything else in the download (lab methods, acquisitions, amino acids, ...) is ignored.

Duplicates: a NEW food whose name (ignoring case and spacing) AND 4 main macros exactly match a
food already imported is skipped. Same name with different numbers is kept and reported.

Safe to run again: foods and portions are matched by their USDA ids and updated in place.
"""

import csv
import io
import re
import zipfile
from collections import defaultdict
from collections.abc import Iterator
from contextlib import contextmanager
from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.foods.models import Food, FoodIngredient, FoodNutrient, FoodPortion, Nutrient

DEFAULT_DATA_TYPES = ("sr_legacy_food", "survey_fndds_food")
SURVEY = "survey_fndds_food"

# USDA nutrient ids for the 7 columns on Food (verified against USDA's API). Several ids are
# listed where datasets differ; the first one present for a food wins.
MACRO_NUTRIENT_IDS: dict[str, tuple[int, ...]] = {
    "calories_kcal": (1008, 2048, 2047),  # Energy (kcal); Foundation uses Atwater energy ids
    "protein_g": (1003,),
    "fat_g": (1004,),
    "carbs_g": (1005,),
    "fiber_g": (1079,),
    "sugar_g": (2000, 1063),  # Total sugars
    "sodium_mg": (1093,),
}
MACRO_IDS = {i for ids in MACRO_NUTRIENT_IDS.values() for i in ids}

# Vitamins and minerals stored in FoodNutrient: those with official daily values (for the
# "daily vitamins" goal), plus saturated fat and cholesterol. Units per USDA (µg forms of
# vitamins A and D, not the old IU forms).
TRACKED_MICRONUTRIENTS: dict[int, str] = {
    1106: "Vitamin A, RAE (µg)",
    1162: "Vitamin C (mg)",
    1114: "Vitamin D, D2 + D3 (µg)",
    1109: "Vitamin E, alpha-tocopherol (mg)",
    1185: "Vitamin K, phylloquinone (µg)",
    1165: "Thiamin (mg)",
    1166: "Riboflavin (mg)",
    1167: "Niacin (mg)",
    1175: "Vitamin B-6 (mg)",
    1190: "Folate, DFE (µg)",
    1178: "Vitamin B-12 (µg)",
    1087: "Calcium (mg)",
    1089: "Iron (mg)",
    1090: "Magnesium (mg)",
    1092: "Potassium (mg)",
    1095: "Zinc (mg)",
    1258: "Fatty acids, total saturated (g)",
    1253: "Cholesterol (mg)",
}
# Which file holds each data type's USDA code, and the column it is in.
CODE_FILES = {
    "sr_legacy_food": ("sr_legacy_food.csv", "NDB_number"),
    "foundation_food": ("foundation_food.csv", "NDB_number"),
    SURVEY: ("survey_fndds_food.csv", "food_code"),
}
BATCH_SIZE = 5000


class CsvSource:
    """Reads CSV files by name from a folder or a .zip, wherever they sit inside it."""

    def __init__(self, path: Path):
        self.path = path
        if path.is_file() and path.suffix.lower() == ".zip":
            self.zip = zipfile.ZipFile(path)
        elif path.is_dir():
            self.zip = None
        else:
            raise CommandError(f"{path} is neither a folder nor a .zip file.")

    def _find(self, name: str) -> str | None:
        if self.zip:
            matches = [n for n in self.zip.namelist() if n.rsplit("/", 1)[-1] == name]
        else:
            matches = [str(p) for p in self.path.rglob(name)]
        return matches[0] if matches else None

    def has(self, name: str) -> bool:
        return self._find(name) is not None

    @contextmanager
    def rows(self, name: str) -> Iterator[Iterator[dict]]:
        found = self._find(name)
        if found is None:
            raise CommandError(f"{name} not found in {self.path}")
        if self.zip:
            with self.zip.open(found) as raw:
                yield csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8-sig", newline=""))
        else:
            with open(found, encoding="utf-8-sig", newline="") as handle:
                yield csv.DictReader(handle)


def to_decimal(value: str | None) -> Decimal | None:
    try:
        return Decimal(value) if value not in ("", None) else None
    except InvalidOperation:
        return None


def normalized_name(name: str) -> str:
    return re.sub(r"\s+", " ", name).strip().lower()


def macro_key(food: Food) -> tuple:
    return (food.calories_kcal, food.protein_g, food.fat_g, food.carbs_g)


def portion_description(row: dict, units: dict[str, str], data_type: str) -> str:
    """Readable text for a USDA portion, following USDA's field descriptions:
    - FNDDS (survey) foods: portion_description holds the household description.
    - SR Legacy: amount + modifier, e.g. "1" + "cup, chopped" (unit id 9999 = no unit).
    - Foundation: amount + unit name + modifier, plus portion_description as a comment.
    """
    if data_type == SURVEY:
        return row.get("portion_description", "").strip() or "1 serving"
    amount = to_decimal(row.get("amount", ""))
    unit_id = row.get("measure_unit_id", "")
    parts = [
        f"{amount.normalize():f}" if amount else "",
        units.get(unit_id, "") if unit_id != "9999" else "",
        row.get("modifier", "").strip(),
    ]
    text = " ".join(p for p in parts if p)
    comment = row.get("portion_description", "").strip()
    if comment:
        text = f"{text} ({comment})" if text else comment
    return text or "1 serving"


class Command(BaseCommand):
    help = "Import USDA FoodData Central CSV data (SR Legacy and FNDDS) into the foods tables."

    def add_arguments(self, parser):
        parser.add_argument("paths", nargs="+", type=Path, help="Downloaded .zip files or folders")
        parser.add_argument(
            "--data-types",
            default=",".join(DEFAULT_DATA_TYPES),
            help="Comma-separated USDA data types to import (default: %(default)s)",
        )

    def handle(self, *args, **options):
        data_types = {t.strip() for t in options["data_types"].split(",") if t.strip()}
        for path in options["paths"]:
            self.import_source(CsvSource(path), data_types)

    @transaction.atomic
    def import_source(self, source: CsvSource, data_types: set[str]) -> None:
        self.stdout.write(f"Importing {source.path} ...")
        nutrients = self.import_nutrient_definitions(source)
        foods = self.read_foods(source, data_types)
        if not foods:
            self.stdout.write(self.style.WARNING("  No foods of the requested data types found."))
            return
        amounts = self.read_amounts(source, foods)
        food_ids, report = self.save_foods(foods, amounts)
        nutrient_rows = self.save_micronutrients(food_ids, amounts, nutrients)
        portions = self.import_portions(source, food_ids, foods)
        ingredients = self.import_ingredients(source, food_ids, foods)
        linked = link_ingredients()

        self.stdout.write(
            self.style.SUCCESS(
                f"  {report['created']} foods added, {report['updated']} updated, "
                f"{report['duplicates']} exact duplicates skipped; {nutrient_rows} vitamin/mineral "
                f"values, {portions} portions, {ingredients} ingredient lines "
                f"({linked} newly linked to their food)."
            )
        )
        if report["near_duplicates"]:
            self.stdout.write(
                self.style.WARNING(
                    f"  {len(report['near_duplicates'])} foods share a name with another food but "
                    "have different numbers (kept; review in the admin panel). First few: "
                    + "; ".join(report["near_duplicates"][:5])
                )
            )

    # --- 1. Nutrient definitions (only the tracked micronutrients) ------------------------------
    def import_nutrient_definitions(self, source: CsvSource) -> dict[int, Nutrient]:
        existing = {n.usda_id: n for n in Nutrient.objects.all()}
        new = []
        with source.rows("nutrient.csv") as rows:
            for row in rows:
                usda_id = int(row["id"])
                if usda_id in TRACKED_MICRONUTRIENTS and usda_id not in existing:
                    nutrient = Nutrient(
                        usda_id=usda_id, name=row["name"], unit_name=row["unit_name"]
                    )
                    existing[usda_id] = nutrient
                    new.append(nutrient)
        Nutrient.objects.bulk_create(new)
        return {n.usda_id: n for n in Nutrient.objects.filter(usda_id__in=TRACKED_MICRONUTRIENTS)}

    # --- 2. Foods of the wanted data types, with category and USDA code ------------------------
    def read_foods(self, source: CsvSource, data_types: set[str]) -> dict[int, dict]:
        categories: dict[str, str] = {}
        if source.has("food_category.csv"):
            with source.rows("food_category.csv") as rows:
                categories = {row["id"]: row["description"] for row in rows}

        foods: dict[int, dict] = {}
        with source.rows("food.csv") as rows:
            for row in rows:
                if row["data_type"] in data_types:
                    foods[int(row["fdc_id"])] = {
                        "name": row["description"][:255],
                        "category": categories.get(row.get("food_category_id", ""), "")[:255],
                        "usda_data_type": row["data_type"],
                        "usda_code": "",
                    }

        # USDA codes (FNDDS ingredient lists refer to foods by these) and FNDDS categories
        wweia: dict[str, str] = {}
        if source.has("wweia_food_category.csv"):
            with source.rows("wweia_food_category.csv") as rows:
                for row in rows:
                    code = row.get("wweia_food_category") or row.get("wweia_food_category_code")
                    if code:
                        wweia[code] = row.get("wweia_food_category_description", "")
        for data_type, (file_name, code_column) in CODE_FILES.items():
            if data_type not in data_types or not source.has(file_name):
                continue
            with source.rows(file_name) as rows:
                for row in rows:
                    info = foods.get(int(row["fdc_id"]))
                    if info is None:
                        continue
                    info["usda_code"] = (row.get(code_column) or "").strip()
                    # The column name changed between releases (2024-10: wweia_category_number).
                    code = row.get("wweia_category_number") or row.get("wweia_category_code") or ""
                    category = wweia.get(code)
                    if category and not info["category"]:
                        info["category"] = category[:255]
        return foods

    # --- 3. Nutrient amounts (per 100 g), only those we keep ----------------------------------
    def read_amounts(self, source: CsvSource, foods: dict) -> dict[int, dict[int, Decimal]]:
        wanted = MACRO_IDS | TRACKED_MICRONUTRIENTS.keys()
        # Some releases (e.g. FNDDS 2024-10) put USDA's older nutrient NUMBER in
        # food_nutrient.nutrient_id (208 = Energy) instead of the id (1008). nutrient.csv maps
        # one to the other; translate numbers that are not themselves a known id.
        known_ids: set[int] = set()
        id_by_number: dict[int, int] = {}
        with source.rows("nutrient.csv") as rows:
            for row in rows:
                known_ids.add(int(row["id"]))
                number = to_decimal(row.get("nutrient_nbr"))
                if number is not None and number == int(number):
                    id_by_number[int(number)] = int(row["id"])
        amounts: dict[int, dict[int, Decimal]] = defaultdict(dict)
        with source.rows("food_nutrient.csv") as rows:
            for row in rows:
                nutrient_id = int(row["nutrient_id"])
                if nutrient_id not in known_ids:
                    nutrient_id = id_by_number.get(nutrient_id, nutrient_id)
                fdc_id = int(row["fdc_id"])
                if nutrient_id in wanted and fdc_id in foods:
                    amount = to_decimal(row["amount"])
                    if amount is not None:
                        amounts[fdc_id][nutrient_id] = amount
        return amounts

    # --- 4. Create or update Food rows, skipping exact duplicates -----------------------------
    def save_foods(self, foods: dict, amounts: dict) -> tuple[dict[int, int], dict]:
        existing = {f.fdc_id: f for f in Food.objects.filter(fdc_id__in=foods.keys())}
        # Every USDA food already stored, by name, to detect duplicates across datasets.
        by_name: dict[str, list[Food]] = defaultdict(list)
        for food in Food.objects.filter(source=Food.Source.USDA).exclude(fdc_id__in=foods.keys()):
            by_name[normalized_name(food.name)].append(food)

        to_create, to_update, near = [], [], []
        duplicates = 0
        for fdc_id, info in foods.items():
            food = existing.get(fdc_id) or Food(source=Food.Source.USDA, fdc_id=fdc_id)
            food.name = info["name"]
            food.category = info["category"]
            food.usda_data_type = info["usda_data_type"]
            food.usda_code = info["usda_code"]
            values = amounts.get(fdc_id, {})
            for field, ids in MACRO_NUTRIENT_IDS.items():
                setattr(food, field, next((values[i] for i in ids if i in values), None))

            if food.pk:
                to_update.append(food)
                continue
            same_name = by_name[normalized_name(food.name)]
            if any(macro_key(other) == macro_key(food) for other in same_name):
                duplicates += 1
                continue
            if same_name:
                near.append(food.name)
            same_name.append(food)
            to_create.append(food)

        Food.objects.bulk_create(to_create, batch_size=BATCH_SIZE)
        Food.objects.bulk_update(
            to_update,
            ["name", "category", "usda_data_type", "usda_code", *MACRO_NUTRIENT_IDS.keys()],
            batch_size=BATCH_SIZE,
        )
        food_ids = dict(Food.objects.filter(fdc_id__in=foods.keys()).values_list("fdc_id", "id"))
        report = {
            "created": len(to_create),
            "updated": len(to_update),
            "duplicates": duplicates,
            "near_duplicates": near,
        }
        return food_ids, report

    # --- 5. Vitamins and minerals --------------------------------------------------------------
    def save_micronutrients(self, food_ids: dict, amounts: dict, nutrients: dict) -> int:
        FoodNutrient.objects.filter(food_id__in=food_ids.values()).delete()
        batch, total = [], 0
        for fdc_id, values in amounts.items():
            if fdc_id not in food_ids:  # skipped as a duplicate
                continue
            for nutrient_id, amount in values.items():
                if nutrient_id in nutrients:
                    batch.append(
                        FoodNutrient(
                            food_id=food_ids[fdc_id], nutrient=nutrients[nutrient_id], amount=amount
                        )
                    )
            if len(batch) >= BATCH_SIZE:
                FoodNutrient.objects.bulk_create(batch)
                total += len(batch)
                batch = []
        FoodNutrient.objects.bulk_create(batch)
        return total + len(batch)

    # --- 6. Household portions, updated in place by USDA portion id ----------------------------
    def import_portions(self, source: CsvSource, food_ids: dict[int, int], foods: dict) -> int:
        if not source.has("food_portion.csv"):
            return 0
        units: dict[str, str] = {}
        if source.has("measure_unit.csv"):
            with source.rows("measure_unit.csv") as rows:
                units = {row["id"]: row["name"] for row in rows}

        existing = {
            p.usda_portion_id: p
            for p in FoodPortion.objects.filter(food_id__in=food_ids.values()).exclude(
                usda_portion_id=None
            )
        }
        to_create, to_update = [], []
        with source.rows("food_portion.csv") as rows:
            for row in rows:
                fdc_id = int(row["fdc_id"])
                gram_weight = to_decimal(row.get("gram_weight", ""))
                if fdc_id not in food_ids or not gram_weight:
                    continue
                usda_id = int(row["id"])
                portion = existing.get(usda_id) or FoodPortion(usda_portion_id=usda_id)
                portion.food_id = food_ids[fdc_id]
                portion.description = portion_description(
                    row, units, foods[fdc_id]["usda_data_type"]
                )[:255]
                portion.gram_weight = gram_weight
                portion.position = int(row.get("seq_num") or 0)
                (to_update if portion.pk else to_create).append(portion)
        FoodPortion.objects.bulk_create(to_create, batch_size=BATCH_SIZE)
        FoodPortion.objects.bulk_update(
            to_update, ["food", "description", "gram_weight", "position"], batch_size=BATCH_SIZE
        )
        return len(to_create) + len(to_update)

    # --- 7. FNDDS ingredient lists ------------------------------------------------------------
    def import_ingredients(self, source: CsvSource, food_ids: dict[int, int], foods: dict) -> int:
        """In FNDDS, input_food lists a dish's ingredients. (For Foundation foods the same file
        lists lab "source" samples, which are not ingredients, so only FNDDS dishes are used.)"""
        if not source.has("input_food.csv"):
            return 0
        dish_ids = {
            fdc: food_ids[fdc]
            for fdc, info in foods.items()
            if info["usda_data_type"] == SURVEY and fdc in food_ids
        }
        if not dish_ids:
            return 0
        FoodIngredient.objects.filter(food_id__in=dish_ids.values()).delete()
        batch = []
        with source.rows("input_food.csv") as rows:
            for row in rows:
                dish = dish_ids.get(int(row["fdc_id"]))
                gram_weight = to_decimal(row.get("gram_weight"))
                if dish is None or gram_weight is None:
                    continue
                batch.append(
                    FoodIngredient(
                        food_id=dish,
                        usda_code=(row.get("sr_code") or "").strip(),
                        description=(row.get("sr_description") or "")[:255],
                        gram_weight=gram_weight,
                        position=int(row.get("seq_num") or 0),
                    )
                )
        FoodIngredient.objects.bulk_create(batch, batch_size=BATCH_SIZE)
        return len(batch)


def link_ingredients() -> int:
    """Point every unlinked ingredient line at its Food, matching USDA codes. Runs after every
    import, so the order in which SR Legacy and FNDDS are imported does not matter."""
    unlinked = list(FoodIngredient.objects.filter(ingredient__isnull=True).exclude(usda_code=""))
    if not unlinked:
        return 0
    by_code = dict(
        Food.objects.filter(source=Food.Source.USDA, usda_code__in={i.usda_code for i in unlinked})
        .exclude(usda_code="")
        .values_list("usda_code", "id")
    )
    linked = [i for i in unlinked if i.usda_code in by_code]
    for line in linked:
        line.ingredient_id = by_code[line.usda_code]
    FoodIngredient.objects.bulk_update(linked, ["ingredient"], batch_size=BATCH_SIZE)
    return len(linked)
