# Architecture

**Pattern: Model-View-Controller with a service layer, in a client-server setup.**
React is the View, Django REST Framework views are the Controllers, Django models (MySQL) are
the Model. Business logic shared by several use cases lives in a **service layer**, which the
controllers and the weekly **scheduler** both call.

## 1. The big picture

```mermaid
flowchart TD
    Browser["Browser<br/>React app (VIEW)"]
    Proxy["Nginx (production)<br/>Vite dev server (development)"]
    subgraph Django["Django + DRF, run by Gunicorn in production"]
        Controllers["Controllers<br/>apps/*/views.py"]
        Services["Services<br/>apps/*/services.py"]
        Models["Models<br/>apps/*/models.py"]
    end
    DB[("MySQL 8.4<br/>one central database")]
    Scheduler["Scheduler container<br/>supercronic, hourly<br/>manage.py run_weekly_update"]
    Import["USDA import<br/>manage.py import_fdc"]
    USDA[/"USDA FoodData Central<br/>CSV downloads"/]

    Browser -- "JSON over HTTPS, session cookie" --> Proxy
    Proxy -- "/api/..." --> Controllers
    Controllers --> Services --> Models --> DB
    Scheduler --> Services
    USDA -. "downloaded once" .-> Import --> DB
```

| MVC role | In this project | Rule |
|---|---|---|
| **View** | React pages in `frontend/src/pages/` | Shows data and collects input. Talks to the backend only through `frontend/src/api/endpoints.ts`. |
| **Controller** | `views.py` in each Django app | Thin: check the input with a serializer, call one service function, return JSON. No business logic. |
| **Service** | `services.py` in each Django app | All business logic: calculations, plan generation, anything shared between use cases. |
| **Model** | `models.py` in each Django app | Data and its rules (fields, constraints). Stored in MySQL through the Django ORM. |

Why the service layer: UC13 Recalculate Progress is triggered by four other use cases (UC5, UC9,
UC12, UC14) and the scheduler has no controller at all. Keeping that logic in one service function
means it is written once and called from everywhere.

## 2. Code layout

```
backend/
  config/          settings.py (all from environment variables), urls.py
  common/          shared code: health rules, week/timezone helpers, request timing
  apps/
    accounts/      UC1 Register, UC2 Log In, settings, password and email changes, password
                   reset, delete account; seed_demo command (demo data, development only)
    onboarding/    UC3 Select Planning Mode, UC4 Dietary Survey, meal structure
    foods/         food database (USDA), UC8 Save Custom Preset, recipes; import_fdc command;
                   roles.py (what part of a meal each USDA category can be)
    mealplans/     UC6 View, UC7 Edit, UC9 Log Eaten Food; generator.py (automatic plans)
    progress/      UC10, UC11, UC12, UC13 Recalculate Progress, UC14 Record Body Weight,
                   calorie estimates and targets, vitamin targets
    scheduling/    UC5 Run Weekly Plan Update; run_weekly_update command
  scheduler/crontab   the hourly schedule
frontend/src/
  api/             client.ts (fetch + CSRF), endpoints.ts (every endpoint), types.ts (JSON shapes)
  auth/            AuthContext (who is signed in), RequireAuth (protected pages)
  components/      Layout (navigation), FoodPicker (food search), FoodDetails,
                   MealStructureEditor, ui.tsx (shared pieces)
  utils/           format.ts (units, dates in the user's timezone, nutrition math), health.ts
  pages/           one page per screen in the state diagram
```

Each Django app has the same files: `models.py`, `serializers.py` (request/response formats),
`views.py` (controllers), `urls.py`, `services.py`, `admin.py`, `tests/`.

## 3. Use cases → code

