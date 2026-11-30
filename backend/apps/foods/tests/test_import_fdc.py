"""The USDA import command, on tiny CSV sets with the same columns as the real downloads."""

import zipfile
from decimal import Decimal

import pytest
from django.core.management import call_command
from django.db import IntegrityError, transaction

from apps.foods.models import Food, FoodIngredient, FoodNutrient, FoodPortion, Nutrient

pytestmark = pytest.mark.django_db

NUTRIENTS = (
    '"id","name","unit_name","nutrient_nbr","rank"\n'
    '"1003","Protein","G","203","600"\n'
    '"1004","Total lipid (fat)","G","204","800"\n'
    '"1005","Carbohydrate, by difference","G","205","1110"\n'
    '"1008","Energy","KCAL","208","300"\n'
    '"1162","Vitamin C, total ascorbic acid","MG","401","6300"\n'
    '"1213","Leucine","G","504","16600"\n'
)

SR_LEGACY = {
    "nutrient.csv": NUTRIENTS,
    "food_category.csv": '"id","code","description"\n"1","0100","Dairy and Egg Products"\n'
    '"9","0900","Fruits and Fruit Juices"\n',
    "food.csv": (
        '"fdc_id","data_type","description","food_category_id","publication_date"\n'
        '"171688","sr_legacy_food","Apples, raw, with skin","9","2019-04-01"\n'
        '"170850","sr_legacy_food","Cheese, mozzarella, low moisture, part-skim","1","2019-04-01"\n'
        '"999999","branded_food","Some branded snack","","2024-01-01"\n'
    ),
    "sr_legacy_food.csv": '"fdc_id","NDB_number"\n"171688","9003"\n"170850","1029"\n',
    "food_nutrient.csv": (
        '"id","fdc_id","nutrient_id","amount"\n'
        '"1","171688","1008","52"\n'
        '"2","171688","1003","0.26"\n'
        '"3","171688","1004","0.17"\n'
        '"4","171688","1005","13.81"\n'
        '"5","171688","1162","4.6"\n'
        '"6","171688","1213","0.013"\n'
        '"7","170850","1008","254"\n'
        '"8","999999","1008","500"\n'
    ),
    "food_portion.csv": (
        '"id","fdc_id","seq_num","amount","measure_unit_id","portion_description","modifier",'
        '"gram_weight"\n'
        '"90001","171688","1","1.0","9999","","cup, quartered or chopped","125"\n'
        '"90002","999999","1","1","9999","","bar","40"\n'
    ),
}

FNDDS = {
    "nutrient.csv": NUTRIENTS,
    "food.csv": (
        '"fdc_id","data_type","description","food_category_id","publication_date"\n'
        '"2705787","survey_fndds_food","Topping from cheese pizza","","2024-10-31"\n'
        # Same name and macros as the SR Legacy apple: an exact duplicate, skipped.
        '"2709215","survey_fndds_food","Apples, raw, with skin","","2024-10-31"\n'
    ),
    "survey_fndds_food.csv": '"fdc_id","food_code","wweia_category_code"\n'
    '"2705787","58106210","3602"\n"2709215","63101000","6002"\n',
    "wweia_food_category.csv": '"wweia_food_category","wweia_food_category_description"\n'
    '"3602","Pizza"\n"6002","Apples"\n',
    "food_nutrient.csv": (
        '"id","fdc_id","nutrient_id","amount"\n'
        '"1","2705787","1008","215"\n'
        '"2","2709215","1008","52"\n'
        '"3","2709215","1003","0.26"\n'
        '"4","2709215","1004","0.17"\n'
        '"5","2709215","1005","13.81"\n'
    ),
    "food_portion.csv": (
        '"id","fdc_id","seq_num","amount","measure_unit_id","portion_description","modifier",'
        '"gram_weight"\n'
        '"95001","2705787","1","","9999","Topping from 1 piece","10205","40"\n'
    ),
    "input_food.csv": (
        '"id","fdc_id","fdc_id_of_input_food","seq_num","amount","sr_code","sr_description",'
        '"unit","portion_code","portion_description","gram_weight","retention_code",'
        '"survey_flag"\n'
        '"1","2705787","","1","","1029","Cheese, mozzarella, low moisture, part-skim","","","",'
        '"142","0",""\n'
        '"2","2705787","","2","","6931","Sauce, pasta, spaghetti/marinara","","","","120","0",""\n'
    ),
}


def make_folder(tmp_path, name, files):
    folder = tmp_path / name
    folder.mkdir()
    for file_name, content in files.items():
        (folder / file_name).write_text(content, encoding="utf-8")
    return folder


@pytest.fixture
def sr_folder(tmp_path):
    return make_folder(tmp_path, "FoodData_Central_sr_legacy_food_csv_test", SR_LEGACY)


@pytest.fixture
def fndds_folder(tmp_path):
    return make_folder(tmp_path, "FoodData_Central_survey_food_csv_test", FNDDS)


