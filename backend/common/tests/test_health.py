from datetime import date
from decimal import Decimal

from common import health


def test_age_counts_birthdays():
    assert health.age_on(date(2008, 11, 28), date(2026, 11, 27)) == 17  # birthday tomorrow
    assert health.age_on(date(2008, 11, 27), date(2026, 11, 27)) == 18  # birthday today
    assert not health.is_adult(date(2008, 11, 28), date(2026, 11, 27))
    assert health.is_adult(date(2008, 11, 27), date(2026, 11, 27))


def test_calorie_target_never_goes_below_the_floor():
    assert health.safe_calorie_target(700, "female") == 1000
    assert health.safe_calorie_target(1100, "male") == 1200
    assert health.safe_calorie_target(900, "unspecified") == 1200
    assert health.safe_calorie_target(2100, "female") == 2100
    assert min(health.CALORIE_FLOOR_KCAL.values()) > health.VERY_LOW_CALORIE_DIET_KCAL


def test_weight_loss_is_blocked_when_underweight_or_pregnant():
    healthy = {"weight_kg": Decimal("70"), "height_cm": Decimal("175")}  # BMI 22.9
    underweight = {"weight_kg": Decimal("50"), "height_cm": Decimal("175")}  # BMI 16.3
    assert health.weight_loss_blocked_reason(**healthy, pregnant_or_breastfeeding=False) is None
    assert health.weight_loss_blocked_reason(**underweight, pregnant_or_breastfeeding=False)
    assert health.weight_loss_blocked_reason(**healthy, pregnant_or_breastfeeding=True)


def test_bmi():
    assert health.bmi(Decimal("70"), Decimal("175")) == Decimal("22.9")
