"""The USDA import command, on a tiny CSV set with the same columns as the real downloads."""

import zipfile
from decimal import Decimal

import pytest
from django.core.management import call_command
from django.db import IntegrityError, transaction

from apps.foods.models import Food, FoodNutrient

pytestmark = pytest.mark.django_db

CSV_FILES = {
    "nutrient.csv": (
        '"id","name","unit_name","nutrient_nbr","rank"\n'
        '"1003","Protein","G","203","600"\n'
        '"1004","Total lipid (fat)","G","204","800"\n'
        '"1005","Carbohydrate, by difference","G","205","1110"\n'
        '"1008","Energy","KCAL","208","300"\n'
        '"1162","Vitamin C, total ascorbic acid","MG","401","6300"\n'
    ),
    "food_category.csv": '"id","code","description"\n"9","0900","Fruits and Fruit Juices"\n',
    "food.csv": (
        '"fdc_id","data_type","description","food_category_id","publication_date"\n'
        '"171688","sr_legacy_food","Apples, raw, with skin","9","2019-04-01"\n'
        '"999999","branded_food","Some branded snack","","2024-01-01"\n'
    ),
    "food_nutrient.csv": (
        '"id","fdc_id","nutrient_id","amount"\n'
        '"1","171688","1008","52"\n'
        '"2","171688","1003","0.26"\n'
        '"3","171688","1004","0.17"\n'
        '"4","171688","1005","13.81"\n'
        '"5","171688","1162","4.6"\n'
        '"6","999999","1008","500"\n'
    ),
}


@pytest.fixture
def fdc_folder(tmp_path):
    folder = tmp_path / "FoodData_Central_sr_legacy_food_csv_test"
    folder.mkdir()
    for name, content in CSV_FILES.items():
        (folder / name).write_text(content, encoding="utf-8")
    return folder


def test_imports_sr_legacy_foods_and_skips_branded(fdc_folder):
    call_command("import_fdc", str(fdc_folder))

    apple = Food.objects.get(fdc_id=171688)
    assert apple.source == Food.Source.USDA and apple.owner is None
    assert apple.name == "Apples, raw, with skin"
    assert apple.category == "Fruits and Fruit Juices"
    assert apple.calories_kcal == Decimal("52")
    assert apple.carbs_g == Decimal("13.81")
    assert FoodNutrient.objects.filter(food=apple, nutrient__usda_id=1162).exists()  # vitamin C
    assert not Food.objects.filter(fdc_id=999999).exists()


def test_running_twice_updates_instead_of_duplicating(fdc_folder):
    call_command("import_fdc", str(fdc_folder))
    call_command("import_fdc", str(fdc_folder))
    assert Food.objects.filter(fdc_id=171688).count() == 1
    assert FoodNutrient.objects.filter(food__fdc_id=171688).count() == 5


def test_reads_zip_files_directly(tmp_path, fdc_folder):
    archive = tmp_path / "fdc.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        for path in fdc_folder.iterdir():
            zf.write(path, f"FoodData_Central_sr_legacy_food_csv_test/{path.name}")
    call_command("import_fdc", str(archive))
    assert Food.objects.filter(fdc_id=171688).exists()


def test_usda_food_cannot_have_an_owner(user):
    with pytest.raises(IntegrityError), transaction.atomic():
        Food.objects.create(source=Food.Source.USDA, name="Bad", owner=user)
