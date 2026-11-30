"""What part of a meal each food can be, from its USDA category (used by automatic plans).

FNDDS foods carry one of USDA's "What We Eat in America" (WWEIA) categories, which describe
foods as people actually eat them. Instead of listing foods one by one, every category gets a
ROLE (main dish, protein, side...) and the MEALS it suits. A food can be planned when its
category has a role; nothing else about it needs to be listed.

Not planned, on purpose: categories that are not a food choice on their own (baby food,
formula, water, alcohol, fats, sauces, condiments, sugar, diet drinks, supplement powders) and
"Not included in a food category" (mostly USDA recipe parts such as "Chicken as ingredient in
recipes"). Treats are planned only when the user adds a Treat group to a meal.
Administrators can also exclude single foods (Food.exclude_from_plans).
"""

MAIN = "main"
PROTEIN = "protein"
GRAIN = "grain"
VEGETABLE = "vegetable"
FRUIT = "fruit"
DAIRY = "dairy"
DRINK = "drink"
SNACK = "snack"
TREAT = "treat"

# Groups a user can put in a meal; "side" means any of the side roles.
SIDE = "side"
SIDE_ROLES = (VEGETABLE, FRUIT, GRAIN, DAIRY)
GROUPS = {
    MAIN: "Main dish",
    PROTEIN: "Protein",
    GRAIN: "Grain or starch",
    VEGETABLE: "Vegetable",
    FRUIT: "Fruit",
    DAIRY: "Dairy",
    SIDE: "Side (vegetable, fruit, grain or dairy)",
    DRINK: "Drink",
    SNACK: "Snack",
    TREAT: "Treat",
}

B, L, D, S = "breakfast", "lunch", "dinner", "snack"
ALL = (B, L, D, S)
MEALS = (L, D)
DAYTIME = (B, L, D)


def _table(meals: tuple, role: str, names: str) -> dict:
    return {" ".join(name.split()): (role, meals) for name in names.split(";") if name.strip()}


