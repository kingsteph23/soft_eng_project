"""Automatic meal plan generation (UC4 for the first week, UC5 for every later week).

How a week is built (bounded work, no external API, well within the 4-second NFR):

1. Options, loaded once: every FNDDS food whose USDA category has a role (foods/roles.py:
   main dish, protein, grain, vegetable, fruit, dairy, drink, snack, treat), the user's shared
   and own recipes (as main dishes), and the user's favorite and available foods. Each option
   has a TYPICAL PORTION from USDA's household portions ("1 burrito", "1 cup").
2. Safety first (hard filters): anything matching the user's allergies, diets or avoided
   ingredients is removed, checking the food's name, its category AND its ingredient list
   (a dish's name often hides milk or wheat). Treats are only used when a meal has a Treat
   group. Administrators can exclude single foods (Food.exclude_from_plans).
3. Each meal follows the user's meal structure: groups with a min-max count, e.g. lunch =
   1-2 main dishes + 1-2 sides (defaults in foods/roles.py when the user did not customize).
4. For each meal, about 30 candidate meals are built (random counts within the ranges, foods
   picked by weighted chance: favorites and available foods more likely, foods used this week
   less likely) and portions are sized between half and double a typical portion to hit the
   meal's calories. Each candidate gets a SCORE (calorie fit, macro ranges, portion sizes,
   favorites, variety, protein when muscle matters) and a good one is kept. Nothing reasonable
   is thrown away: a food that cannot fit one meal can still fit another.
5. The day is then scaled so its calories land within about 2% of the target (never below the
   calorie floor: the target comes from progress.services.active_calorie_target).

Randomness is seeded with the user and the week, so the same week always gives the same plan.
"""

import math
import random
import re
from dataclasses import dataclass, field
from decimal import Decimal
from itertools import accumulate

from django.db.models import Prefetch

from apps.accounts.models import User
from apps.foods.models import (
    Allergen,
    DietaryRestriction,
    Food,
    FoodIngredient,
    FoodPortion,
    Rating,
    Recipe,
    RecipeIngredient,
)
from apps.foods.naming import best_portion, same_food_key
from apps.foods.roles import (
    CATEGORY_ROLES,
    CATEGORY_WEIGHTS,
    DEFAULT_GROUPS,
    GRAIN,
    MAIN,
    NOT_AS_EATEN,
    PROTEIN,
    SIDE,
    SIDE_MIX,
    role_of,
    roles_for_group,
)
from apps.foods.services import foods_visible_to, recipes_visible_to, text_matches_keywords
from common.health import KCAL_PER_GRAM, MACRO_RANGES

# Used when the user did not describe their own meals: (name, meal type, share of the day)
DEFAULT_SLOTS = [
    ("Breakfast", "breakfast", 0.25),
    ("Lunch", "lunch", 0.32),
    ("Dinner", "dinner", 0.33),
    ("Snack", "snack", 0.10),
]
MACROS = ("protein_g", "carbs_g", "fat_g")
MEAL_TYPES = ("breakfast", "lunch", "dinner", "snack")
PORTION_RANGE = (0.5, 2.0)  # half to double a typical portion
TOP_UP_RANGE = (0.4, 2.5)  # a little more room when balancing the whole day
TOP_UP_TOLERANCE = 0.02
ATTEMPTS = 30  # candidate meals tried per meal slot
GOOD_ENOUGH = 0.10  # pick at random among candidates scoring within this of the best
MAX_REDRAWS = 6
# How a user's star rating changes a food's chance of being suggested (1 star: never).
STAR_WEIGHT = {2: 0.3, 3: 1.0, 4: 2.5, 5: 5.0}
# Foods the user has not rated, in a category they rated: (category average / 3) squared,
# kept between these limits, so liking several burritos makes other burritos likelier.
CATEGORY_LEARNING = (0.4, 2.0)
BREAKFAST_WORDS = re.compile(
    r"\b(oat|oats|oatmeal|pancakes?|waffles?|eggs?|omelets?|toast|cereal|granola|smoothie|"
    r"yogurt|breakfast)\b",
    re.I,
)
FOOD_FIELDS = (
    "id",
    "name",
    "category",
    "source",
    "usda_data_type",
    "calories_kcal",
    "protein_g",
    "carbs_g",
    "fat_g",
)


