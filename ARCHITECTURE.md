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
  common/          shared code: week/timezone helpers, request timing, the 501 stub helper
  apps/
    accounts/      UC1 Register, UC2 Log In, settings          (implemented)
    onboarding/    UC3 Select Planning Mode, UC4 Dietary Survey
    foods/         food database (USDA), UC8 Save Custom Preset; import_fdc command (implemented)
    mealplans/     UC6 View, UC7 Edit, UC9 Log Eaten Food, plan generation
    progress/      UC10, UC11, UC12, UC13 Recalculate Progress, UC14 Record Body Weight
    scheduling/    UC5 Run Weekly Plan Update (orchestration implemented)
  scheduler/crontab   the hourly schedule
frontend/src/
  api/             client.ts (fetch + CSRF), endpoints.ts (every endpoint), types.ts (JSON shapes)
  auth/            AuthContext (who is signed in), RequireAuth (protected pages)
  components/      Layout (navigation), PagePlaceholder
  pages/           one page per screen in the state diagram
```

Each Django app has the same files: `models.py`, `serializers.py` (request/response formats),
`views.py` (controllers), `urls.py`, `services.py`, `admin.py`, `tests/`.

## 3. Use cases → code

| Use case | Endpoint | Service function | Status |
|---|---|---|---|
| UC1 Register | `POST /api/auth/register/` | (Django auth) | **Working** |
| UC2 Log In | `POST /api/auth/login/`, `POST /api/auth/logout/`, `GET/PATCH /api/auth/me/` | (Django auth) | **Working** |
| UC3 Select Planning Mode | part of `POST /api/survey/` | `onboarding.services.submit_survey` | Stub |
| UC4 Take Dietary Survey | `GET/POST /api/survey/` | `onboarding.services.submit_survey` | Stub |
| UC5 Run Weekly Plan Update | none (scheduler) | `scheduling.services.run_weekly_update` | **Orchestration working**; calls stubs |
| UC6 View Meal Plan | `GET /api/meal-plans/week/?week_start=` | `mealplans.services.daily_totals` | Stub |
| UC7 Edit Meal Plan | `PUT /api/meal-plans/{id}/`, `POST /api/meal-plans/{id}/apply-preset/`, `POST /api/meals/{id}/insert-preset/`, `GET/POST /api/weekly-presets/` | `mealplans.services.update_plan`, `apply_weekly_preset`, `insert_meal_preset`, `save_weekly_preset` | Stub |
| UC8 Save Custom Preset | `POST /api/foods/`, `GET/POST /api/meal-presets/`, `GET/PUT/DELETE /api/meal-presets/{id}/` | `foods.services.create_custom_ingredient`, `save_meal_preset` | Stub |
| Food database | `GET /api/foods/?search=`, `GET /api/foods/{id}/` | `foods.services.search_foods` | Stub (data import **working**) |
| UC9 Log Eaten Food | `POST /api/meal-items/{id}/check/` | `mealplans.services.set_item_checked` | Stub |
| UC10 View Goals and Progress | `GET /api/goals/` | `progress.services.goals_page` | Stub |
| UC11 View Progress Calendar | `GET /api/calendar/?start=&end=` | `progress.services.calendar` → `mealplans.services.completed_days` | Stub |
| UC12 Update Goals | `PUT /api/goals/` | `progress.services.update_goals` | Stub |
| UC13 Recalculate Progress | none (triggered) | `progress.services.recalculate` | Stub |
| UC14 Record Body Weight | `GET/POST /api/weights/` | `progress.services.record_weight` | Stub |

"Stub" means the URL, request format and response format are final, and the endpoint answers
**501 Not Implemented** until someone builds it. The exact formats are in the live API docs at
<http://localhost:8000/api/docs/> and in `frontend/src/api/types.ts`. Every service stub's
docstring describes what it must do, taken from the design document.

**Triggers (who calls UC13):** `set_item_checked` (UC9), `update_goals` (UC12), `record_weight`
(UC14) and the weekly update (UC5) each finish by calling `progress.services.recalculate(user)`.

## 4. Data model

```mermaid
erDiagram
    User ||--o{ SurveyResponse : "takes (history kept)"
    User ||--o{ Goal : "has (history kept)"
    User ||--o{ WeightEntry : records
    User ||--o{ MaintenanceEstimate : "one per week"
    User ||--o{ ProgressSnapshot : "UC13 output"
    User ||--o{ MealPlan : "one per week, plus presets"
    User ||--o{ Food : "custom ingredients"
    User ||--o{ MealPreset : "custom meals"
    MealPlan ||--o{ Meal : "slots by day"
    Meal ||--o{ MealItem : contains
    MealItem }o--|| Food : "is"
    MealPreset ||--o{ MealPresetItem : contains
    MealPresetItem }o--|| Food : "is"
    Food ||--o{ FoodNutrient : "vitamins etc."
    FoodNutrient }o--|| Nutrient : "is"
    Goal ||--o{ ProgressSnapshot : measures
```

Key rules (enforced in the database where possible):

- **Users** log in with email. `timezone` (IANA, e.g. `America/New_York`) is captured from the
  browser at registration. `is_staff` marks administrators.
- **Food:** USDA foods and users' custom ingredients share one table (`source` = `usda` or
  `custom`). A custom food always has an `owner`; a USDA food never does. Nutrition is
  **per 100 g**. A user may see all USDA foods plus only their own custom foods: always query
  through `foods.services.foods_visible_to(user)`.
- **MealPlan:** at most one per user per week (`week_start` = that Monday). A saved weekly
  preset has `is_preset=True` and no `week_start`.
- **MealItem.checked** = the user ate it (UC9). Only checked items count toward progress, and a
  day is complete when at least one of its items is checked (UC11). Completion is computed,
  not stored, so it can never be out of date.
- **History is kept:** retaking the survey adds a `SurveyResponse`; updating goals marks old
  `Goal` rows inactive and adds new ones with the current time.
- All measurements are **metric** (kg, cm, g). The frontend may convert for display.
- Every model is editable by administrators in the Django admin panel.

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
- Passwords are hashed by Django (PBKDF2) and checked by its password validators.
  Register/login are rate-limited to 20 requests per minute per client.
- Every endpoint requires login except register, login, csrf and health.
- **Administrators** use the Django admin panel. Its address comes from `DJANGO_ADMIN_URL`;
  production uses a hard-to-guess path. Admins can see users' data but never their passwords.
- Secrets live only in `.env` / `.env.prod`, which git ignores.

## 7. Non-functional requirement: every action within 4 seconds

Phrased so it can be tested: *95% of user actions complete within 4 seconds, measured from
request to response, once the app has loaded.*

- Every response carries a `Server-Timing` header (visible in the browser's Network tab), and any
  request over `SLOW_REQUEST_MS` (default 1000 ms) is logged as a warning: watch
  `docker compose logs backend` for `Slow request`.
- Food data is local (imported), so no request ever waits on USDA's servers.
- Plan generation (`mealplans.services.generate_week`) runs inside UC4's request, so it must use
  a bounded algorithm (e.g. greedy selection from a pre-filtered candidate list).
- The weekly update runs in the background and is not part of this requirement.
- Measured on the production setup: a health check takes about 4 ms; all five containers together
  use about 390 MB of memory at idle.

## 8. Deployment

One AWS EC2 `t4g.small` (2 GB memory, no swap) runs the production Docker Compose file:
`web` (Nginx + React build), `backend` (Gunicorn, 3 workers), `scheduler`, `db` (MySQL, tuned
for low memory), and `db-backup` (nightly `mysqldump`, 7 days kept). See [DEPLOY.md](DEPLOY.md).

## 9. Decisions and reasons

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

## 10. Additions beyond the design document

These came up while designing the architecture; consider adding them to the design document.

- **Administrator** role (Django admin panel): a new actor; manages users, foods and goal-benefit texts.
- **Settings** screen (from the state diagram): name and timezone.
- `SurveyResponse.sex`: standard maintenance-calorie formulas depend on it; "prefer not to say" is allowed.
- **Weekly presets:** UC7 mentions inserting "a saved weekly plan", so there are endpoints to save and list them.
- The state diagram's **Recipe Database** and **Create Goals** have no matching use case. In this
  architecture, recipes are the custom meals of UC8, and goals are created by the survey (UC4)
  and changed by UC12.
