"""Automatic meal plan generation (UC4 for the first week, UC5 for every later week).

How it works, in bounded steps (no open-ended search, no external API, NFR 4 s):
1. Load candidate foods ONCE: USDA foods in categories that make sense as part of a meal, plus
   the user's own custom foods, minus anything excluded by their allergies, dietary
   restrictions and avoided ingredients (whole-word keyword matching, best effort).
2. Daily calorie target = maintenance estimate +/- the weight goal, never below the calorie
   floor (progress.services.calorie_target -> common.health.safe_calorie_target).
3. Split the day into the user's meal slots (from the survey, or a default structure), and each
   meal into components (e.g. lunch = protein + starch + vegetable), each with a calorie share.
4. Pick each component's food by weighted random choice: favorite and available foods are
   much more likely, foods already used this week less likely (more so when "trying new foods"
   matters to the user). When muscle matters, protein components use high-protein foods and a
   bigger calorie share.
5. Size each portion in grams so the meal reaches its calorie share, within sensible limits.

The random generator is seeded with the user and the week, so regenerating the same week gives
the same plan, which makes the results reproducible and testable.
"""

import random
from dataclasses import dataclass, field
from decimal import Decimal

from apps.accounts.models import User
from apps.foods.models import Allergen, DietaryRestriction, Food
from apps.foods.services import foods_visible_to, matches_any_keyword

# --- What counts as a sensible food for each part of a meal ----------------------------------

