# Contributing

## Branches and pull requests

- `main` always works. Never commit directly to it; every change arrives through a pull request.
- One branch per use case or task, named after it:
  `feature/uc9-log-eaten-food`, `fix/calendar-timezone`, `docs/readme-setup`.
- Open a pull request into `main`. CI (GitHub Actions) runs the backend tests and lint and the
  frontend checks; a red check means fix before merging.
- At least one teammate reviews and approves before merging. (If the repository is private on a
  free GitHub plan, GitHub cannot enforce this; we follow it by agreement.)
- Keep pull requests small: one use case at a time is ideal.

## Who owns what

Work is split by Django app, so people rarely edit the same files:

| Area | Apps / folders | Owner |
|---|---|---|
| Accounts and survey (UC1-UC4, Settings) | `apps/accounts`, `apps/onboarding`; `AuthPages.tsx`, `SurveyPage.tsx`, `SettingsPage.tsx` | _TBD_ |
| Foods and meal plans (UC6-UC9, food database, plan generation) | `apps/foods`, `apps/mealplans`; `FoodsPage.tsx`, `MealPlanPage.tsx` | _TBD_ |
| Progress and scheduling (UC5, UC10-UC14) | `apps/progress`, `apps/scheduling`; `GoalsPage.tsx`, `CalendarPage.tsx` | _TBD_ |
| Shared code | `common/`, `config/`, `frontend/src/api/`, Docker, CI | everyone, with a heads-up in the team chat |

Each owner builds full features: the backend endpoint and service, and the frontend page.

## Adding or changing a feature (the usual steps)

1. Every use case is already built: find its row in
   [ARCHITECTURE.md](ARCHITECTURE.md#3-use-cases--code) and read the docstring of its service
   function. For a new feature, add a row there.
2. Write the logic in the service function in `services.py`.
3. Make the controller in `views.py` call it: validate with the serializer, call the service,
   return the serializer's output. New endpoints can start with `return not_implemented(...)`
   (`common/stubs.py`) until they are built.
4. Write tests in the app's `tests/` folder (see `test_*_flow.py` for API-level examples).
5. Build the page in its own file (e.g. `frontend/src/pages/MealPlanPage.tsx`; one page per
   file), using the functions in `frontend/src/api/endpoints.ts`. Shared pieces are in
   `frontend/src/components/` (`ui.tsx`, `FoodPicker.tsx`); styles in `frontend/src/index.css`.
6. Run the checks (see the README, section 4), then open a pull request.

## Changing the API contract

The request and response formats are shared between frontend and backend. If you need to change
one (add a field, rename something), change the serializer **and** `frontend/src/api/types.ts`
in the same pull request, and tell whoever uses that endpoint.

## Database migrations (read this, it avoids the worst merge conflicts)

- Only change models in apps you own; ask the owner otherwise.
- Before running `makemigrations`, pull the latest `main` and merge it into your branch.
- Then: `docker compose run --rm backend python manage.py makemigrations`
- Commit the new migration file together with the model change.
- Never edit or delete a migration that is already on `main`. Make a new one instead.
- If two branches both added a migration to the same app, the second to merge runs
  `makemigrations --merge` after pulling `main`.

## Code style

- **Python:** Ruff checks and formats (`ruff check .` and `ruff format .`). Line length 100.
- **TypeScript/React:** ESLint and Prettier. Run the formatting commands in README section 4
  before committing.
- Controllers stay thin; business logic goes in services.
- Use the helpers in `common/weeks.py` for anything about days, weeks or timezones.
- Food queries go through `foods.services.foods_visible_to(user)`.
- Keep every request well under 4 seconds (the NFR); the backend log warns above 1 second.

## Commit messages

Short and in the imperative: `Add UC14 record body weight endpoint`, `Fix calendar off-by-one`.
