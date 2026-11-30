# Meal Prep Web Application

CMPT 456 Software Engineering project: a web app where users plan meals, log what they eat,
and track progress toward their goals.

**What it does:** an 18+ dietary survey sets your goals and estimates your calories; the app
builds a weekly meal plan from about 13,000 USDA foods (or you plan it yourself), following your
own meal structure, allergies and diet, in household amounts ("1 burrito", "1½ cups"); you
rate foods with stars so plans learn your taste; you check off what you eat; goals, body weight,
every vitamin and mineral (today and over 7 or 30 days), and a progress calendar show how you
are doing. Health rules (calorie
floor, safe weight-loss rate, no weight loss when underweight or pregnant) are built in.

**Stack:** React + TypeScript (Vite) · Django + Django REST Framework · MySQL 8.4 ·
USDA FoodData Central · Docker · AWS EC2 (deployment)

| Document | What it covers |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | How the system is built, where code goes, the data model, every endpoint |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Branches, pull requests, migrations, code style |
| [DEPLOY.md](DEPLOY.md) | Putting the app on AWS |

---

## 1. Requirements

Install everything listed in **[SETUP-REQUIREMENTS.txt](SETUP-REQUIREMENTS.txt)** (Git and
Docker Desktop, plus WSL 2 on Windows). Nothing else is needed.

## 2. Setup

Make sure **Docker Desktop is running** ("Engine running"), then open a terminal (PowerShell on
Windows, Terminal on Mac/Linux) and run:

1. Download the project and go into its folder:
   ```powershell
   git clone https://github.com/kingsteph23/soft_eng_project.git
   ```
   ```powershell
   cd soft_eng_project
   ```
2. Create your local settings file (no edits needed). On Mac/Linux: `cp .env.example .env`
   ```powershell
   Copy-Item .env.example .env
   ```
3. Start the app. The first start downloads and builds everything (about 5 to 10 minutes);
   later starts take seconds. Leave this terminal open: it shows the app's logs.
   ```powershell
   docker compose up --build
   ```
4. When the log shows `Starting development server at http://0.0.0.0:8000/` and
   `Local: http://localhost:5173/`, open **<http://localhost:5173>** in your browser.
   (On the very first start the page may reload once by itself while it finishes preparing.)

   | Open | Address |
   |---|---|
   | The app | <http://localhost:5173> |
   | API documentation | <http://localhost:8000/api/docs/> |
   | Admin panel | <http://localhost:8000/admin/> |

5. To stop the app, press `Ctrl+C` in that terminal, then run:
   ```powershell
   docker compose down
   ```

Next time, only steps 3 to 5 are needed (from inside the `soft_eng_project` folder).

To use the admin panel, create your own administrator account while the app is running
(in a second terminal; it asks for an email and a password):
```powershell
docker compose exec backend python manage.py createsuperuser
```

### Try it with demo data

With the app running, in a second terminal (from the `soft_eng_project` folder): import the
USDA foods once (section 5), then create the demo account, which has three weeks of history:
```powershell
docker compose exec backend python manage.py seed_demo
```
Log in at <http://localhost:5173> with the email and password it prints. Running it again
resets the demo account. It only runs in development: the demo password is public, so it
refuses to run on a production server. To show the weekly update (UC5) without waiting for
Monday, prepare next week for the demo account now:
```powershell
docker compose exec backend python manage.py run_weekly_update --user demo@mealprep.test
```

### Password reset emails (development)

"Forgot your password?" sends a reset link by email. In development nothing is really sent: the
email, with its link, is printed in the backend log. To see it:
```powershell
docker compose logs backend --tail 30
```
On a server, set the email settings in `.env.prod` (see DEPLOY.md).

## 3. Daily workflow

```powershell
git switch main
```
```powershell
git pull
```
```powershell
git switch -c feature/uc9-log-eaten-food
```
```powershell
docker compose up
```

Code changes reload automatically (backend and frontend). Commit, push, and open a pull request;
see [CONTRIBUTING.md](CONTRIBUTING.md). If `package.json` or a `requirements*.txt` file changed
after a pull, rebuild:
```powershell
docker compose up --build --renew-anon-volumes
```

## 4. Stopping, resetting, running checks

| Task | Command |
|---|---|
| Stop the app | `Ctrl+C` in its terminal, then `docker compose down` |
| Stop and **delete your local database** (start fresh) | `docker compose down -v` |
| Backend tests | `docker compose run --rm backend pytest` |
| Backend lint and formatting | `docker compose run --rm --no-deps backend sh -c "ruff check . && ruff format --check ."` |
| Auto-fix backend formatting | `docker compose run --rm --no-deps backend sh -c "ruff check --fix . && ruff format ."` |
| Frontend checks | `docker compose run --rm --no-deps frontend sh -c "npm run lint && npm run typecheck && npm test"` |
| Auto-fix frontend formatting | `docker compose run --rm --no-deps frontend npm run format` |
| Make migrations after changing models | `docker compose run --rm backend python manage.py makemigrations` |
| Django shell | `docker compose exec backend python manage.py shell` |
| Run the weekly update now (UC5) | `docker compose exec backend python manage.py run_weekly_update` (only users in their Monday window; add `--user EMAIL` to run it for one user now) |
| See logs of one service | `docker compose logs -f backend` (or `frontend`, `db`, `scheduler`) |

Docker Desktop keeps running in the background after you stop the app; quit it from its tray
icon to free memory.


## 5. USDA food data

The food database is USDA FoodData Central (public domain), imported into MySQL so the app never
calls USDA's servers during a request. Download the **CSV** versions of **SR Legacy** (about 6 MB, 7,800 basic foods)
and **FNDDS /
Survey Foods** (about 3 MB, 5,400 dishes with ingredient lists; automatic plans are built
mostly from these) from
<https://fdc.nal.usda.gov/download-datasets>, put the .zip files in `data/fdc/` (not uploaded to
GitHub), then import SR Legacy **first** (FNDDS ingredient lists point to its foods). Each
import takes a few seconds:

```powershell
docker compose exec backend python manage.py import_fdc /data/fdc/FoodData_Central_sr_legacy_food_csv_2018-04.zip
```
```powershell
docker compose exec backend python manage.py import_fdc /data/fdc/FoodData_Central_survey_food_csv_2024-10-31.zip
```

What is kept from each food, and why, is in ARCHITECTURE.md ("What is taken from USDA").
Running it again is safe: foods and portions are updated in place, not duplicated.

## 6. Troubleshooting

| Problem | Fix |
|---|---|
| `docker: command not found` / "cannot connect to the Docker daemon" | Open Docker Desktop and wait for "Engine running". |
| A port is already in use (5173, 8000, 3307) | Another program uses it. Stop it, or change `DB_HOST_PORT` in `.env` for 3307. |
| Errors mentioning `\r` or `^M` in a script | A file got Windows line endings. Run `git add --renormalize .` or re-clone; `.gitattributes` prevents this for new clones. |
| Backend says "Can't connect to server on 'db'" | The database is still starting. Wait a few seconds; `docker compose ps` shows `healthy` when ready. |
| Frontend shows errors about missing packages after a pull | `docker compose up --build --renew-anon-volumes` |
| Everything is weird | `docker compose down -v`, then `docker compose up --build` (this deletes your local database). |

**Note on OneDrive:** keep the repository in a folder that OneDrive does not sync (for example
`C:\dev\soft_eng_project`). Syncing thousands of small files (such as `node_modules`) slows
the computer and can lock files while Docker uses them.