# category -> (role, meal types it suits)
CATEGORY_ROLES: dict[str, tuple[str, tuple]] = {
    # Main dishes: a meal by themselves
    **_table(
        MEALS,
        MAIN,
        """Bean, pea, legume dishes; Burgers; Burritos and tacos; Cheese sandwiches;
        Chicken fillet sandwiches; Deli and cured meat sandwiches; Egg rolls, dumplings, sushi;
        Frankfurter sandwiches; Fried rice and lo/chow mein; Macaroni and cheese;
        Meat and BBQ sandwiches; Meat mixed dishes; Nachos; Other Mexican mixed dishes;
        Pasta mixed dishes, excludes macaroni and cheese; Peanut butter and jelly sandwiches; Pizza;
        Poultry mixed dishes; Ramen and Asian broth-based soups; Rice mixed dishes;
        Seafood mixed dishes; Seafood sandwiches; Soups, broth-based; Soups, cream-based;
        Stir-fry and soy-based sauce mixtures; Vegetable sandwiches/burgers""",
    ),
    **_table((B, L), MAIN, "Egg/breakfast sandwiches; Eggs and omelets"),
    **_table(
        (B,),
        MAIN,
        """Pancakes, waffles, French toast; Oatmeal; Grits and other cooked cereals;
        Ready-to-eat cereal, higher sugar (>21.2g/100g);
                Ready-to-eat cereal, lower sugar (=<21.2g/100g)""",
    ),
    **_table((B, S), MAIN, "Turnovers and other grain-based items"),
    # Proteins
    **_table(
        MEALS,
        PROTEIN,
        """Beef, excludes ground; Ground beef; Chicken, whole pieces;
        Chicken patties, nuggets and tenders; Turkey, duck, other poultry; Pork;
                Lamb, goat, game; Fish;
        Shellfish; Soy and meat-alternative products; Beans, peas, legumes;
                Liver and organ meats""",
    ),
    **_table(DAYTIME, PROTEIN, "Sausages; Bacon; Frankfurters; Cold cuts and cured meats"),
    # Grains and starches
    **_table(
        DAYTIME,
        GRAIN,
        """Yeast breads; Rolls and buns; Bagels and English muffins; Tortillas;
        Biscuits, muffins, quick breads""",
    ),
    **_table(
        MEALS,
        GRAIN,
        """Rice; Pasta, noodles, cooked grains; White potatoes, baked or boiled;
        Mashed potatoes and white potato mixtures; French fries and other fried white potatoes;
        Other starchy vegetables; Corn""",
    ),
    # Vegetables
    **_table(
        MEALS,
        VEGETABLE,
        """Broccoli; Cabbage; Carrots; Lettuce and lettuce salads;
        Coleslaw, non-lettuce salads; Onions; Other dark green vegetables;
                Other red and orange vegetables;
        Other vegetables and combinations; Spinach; String beans; Tomatoes; Vegetable dishes;
        Fried vegetables""",
    ),
    # Fruit
    **_table(
        ALL,
        FRUIT,
        """Apples; Bananas; Blueberries and other berries; Citrus fruits; Grapes;
        Mango and papaya; Melons; Other fruits and fruit salads; Peaches and nectarines; Pears;
        Pineapple; Strawberries; Dried fruits""",
    ),
    # Dairy and alternatives
    **_table(
        ALL,
        DAIRY,
        """Milk, whole; Milk, reduced fat; Milk, lowfat; Milk, nonfat; Flavored milk, whole;
        Flavored milk, reduced fat; Flavored milk, lowfat; Flavored milk, nonfat; Plant-based milk;
        Yogurt, Greek; Yogurt, regular; Plant-based yogurt; Cheese; Cottage/ricotta cheese""",
    ),
    # Drinks
    **_table(
        ALL,
        DRINK,
        """Apple juice; Citrus juice; Other fruit juice; Vegetable juice;
        Smoothies and grain drinks; Coffee; Tea; Nutritional beverages""",
    ),
    # Snacks
    **_table(
        ALL,
        SNACK,
        """Nuts and seeds; Popcorn; Pretzels/snack mix; Crackers, excludes saltines;
        Saltine crackers; Tortilla, corn, other chips; Potato chips; Cereal bars; Nutrition bars""",
    ),
    # Treats (only when the user adds a Treat group)
    **_table(
        ALL,
        TREAT,
        """Cakes and pies; Candy containing chocolate; Candy not containing chocolate;
        Cookies and brownies; Doughnuts, sweet rolls, pastries; Ice cream and frozen dairy desserts;
        Pudding; Gelatins, ices, sorbets; Milk shakes and other dairy drinks; Soft drinks;
                Fruit drinks;
        Sport and energy drinks""",
    ),
}

# SR Legacy foods (single ingredients) are planned only when the user chose them as favorite or
# available foods; their broad categories map to a role like this.
SR_LEGACY_ROLES: dict[str, str] = {
    "Poultry Products": PROTEIN,
    "Beef Products": PROTEIN,
    "Pork Products": PROTEIN,
    "Lamb, Veal, and Game Products": PROTEIN,
    "Finfish and Shellfish Products": PROTEIN,
    "Sausages and Luncheon Meats": PROTEIN,
    "Legumes and Legume Products": PROTEIN,
    "Vegetables and Vegetable Products": VEGETABLE,
    "Fruits and Fruit Juices": FRUIT,
    "Dairy and Egg Products": DAIRY,
    "Cereal Grains and Pasta": GRAIN,
    "Baked Products": GRAIN,
    "Breakfast Cereals": MAIN,
    "Meals, Entrees, and Side Dishes": MAIN,
    "Fast Foods": MAIN,
    "Restaurant Foods": MAIN,
    "Soups, Sauces, and Gravies": MAIN,
    "Nut and Seed Products": SNACK,
    "Snacks": SNACK,
    "Sweets": TREAT,
    "Beverages": DRINK,
}
ROLE_MEALS = {
    MAIN: MEALS,
    PROTEIN: MEALS,
    GRAIN: DAYTIME,
    VEGETABLE: MEALS,
    FRUIT: ALL,
    DAIRY: ALL,
    DRINK: ALL,
    SNACK: ALL,
    TREAT: ALL,
}

