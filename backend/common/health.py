"""Health and safety rules the whole app must follow (domain requirements).

Every number here comes from a public health source, cited next to it. Change a value only with
a new source, and update ARCHITECTURE.md ("Health and safety rules") at the same time.
Services that set goals, calorie targets or generate plans MUST use these helpers.
"""

from datetime import date
from decimal import Decimal

# --- Who may use the app --------------------------------------------------------------------
# 18+: the app is built on calorie counting and deficits, which the American Academy of
# Pediatrics advises against for adolescents ("Preventing Obesity and Eating Disorders in
# Adolescents", Pediatrics, 2016). (US law, COPPA, alone would only require 13+.)
MINIMUM_AGE = 18

# --- Weight loss ----------------------------------------------------------------------------
# CDC: people who lose about 1-2 lb per week are more likely to keep it off.
# https://www.cdc.gov/healthy-weight-growth/losing-weight
MAX_WEIGHT_LOSS_KG_PER_WEEK = Decimal("0.9")  # 2 lb = 0.907 kg
# NIH/NIDDK: diets of 800 kcal/day or less are very-low-calorie diets, for medical supervision
# only. Typical low-calorie diets: 1,000-1,200 kcal/day (women), 1,200-1,600 (men).
# https://pubmed.ncbi.nlm.nih.gov/8345648/
VERY_LOW_CALORIE_DIET_KCAL = 800
# The app never plans below the LOWER end of those low-calorie-diet ranges.
CALORIE_FLOOR_KCAL = {"female": 1000, "male": 1200, "unspecified": 1200}
# Recommended daily calorie change for a weight goal: a 250-500 kcal deficit or surplus (the
# app's starting suggestion; a 500 kcal/day deficit is about 1 lb a week). Users may set their
# own target, but only within the limits below.
RECOMMENDED_CALORIE_CHANGE_KCAL = (250, 500)
# Largest daily deficit a user may choose: the CDC's 2 lb (0.9 kg) a week, at about 7,700 kcal
# per kg of body weight (0.9 x 7700 / 7 = 990).
MAX_DAILY_DEFICIT_KCAL = 990
# Largest daily surplus a user may choose. Not a published limit: it keeps typos (e.g. an extra
# zero) out of the plan.
MAX_DAILY_SURPLUS_KCAL = 1000
# CDC adult BMI categories: underweight is below 18.5.
# https://www.cdc.gov/bmi/adult-calculator/bmi-categories.html
UNDERWEIGHT_BMI = Decimal("18.5")

# --- Protein --------------------------------------------------------------------------------
# RDA for healthy adults: 0.8 g/kg/day. ISSN position stand (2017): 1.4-2.0 g/kg/day for people
# who exercise and want to build or keep muscle. https://www.ncbi.nlm.nih.gov/pmc/articles/PMC5477153/
PROTEIN_RDA_G_PER_KG = Decimal("0.8")
PROTEIN_MUSCLE_G_PER_KG = (Decimal("1.4"), Decimal("2.0"))
# Highest custom protein target: the same ISSN position stand notes intakes of 2.3-3.1 g/kg of
# fat-free mass may help keep muscle during a calorie deficit; nothing higher is suggested.
PROTEIN_MAX_G_PER_KG = Decimal("3.1")

# --- Balanced meals -------------------------------------------------------------------------
# Acceptable Macronutrient Distribution Ranges for adults (National Academies, Dietary Reference
# Intakes; used by the Dietary Guidelines for Americans): share of daily calories.
# https://www.dietaryguidelines.gov/ (Appendix: Macronutrient distribution)
MACRO_RANGES = {
    "protein_g": (Decimal("0.10"), Decimal("0.35")),
    "carbs_g": (Decimal("0.45"), Decimal("0.65")),
    "fat_g": (Decimal("0.20"), Decimal("0.35")),
}
KCAL_PER_GRAM = {"protein_g": 4, "carbs_g": 4, "fat_g": 9}

# --- Messages the app must show ---------------------------------------------------------------
NOT_MEDICAL_ADVICE = (
    "This app gives general nutrition information, not medical advice. Talk to a healthcare "
    "provider before changing your diet, especially if you have a medical condition."
)
ALLERGEN_DISCLAIMER = (
    "Allergen and diet filtering is best effort: generic foods do not list allergens. Always "
    "check ingredients yourself."
)
PREGNANCY_MESSAGE = (
    "Weight-loss goals are not available during pregnancy or breastfeeding. Please talk to your "
    "healthcare provider about your nutrition needs."
)


def age_on(birth_date: date, today: date) -> int:
    """Age in whole years on `today`."""
    had_birthday = (today.month, today.day) >= (birth_date.month, birth_date.day)
    return today.year - birth_date.year - (0 if had_birthday else 1)


def is_adult(birth_date: date, today: date) -> bool:
    return age_on(birth_date, today) >= MINIMUM_AGE


def bmi(weight_kg: Decimal, height_cm: Decimal) -> Decimal:
    height_m = Decimal(height_cm) / 100
    return (Decimal(weight_kg) / (height_m * height_m)).quantize(Decimal("0.1"))


def calorie_floor(sex: str) -> int:
    """The lowest daily calorie target the app may ever set or plan for."""
    return CALORIE_FLOOR_KCAL.get(sex, CALORIE_FLOOR_KCAL["unspecified"])


def safe_calorie_target(proposed_kcal: int, sex: str) -> int:
    """Clamp any computed daily calorie target to the floor (never a very-low-calorie diet)."""
    return max(int(proposed_kcal), calorie_floor(sex))


def weight_loss_blocked_reason(
    *, weight_kg: Decimal, height_cm: Decimal, pregnant_or_breastfeeding: bool
) -> str | None:
    """Why this user may NOT choose a weight-loss goal, or None if they may."""
    if pregnant_or_breastfeeding:
        return PREGNANCY_MESSAGE
    if bmi(weight_kg, height_cm) < UNDERWEIGHT_BMI:
        return (
            "Weight-loss goals are not available when your BMI is below 18.5 (underweight). "
            "Please talk to a healthcare provider."
        )
    return None


def calorie_target_limits(maintenance_kcal: int, sex: str, loss_blocked: bool) -> tuple[int, int]:
    """The lowest and highest daily calorie target a user may choose for themselves.

    Never below the calorie floor or a deficit faster than 0.9 kg (2 lb) a week; no deficit at
    all when weight loss is not allowed (underweight, pregnancy or breastfeeding).
    """
    low = maintenance_kcal if loss_blocked else maintenance_kcal - MAX_DAILY_DEFICIT_KCAL
    return max(low, calorie_floor(sex)), maintenance_kcal + MAX_DAILY_SURPLUS_KCAL


def protein_target_limits(weight_kg: Decimal) -> tuple[int, int]:
    """The lowest (adult RDA) and highest (ISSN) daily protein target, in grams."""
    weight = Decimal(weight_kg)
    return int(round(weight * PROTEIN_RDA_G_PER_KG)), int(round(weight * PROTEIN_MAX_G_PER_KG))