| Use case | Endpoint | Service function | Status |
|---|---|---|---|
| UC1 Register | `POST /api/auth/register/` | (Django auth) | **Working** |
| UC2 Log In | `POST /api/auth/login/`, `POST /api/auth/logout/`, `GET/PATCH /api/auth/me/` | (Django auth) | **Working** |
| Change password / email (Settings) | `POST /api/auth/change-password/`, `POST /api/auth/change-email/` | `accounts.services.change_password`, `change_email` | **Working** |
| Forgot password | `POST /api/auth/password-reset/`, `POST /api/auth/password-reset/confirm/` | `accounts.services.send_password_reset`, `reset_password` | **Working** |
| Delete account (privacy) | `POST /api/auth/delete-account/` | (cascading delete) | **Working** |
| UC3 Select Planning Mode | part of `POST /api/survey/` | `onboarding.services.submit_survey` | **Working** |
| UC4 Take Dietary Survey | `GET/POST /api/survey/` | `onboarding.services.submit_survey` | **Working** |
| UC4 meal structure (also in Settings) | `GET/PUT /api/survey/meal-structure/` | `onboarding.services.save_meal_structure` | **Working** |
| UC5 Run Weekly Plan Update | none (scheduler) | `scheduling.services.run_weekly_update` | **Working** (`run_weekly_update --user EMAIL` runs it now, for demos) |
| UC6 View Meal Plan | `GET /api/meal-plans/week/?week_start=` | `mealplans.services.daily_totals` | **Working** |
| UC7 Edit Meal Plan | `PUT /api/meal-plans/{id}/`, `POST /api/meal-plans/{id}/apply-preset/`, `POST /api/meals/{id}/insert-recipe/`, `GET/POST /api/weekly-presets/` | `mealplans.services.update_plan`, `apply_weekly_preset`, `insert_recipe`, `save_weekly_preset` | **Working** |
| New Plan (state diagram) | `POST /api/meal-plans/{id}/generate/` | `mealplans.services.generate_week` | **Working** |
| UC8 Save Custom Preset | `POST /api/foods/`, `PUT /api/foods/{id}/`, `DELETE /api/foods/{id}/` (archive), `POST /api/recipes/`, `PUT/DELETE /api/recipes/{id}/` | `foods.services.create_custom_food`, `update_custom_food`, `archive_custom_food`, `save_recipe`, `archive_recipe` | **Working** |
| Food Database | `GET /api/foods/?search=`, `GET /api/foods/{id}/` (with portions, ingredients, nutrients) | `foods.services.search_foods` | **Working** (USDA import too; versions of the same food are grouped, never merged) |
| Star ratings | `GET/PUT /api/ratings/` | `foods.services.rate` | **Working** (plans learn from them) |
| Recipe Database | `GET /api/recipes/?search=`, `GET /api/recipes/{id}/` | `foods.services.recipes_visible_to` | **Working** |
| Survey choices | `GET /api/allergens/`, `GET /api/dietary-restrictions/` | (reference lists) | **Working** |
| UC9 Log Eaten Food | `POST /api/meal-items/{id}/check/` | `mealplans.services.set_item_checked` | **Working** |
| UC10 View Goals and Progress | `GET /api/goals/` (includes each vitamin and mineral, and the target limits) | `progress.services.goals_page`, `vitamin_breakdown` | **Working** |
| Goals over time (UC10/UC13) | `GET /api/history/?days=7\|30` | `progress.services.history` | **Working** |
| UC11 View Progress Calendar | `GET /api/calendar/?start=&end=` | `progress.services.calendar` → `mealplans.services.completed_days` | **Working** |
| UC12 Update Goals | `PUT /api/goals/` | `progress.services.update_goals` | **Working** |
| UC13 Recalculate Progress | none (triggered) | `progress.services.recalculate` | **Working** |
| UC14 Record Body Weight | `GET/POST /api/weights/` | `progress.services.record_weight` | **Working** |

Every use case is implemented and tested (`pytest`). The exact request and response formats
are in the live API docs at <http://localhost:8000/api/docs/> and in `frontend/src/api/types.ts`.

**How the automatic plan is built** (`mealplans/generator.py`, `foods/roles.py`):

