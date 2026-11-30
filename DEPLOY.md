# Deploying to AWS

Status: the production setup is **tested on a laptop** (see "Test production locally");
it has **not yet been run on AWS**. Update this file with anything learned during the first deployment.

## What runs where

One EC2 server runs everything with `docker-compose.prod.yml`:
`web` (Nginx: React build + forwards /api and the admin panel), `backend` (Django under Gunicorn),
`scheduler` (hourly UC5 job), `db` (MySQL 8.4, tuned for low memory), `db-backup` (nightly dump,
7 days kept in `backups/`). Measured on a laptop: about 390 MB of memory in total at idle.

## Cost rules (keep it at $0)

- Create the AWS account **only when ready to deploy**: the Free plan lasts 6 months from sign-up
  (or until its credits run out) and cannot be extended.
- On the Free plan nothing is charged unless you upgrade to a paid plan. **Never click "Upgrade plan".**
- Right after sign-up, create a **$1 budget alert** (Billing → Budgets).
- Server: **`t4g.small`** (2 GB, ARM; Free-plan eligible for accounts created after
  15 July 2025). Rough estimate: about $17-18 a month of credits including storage and the
  public IP, so about $105 of the $200 over six months. Check current prices when launching.
- At launch, set **Credit specification: Standard** (Advanced details). The default "Unlimited"
  can bill extra under sustained heavy load.

## First deployment (one time)

1. **Launch the server** (EC2 → Launch instance):
   - Name: `mealprep`
   - Image: **Ubuntu Server 24.04 LTS (64-bit Arm)**
   - Type: **t4g.small**
   - Key pair: create one, download the `.pem` file, keep it safe (it is the only way in).
   - Network: allow **SSH (22) from My IP** only, and **HTTP (80) from anywhere**.
     Never open 3306 (MySQL) to the internet.
   - Storage: 20 GB gp3, with **Encrypted** turned on (free; protects users' health data on disk
     and the nightly backups stored there).
   - Advanced details → Credit specification: **Standard**.
2. **Connect** (from PowerShell, in the folder with the key):
   ```powershell
   ssh -i mealprep.pem ubuntu@<server-public-ip>
   ```
3. **Install Docker** on the server:
   ```bash
   curl -fsSL https://get.docker.com | sudo sh
   sudo usermod -aG docker ubuntu && exit
   ```
   Then connect again (step 2) so the group change applies.
4. **Get the code:**
   ```bash
   git clone https://github.com/kingsteph23/soft_eng_project.git && cd soft_eng_project
   ```
5. **Production settings:** copy the template and fill in every `CHANGE-ME`:
   ```bash
   cp .env.prod.example .env.prod && nano .env.prod
   ```
   Generate each secret with `python3 -c "import secrets; print(secrets.token_urlsafe(50))"`.
   `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS` and `FRONTEND_URL` use the server's
   public IP (or domain). For "Forgot password?" emails, fill in the email settings (see
   "Email" below); until then reset emails are only written to the backend log.
6. **Start:**
   ```bash
   docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build
   ```
   Migrations run automatically. Check with `docker compose -f docker-compose.prod.yml ps`.
7. **Admin account and food data:**
   ```bash
   docker compose -f docker-compose.prod.yml exec backend python manage.py createsuperuser
   mkdir -p data/fdc   # copy the two USDA .zip files here (scp from your laptop), then:
   docker compose -f docker-compose.prod.yml exec backend python manage.py import_fdc /data/fdc/FoodData_Central_sr_legacy_food_csv_2018-04.zip
   docker compose -f docker-compose.prod.yml exec backend python manage.py import_fdc /data/fdc/FoodData_Central_survey_food_csv_2024-10-31.zip
   ```
8. Open `http://<server-public-ip>`. The admin panel is at `http://<server-public-ip>/<DJANGO_ADMIN_URL>`.

Do **not** run `seed_demo` on the server: its demo password is public (it refuses to run when
`DJANGO_DEBUG=false`).

**Email** (password reset): any SMTP service works. Amazon SES is the usual choice on AWS: verify
a sender address or domain in SES, create SMTP credentials, then in `.env.prod` set
`EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend`, `EMAIL_HOST` (e.g.
`email-smtp.us-east-1.amazonaws.com`), `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` and
`DEFAULT_FROM_EMAIL`. SES charges per email (check current prices first) and starts in a
"sandbox" that only sends to verified addresses until AWS approves production access.

**HTTPS** needs a domain name; add it later (e.g. Certbot for Nginx), then set
`DJANGO_SECURE_COOKIES=true` and use `https://` in `DJANGO_CSRF_TRUSTED_ORIGINS` and
`FRONTEND_URL`.

## Updating after new merges to main

```bash
cd soft_eng_project && git pull
docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build
```

## Stopping and cleaning up

| Task | Command (on the server) |
|---|---|
| Stop the app (data kept) | `docker compose -f docker-compose.prod.yml down` |
| Logs | `docker compose -f docker-compose.prod.yml logs -f backend` |
| Restore a backup | `gunzip -c backups/mealprep-YYYY-MM-DD.sql.gz \| docker compose -f docker-compose.prod.yml exec -T db sh -c 'mysql -uroot -p"$MYSQL_ROOT_PASSWORD" "$MYSQL_DATABASE"'` |

To stop all AWS spending: **terminate** the EC2 instance in the console (stopping it still
bills for storage and the public IP).

## Test production locally (before deploying)

Runs the production setup on your laptop under a separate name, so your development database
is untouched. Port 80 must be free.

```powershell
Copy-Item .env.prod.example .env.prod
```
Edit `.env.prod`: set every secret to any test value, `DJANGO_ALLOWED_HOSTS=localhost`,
`DJANGO_CSRF_TRUSTED_ORIGINS=http://localhost`, `DJANGO_ADMIN_URL=manage-local/`. Then:
```powershell
docker compose -p mealprep-prodtest -f docker-compose.prod.yml --env-file .env.prod up -d --build
```
Open <http://localhost>. When done, remove it and its data, and delete `.env.prod`:
```powershell
docker compose -p mealprep-prodtest -f docker-compose.prod.yml --env-file .env.prod down -v
```
