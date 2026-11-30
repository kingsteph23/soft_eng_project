"""UC10-UC14 and the UC5 calorie estimate update."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from apps.progress import services
from apps.progress.models import Goal, GoalBenefit, GoalProgress, GoalType, MaintenanceEstimate
from common.weeks import local_today, week_start_of

pytestmark = pytest.mark.django_db


@pytest.fixture
def goals(user):
    MaintenanceEstimate.objects.create(
        user=user, week_start=week_start_of(local_today(user.timezone)), calories_kcal=2500
    )
    return services.save_goals(
        user,
        [
            {"goal_type": GoalType.WEIGHT_CHANGE, "horizon": "long_term", "direction": "maintain"},
            {"goal_type": GoalType.DAILY_CALORIES, "horizon": "daily", "unit": "kcal"},
            {"goal_type": GoalType.DAILY_PROTEIN, "horizon": "daily", "unit": "g"},
        ],
    )


def test_maintenance_estimate_formula():
    # Mifflin-St Jeor for a 30-year-old man, 80 kg, 180 cm: 1780 kcal resting; x 1.2 sedentary
    kcal = services.estimate_maintenance_calories(
        age=30,
        sex="male",
        height_cm=Decimal(180),
        weight_kg=Decimal(80),
        activity_level="sedentary",
    )
    assert kcal == 2136


def test_goals_page(auth_client, goals):
    response = auth_client.get("/api/goals/")
    assert response.status_code == 200
    assert response.data["maintenance_calories_kcal"] == 2500
    assert {g["goal"]["goal_type"] for g in response.data["daily_goals"]} == {
        "daily_calories",
        "daily_protein",
    }
    assert response.data["random_benefit"] is not None  # seeded by migration


def test_record_weight_updates_history_and_progress(auth_client, user, goals):
    response = auth_client.post("/api/weights/", {"weight_kg": "80.5"}, format="json")
    assert response.status_code == 201
    assert auth_client.get("/api/weights/").data[0]["weight_kg"] == "80.50"
    weight_goal = Goal.objects.get(user=user, goal_type=GoalType.WEIGHT_CHANGE)
    assert GoalProgress.objects.get(goal=weight_goal).value == Decimal("80.50")


def test_update_goals_keeps_history_and_enforces_health_rules(auth_client, user, goals):
    new = [
        {
            "goal_type": "weight_change",
            "horizon": "long_term",
            "direction": "lose",
            "weekly_rate_kg": "1.5",
            "importance": 4,
        }
    ]
    assert auth_client.put("/api/goals/", {"goals": new}, format="json").status_code == 400

    new[0]["weekly_rate_kg"] = "0.5"
    response = auth_client.put("/api/goals/", {"goals": new}, format="json")
    assert response.status_code == 200, response.data
    active = Goal.objects.filter(user=user, is_active=True)
    # Calories and protein are always tracked, even if left out.
    assert {g.goal_type for g in active} == {"weight_change", "daily_calories", "daily_protein"}
    assert Goal.objects.filter(user=user, is_active=False).count() == 3
    calories = active.get(goal_type="daily_calories")
    assert calories.target_value == 2500 - 550


def test_calendar_starts_at_account_creation(auth_client, user):
    days = auth_client.get("/api/calendar/").data["days"]
    assert len(days) == 1 and days[0]["complete"] is False


def test_weekly_estimate_moves_toward_observed_intake(user, monkeypatch):
    week = week_start_of(local_today(user.timezone)) - timedelta(days=7)
    MaintenanceEstimate.objects.create(user=user, week_start=week, calories_kcal=2500)
    # Ate 2000 kcal on 5 days and weight did not change: observed maintenance is 2000.
    monkeypatch.setattr(
        "apps.mealplans.services.eaten_totals_by_date",
        lambda u, s, e: {s + timedelta(days=i): {"calories_kcal": Decimal(2000)} for i in range(5)},
    )
    start = timezone.make_aware(timezone.datetime.combine(week, timezone.datetime.min.time()))
    for offset in (0, 6):
        user.weight_entries.create(weight_kg=80, recorded_at=start + timedelta(days=offset))
    new = services.update_maintenance_estimate(user, week)
    assert new.week_start == week + timedelta(days=7)
    assert new.calories_kcal == 2500 - 125  # 25% of the 500 kcal gap


def test_benefits_cite_sources():
    assert GoalBenefit.objects.exists()
    assert all(b.source_url.startswith("https://") for b in GoalBenefit.objects.all())


@pytest.mark.parametrize(
    ("sex", "pregnant", "born", "iron", "calcium"),
    [
        ("female", False, (1990, 1, 1), 18, 1000),  # 19-50
        ("female", False, (2008, 6, 1), 15, 1300),  # 18: NIH's 14-18 group
        ("male", False, (1950, 1, 1), 8, 1200),  # 71+
        ("female", True, (1990, 1, 1), 27, 1000),  # higher of pregnancy (27) and lactation (9)
        ("unspecified", False, (1990, 1, 1), 18, 1000),  # higher of male (8) and female (18)
    ],
)
def test_vitamin_targets_follow_nih_by_age_and_sex(user, sex, pregnant, born, iron, calcium):
    from datetime import date

    from apps.onboarding.models import SurveyResponse

    user.date_of_birth = date(*born)
    user.save()
    SurveyResponse.objects.create(
        user=user,
        sex=sex,
        height_cm=165,
        weight_kg=60,
        activity_level="light",
        planning_mode="manual",
        pregnant_or_breastfeeding=pregnant,
    )
    targets = services.nutrient_targets_for(user, date(2026, 11, 30))
    assert len(targets) == 16
    assert targets[1089] == iron and targets[1087] == calcium


def test_goals_page_lists_each_vitamin_lowest_first(auth_client, user, goals):

    from apps.foods.models import Food, FoodNutrient, Nutrient
    from apps.mealplans.models import Meal, MealItem, MealPlan
    from apps.onboarding.models import SurveyResponse

    SurveyResponse.objects.create(
        user=user,
        sex="male",
        height_cm=180,
        weight_kg=80,
        activity_level="light",
        planning_mode="manual",
    )
    vitamin_c = Nutrient.objects.create(usda_id=1162, name="Vitamin C", unit_name="MG")
    orange = Food.objects.create(source=Food.Source.USDA, name="Orange", calories_kcal=47)
    FoodNutrient.objects.create(food=orange, nutrient=vitamin_c, amount=Decimal("53.2"))
    today = local_today(user.timezone)
    plan = MealPlan.objects.create(user=user, week_start=week_start_of(today))
    meal = Meal.objects.create(plan=plan, day_of_week=today.weekday(), name="Snack")
    item = MealItem.objects.create(meal=meal, food=orange, quantity_g=100)
    auth_client.post(f"/api/meal-items/{item.pk}/check/", {"checked": True}, format="json")

    vitamins = auth_client.get("/api/goals/").json()["vitamins"]
    assert len(vitamins) == 16
    c = next(v for v in vitamins if v["name"] == "Vitamin C")
    assert c["eaten"] == "53.20" and c["target"] == "90.00" and c["percent"] == "59.11"
    percents = [float(v["percent"]) for v in vitamins]
    assert percents == sorted(percents)  # lowest first


def test_history_shows_calories_protein_and_vitamin_averages(auth_client, user, goals):
    from apps.foods.models import Food, FoodNutrient, Nutrient
    from apps.mealplans.models import Meal, MealItem, MealPlan
    from apps.onboarding.models import SurveyResponse

    SurveyResponse.objects.create(
        user=user,
        sex="male",
        height_cm=180,
        weight_kg=80,
        activity_level="light",
        planning_mode="manual",
    )
    vitamin_c = Nutrient.objects.create(usda_id=1162, name="Vitamin C", unit_name="MG")
    orange = Food.objects.create(
        source=Food.Source.USDA, name="Orange", calories_kcal=47, protein_g=1
    )
    FoodNutrient.objects.create(food=orange, nutrient=vitamin_c, amount=Decimal("53.2"))
    today = local_today(user.timezone)
    yesterday = today - timedelta(days=1)
    for day in (today, yesterday):
        plan, _ = MealPlan.objects.get_or_create(user=user, week_start=week_start_of(day))
        meal = Meal.objects.create(plan=plan, day_of_week=day.weekday(), name="Snack")
        MealItem.objects.create(meal=meal, food=orange, quantity_g=100, checked_at=timezone.now())

    data = auth_client.get("/api/history/?days=7").json()
    assert len(data["days"]) == 7 and data["logged_days"] == 1  # today counts once it is over
    assert data["days"][-1]["calories_kcal"] == "47.0" and data["days"][0]["logged"] is False
    c = next(v for v in data["vitamins"] if v["name"] == "Vitamin C")
    assert c["average_eaten"] == "53.20" and c["days_below_half"] == 0
    assert len(auth_client.get("/api/history/?days=30").json()["days"]) == 30