1. **What can be planned:** every USDA FNDDS food (foods as people actually eat them) whose
   category has a *role* in `foods/roles.py`: main dish, protein, grain, vegetable, fruit, dairy,
   drink, snack or treat, plus the meals it suits. One table of USDA's 172 categories replaces
   food-by-food lists: about 4,200 foods are eligible. Not planned on purpose: baby food,
   formula, water, alcohol, fats, sauces, condiments, sugar, diet drinks, powders and USDA recipe
   parts ("as ingredient", "pie filling"...). The user's own recipes (UC8) and shared recipes
   are main dishes; favorite and available foods are always eligible. Admins can exclude a single
   food (`Food.exclude_from_plans`, admin panel).
2. **Safety (hard rules):** allergies, diets and avoided ingredients are checked against each
   food's name, category **and ingredient list** (289 dishes hide milk in their ingredients but
   not their name). Treats only appear in meals where the user adds a Treat group.
3. **The user's meal structure:** each meal lists food groups with a min-max count, e.g.
   lunch = Main dish 1-2 + Side 1-2 (Side = vegetable, fruit, grain or dairy). Defaults per meal
   type live in `DEFAULT_GROUPS`; users change them in the survey or in Settings at any time
   (`GET/PUT /api/survey/meal-structure/`).
4. **Ratings:** 1 star = never suggested; 2 = rarely; 4-5 = more often and treated like a
   favorite. Unrated foods in a category the user rated are nudged by that category's average,
   so liking several burritos makes other burritos likelier (`STAR_WEIGHT`, `CATEGORY_LEARNING`).
5. **Score, don't discard:** for each meal about 30 candidate meals are built (counts within the
   ranges; foods by weighted chance; sides chosen to suit the meal, never two of the same kind or
   a second starch unless asked) and sized in USDA household portions (half to double a typical
   portion). Each gets a score: calorie fit, the user's macro ranges, near-typical portions,
   favorites, variety, protein when muscle matters, and a balanced-meal preference (fat 20-35%,
   carbs 45-65%, protein 10-35% of calories; a preference, never a rule). A good one is kept.
6. **The day** is balanced to the calorie target (never below the floor); amounts are then
   rounded to whole quarters of a household measure, so days land within about 3%.

Seeded by user and week (reproducible); about 0.17 s per week. A quality report on 20 test users
(diets, allergies, 1,000-4,100 kcal, custom structures) found no safety or group-range
violations, every day within about 3% of its target, and average days inside the balanced ranges.

**Design-document details covered:** UC4 meal structure with calorie *and* optional
protein/carbs/fat ranges per meal (the generator resizes foods to fit them); UC6 any food in the
plan opens its details, including a USDA dish's ingredients; UC7 reorder meals (▲▼), insert a
recipe or a weekly preset; UC12 goals and their importance, plus the user's own calorie and
protein targets (or the recommended ones, which then follow the weekly estimate); UC14 weight
with a date of entry; state diagram "New Plan" = an empty week offers *Generate automatically /
Use a weekly preset / Start blank* (`POST /api/meal-plans/{id}/generate/`).

**Calorie estimate:** Mifflin-St Jeor resting energy x an activity factor (1.2 to 1.9), at the
survey (UC4). Every Monday (UC5) it moves 25% of the way toward the maintenance observed from
eaten calories and weight change (7,700 kcal per kg), by at most 150 kcal, and only with enough
data (4+ logged days and two weigh-ins 3+ days apart).

**Triggers (who calls UC13):** `set_item_checked` (UC9), `update_goals` (UC12), `record_weight`
(UC14) and the weekly update (UC5) each finish by calling `progress.services.recalculate(user)`.

## 4. Data model

One MySQL database for everyone. **Shared** rows (USDA foods, shared recipes, reference lists)
are readable by every user and edited only by administrators. **Private** rows belong to one
user, are only ever queried for that user, and are deleted with the account.