NEVER_WORDS = (
    "baby",
    "infant",
    "toddler",
    "formula",
    "dehydrated",
    "dry mix",
    "powder",
    "unprepared",
    "concentrate",
    "imitation",
    "industrial",
    "variety meats",
    "liver",
    "tongue",
    "brain",
    "heart",
    "tripe",
    "spleen",
    "lung",
    "pancreas",
    "thymus",
    "chitterlings",
    "feet",
    "ears",
    "tail",
    "gizzard",
    "giblets",
    "skin only",
    "separable fat",
    "fat only",
    "back fat",
    "leaf fat",
    "neck bones",
    "mechanically",
    "frozen, prepared",
    "glandular",
    "uncooked",
    "ostrich",
    "emu",
    "squab",
    "pheasant",
    "guinea hen",
    "game",
    "bear",
    "beaver",
    "caribou",
    "moose",
    "elk",
    "bison",
    "buffalo",
    "goat",
    "rabbit",
    "frog",
    "turtle",
    "lard",
    "salt pork",
    "pickled",
    "brine",
    "with salt",
    "enriched, dry",
)
# Common, everyday foods only (USDA also lists many regional or unusual foods). A user's own
# favorite and available foods may always be used, even when they are not on these lists.
GROUPS = {
    "main_protein": {
        "categories": (
            "Poultry Products",
            "Beef Products",
            "Pork Products",
            "Finfish and Shellfish Products",
            "Legumes and Legume Products",
        ),
        "name_starts": (
            "Chicken, broilers or fryers, breast",
            "Chicken, broilers or fryers, thigh",
            "Chicken, broilers or fryers, drumstick",
            "Chicken, ground",
            "Turkey, ground",
            "Turkey, breast",
            "Beef, ground",
            "Beef, top sirloin",
            "Beef, round, eye of round",
            "Beef, tenderloin",
            "Beef, loin, top loin",
            "Pork, fresh, loin, tenderloin",
            "Pork, fresh, loin, center loin (chops)",
            "Pork, ground",
            "Fish, salmon",
            "Fish, tuna, light, canned",
            "Fish, cod, Atlantic, cooked",
            "Fish, tilapia, cooked",
            "Fish, trout, rainbow, farmed, cooked",
            "Fish, halibut",
            "Fish, pollock",
            "Crustaceans, shrimp",
            "Beans, black, mature seeds, cooked",
            "Beans, kidney, all types, mature seeds, cooked",
            "Beans, pinto, mature seeds, cooked",
            "Chickpeas (garbanzo beans, bengal gram), mature seeds, cooked",
            "Lentils, mature seeds, cooked",
            "Tofu, firm",
            "Tofu, extra firm",
        ),
        "exclude": ("raw", "skin, cooked, fried, batter", "batter", "with salt"),
        "grams": (75, 250),
    },
    "breakfast_protein": {
        "categories": ("Dairy and Egg Products",),
        "name_starts": (
            "Egg, whole, cooked",
            "Egg, white, cooked",
            "Yogurt, Greek, plain",
            "Yogurt, plain",
            "Yogurt, Greek, nonfat",
            "Yogurt, Greek, low fat",
            "Cheese, cottage",
        ),
        "exclude": ("dried", "frozen", "lactose"),
        "grams": (100, 250),
    },
    "breakfast_carb": {
        "categories": ("Breakfast Cereals", "Baked Products"),
        "name_starts": (
            "Cereals, oats, regular and quick, not fortified, dry",
            "Cereals, oats, regular and quick, unenriched, cooked",
            "Cereals ready-to-eat, GENERAL MILLS, CHEERIOS",
            "Cereals ready-to-eat, KELLOGG, KELLOGG'S RAISIN BRAN",
            "Cereals ready-to-eat, granola",
            "Bread, whole-wheat",
            "Bread, multi-grain",
            "Bread, white, commercially prepared",
            "Bread, rye",
            "Bagels, plain",
            "English muffins, plain",
            "Pancakes, plain, prepared from recipe",
            "Tortillas, ready-to-bake or -fry, corn",
            "Tortillas, ready-to-bake or -fry, flour",
        ),
        "exclude": ("frozen", "mix", "crumbs", "toasted"),
        "grams": (30, 200),
    },
    "starch": {
        "categories": ("Cereal Grains and Pasta", "Vegetables and Vegetable Products"),
        "name_starts": (
            "Rice, white, long-grain, regular, enriched, cooked",
            "Rice, brown, long-grain, cooked",
            "Rice, brown, medium-grain, cooked",
            "Pasta, cooked, enriched",
            "Pasta, whole-wheat, cooked",
            "Spaghetti, cooked",
            "Couscous, cooked",
            "Quinoa, cooked",
            "Bulgur, cooked",
            "Noodles, egg, cooked",
            "Potatoes, baked, flesh and skin",
            "Potatoes, boiled, cooked in skin, flesh",
            "Potatoes, mashed, home-prepared, whole milk",
            "Sweet potato, cooked, baked in skin, flesh",
            "Corn, sweet, yellow, cooked",
        ),
        "exclude": ("raw", "dry", "frozen", "with salt"),
        "grams": (80, 350),
    },
    "vegetable": {
        "categories": ("Vegetables and Vegetable Products",),
        "name_starts": (
            "Broccoli, cooked",
            "Broccoli, raw",
            "Carrots, cooked",
            "Carrots, raw",
            "Spinach, cooked",
            "Spinach, raw",
            "Beans, snap, green, cooked",
            "Peas, green, cooked",
            "Cauliflower, cooked",
            "Brussels sprouts, cooked",
            "Asparagus, cooked",
            "Squash, summer, zucchini, includes skin, cooked",
            "Kale, cooked",
            "Cabbage, cooked",
            "Peppers, sweet, red, raw",
            "Peppers, sweet, green, raw",
            "Tomatoes, red, ripe, raw",
            "Cucumber, with peel, raw",
            "Lettuce, cos or romaine, raw",
            "Mushrooms, white, cooked",
            "Squash, winter, butternut, cooked",
            "Eggplant, cooked",
        ),
        "exclude": ("with salt",),
        "grams": (75, 250),
    },
    "fruit": {
        "categories": ("Fruits and Fruit Juices",),
        "name_starts": (
            "Apples, raw, with skin",
            "Bananas, raw",
            "Oranges, raw, all commercial varieties",
            "Strawberries, raw",
            "Blueberries, raw",
            "Raspberries, raw",
            "Blackberries, raw",
            "Grapes, red or green",
            "Pears, raw",
            "Peaches, yellow, raw",
            "Pineapple, raw, all varieties",
            "Mangos, raw",
            "Kiwifruit, green, raw",
            "Melons, cantaloupe, raw",
            "Watermelon, raw",
            "Cherries, sweet, raw",
            "Plums, raw",
            "Tangerines, (mandarin oranges), raw",
        ),
        "grams": (80, 250),
    },
    "breakfast_plant_protein": {
        "categories": ("Legumes and Legume Products", "Nut and Seed Products"),
        "name_starts": (
            "Tofu, firm",
            "Tofu, extra firm",
            "Soymilk, original and vanilla",
            "Peanut butter, smooth style",
            "Nuts, almond butter",
            "Hummus, commercial",
        ),
        "exclude": ("with salt",),
        "grams": (30, 300),
    },
    "snack": {
        "categories": (
            "Fruits and Fruit Juices",
            "Nut and Seed Products",
            "Dairy and Egg Products",
            "Legumes and Legume Products",
        ),
        "name_starts": (
            "Apples, raw, with skin",
            "Bananas, raw",
            "Oranges, raw, all commercial varieties",
            "Grapes, red or green",
            "Strawberries, raw",
            "Blueberries, raw",
            "Pears, raw",
            "Nuts, almonds",
            "Nuts, cashew nuts, dry roasted",
            "Nuts, walnuts, english",
            "Nuts, pistachio nuts, dry roasted",
            "Peanuts, all types, dry-roasted",
            "Seeds, sunflower seed kernels, dry roasted",
            "Yogurt, Greek, plain",
            "Yogurt, plain",
            "Cheese, cheddar",
            "Cheese, mozzarella, part skim",
            "Cheese, cottage",
            "Hummus, commercial",
        ),
        "exclude": ("with salt", "blanched", "oil roasted"),
        "grams": (25, 200),
    },
}
# Each meal type as components: (group, share of the meal's calories). The carbohydrate part
# comes last: it fills whatever calories the others left (vegetables are capped by weight).
MEAL_COMPONENTS = {
    "breakfast": [("fruit", 0.20), ("breakfast_protein", 0.35), ("breakfast_carb", 0.45)],
    "lunch": [("vegetable", 0.12), ("main_protein", 0.48), ("starch", 0.40)],
    "dinner": [("vegetable", 0.12), ("main_protein", 0.48), ("starch", 0.40)],
    "snack": [("snack", 1.0)],
    "other": [("snack", 1.0)],
}
# Used when the user did not describe their own meal structure in the survey.
DEFAULT_SLOTS = [
    ("Breakfast", "breakfast", 0.25),
    ("Lunch", "lunch", 0.32),
    ("Dinner", "dinner", 0.33),
    ("Snack", "snack", 0.10),
]
HIGH_PROTEIN_G_PER_100G = Decimal("20")
# When a group has no foods left for this user (e.g. no dairy or eggs), use this one instead.
FALLBACK_GROUPS = {"breakfast_protein": "breakfast_plant_protein"}
# Survey meal-structure macro names -> Food columns.
MACRO_FIELDS = {"protein_g": "protein_g", "carbs_g": "carbs_g", "fat_g": "fat_g"}