@dataclass
class Option:
    """Something that can fill one place in a meal, with nutrition for a TYPICAL portion."""

    key: str
    name: str
    role: str
    meals: tuple
    grams: float
    kcal: float
    protein_g: float
    carbs_g: float
    fat_g: float
    weight: float = 1.0  # favorites and available foods are more likely
    favorite: bool = False
    food: Food | None = None
    portion_id: int | None = None
    recipe: Recipe | None = None
    lines: list = field(default_factory=list)  # recipe: [(food, grams per serving, portion_id)]
    portions: list = field(default_factory=list)  # household measures, to show the amount
    variety_key: str = ""  # versions of the same food share it (counted once for variety)

    def __post_init__(self):
        self.variety_key = self.variety_key or self.key


@dataclass(eq=False)
class Choice:
    option: Option
    mult: float = 1.0  # times the typical portion

    def amount(self, macro: str) -> float:
        value = self.option.kcal if macro == "calories_kcal" else getattr(self.option, macro)
        return value * self.mult


@dataclass
class Slot:
    name: str
    meal_type: str
    calories: float
    groups: list
    min_kcal: float | None = None
    max_kcal: float | None = None
    macros: dict = field(default_factory=dict)


@dataclass
class Pick:
    """One planned food, ready to become a MealItem."""

    food: Food
    grams: Decimal
    portion_id: int | None = None
    recipe: Recipe | None = None


# --- 1-2. Loading the options, with the safety filters -------------------------------------


def _typical_portion(rows: list[dict]) -> tuple[float, int | None]:
    """USDA's "Quantity not specified" portion is the amount typically eaten; otherwise the
    first household portion of a sensible size; otherwise 100 g."""
    for row in rows:
        if "not specified" in row["description"].lower():
            return float(row["gram_weight"]), row["id"]
    sensible = [r for r in rows if 20 <= float(r["gram_weight"]) <= 500]
    if sensible:
        row = min(sensible, key=lambda r: r["position"])
        return float(row["gram_weight"]), row["id"]
    return 100.0, None