```mermaid
erDiagram
    User ||--o{ SurveyResponse : "takes (history kept)"
    User ||--o{ Goal : "has (history kept)"
    User ||--o{ WeightEntry : records
    User ||--o{ MaintenanceEstimate : "one per week"
    User ||--o{ MealPlan : "one per week, plus weekly presets"
    User |o--o{ Food : "owns custom foods"
    User |o--o{ Recipe : "owns private recipes"
    SurveyResponse }o--o{ Allergen : allergies
    SurveyResponse }o--o{ DietaryRestriction : restrictions
    SurveyResponse }o--o{ Food : "favourite, available, avoided"
    Goal ||--o{ GoalProgress : "one row per day"
    MealPlan ||--o{ Meal : "slots by day"
    Meal ||--o{ MealItem : contains
    MealItem }o--|| Food : "is"
    MealItem }o--o| FoodPortion : "picked portion"
    MealItem }o--o| Recipe : "copied from"
    Recipe ||--o{ RecipeIngredient : contains
    RecipeIngredient }o--|| Food : "is"
    Food ||--o{ FoodPortion : "household measures"
    Food ||--o{ FoodIngredient : "USDA dish ingredients"
    FoodIngredient }o--o| Food : "ingredient (by USDA code)"
    Food ||--o{ FoodNutrient : "vitamins and minerals"
    FoodNutrient }o--|| Nutrient : "is"
    Food |o--o| Food : "previous version"
```