# Default meal structure: what each meal is made of when the user did not customize it.
# Each group: (group, min, max). A meal always gets at least one food, and a meal that lists
# main dishes or proteins gets at least one of them.
DEFAULT_GROUPS: dict[str, list[tuple[str, int, int]]] = {
    "breakfast": [(MAIN, 1, 1), (FRUIT, 0, 1), (DAIRY, 0, 1)],
    "lunch": [(MAIN, 1, 1), (SIDE, 0, 2)],
    "dinner": [(MAIN, 0, 1), (PROTEIN, 0, 1), (SIDE, 1, 2)],
    "snack": [(FRUIT, 0, 1), (SNACK, 0, 1), (DAIRY, 0, 1)],
    "other": [(SNACK, 0, 1), (FRUIT, 0, 1)],
}
MAX_PER_GROUP = 3

# Which kind of side suits each meal (relative chances). A "side" first picks one of these
# kinds, then a food of that kind: dinner sides are mostly vegetables, breakfast sides fruit or
# dairy. A meal never gets two sides of the same kind, and no grain side when the main dish is
# already starchy, unless the user asked for that group directly.
SIDE_MIX: dict[str, dict[str, float]] = {
    "breakfast": {FRUIT: 4, DAIRY: 3, GRAIN: 2},
    "lunch": {VEGETABLE: 5, FRUIT: 2, GRAIN: 2, DAIRY: 1},
    "dinner": {VEGETABLE: 6, GRAIN: 3, FRUIT: 1, DAIRY: 0.5},
    "snack": {FRUIT: 4, DAIRY: 3, GRAIN: 1},
    "other": {FRUIT: 3, DAIRY: 2, VEGETABLE: 1, GRAIN: 1},
}

# Allowed, but suggested less often (heavier, sweeter or less typical as part of a meal).
CATEGORY_WEIGHTS: dict[str, float] = {
    "Biscuits, muffins, quick breads": 0.4,
    "French fries and other fried white potatoes": 0.4,
    "Fried vegetables": 0.4,
    "Turnovers and other grain-based items": 0.4,
    "Ready-to-eat cereal, higher sugar (>21.2g/100g)": 0.5,
    "Flavored milk, whole": 0.4,
    "Flavored milk, reduced fat": 0.4,
    "Flavored milk, lowfat": 0.4,
    "Flavored milk, nonfat": 0.4,
    "Vegetable dishes": 0.6,
    "Coleslaw, non-lettuce salads": 0.6,
    "Dried fruits": 0.5,
    "Liver and organ meats": 0.3,
    "Nutritional beverages": 0.3,
    "Cold cuts and cured meats": 0.6,
}

# USDA entries that are not something you eat as they are (ingredients, mixes, fillings).
NOT_AS_EATEN = (
    "pie filling",
    "dry mix",
    "not reconstituted",
    "as ingredient",
    "for use on",
    "for use with",
    "for use in",
    "frozen concentrate",
    "baby",
    "candied",
    "pickled",
    "evaporated",
    "condensed",
    "powder",
    "dry, ",
    "yolk only",
)


def role_of(food) -> tuple[str, tuple] | None:
    """(role, meal types) for a food, or None if it is not planned automatically."""
    if food.usda_data_type == "survey_fndds_food":
        return CATEGORY_ROLES.get(food.category)
    role = SR_LEGACY_ROLES.get(food.category)
    if role:
        return role, ROLE_MEALS[role]
    if food.source == "custom":
        return MAIN, ALL  # a custom food is usually a whole meal (e.g. a takeout order)
    return None


def roles_for_group(group: str) -> tuple[str, ...]:
    return SIDE_ROLES if group == SIDE else (group,)