def test_imports_sr_legacy_foods_macros_codes_and_portions(sr_folder):
    call_command("import_fdc", str(sr_folder))

    apple = Food.objects.get(fdc_id=171688)
    assert apple.source == Food.Source.USDA and apple.owner is None
    assert apple.usda_code == "9003"
    assert apple.category == "Fruits and Fruit Juices"
    assert apple.calories_kcal == Decimal("52") and apple.carbs_g == Decimal("13.81")
    assert not Food.objects.filter(fdc_id=999999).exists()  # branded: not imported

    portion = apple.portions.get()
    assert portion.description == "1 cup, quartered or chopped"
    assert portion.gram_weight == Decimal("125")


def test_only_tracked_micronutrients_are_stored_and_macros_are_not_duplicated(sr_folder):
    call_command("import_fdc", str(sr_folder))
    apple = Food.objects.get(fdc_id=171688)
    stored = set(
        FoodNutrient.objects.filter(food=apple).values_list("nutrient__usda_id", flat=True)
    )
    assert stored == {1162}  # vitamin C; protein is a column, leucine is not tracked
    assert set(Nutrient.objects.values_list("usda_id", flat=True)) == {1162}


def test_fndds_dish_ingredients_link_to_sr_legacy_foods_in_either_order(sr_folder, fndds_folder):
    call_command("import_fdc", str(fndds_folder))  # FNDDS first: mozzarella not there yet
    topping = Food.objects.get(fdc_id=2705787)
    assert topping.usda_code == "58106210" and topping.category == "Pizza"
    assert topping.portions.get().description == "Topping from 1 piece"
    lines = list(topping.ingredients.all())
    assert [(i.usda_code, i.gram_weight) for i in lines] == [("1029", 142), ("6931", 120)]
    assert all(i.ingredient_id is None for i in lines)

    call_command("import_fdc", str(sr_folder))  # now the mozzarella arrives and gets linked
    mozzarella_line = topping.ingredients.get(usda_code="1029")
    assert mozzarella_line.ingredient.fdc_id == 170850
    assert topping.ingredients.get(usda_code="6931").ingredient is None  # not imported: text only


def test_exact_duplicates_are_skipped(sr_folder, fndds_folder):
    call_command("import_fdc", str(sr_folder))
    call_command("import_fdc", str(fndds_folder))
    assert Food.objects.filter(name="Apples, raw, with skin").count() == 1
    assert not Food.objects.filter(fdc_id=2709215).exists()


def test_running_twice_updates_instead_of_duplicating(sr_folder):
    call_command("import_fdc", str(sr_folder))
    first_portion_id = FoodPortion.objects.get(usda_portion_id=90001).pk
    call_command("import_fdc", str(sr_folder))
    assert Food.objects.filter(fdc_id=171688).count() == 1
    assert FoodNutrient.objects.filter(food__fdc_id=171688).count() == 1
    # Portions are updated in place, so meal items that point at them keep working.
    assert FoodPortion.objects.get(usda_portion_id=90001).pk == first_portion_id


def test_reads_zip_files_directly(tmp_path, sr_folder):
    archive = tmp_path / "fdc.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        for path in sr_folder.iterdir():
            zf.write(path, f"FoodData_Central_sr_legacy_food_csv_test/{path.name}")
    call_command("import_fdc", str(archive))
    assert Food.objects.filter(fdc_id=171688).exists()


def test_usda_food_cannot_have_an_owner(user):
    with pytest.raises(IntegrityError), transaction.atomic():
        Food.objects.create(source=Food.Source.USDA, name="Bad", owner=user)


def test_ingredient_lines_keep_their_text_when_unlinked():
    dish = Food.objects.create(source=Food.Source.USDA, name="Dish")
    line = FoodIngredient.objects.create(food=dish, description="Secret spice", gram_weight=2)
    assert line.ingredient is None and str(line) == "Dish: 2 g Secret spice"


def test_fndds_2024_release_format(tmp_path):
    """The 2024-10 FNDDS release puts nutrient NUMBERS (208 = Energy) in food_nutrient.csv and
    names the category column wweia_category_number; both must import."""
    files = dict(FNDDS)
    files["survey_fndds_food.csv"] = (
        '"fdc_id","food_code","wweia_category_number","start_date","end_date"\n'
        '"2705787","58106210","3602","2021-01-01","2023-12-31"\n'
    )
    files["food.csv"] = (
        '"fdc_id","data_type","description","food_category_id","publication_date"\n'
        '"2705787","survey_fndds_food","Topping from cheese pizza","3602","2024-10-31"\n'
    )
    files["food_nutrient.csv"] = (
        '"id","fdc_id","nutrient_id","amount"\n'
        '"1","2705787","208","215"\n'
        '"2","2705787","203","9.5"\n'
        '"3","2705787","401","1.2"\n'
    )
    call_command("import_fdc", str(make_folder(tmp_path, "fndds_2024", files)))
    dish = Food.objects.get(fdc_id=2705787)
    assert dish.category == "Pizza"
    assert dish.calories_kcal == Decimal("215") and dish.protein_g == Decimal("9.5")
    assert FoodNutrient.objects.get(food=dish, nutrient__usda_id=1162).amount == Decimal("1.2")