@dataclass
class Slot:
    name: str
    meal_type: str
    calories: float
    min_kcal: float | None = None
    max_kcal: float | None = None
    # Optional macro ranges from the survey's meal structure: {"protein_g": (min, max), ...}
    macros: dict = field(default_factory=dict)


@dataclass
class Pick:
    food: Food
    grams: Decimal
    group: str = "snack"


def _text(food: Food) -> str:
    return food.name.lower()


def _in_group(food: Food, group: dict) -> bool:
    if food.category not in group["categories"]:
        return False
    name = _text(food)
    starts = group.get("name_starts")
    if starts and not any(food.name.startswith(prefix) for prefix in starts):
        return False
    required = group.get("require_any")
    if required and not any(word in name for word in required):
        return False
    return not any(word in name for word in group.get("exclude", ()))


class Candidates:
    """The foods the generator may use for one user, grouped by meal component."""

    def __init__(self, user: User, survey):
        allergy_words: list[str] = []
        diet_words: list[str] = []
        avoided_names: list[str] = []
        favorite_ids: set[int] = set()
        available_ids: set[int] = set()
        avoided_ids: set[int] = set()
        if survey is not None:
            for allergen in Allergen.objects.filter(pk__in=survey.allergies.all()):
                allergy_words += allergen.match_keywords
            for diet in DietaryRestriction.objects.filter(pk__in=survey.dietary_restrictions.all()):
                diet_words += diet.excluded_keywords
            for food in survey.avoided_ingredients.all():
                avoided_ids.add(food.pk)
                avoided_names.append(food.name.split(",")[0].strip().lower())
            favorite_ids = set(survey.favorite_foods.values_list("pk", flat=True))
            available_ids = set(survey.available_foods.values_list("pk", flat=True))
        self.favorite_ids = favorite_ids
        self.available_ids = available_ids
        excluded_words = tuple(allergy_words + diet_words + avoided_names)

        categories = {c for g in GROUPS.values() for c in g["categories"]}
        foods = foods_visible_to(user).filter(calories_kcal__gt=0).filter(
            category__in=categories
        ) | foods_visible_to(user).filter(source=Food.Source.CUSTOM, calories_kcal__gt=0)
        self.groups: dict[str, list[Food]] = {name: [] for name in GROUPS}
        for food in foods.only(
            "id", "name", "category", "source", "calories_kcal", "protein_g", "carbs_g", "fat_g"
        ):
            # Whole words, so "ears" never rules out "pears".
            if food.pk in avoided_ids or matches_any_keyword(food, NEVER_WORDS):
                continue
            if excluded_words and matches_any_keyword(food, excluded_words):
                continue
            for name, group in GROUPS.items():
                # The user's own favorite/available foods may fill a component of their own
                # category even if their name is not on the usual list.
                preferred = food.pk in favorite_ids or food.pk in available_ids
                if _in_group(food, group) or (preferred and food.category in group["categories"]):
                    self.groups[name].append(food)


