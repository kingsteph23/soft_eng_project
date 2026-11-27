"""Import USDA FoodData Central CSV downloads into the foods table.

Usage (inside Docker), with the downloaded .zip files or their extracted folders in data/fdc/
(your computer's data/fdc/ folder is /data/fdc/ inside the container):
    docker compose exec backend python manage.py import_fdc /data/fdc/<sr legacy zip>
    docker compose exec backend python manage.py import_fdc /data/fdc/<foundation zip>

Downloads: https://fdc.nal.usda.gov/download-datasets (CSV, "Foundation Foods" and
"SR Legacy"). The data is public domain (CC0). Safe to run again: foods are matched by fdc_id
and updated in place, so re-running after a new USDA release just refreshes them.
"""

import csv
import io
import zipfile
from collections import defaultdict
from collections.abc import Iterator
from contextlib import contextmanager
from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.foods.models import Food, FoodNutrient, Nutrient

DEFAULT_DATA_TYPES = ("foundation_food", "sr_legacy_food")

# USDA nutrient ids for the columns on Food. Several ids are listed when USDA uses different
# ids in different datasets; the first one present for a food wins.
MACRO_NUTRIENT_IDS: dict[str, tuple[int, ...]] = {
    "calories_kcal": (1008, 2048, 2047),  # Energy kcal; Foundation uses Atwater energy ids
    "protein_g": (1003,),
    "fat_g": (1004,),
    "carbs_g": (1005,),
    "fiber_g": (1079,),
    "sugar_g": (2000, 1063),  # Total sugars (SR Legacy / Foundation)
    "sodium_mg": (1093,),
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


def to_decimal(value: str) -> Decimal | None:
    try:
        return Decimal(value) if value not in ("", None) else None
    except InvalidOperation:
        return None


class Command(BaseCommand):
    help = "Import USDA FoodData Central CSV data (Foundation and SR Legacy) into the foods table."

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

        # 1. Nutrient definitions
        nutrients: dict[int, Nutrient] = {n.usda_id: n for n in Nutrient.objects.all()}
        new_nutrients = []
        with source.rows("nutrient.csv") as rows:
            for row in rows:
                usda_id = int(row["id"])
                if usda_id not in nutrients:
                    nutrient = Nutrient(
                        usda_id=usda_id, name=row["name"], unit_name=row["unit_name"]
                    )
                    nutrients[usda_id] = nutrient
                    new_nutrients.append(nutrient)
        Nutrient.objects.bulk_create(new_nutrients, batch_size=BATCH_SIZE)
        nutrients = {n.usda_id: n for n in Nutrient.objects.all()}

        # 2. Category names
        categories: dict[str, str] = {}
        if source.has("food_category.csv"):
            with source.rows("food_category.csv") as rows:
                categories = {row["id"]: row["description"] for row in rows}

        # 3. Foods of the wanted data types
        foods: dict[int, dict] = {}
        with source.rows("food.csv") as rows:
            for row in rows:
                if row["data_type"] in data_types:
                    foods[int(row["fdc_id"])] = {
                        "name": row["description"][:255],
                        "category": categories.get(row.get("food_category_id", ""), "")[:255],
                        "usda_data_type": row["data_type"],
                    }
        if not foods:
            self.stdout.write(self.style.WARNING("  No foods of the requested data types found."))
            return

        # 4. Nutrient amounts for those foods (per 100 g)
        amounts: dict[int, dict[int, Decimal]] = defaultdict(dict)
        with source.rows("food_nutrient.csv") as rows:
            for row in rows:
                fdc_id = int(row["fdc_id"])
                if fdc_id in foods:
                    amount = to_decimal(row["amount"])
                    if amount is not None:
                        amounts[fdc_id][int(row["nutrient_id"])] = amount

        # 5. Create or update the Food rows
        existing = {f.fdc_id: f for f in Food.objects.filter(fdc_id__in=foods.keys())}
        to_create, to_update = [], []
        for fdc_id, info in foods.items():
            food = existing.get(fdc_id) or Food(source=Food.Source.USDA, fdc_id=fdc_id)
            food.name = info["name"]
            food.category = info["category"]
            food.usda_data_type = info["usda_data_type"]
            food_amounts = amounts.get(fdc_id, {})
            for field, ids in MACRO_NUTRIENT_IDS.items():
                value = next((food_amounts[i] for i in ids if i in food_amounts), None)
                setattr(food, field, value)
            (to_update if food.pk else to_create).append(food)

        Food.objects.bulk_create(to_create, batch_size=BATCH_SIZE)
        Food.objects.bulk_update(
            to_update,
            ["name", "category", "usda_data_type", *MACRO_NUTRIENT_IDS.keys()],
            batch_size=BATCH_SIZE,
        )

        # 6. Replace the detailed nutrient rows for these foods
        food_ids = dict(Food.objects.filter(fdc_id__in=foods.keys()).values_list("fdc_id", "id"))
        FoodNutrient.objects.filter(food_id__in=food_ids.values()).delete()
        batch = []
        for fdc_id, food_amounts in amounts.items():
            for nutrient_id, amount in food_amounts.items():
                if nutrient_id in nutrients:
                    batch.append(
                        FoodNutrient(
                            food_id=food_ids[fdc_id], nutrient=nutrients[nutrient_id], amount=amount
                        )
                    )
            if len(batch) >= BATCH_SIZE:
                FoodNutrient.objects.bulk_create(batch)
                batch = []
        FoodNutrient.objects.bulk_create(batch)

        self.stdout.write(
            self.style.SUCCESS(
                f"  {len(to_create)} foods added, {len(to_update)} updated, "
                f"{sum(len(a) for a in amounts.values())} nutrient values stored."
            )
        )