class Options:
    """Everything this user's plans may use, grouped by role and meal type."""

    def __init__(self, user: User, survey):
        self.favorite_ids: set[int] = set()
        self.available_ids: set[int] = set()
        self.avoided_ids: set[int] = set()
        words: list[str] = []
        if survey is not None:
            for allergen in Allergen.objects.filter(pk__in=survey.allergies.all()):
                words += allergen.match_keywords
            for diet in DietaryRestriction.objects.filter(pk__in=survey.dietary_restrictions.all()):
                words += diet.excluded_keywords
            for food in survey.avoided_ingredients.all():
                self.avoided_ids.add(food.pk)
                words.append(food.name.split(",")[0].strip().lower())
            self.favorite_ids = set(survey.favorite_foods.values_list("pk", flat=True))
            self.available_ids = set(survey.available_foods.values_list("pk", flat=True))
        self.excluded_words = tuple(words)

        chosen = self.favorite_ids | self.available_ids
        visible = foods_visible_to(user).filter(calories_kcal__gt=0, exclude_from_plans=False)
        foods = list(
            (
                visible.filter(usda_data_type="survey_fndds_food", category__in=CATEGORY_ROLES)
                | visible.filter(pk__in=chosen)
            ).only(*FOOD_FIELDS)
        )
        lines = RecipeIngredient.objects.select_related("food").order_by("position", "id")
        recipes = list(recipes_visible_to(user).prefetch_related(Prefetch("ingredients", lines)))
        ids = {f.pk for f in foods} | {
            line.food_id for r in recipes for line in r.ingredients.all()
        }

        portions: dict[int, list[dict]] = {}
        for row in FoodPortion.objects.filter(food_id__in=ids).values(
            "food_id", "id", "description", "gram_weight", "position"
        ):
            portions.setdefault(row["food_id"], []).append(row)
        self._ingredient_text: dict[int, list[str]] = {}
        self._ingredient_ids: dict[int, set[int]] = {}
        for row in FoodIngredient.objects.filter(food_id__in=ids).values(
            "food_id", "description", "ingredient_id"
        ):
            self._ingredient_text.setdefault(row["food_id"], []).append(row["description"])
            if row["ingredient_id"]:
                self._ingredient_ids.setdefault(row["food_id"], set()).add(row["ingredient_id"])

        # Ratings: 1 star = never suggest; others change the chance (STAR_WEIGHT).
        self.food_stars: dict[int, int] = {}
        self.recipe_stars: dict[int, int] = {}
        for row in Rating.objects.filter(user=user).values("food_id", "recipe_id", "stars"):
            if row["food_id"]:
                self.food_stars[row["food_id"]] = row["stars"]
            else:
                self.recipe_stars[row["recipe_id"]] = row["stars"]
        by_category: dict[str, list[int]] = {}
        for category, food_id in Food.objects.filter(pk__in=self.food_stars).values_list(
            "category", "pk"
        ):
            by_category.setdefault(category, []).append(self.food_stars[food_id])
        self.category_average = {c: sum(v) / len(v) for c, v in by_category.items()}

        self.options: list[Option] = []
        for food in foods:
            role = role_of(food)
            if role is None or not self.is_safe(food) or self.food_stars.get(food.pk) == 1:
                continue
            name = food.name.lower()
            if food.usda_data_type == "survey_fndds_food" and any(w in name for w in NOT_AS_EATEN):
                continue
            grams, portion_id = _typical_portion(portions.get(food.pk, []))
            option = self._food_option(food, role, grams, portion_id)
            option.portions = portions.get(food.pk, [])
            # Versions of the same food (USDA lists some twice) all stay available, but count
            # as one food for variety, so a day never gets both.
            if food.source == Food.Source.USDA:
                option.variety_key = same_food_key(food.name)
            self.options.append(option)
        for recipe in recipes:
            option = self._recipe_option(recipe)
            if option is not None:
                self.options.append(option)
        self._pools: dict[tuple, tuple[list[Option], list[float]]] = {}

    def is_safe(self, food: Food) -> bool:
        """Allergies, diets and avoided ingredients: name, category AND ingredient list."""
        if food.pk in self.avoided_ids:
            return False
        if self._ingredient_ids.get(food.pk, set()) & self.avoided_ids:
            return False
        if not self.excluded_words:
            return True
        text = " ".join([food.name, food.category, *self._ingredient_text.get(food.pk, [])])
        return not text_matches_keywords(text, self.excluded_words)

    def _food_option(self, food: Food, role: tuple, grams: float, portion_id) -> Option:
        factor = grams / 100
        weight = CATEGORY_WEIGHTS.get(food.category, 1.0)
        stars = self.food_stars.get(food.pk)
        if stars:
            weight *= STAR_WEIGHT.get(stars, 1.0)
        elif food.category in self.category_average:
            low, high = CATEGORY_LEARNING
            weight *= min(high, max(low, (self.category_average[food.category] / 3) ** 2))
        if food.pk in self.favorite_ids:
            weight *= 6
        if food.pk in self.available_ids:
            weight *= 3
        return Option(
            key=f"f{food.pk}",
            name=food.name,
            role=role[0],
            meals=role[1],
            grams=grams,
            kcal=float(food.calories_kcal) * factor,
            protein_g=float(food.protein_g or 0) * factor,
            carbs_g=float(food.carbs_g or 0) * factor,
            fat_g=float(food.fat_g or 0) * factor,
            weight=weight,
            favorite=food.pk in self.favorite_ids or (stars or 0) >= 4,
            food=food,
            portion_id=portion_id,
        )

    def _recipe_option(self, recipe: Recipe) -> Option | None:
        lines = list(recipe.ingredients.all())
        stars = self.recipe_stars.get(recipe.pk)
        if not lines or stars == 1 or not all(self.is_safe(line.food) for line in lines):
            return None
        servings = max(recipe.servings, 1)
        totals = dict.fromkeys(("calories_kcal", *MACROS), 0.0)
        for line in lines:
            for macro in totals:
                value = float(getattr(line.food, macro) or 0)
                totals[macro] += value * float(line.quantity_g) / 100
        if totals["calories_kcal"] <= 0:
            return None
        meals = ("breakfast",) if BREAKFAST_WORDS.search(recipe.name) else ("lunch", "dinner")
        return Option(
            key=f"r{recipe.pk}",
            name=recipe.name,
            role=MAIN,
            meals=meals,
            grams=sum(float(line.quantity_g) for line in lines) / servings,
            kcal=totals["calories_kcal"] / servings,
            protein_g=totals["protein_g"] / servings,
            carbs_g=totals["carbs_g"] / servings,
            fat_g=totals["fat_g"] / servings,
            # The user's own recipes come up more often; ratings change the chance too.
            weight=(2.0 if recipe.owner_id else 1.0) * STAR_WEIGHT.get(stars or 3, 1.0),
            favorite=(stars or 0) >= 4,
            recipe=recipe,
            lines=[
                (line.food, float(line.quantity_g) / servings, line.portion_id) for line in lines
            ],
        )

    def pool(self, group: str, meal_type: str) -> tuple[list[Option], list[float]]:
        """Options for one group in one meal type, with cumulative weights for fast picking."""
        key = (group, meal_type)
        if key not in self._pools:
            roles = roles_for_group(group)
            meal = meal_type if meal_type in MEAL_TYPES else "snack"
            options = [o for o in self.options if o.role in roles and meal in o.meals]
            if not options:  # a group this meal type rarely has: allow any meal type
                options = [o for o in self.options if o.role in roles]
            self._pools[key] = (options, list(accumulate(o.weight for o in options)))
        return self._pools[key]


