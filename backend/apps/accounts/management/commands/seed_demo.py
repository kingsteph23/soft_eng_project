"""Demo data: a demo user with about three weeks of history, plus shared recipes.

    docker compose exec backend python manage.py seed_demo

Needs the USDA SR Legacy foods (see README, "USDA food data"). Running it again deletes and
recreates the demo user, so the demo always starts from the same state. Other users are never
touched. Log in with the email and password printed at the end (test values, local use only).
"""

import random
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.foods.models import Allergen, Food, Recipe, RecipeIngredient
from apps.mealplans import services as mealplans
from apps.mealplans.models import MealItem
from apps.onboarding.services import submit_survey
from apps.progress import services as progress
from apps.progress.models import Goal, GoalType, MaintenanceEstimate, WeightEntry
from common.weeks import local_today, week_start_of

DEMO_EMAIL = "demo@mealprep.test"
DEMO_PASSWORD = "demo-password-2026"
HISTORY_DAYS = 20

# Shared Recipe Database entries (is_shared): (name, servings, minutes, instructions, lines)
# Each line: (start of the USDA food name, grams for the whole recipe).
SHARED_RECIPES = [
    (
        "Chicken, rice and broccoli bowl",
        2,
        25,
        "Roast the chicken, cook the rice, steam the broccoli, and divide between two bowls.",
        [
            ("Chicken, broilers or fryers, breast, meat only, cooked, roasted", 300),
            ("Rice, white, long-grain, regular, enriched, cooked", 400),
            ("Broccoli, cooked, boiled, drained, without salt", 200),
        ],
    ),
    (
        "Overnight oats with berries",
        1,
        5,
        "Mix the oats and yogurt, top with blueberries, and refrigerate overnight.",
        [
            ("Cereals, oats, regular and quick, not fortified, dry", 50),
            ("Yogurt, Greek, plain, nonfat", 170),
            ("Blueberries, raw", 75),
        ],
    ),
    (
        "Salmon with sweet potato and asparagus",
        2,
        35,
        "Bake the salmon and sweet potato at 200 C (400 F); steam the asparagus.",
        [
            ("Fish, salmon, Atlantic, farmed, cooked, dry heat", 300),
            ("Sweet potato, cooked, baked in skin, flesh, without salt", 400),
            ("Asparagus, cooked, boiled, drained", 200),
        ],
    ),
    (
        "Black bean tacos",
        2,
        15,
        "Warm the beans and tortillas; top with tomato and lettuce.",
        [
            ("Beans, black, mature seeds, cooked, boiled, without salt", 300),
            ("Tortillas, ready-to-bake or -fry, corn", 120),
            ("Tomatoes, red, ripe, raw", 120),
            ("Lettuce, cos or romaine, raw", 60),
        ],
    ),
]


def find_food(prefix: str) -> Food | None:
    return (
        Food.objects.filter(source=Food.Source.USDA, name__startswith=prefix)
        .order_by("name")
        .first()
    )