| Table | Shared or private | Holds |
|---|---|---|
| `User` | private | email (unique login), optional `display_name` (not unique), `date_of_birth` (18+, set at registration), timezone, unit display preference, planning mode, `last_processed_week`. Password stored as an Argon2id hash (see section 6). |
| `SurveyResponse` | private | one row per survey taken (UC4): goal importances, sex, height, weight, activity level, pregnant or breastfeeding, links to allergens, diets and foods, meal structure (meals, calorie and macro ranges, food groups with min-max counts), planning mode. Age is computed from the date of birth. |
| `Food` | **both** | USDA foods (`source=usda`, never an owner) and custom foods (`source=custom`, `owner`, optional `brand`). The 7 main values per 100 g as columns. `usda_code`, `is_archived`, `previous_version`, `exclude_from_plans` (admins) |
| `FoodNutrient`, `Nutrient` | shared | 18 tracked vitamins, minerals, saturated fat and cholesterol, per 100 g |
| `FoodPortion` | both | household measures ("1 cup, chopped" = 125 g): from USDA, or defined for a custom food |
| `FoodIngredient` | shared | ingredients of USDA mixed dishes (FNDDS) with gram weights, linked by USDA code |
| `Recipe`, `RecipeIngredient` | **both** | the Recipe Database: shared recipes (`is_shared`, admin-written) and users' private recipes (UC8); instructions, servings, prep time |
| `Allergen`, `DietaryRestriction` | shared | the survey's fixed choices (9 major US allergens, 7 diets) |
| `MealPlan`, `Meal`, `MealItem` | private | weeks and weekly presets; meals with a type; items in grams, the portion picked, the recipe copied from, and `checked_at` (UC9) |
| `Goal`, `GoalProgress` | private | goals and their history (weight goals also have a direction and a weekly rate; daily calorie and protein goals can hold the user's own target, `is_custom_target`); one progress row per goal per day (UC13) |
| `NutrientTarget` | shared | daily targets (RDA/AI) per vitamin/mineral, by sex, age range and life stage, from the NIH ODS fact sheets (154 rows, loaded by migration `progress/0004`; editable by admins). An `upper_limit` column exists but is left empty on purpose: most upper limits apply to supplements, not food |
| `WeightEntry`, `MaintenanceEstimate` | private | weight history; weekly calorie estimates |
| `GoalBenefit` | shared | the "why this goal matters" texts shown on the goals page (UC10) |
| `Rating` | private | a user's 1-5 stars for a food or a recipe (one per user per food/recipe) |

### What is taken from USDA FoodData Central (and why)

| Taken | Why | Not taken |
|---|---|---|
| **SR Legacy** foods (about 7,800 generic foods) | broad coverage; FNDDS ingredients refer to these | Foundation (few foods, near-duplicate names), Branded (store products, ingredients only as label text, about 3 GB) |
| **FNDDS** foods (foods as eaten, including mixed dishes) | "foods and their ingredients" | |
| Per food: name, category, USDA ids/codes | search, browsing, linking ingredients | lab methods, acquisition and sample records, footnotes |
| 7 main values: energy (1008), protein (1003), fat (1004), carbohydrate (1005), fiber (1079), total sugars (2000), sodium (1093) | plan totals, progress (UC6, UC7, UC13) | amino acids, individual fatty acids and sugars (about 90 of the 110 nutrients per food) |
| 18 micronutrients: vitamins A RAE, C, D, E, K, B1, B2, B3, B6, folate DFE, B12; calcium, iron, magnesium, potassium, zinc; saturated fat; cholesterol | the "daily vitamins" goal, health display | |
| household portions | the class diagram's serving size | |
| FNDDS ingredient lists (input foods) | what a dish is made of | |

Effect on speed: about 13,000 foods to search (milliseconds), daily totals read columns with no
joins, and about 18 nutrient rows per food instead of about 110.

### Key rules (enforced in the database where possible)

- **Identity:** users log in with their unique email; `display_name` is optional and may repeat.
  A user's email is never shown to other users. Future multi-user features refer to users by id.
- **Visibility:** a user sees shared rows plus their own private rows, never another user's.
  Always query through `foods.services.foods_visible_to(user)` and `recipes_visible_to(user)`.
  Shared-ness comes from `source` (foods) and `is_shared` (recipes), never from "owner is empty",
  so a private row can never become public by accident. The database guarantees that USDA foods
  and shared recipes have no owner.
- **Nothing stored twice:** the 7 main values live only on `Food`; vitamins and minerals only in
  `FoodNutrient`; "eaten" is only `MealItem.checked_at`; the user's current weight, planning mode
  and goals live only in `WeightEntry`, `User` and `Goal`. The survey keeps its own copy of the
  answers as a history record, as UC4 describes.
- **History stays correct:** custom foods and recipes are archived, not deleted. Editing the
  nutrition of a custom food that is already used creates a new version (`previous_version`) and
  archives the old one. Recipes are **copied** into meals (UC7), with `from_recipe` remembered.
- **Composition:** a recipe's nutrition is always computed from its ingredients. A USDA mixed
  dish keeps USDA's own nutrition (measured after cooking), and its ingredient list is shown for
  information. A simple custom food (for example takeout) has its own values, no ingredients.
- **Amounts are always grams** (`quantity_g`); the household measure the user (or the
  generator) chose is remembered in `portion_id` and shown as "1½ cups (360 g)". Generated
  amounts are whole quarters of a measure when the food has one.
- **Versions of the same food are grouped, never merged:** USDA lists some foods twice (SR Legacy
  and FNDDS) or with cosmetic name differences ("Bananas, raw" / "Banana, raw"). Every version
  keeps its own row and numbers; search shows them as one result with the other versions listed
  under it (`foods/naming.py same_food_key`), and plans count them as one food for variety.
  Differently named foods (apple pie, pumpkin pie) are never grouped.
  Nutrition is **per 100 g**, so an item contributes value x quantity_g / 100.
- **MealPlan:** at most one per user per week (`week_start` = that Monday). A weekly preset has
  `is_preset=True` and no `week_start`.
- **Eaten:** `MealItem.checked_at` is set when the user checks a food off (UC9). Only eaten items
  count toward progress, and a day is complete when at least one item is eaten (UC11, computed).
- **Progress:** one `GoalProgress` row per goal per day, updated in place on every recalculation.
- **Deleting an account** removes everything the user owns (`POST /api/auth/delete-account/`).
  Foods used in plans cannot be deleted on their own (`RESTRICT`); they are archived instead.
- **Allergen and diet filtering is best effort:** generic USDA foods have no allergen data, so
  the plan generator matches keywords (maintained by admins) against each food's name,
  category and ingredient list. The app must tell users to check ingredients themselves.
- All measurements are stored **metric** (kg, cm, g); `unit_system` only changes the display.
- Every table is editable by administrators in the Django admin panel.

## 5. Time and the weekly rollover (UC5)

- Every timestamp is stored in **UTC** (`USE_TZ = True`).
- "Today" and "this week" are always the **user's local** day and week. Use the helpers in
  `backend/common/weeks.py` (`local_today`, `week_start_of`, ...), never the server's clock.
- Weeks run **Monday to Sunday** and are identified by their Monday.
- **Rollover window: Monday 00:00-04:00 in the user's own timezone.** Changes from the weekly
  update happen only inside it, while users are normally asleep.
- The scheduler container runs `manage.py run_weekly_update` at the start of every hour (UTC).
  Each run processes only users inside their window whose new week is not processed yet:
  1. update the maintenance calorie estimate from the week that ended,
  2. automatic mode: generate the new week's plan; manual mode: create a blank week,
  3. recalculate progress (UC13),
  4. set `user.last_processed_week`.
  All four steps run in one database transaction, under a lock on the user's row.
- **Safe to run twice:** a user already marked for that week is skipped.
- **Failures retry:** a failed user is logged and left unmarked, so the next hourly run inside
  the window tries again (up to four tries). One user's failure never stops the others.

## 6. Login and security

- **Session login** (Django's built-in): an HttpOnly session cookie, plus a CSRF token that the
  frontend's API client sends on every request that changes data. React and the API are served
  from the same address (Vite in development, Nginx in production), which keeps this simple.
- Passwords are **hashed, never encrypted or stored as text**: Django's Argon2id hasher (OWASP's
  first choice), checked by Django's password validators. Older hashes upgrade automatically
  on the next login. Email is the unique login; users must be 18+ (date of birth).
- In production: HTTPS with secure cookies, MySQL never reachable from the internet, and the
  server's disk (database and backups) encrypted with AWS EBS encryption (see DEPLOY.md).
- **Account changes:** changing the password or email needs the current password; changing the
  password keeps this session signed in and signs out the user's other sessions.
- **Forgot password:** a one-time link is emailed (Django's signed tokens; it expires after
  2 hours, works once, and stops working if the password changes). The answer is the same
  whether or not the email has an account, so the form cannot reveal who uses the app. In
  development the email is printed in the backend log; in production it is sent through the
  SMTP service set in `.env.prod` (for example Amazon SES).
- Every endpoint requires login except register, login, password reset, csrf and health.
  Register, login and all password and account endpoints are rate-limited (20 per minute).
- **Administrators** use the Django admin panel. Its address comes from `DJANGO_ADMIN_URL`;
  production uses a hard-to-guess path. Admins can see users' data but never their passwords.
- Secrets live only in `.env` / `.env.prod`, which git ignores.

## 7. Health and safety rules (domain requirements)

All numbers live in `backend/common/health.py`, each with its source. The backend enforces
them; the frontend only explains them. Change a value only with a new source.

| Rule | Value | Source | Enforced where |
|---|---|---|---|
| Minimum age | **18+** (date of birth at registration) | AAP advises against dieting and calorie counting for adolescents ([2016 report](https://med.stanford.edu/news/all-news/2016/08/new-guidelines-offer-one-approach-to-prevent-teen-obesity-eating-disorders.html)); US law (COPPA) alone would require 13+ | registration |
| Weight-loss rate | at most **0.9 kg (2 lb) per week** | [CDC](https://www.cdc.gov/healthy-weight-growth/losing-weight) | `Goal.clean()`, goal serializer |
| Calorie floor | never below **1,000 kcal/day (female), 1,200 (male or unspecified)**; never a very-low-calorie diet (800 kcal or less) | NIH/NIDDK low-calorie-diet ranges and VLCD definition ([NIH](https://pubmed.ncbi.nlm.nih.gov/8345648/)) | `health.safe_calorie_target()`: every calorie target and generated plan |
| No weight loss when underweight | BMI below **18.5** | [CDC adult BMI](https://www.cdc.gov/bmi/adult-calculator/bmi-categories.html) | `health.weight_loss_blocked_reason()` |
| No weight loss when pregnant or breastfeeding | survey answer | general clinical guidance (talk to a provider) | `health.weight_loss_blocked_reason()` |
| Protein for muscle goals | **1.4-2.0 g/kg/day** (RDA 0.8 for everyone) | [ISSN position stand](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC5477153/) | plan generation, goal targets |
| Recommended calorie change (UC12) | a **250 or 500 kcal/day** deficit or surplus as the starting suggestion | team decision (500 kcal/day is about 1 lb a week) | `progress.services.calorie_target()` |
| A user's own calorie target | at least the calorie floor and no deficit beyond **990 kcal/day** (= 0.9 kg/week); no deficit at all when weight loss is not allowed; at most +1,000 kcal | the rules above | `health.calorie_target_limits()`, UC12 |
| A user's own protein target | **0.8-3.1 g/kg/day** | RDA; ISSN (2.3-3.1 g/kg of lean mass during a deficit) | `health.protein_target_limits()`, UC12 |
| Vitamin and mineral targets | 16 nutrients, by sex and age (18, 19-30/50, 51-70, 71+), pregnancy and lactation; the higher value when the survey cannot tell which applies | [NIH ODS fact sheets](https://ods.od.nih.gov/factsheets/list-VitaminsMinerals/) (RDA or AI tables) | `NutrientTarget` rows (migration `progress/0004`); upper limits not shown on purpose (they mostly apply to supplements) |
| Balanced meals | prefer fat **20-35%**, carbs **45-65%**, protein **10-35%** of calories | Acceptable Macronutrient Distribution Ranges (National Academies; [Dietary Guidelines](https://www.dietaryguidelines.gov/)) | plan generator score (a preference, never a rule; a user's own macro ranges come first) |
| Disclaimers | "not medical advice" on every page; allergen filtering is best effort | | frontend footer and registration page; survey and food pages |

## 8. Non-functional requirement: every action within 4 seconds

Phrased so it can be tested: *95% of user actions complete within 4 seconds, measured from
request to response, once the app has loaded.*

- Every response carries a `Server-Timing` header (visible in the browser's Network tab), and any
  request over `SLOW_REQUEST_MS` (default 1000 ms) is logged as a warning: watch
  `docker compose logs backend` for `Slow request`.
- Food data is local (imported), so no request ever waits on USDA's servers.
- Plan generation (`mealplans.services.generate_week`) runs inside UC4's request, so it uses a
  bounded algorithm: one query for the candidate foods, about 30 scored candidates per meal.
  Measured: about 0.17 s for a whole week.
- The weekly update runs in the background and is not part of this requirement.
- Measured on the production setup: a health check takes about 4 ms; all five containers together
  use about 390 MB of memory at idle.

## 9. Deployment

One AWS EC2 `t4g.small` (2 GB memory, no swap) runs the production Docker Compose file:
`web` (Nginx + React build), `backend` (Gunicorn, 3 workers), `scheduler`, `db` (MySQL, tuned
for low memory), and `db-backup` (nightly `mysqldump`, 7 days kept). See [DEPLOY.md](DEPLOY.md).

## 10. Decisions and reasons

| Decision | Why | Alternatives considered |
|---|---|---|
| MVC + service layer | MVC fits the many views of the same data (plan, goals, calendar); the service layer covers shared logic and the scheduler, which plain MVC does not | Plain MVC (would duplicate UC13 logic), layered architecture |
| Django 5.2 LTS | Supported until April 2028 | Django 6.x (shorter support) |
| MySQL 8.4 | Long-term-support release; 8.0 has reached end of life | MySQL 8.0 |
| USDA data imported from CSV | No runtime dependency on USDA, no API rate limit (1,000 requests/hour), fast searches | Calling the USDA API per request |
| Session login | Simplest secure option when frontend and API share one address | JWT tokens |
| supercronic (cron) for UC5 | One small container (about 10 MB) for one hourly job; failures are retried by the next run | Celery + Redis (3 more containers, more memory) |
| Per-user timezone weeks | Each user's day and week match their own clock | One fixed timezone for everyone |
| Everything on one EC2 server | Cheapest setup that meets the requirements | EC2 + RDS (more cost) |

## 11. Additions beyond the design document

These came up while designing the architecture and database; consider adding them to the design
document.

- **Administrator** role (Django admin panel): a new actor; manages users, foods, shared recipes,
  allergen and diet keywords, and goal-benefit texts.
- **Settings** screen (from the state diagram): display name, timezone, units, meal structure,
  change password, change email, delete account.
- **Forgot password:** a reset link by email (see section 6).
- **Meal structure groups (UC4):** each meal lists food groups with a min-max count (e.g. lunch =
  1-2 main dishes + 1-2 sides), editable any time in Settings, and automatic plans follow it.
- **Own calorie and protein targets (UC12):** the app recommends a 250-500 kcal change; users may
  set their own target within the health limits (section 7).
- **Vitamin breakdown (UC10):** each of the 16 vitamins and minerals eaten today against its
  target, next to the combined percentage.
- **History (UC10/UC13):** the last 7 or 30 days of calories, protein and vitamins against their
  targets, each nutrient's average, and the nutrients that are often low.
- **Star ratings:** rate any food or recipe 1-5; automatic plans learn the user's taste.
- **Household portions:** amounts shown and edited as "1 burrito" or "1½ cups" (grams stored).
- **Food versions:** foods USDA lists twice are grouped in search, never merged.
- **User:** optional `display_name` (the class diagram's username; not unique). The class
  diagram's phone `number` is left out on purpose: no use case needs it. Login is by email.
- **Delete account:** users can delete their account and all their data (health-data privacy).
- **Age and health rules:** 18+ only (date of birth at registration instead of the survey's age),
  a pregnant-or-breastfeeding survey answer, weight-goal direction and weekly rate, and the
  vitamin reference table (section 7).
- **Food:** `brand` (class diagram) for custom foods; **household portions** (class diagram
  "servingsize"); **ingredients** of USDA mixed dishes; **archive** instead of delete.
- **Recipe** (class diagram, and the state diagram's Recipe Database): shared admin recipes plus
  private user recipes (UC8 custom meals), with instructions, servings and prep time.
- **Survey (UC4):** allergies and diets chosen from fixed lists; favourite, available and avoided
  foods linked to real foods; `sex` added because calorie formulas depend on it.
- **Meal:** a meal type (breakfast, lunch, dinner, snack) next to its name.
- **Weekly presets:** UC7 mentions inserting "a saved weekly plan", so they can be saved and listed.
- The state diagram's **Create Goals** has no matching use case: goals are created by the survey
  (UC4), and the Goals page's "Create or update goals" (UC12) adds, changes or removes them.

## 12. Future ideas

Not needed for the design document; listed so the team can pick them up later.

- **Phone layouts:** every screen has basic small-screen styles, but the newer screens (meal
  structure editor, history charts, vitamin breakdown, password pages) have not been checked on
  phones.
- **AWS deployment:** DEPLOY.md has the steps; nothing is deployed yet.
- **Real email sending:** password reset works, but emails are only written to the log until an
  SMTP service (for example Amazon SES) is set up on the server.
- **Email verification** at sign-up (best added together with real email sending).
- **Guaranteed allergy, diet and nutrition accuracy:** filtering is keyword-based and USDA
  values are averages; a stronger version would need verified ingredient and allergen data and
  a review process.
- **Automated click-through tests** of the pages (for example with Playwright); today the
  frontend tests cover the calculation and save logic.
- **Swap a food:** one click to replace a planned food with a similar one (same kind and
  calories).
- **Vitamin upper limits:** left out on purpose (they mostly apply to supplements); would matter
  if the app ever tracked supplements.