# --- 3-5. Building meals and days --------------------------------------------------------------


def _log(x: float) -> float:
    return abs(math.log(x)) if x > 0 else 10.0


class Generator:
    def __init__(self, user: User, week_start, survey, daily_kcal: int, protein_focus: bool):
        self.daily_kcal = daily_kcal
        self.survey = survey
        self.protein_focus = protein_focus
        self.rng = random.Random(f"{user.pk}:{week_start.isoformat()}")
        self.options = Options(user, survey)
        self.used: dict[str, int] = {}
        # Importance comes from the CURRENT goals (UC12 may have changed them since the survey).
        from apps.progress.models import GoalType  # avoid a circular import

        goals = {g.goal_type: g.importance for g in user.goals.filter(is_active=True)}
        if goals:
            new_foods = goals.get(GoalType.NEW_FOODS, 0)
            taste = goals.get(GoalType.TASTE, 0)
        else:
            new_foods = survey.new_foods_importance if survey else 2
            taste = survey.taste_importance if survey else 2
        self.repeat_penalty = 1 + new_foods * 1.5  # more variety when trying new foods matters
        self.favorite_bonus = 0.1 + taste * 0.08  # favorites score better when taste matters

    def slots(self) -> list[Slot]:
        structure = (self.survey.meal_structure if self.survey else None) or []
        if not structure:
            return [
                Slot(name, kind, self.daily_kcal * share, meal_groups(None, kind))
                for name, kind, share in DEFAULT_SLOTS
            ]
        slots = [
            Slot(
                s["name"],
                s.get("meal_type", "other"),
                (s["calories_min"] + s["calories_max"]) / 2,
                meal_groups(s.get("groups"), s.get("meal_type", "other")),
                s["calories_min"],
                s["calories_max"],
                {
                    macro: (s.get(f"{macro}_min"), s.get(f"{macro}_max"))
                    for macro in MACROS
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
            current = sum(x.calories for x in slots) or 1
            for s in slots:
                s.calories += shortfall * s.calories / current
        return slots

    def _draw(self, group: str, meal_type: str, taken: set[str]) -> Option | None:
        options, cumulative = self.options.pool(group, meal_type)
        if not options:
            return None
        option = None
        for _ in range(MAX_REDRAWS):
            option = self.rng.choices(options, cum_weights=cumulative, k=1)[0]
            if option.variety_key in taken:
                continue
            # Foods already used this week are accepted less often.
            if self.rng.random() < 1 / (
                self.repeat_penalty ** self.used.get(option.variety_key, 0)
            ):
                return option
        return option if option is not None and option.variety_key not in taken else None

    def _side_role(self, meal_type: str, in_meal: list[Option], asked: set[str]) -> str | None:
        """The kind of side to add: by the meal's side mix, never a kind already in the meal,
        and no grain when the meal already has a starchy main dish."""
        mix = dict(SIDE_MIX.get(meal_type, SIDE_MIX["other"]))
        roles_in_meal = {o.role for o in in_meal}
        starchy = any(
            o.role in (MAIN, GRAIN) and o.carbs_g * 4 > 0.45 * max(o.kcal, 1) for o in in_meal
        )
        for role in list(mix):
            if (role in roles_in_meal or (role == GRAIN and starchy)) and role not in asked:
                del mix[role]
        if not mix:
            return None
        roles = list(mix)
        return self.rng.choices(roles, weights=[mix[r] for r in roles], k=1)[0]

    def _counts(self, slot: Slot) -> list[tuple[str, int]]:
        """Random counts within each group's range, following the meal rules: at least one
        food, at least one main dish or protein when the meal lists them, and "main 0-1,
        protein 0-1" means one or the other."""
        core = [g for g in slot.groups if g[0] in (MAIN, PROTEIN)]
        for _ in range(12):
            counts = [(g, self.rng.randint(low, high)) for g, low, high in slot.groups]
            core_count = sum(n for g, n in counts if g in (MAIN, PROTEIN))
            if sum(n for _, n in counts) == 0 or (core and core_count == 0):
                continue
            if len(core) == 2 and all(low == 0 for _, low, _ in core) and core_count > 1:
                continue
            # Main dishes and proteins first, so sides can be chosen to go with them.
            return sorted(counts, key=lambda c: c[0] not in (MAIN, PROTEIN))
        first = next((g for g, _, high in slot.groups if high > 0), slot.groups[0][0])
        return [(first, 1)]

    def _candidate(self, slot: Slot) -> list[Choice]:
        taken: set[str] = set()
        choices: list[Choice] = []
        asked = {g for g, _, _ in slot.groups if g != SIDE}  # kinds the user asked for directly
        for group, count in self._counts(slot):
            for _ in range(count):
                pool = group
                if group == SIDE:
                    pool = self._side_role(slot.meal_type, [c.option for c in choices], asked)
                    if pool is None:
                        continue
                option = self._draw(pool, slot.meal_type, taken)
                if option is not None:
                    taken.add(option.variety_key)
                    choices.append(Choice(option))
        size_portions(choices, slot.calories, PORTION_RANGE)
        if slot.macros:
            fit_macros(choices, slot.macros, PORTION_RANGE)
        return choices

    def score(self, choices: list[Choice], slot: Slot) -> float:
        """Lower is better."""
        if not choices:
            return math.inf
        kcal = sum(c.amount("calories_kcal") for c in choices)
        score = 3 * abs(kcal - slot.calories) / max(slot.calories, 1)
        for macro, (low, high) in slot.macros.items():
            value = sum(c.amount(macro) for c in choices)
            if low is not None and value < low:
                score += (low - value) / max(low, 1)
            if high is not None and value > high:
                score += (value - high) / max(high, 1)
        score += 0.15 * sum(_log(c.mult) for c in choices)  # prefer near-typical portions
        score += (
            0.25
            * sum(self.used.get(c.option.variety_key, 0) for c in choices)
            / self.repeat_penalty
        )
        score -= self.favorite_bonus * sum(c.option.favorite for c in choices)
        # Balanced meals score better (Acceptable Macronutrient Distribution Ranges); this is a
        # preference, never a rule. Meals with the user's own macro ranges follow those instead.
        if kcal and not slot.macros and slot.meal_type != "snack":
            for macro, (low, high) in MACRO_RANGES.items():
                share = sum(c.amount(macro) for c in choices) * KCAL_PER_GRAM[macro] / kcal
                score += 4 * (max(0.0, float(low) - share) + max(0.0, share - float(high)))
        # Two foods of the same kind in one meal (e.g. two rice dishes) are less appealing.
        categories = [c.option.food.category for c in choices if c.option.food is not None]
        score += 0.3 * (len(categories) - len(set(categories)))
        if self.protein_focus and slot.meal_type in ("breakfast", "lunch", "dinner") and kcal:
            share = sum(c.amount("protein_g") for c in choices) * 4 / kcal
            score += max(0.0, 0.25 - share) * 4  # aim for 25%+ of calories from protein
        return score

    def meal(self, slot: Slot) -> list[Choice]:
        scored = []
        for _ in range(ATTEMPTS):
            choices = self._candidate(slot)
            scored.append((self.score(choices, slot), choices))
        best = min(score for score, _ in scored)
        good = [choices for score, choices in scored if score <= best + GOOD_ENOUGH]
        chosen = self.rng.choice(good)
        for choice in chosen:
            self.used[choice.option.variety_key] = self.used.get(choice.option.variety_key, 0) + 1
        return chosen

    def day(self, slots: list[Slot]) -> list[list[Choice]]:
        meals = [self.meal(slot) for slot in slots]
        everything = [c for meal in meals for c in meal]
        size_portions(everything, self.daily_kcal, TOP_UP_RANGE, TOP_UP_TOLERANCE)
        # Put meals with macro ranges back inside them, then balance the day with the others.
        for slot, choices in zip(slots, meals, strict=True):
            if slot.macros:
                fit_macros(choices, slot.macros, TOP_UP_RANGE)
        free = [c for slot, m in zip(slots, meals, strict=True) if not slot.macros for c in m]
        if free and len(free) < len(everything):
            fixed = sum(c.amount("calories_kcal") for c in everything if c not in free)
            size_portions(free, self.daily_kcal - fixed, TOP_UP_RANGE, TOP_UP_TOLERANCE)
        return meals


def meal_groups(groups, meal_type: str) -> list[tuple[str, int, int]]:
    """The user's groups for a meal, or the default for its meal type."""
    if groups:
        return [(g["group"], g["min"], g["max"]) for g in groups if g["max"] > 0]
    return DEFAULT_GROUPS.get(meal_type, DEFAULT_GROUPS["other"])


def size_portions(choices: list[Choice], target: float, bounds: tuple, tolerance=0.01) -> None:
    """Scale portions together toward `target` kcal; foods at a limit stop, the rest go on."""
    low, high = bounds
    for _ in range(4):
        total = sum(c.amount("calories_kcal") for c in choices)
        if not total or abs(total - target) <= target * tolerance:
            return
        growing = target > total
        free = [c for c in choices if (c.mult < high if growing else c.mult > low)]
        if not free:
            return
        free_total = sum(c.amount("calories_kcal") for c in free)
        if free_total <= 0:
            return
        factor = (target - (total - free_total)) / free_total
        for c in free:
            c.mult = min(high, max(low, c.mult * factor))


def fit_macros(choices: list[Choice], macros: dict, bounds: tuple) -> None:
    """Best effort: move the meal toward its macro ranges by resizing the food richest in each
    macro (within portion limits)."""
    low_bound, high_bound = bounds
    for macro, (low, high) in macros.items():
        current = sum(c.amount(macro) for c in choices)
        target = low if low is not None and current < low else None
        if target is None and high is not None and current > high:
            target = high
        if target is None or not choices:
            continue
        richest = max(choices, key=lambda c: getattr(c.option, macro) / max(c.option.kcal, 1))
        per_portion = getattr(richest.option, macro)
        if per_portion:
            new = richest.mult + (target - current) / per_portion
            richest.mult = min(high_bound, max(low_bound, new))


def to_picks(choices: list[Choice]) -> list[Pick]:
    picks = []
    for choice in choices:
        option = choice.option
        if option.recipe is not None:
            for food, grams, portion_id in option.lines:
                amount = Decimal(str(round(max(grams * choice.mult, 1), 1)))
                picks.append(Pick(food, amount, portion_id, option.recipe))
        else:
            grams = max(5, round(option.grams * choice.mult / 5) * 5)
            # Remember the household measure that describes the amount best ("1 burrito").
            shown = best_portion(option.portions, grams)
            if shown:
                # A clean count of the measure (1, 1 1/2, 2 cups), not 0.98 of a cup.
                weight = float(shown["gram_weight"])
                count = max(0.25, round(grams / weight * 4) / 4)
                grams = round(count * weight, 1)
            picks.append(Pick(option.food, Decimal(str(grams)), shown["id"] if shown else None))
    return picks


def generate(user: User, week_start, survey, daily_kcal: int, protein_focus: bool):
    """Yields (day_of_week, position, slot, picks) for the whole week."""
    generator = Generator(user, week_start, survey, daily_kcal, protein_focus)
    slots = generator.slots()
    for day in range(7):
        for position, (slot, choices) in enumerate(zip(slots, generator.day(slots), strict=True)):
            yield day, position, slot, to_picks(choices)