class Generator:
    def __init__(self, user: User, week_start, survey, daily_kcal: int, protein_focus: bool):
        self.user = user
        self.survey = survey
        self.daily_kcal = daily_kcal
        self.protein_focus = protein_focus
        self.rng = random.Random(f"{user.pk}:{week_start.isoformat()}")
        self.candidates = Candidates(user, survey)
        self.used: dict[int, int] = {}
        # Importance comes from the CURRENT goals (UC12 may have changed them since the survey);
        # a goal type the user removed counts as 0. Before any goals exist, the survey decides.
        from apps.progress.models import GoalType  # avoid a circular import

        goals = {g.goal_type: g.importance for g in user.goals.filter(is_active=True)}
        if goals:
            new_foods = goals.get(GoalType.NEW_FOODS, 0)
            taste = goals.get(GoalType.TASTE, 0)
        else:
            new_foods = survey.new_foods_importance if survey else 2
            taste = survey.taste_importance if survey else 2
        # More variety when trying new foods matters; stronger pull to favorites when taste does.
        self.repeat_penalty = 1 + new_foods * 1.5
        self.favorite_weight = 4 * (1 + taste / 5)
        self.available_weight = 3.0

    def slots(self) -> list[Slot]:
        structure = (self.survey.meal_structure if self.survey else None) or []
        if not structure:
            return [Slot(n, t, self.daily_kcal * share) for n, t, share in DEFAULT_SLOTS]
        slots = [
            Slot(
                s["name"],
                s.get("meal_type", "other"),
                (s["calories_min"] + s["calories_max"]) / 2,
                s["calories_min"],
                s["calories_max"],
                {
                    macro: (s.get(f"{macro}_min"), s.get(f"{macro}_max"))
                    for macro in MACRO_FIELDS
                    if s.get(f"{macro}_min") is not None or s.get(f"{macro}_max") is not None
                },
            )
            for s in structure
        ]
        # Scale the user's meals to the daily target; keep each inside its range when possible,
        # but the day as a whole must reach the target (which is never below the floor).
        total = sum(s.calories for s in slots) or 1
        for s in slots:
            scaled = s.calories * self.daily_kcal / total
            s.calories = min(max(scaled, s.min_kcal or 0), s.max_kcal or scaled)
        shortfall = self.daily_kcal - sum(s.calories for s in slots)
        if shortfall > 0:
            for s in slots:
                s.calories += shortfall * s.calories / (sum(x.calories for x in slots) or 1)
        return slots

    def _choose(self, group: str) -> tuple[Food, str] | None:
        foods = self.candidates.groups.get(group) or []
        if not foods and group in FALLBACK_GROUPS:
            # e.g. vegan breakfast: no dairy or eggs, so a plant protein instead.
            group = FALLBACK_GROUPS[group]
            foods = self.candidates.groups.get(group) or []
        if group == "main_protein" and self.protein_focus:
            dense = [f for f in foods if (f.protein_g or 0) >= HIGH_PROTEIN_G_PER_100G]
            foods = dense or foods
        if not foods:
            return None
        weights = []
        for food in foods:
            weight = 1.0
            if food.pk in self.candidates.favorite_ids:
                weight *= self.favorite_weight
            if food.pk in self.candidates.available_ids:
                weight *= self.available_weight
            weight /= self.repeat_penalty ** self.used.get(food.pk, 0)
            weights.append(weight)
        food = self.rng.choices(foods, weights=weights, k=1)[0]
        self.used[food.pk] = self.used.get(food.pk, 0) + 1
        return food, group

    def meal(self, slot: Slot) -> list[Pick]:
        components = MEAL_COMPONENTS.get(slot.meal_type, MEAL_COMPONENTS["other"])
        if self.protein_focus and slot.meal_type in ("lunch", "dinner"):
            components = [("vegetable", 0.12), ("main_protein", 0.55), ("starch", 0.33)]
        picks: list[Pick] = []
        remaining = slot.calories
        for i, (group, share) in enumerate(components):
            chosen = self._choose(group)
            if chosen is None:
                continue
            food, used_group = chosen
            low, high = GROUPS[used_group]["grams"]
            # The last component fills what the others left (within its limits).
            kcal = remaining if i == len(components) - 1 else slot.calories * share
            grams = kcal * 100 / float(food.calories_kcal)
            grams = max(low, min(high, round(grams / 5) * 5))
            remaining -= grams * float(food.calories_kcal) / 100
            picks.append(Pick(food, Decimal(grams), used_group))
        if slot.macros:
            fit_macros(picks, slot.macros)
        return picks

    def day(self, slots: list[Slot]) -> list[list[Pick]]:
        """One day's meals, then a top-up so the day lands close to the calorie target."""
        meals = [self.meal(slot) for slot in slots]
        top_up(meals, self.daily_kcal)
        # The top-up resizes everything, so put meals with macro ranges back inside them; then
        # balance the day's calories using only the meals that have no macro ranges.
        for slot, picks in zip(slots, meals, strict=True):
            if slot.macros:
                fit_macros(picks, slot.macros, MAX_STRETCH)
        free = [picks for slot, picks in zip(slots, meals, strict=True) if not slot.macros]
        if free and len(free) < len(meals):
            fixed = sum(_amount(p, "calories_kcal") for m in meals if m not in free for p in m)
            top_up(free, self.daily_kcal - fixed)
        return meals