class Command(BaseCommand):
    help = "Create a demo user with three weeks of history, and shared recipes."

    @transaction.atomic
    def handle(self, *args, **options):
        # The demo password is public (it is in this file), so never create it on a real server.
        if not settings.DEBUG:
            raise CommandError(
                "seed_demo only runs in development (DEBUG=True), never in production."
            )
        if not Food.objects.filter(source=Food.Source.USDA).exists():
            raise CommandError("Import the USDA foods first (README, 'USDA food data').")
        rng = random.Random(42)
        self.seed_shared_recipes()

        User.objects.filter(email=DEMO_EMAIL).delete()
        joined = timezone.now() - timedelta(days=HISTORY_DAYS)
        user = User.objects.create_user(
            email=DEMO_EMAIL,
            password=DEMO_PASSWORD,
            display_name="Demo",
            date_of_birth=joined.date().replace(year=joined.year - 28),
            timezone="America/New_York",
        )
        User.objects.filter(pk=user.pk).update(date_joined=joined)
        user.refresh_from_db()

        today = local_today(user.timezone)
        first_day = today - timedelta(days=HISTORY_DAYS)
        favorites = [
            f
            for f in (
                find_food("Chicken, broilers or fryers, breast, meat only, cooked, roasted"),
                find_food("Rice, brown, long-grain, cooked"),
                find_food("Bananas, raw"),
            )
            if f
        ]
        submit_survey(
            user,
            {
                "weight_change_importance": 4,
                "muscle_change_importance": 3,
                "daily_vitamins_importance": 2,
                "new_foods_importance": 3,
                "taste_importance": 3,
                "sex": "male",
                "height_cm": Decimal("178"),
                "weight_kg": Decimal("86.0"),
                "activity_level": "moderate",
                "pregnant_or_breastfeeding": False,
                "allergies": list(Allergen.objects.filter(code="peanuts")),
                "dietary_restrictions": [],
                "avoided_ingredients": [],
                "favorite_foods": favorites,
                "available_foods": [],
                "meal_structure": [],
                "planning_mode": User.PlanningMode.AUTOMATIC,
                "weight_direction": "lose",
                "weekly_rate_kg": Decimal("0.45"),  # a 500 kcal/day deficit
            },
        )

        # History: the survey was "taken" on the day the account was created.
        user.weight_entries.all().delete()
        user.goals.update(created_at=joined)
        Goal.objects.filter(user=user, goal_type=GoalType.WEIGHT_CHANGE).update(
            target_value=Decimal("80.0")
        )
        estimate = progress.latest_maintenance(user)
        week = week_start_of(first_day)
        while week < week_start_of(today):
            MaintenanceEstimate.objects.get_or_create(
                user=user, week_start=week, defaults={"calories_kcal": estimate.calories_kcal}
            )
            mealplans.generate_week(user, week)
            week += timedelta(days=7)
        user.last_processed_week = week_start_of(today)
        user.save(update_fields=["last_processed_week"])

        # Weigh-ins every 2-3 days, trending down about 0.5 kg a week.
        weight = Decimal("86.0")
        day = first_day
        while day <= today:
            WeightEntry.objects.create(
                user=user,
                weight_kg=weight,
                recorded_at=timezone.make_aware(
                    timezone.datetime.combine(day, timezone.datetime.min.time())
                    + timedelta(hours=7, minutes=30)
                ),
            )
            weight -= Decimal(str(round(rng.uniform(0.05, 0.25), 2)))
            day += timedelta(days=rng.choice((2, 3)))

        # Check off most of the food on past days; skip two days entirely (shown as incomplete
        # on the calendar) and log today's breakfast only.
        skipped = {first_day + timedelta(days=5), first_day + timedelta(days=13)}
        items = MealItem.objects.filter(meal__plan__user=user, meal__plan__is_preset=False)
        for item in items.select_related("meal__plan"):
            item_day = mealplans.item_date(item)
            if item_day < first_day or item_day > today or item_day in skipped:
                continue
            if item_day == today and item.meal.meal_type != "breakfast":
                continue
            if item_day == today or rng.random() < 0.85:
                item.checked_at = timezone.now() - (today - item_day)
                item.save(update_fields=["checked_at"])
        day = first_day
        while day <= today:
            progress.recalculate(user, day)
            day += timedelta(days=1)

        self.seed_personal_extras(user)
        self.stdout.write(
            self.style.SUCCESS(
                f"Demo user ready. Log in at http://localhost:5173 with\n"
                f"  email:    {DEMO_EMAIL}\n  password: {DEMO_PASSWORD}"
            )
        )

    def seed_shared_recipes(self):
        for name, servings, minutes, instructions, lines in SHARED_RECIPES:
            foods = [(find_food(prefix), grams) for prefix, grams in lines]
            if any(food is None for food, _ in foods):
                self.stderr.write(f"Skipped recipe {name!r}: a food is missing.")
                continue
            recipe, created = Recipe.objects.get_or_create(
                name=name,
                is_shared=True,
                owner=None,
                defaults={
                    "servings": servings,
                    "prep_time_minutes": minutes,
                    "instructions": instructions,
                },
            )
            if created:
                RecipeIngredient.objects.bulk_create(
                    RecipeIngredient(recipe=recipe, food=food, quantity_g=grams, position=i)
                    for i, (food, grams) in enumerate(foods)
                )

    def seed_personal_extras(self, user: User):
        """One custom food, one private recipe and one weekly preset, for UC7/UC8 demos."""
        from apps.foods.services import create_custom_food, save_recipe

        shake = create_custom_food(
            user,
            {
                "name": "Protein shake",
                "brand": "Homemade",
                "calories_kcal": Decimal("45"),
                "protein_g": Decimal("8"),
                "carbs_g": Decimal("2"),
                "fat_g": Decimal("0.5"),
                "portions": [{"description": "1 bottle", "gram_weight": Decimal("330")}],
            },
        )
        banana = find_food("Bananas, raw")
        if banana:
            save_recipe(
                user,
                {
                    "name": "Post-workout shake",
                    "servings": 1,
                    "prep_time_minutes": 2,
                    "instructions": "Blend the shake with the banana.",
                    "ingredients": [
                        {"food": shake, "quantity_g": Decimal("330")},
                        {"food": banana, "quantity_g": Decimal("120")},
                    ],
                },
            )
        this_week = mealplans.get_or_create_week_plan(
            user, week_start_of(local_today(user.timezone))
        )
        mealplans.save_weekly_preset(user, this_week, "Cutting week")
