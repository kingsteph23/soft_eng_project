"""Matching keywords for the allergens and diets (used by the automatic plan generator).

USDA's generic foods do not list allergens, so a food is excluded when its name or category
contains one of these words (whole words, plurals included: "egg" matches "eggs" but not
"eggplant"). The lists err on the side of excluding too much: a safe food left out is a small
cost; a risky food left in is not. The app tells users this filter is best effort.
Administrators can refine the lists in the Django admin panel.
"""

from django.db import migrations

MILK = ["milk", "cheese", "yogurt", "butter", "buttermilk", "cream", "whey", "casein",
        "dairy", "ice cream", "custard", "pudding", "kefir", "ghee"]
EGGS = ["egg", "eggnog", "mayonnaise", "meringue", "custard", "omelet", "french toast"]
FISH = ["fish", "finfish", "salmon", "tuna", "cod", "tilapia", "trout", "halibut", "sardine",
        "anchovy", "anchovies", "mackerel", "herring", "pollock", "catfish", "haddock", "bass",
        "snapper", "flounder", "sole", "perch", "pike", "carp", "swordfish", "mahimahi",
        "roughy", "whiting", "caviar", "roe", "surimi"]
SHELLFISH = ["shellfish", "shrimp", "crab", "lobster", "crayfish", "crawfish", "prawn"]
MOLLUSCS = ["clam", "oyster", "scallop", "mussel", "squid", "octopus", "snail", "abalone",
            "conch", "whelk", "cuttlefish"]
TREE_NUTS = ["nut", "almond", "walnut", "cashew", "pecan", "pistachio", "hazelnut", "filbert",
             "macadamia", "brazilnut", "pine nut", "pinyon", "chestnut", "praline",
             "marzipan", "nougat", "beechnut", "butternut", "hickorynut", "coconut"]
PEANUTS = ["peanut"]
WHEAT = ["wheat", "bread", "breaded", "breadcrumb", "pasta", "spaghetti", "macaroni", "noodle",
         "flour", "couscous", "bulgur", "semolina", "farina", "cracker", "bagel", "muffin",
         "pancake", "waffle", "tortilla", "biscuit", "cake", "cookie", "pie", "pizza",
         "pretzel", "croissant", "doughnut", "bun", "croutons", "seitan", "cereals ready-to-eat",
         "baked products", "batter", "dumpling", "lasagna", "ravioli", "tortellini"]
SOY = ["soy", "soybean", "tofu", "edamame", "miso", "tempeh", "natto"]
SESAME = ["sesame", "tahini", "hummus", "halvah"]

MEAT = ["beef", "pork", "chicken", "turkey", "lamb", "veal", "bacon", "ham", "sausage", "meat",
        "poultry", "game", "venison", "duck", "goose", "gelatin", "bison", "buffalo",
        "frankfurter", "bologna", "salami", "pepperoni", "jerky", "lard", "broiler", "fryer",
        "hamburger", "meatball", "liverwurst", "bratwurst", "chorizo", "pastrami", "prosciutto",
        "luncheon", "goat", "rabbit", "quail", "pheasant", "ostrich", "elk", "moose", "caribou",
        "squab", "emu", "boar", "deer", "antelope", "beaver", "bear", "seal", "whale", "chili con carne"]
ANIMAL_OTHER = ["honey", "egg"]

ALLERGEN_KEYWORDS = {
    "milk": MILK,
    "eggs": EGGS,
    "fish": FISH,
    "crustacean-shellfish": SHELLFISH,
    "tree-nuts": TREE_NUTS,
    "peanuts": PEANUTS,
    "wheat": WHEAT,
    "soybeans": SOY,
    "sesame": SESAME,
}

DIET_KEYWORDS = {
    "vegetarian": MEAT + FISH + SHELLFISH + MOLLUSCS,
    "vegan": MEAT + FISH + SHELLFISH + MOLLUSCS + MILK + EGGS + ANIMAL_OTHER,
    "pescatarian": MEAT,
    "gluten-free": WHEAT + ["barley", "rye", "malt", "spelt", "triticale"],
    "dairy-free": MILK,
    "halal": ["pork", "bacon", "ham", "lard", "pepperoni", "gelatin", "wine", "beer", "liqueur",
              "alcoholic", "rum", "vodka", "whiskey", "gin"],
    "kosher": ["pork", "bacon", "ham", "lard", "pepperoni", "gelatin", "rabbit", "catfish",
               "eel", "shark"] + SHELLFISH + MOLLUSCS,
}


def fill(apps, schema_editor):
    Allergen = apps.get_model("foods", "Allergen")
    DietaryRestriction = apps.get_model("foods", "DietaryRestriction")
    for code, words in ALLERGEN_KEYWORDS.items():
        Allergen.objects.filter(code=code).update(match_keywords=sorted(set(words)))
    for code, words in DIET_KEYWORDS.items():
        DietaryRestriction.objects.filter(code=code).update(excluded_keywords=sorted(set(words)))


def empty(apps, schema_editor):
    apps.get_model("foods", "Allergen").objects.update(match_keywords=[])
    apps.get_model("foods", "DietaryRestriction").objects.update(excluded_keywords=[])


class Migration(migrations.Migration):
    dependencies = [("foods", "0002_seed_reference_lists")]
    operations = [migrations.RunPython(fill, empty)]