def _amount(pick: Pick, field: str) -> float:
    return float(getattr(pick.food, field) or 0) * float(pick.grams) / 100


def _set_grams(pick: Pick, grams: float, stretch: float = 1.0) -> None:
    low, high = GROUPS[pick.group]["grams"]
    pick.grams = Decimal(max(low, min(high * stretch, round(grams / 5) * 5)))


def fit_macros(picks: list[Pick], macros: dict[str, tuple], stretch: float = 1.0) -> None:
    """Best effort: move each meal toward the user's macro ranges (UC4 meal structure) by
    resizing the food richest in that macro, within its portion limits."""
    for macro, (low, high) in macros.items():
        field = MACRO_FIELDS[macro]
        current = sum(_amount(p, field) for p in picks)
        target = low if low is not None and current < low else None
        if target is None and high is not None and current > high:
            target = high
        if target is None:
            continue
        richest = max(picks, key=lambda p: float(getattr(p.food, field) or 0), default=None)
        density = float(getattr(richest.food, field) or 0) if richest else 0
        if not density:
            continue
        change = (target - current) * 100 / density
        _set_grams(richest, float(richest.grams) + change, stretch)


TOP_UP_TOLERANCE = 0.02  # aim for the calorie target +/- 2%
MAX_STRETCH = 1.4  # a top-up may exceed a food's usual portion limit by up to 40%


def top_up(meals: list[list[Pick]], target_kcal: float) -> None:
    """Scale the day's portions so its calories land within 2% of the target. Portions grow or
    shrink together (keeping each meal's balance), within each food's portion limits; if that
    is not enough, they may grow up to 40% past the usual limit."""
    picks = [pick for meal in meals for pick in meal]
    for stretch in (1.0, MAX_STRETCH):
        total = sum(_amount(p, "calories_kcal") for p in picks)
        if not total or abs(total - target_kcal) <= target_kcal * TOP_UP_TOLERANCE:
            return
        factor = target_kcal / total
        for pick in picks:
            _set_grams(pick, float(pick.grams) * factor, stretch)


def generate(user: User, week_start, survey, daily_kcal: int, protein_focus: bool):
    """Yields (day_of_week, position, slot, picks) for the whole week."""
    generator = Generator(user, week_start, survey, daily_kcal, protein_focus)
    slots = generator.slots()
    for day in range(7):
        for position, (slot, picks) in enumerate(zip(slots, generator.day(slots), strict=True)):
            yield day, position, slot, picks
