# Meal Prep Web Application

CMPT 456 Software Engineering project: a web app where users plan meals, log what they eat,
and track progress toward their goals.

**Stack:** React + TypeScript (Vite) · Django + Django REST Framework · MySQL 8.4 ·
USDA FoodData Central · Docker · AWS EC2 (deployment)

| Document | What it covers |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | How the system is built, where code goes, the data model, every endpoint |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Branches, pull requests, migrations, code style |
| [DEPLOY.md](DEPLOY.md) | Putting the app on AWS |

---

## 1. One-time setup

You need: Windows 10/11 or a Mac, at least 8 GB of memory (16 GB is better), about 15 GB free disk.

1. **GitHub:** accept the collaborator invite for this repository (it arrives by email).
2. **Git:** install from <https://git-scm.com> (accept the defaults), then set your name and email:
   ```powershell
   git config --global user.name "Your Name"
   ```
   ```powershell
   git config --global user.email "you@example.com"
   ```
3. **WSL 2 (Windows only).** Docker needs it. In PowerShell **run as Administrator**, then restart:
   ```powershell
   wsl --install --no-distribution
   ```
4. **Docker Desktop** from <https://www.docker.com/products/docker-desktop/> (free for students
   and personal use; no Docker account needed, skip the sign-in). Open it once and wait for
   "Engine running". If it reports that virtualization is off, enable it in your BIOS. Check:
   ```powershell
   docker compose version
   ```
5. **VS Code** from <https://code.visualstudio.com>. When you open this repository it offers the
   recommended extensions; click **Install All**.
6. **Optional, for editor autocomplete only:** Python 3.12 and Node.js 24 LTS. The app itself
   runs inside Docker and does not need them (see section 5).

## 2. Run the app (first time)

```powershell
git clone https://github.com/kingsteph23/soft_eng_project.git
```
```powershell
cd soft_eng_project
```
```powershell
code .
```

Create your local settings file. For local development, no edits are needed:
```powershell
Copy-Item .env.example .env
```

Start everything. The first run takes 5 to 10 minutes; later runs take seconds. Database
migrations are applied automatically.
```powershell
docker compose up --build
```

| Open | Address |
|---|---|
| The app | <http://localhost:5173> |
| API documentation (every endpoint, try it live) | <http://localhost:8000/api/docs/> |
| Admin panel | <http://localhost:8000/admin/> |

Create your own administrator account (in a second terminal, while the app runs):
```powershell
docker compose exec backend python manage.py createsuperuser
```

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
| Run the weekly update now (UC5) | `docker compose exec backend python manage.py run_weekly_update` |
| See logs of one service | `docker compose logs -f backend` (or `frontend`, `db`, `scheduler`) |

Docker Desktop keeps running in the background after you stop the app; quit it from its tray
icon to free memory.

The local database is reachable from tools such as MySQL Workbench at `localhost:3307`
(user and password from your `.env`).

## 5. Optional: a Python venv for VS Code autocomplete

You never need to activate a venv to run anything; Docker replaces that. A venv only gives
VS Code autocomplete and error highlighting for the Python code. It installs without compiling
anything (the MySQL driver is left out on purpose).

```powershell
py -3.12 -m venv backend\.venv
```
```powershell
backend\.venv\Scripts\Activate.ps1
```
```powershell
pip install -r backend\requirements-dev.txt
```

If PowerShell refuses to run the activate script, run this once, then try again:
```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

Then in VS Code: `Ctrl+Shift+P` → **Python: Select Interpreter** → `backend\.venv`.
For frontend autocomplete, run `npm install` inside `frontend` (needs Node.js 24).

## 6. USDA food data

The food database is USDA FoodData Central (public domain), imported into MySQL so the app never
calls USDA's servers during a request. Download the **CSV** versions of **SR Legacy** (~6.7 MB) and
**FNDDS / Survey Foods** (~200 MB) from <https://fdc.nal.usda.gov/download-datasets>, put the .zip
files in `data/fdc/`, then import SR Legacy **first** (FNDDS ingredient lists point to its foods),
using the file names you downloaded:

```powershell
docker compose exec backend python manage.py import_fdc /data/fdc/FoodData_Central_sr_legacy_food_csv_2018-04.zip
```
```powershell
docker compose exec backend python manage.py import_fdc /data/fdc/<fndds file name>.zip
```

What is kept from each food, and why, is in ARCHITECTURE.md ("What is taken from USDA").
Running it again is safe: foods and portions are updated in place, not duplicated.

## 7. Troubleshooting

| Problem | Fix |
|---|---|
| `docker: command not found` / "cannot connect to the Docker daemon" | Open Docker Desktop and wait for "Engine running". |
| A port is already in use (5173, 8000, 3307) | Another program uses it. Stop it, or change `DB_HOST_PORT` in `.env` for 3307. |
| Errors mentioning `
` or `^M` in a script | A file got Windows line endings. Run `git add --renormalize .` or re-clone; `.gitattributes` prevents this for new clones. |
| Backend says "Can't connect to server on 'db'" | The database is still starting. Wait a few seconds; `docker compose ps` shows `healthy` when ready. |
| Frontend shows errors about missing packages after a pull | `docker compose up --build --renew-anon-volumes` |
| Everything is weird | `docker compose down -v`, then `docker compose up --build` (this deletes your local database). |

**Note on OneDrive:** keep the repository in a folder that OneDrive does not sync (for example
`C:\dev\soft_eng_project`). Syncing thousands of small files (`node_modules`, `.venv`) slows
the computer and can lock files while Docker uses them.
