# FinTrack

FinTrack is a personal finance tracker built with Django. It supports expense and income tracking, monthly budgets, categories, dashboard summaries, and CSV exports. Each account sees only its own financial records, except for built-in categories shared by all accounts.

## Architecture

- Django templates provide the web interface.
- Django models, forms, querysets, and views enforce validation and per-user data isolation.
- PostgreSQL is used by Docker Compose, CI, and production. SQLite can be used for local development.
- Tailwind CSS is compiled locally into `static/css/output.css`.
- The `/healthz/` endpoint checks database readiness for containers and hosting health probes.

## Requirements

- Python 3.12
- Node.js and npm (to build CSS)
- Docker Desktop with Docker Compose (for PostgreSQL development)

## Local setup (PowerShell)

From the repository directory:

```powershell
py -3.12 -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements/dev.txt
Copy-Item .env.example .env
```

Edit `.env` and replace `SECRET_KEY` with a local development key. Generate one with:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(64))"
```

Install frontend dependencies and build the stylesheet:

```powershell
npm install
npm run css:build
```

Apply migrations and run Django:

```powershell
python manage.py migrate
python manage.py runserver
```

Open `http://127.0.0.1:8000/`. Create an administrator when needed with `python manage.py createsuperuser`.

## PostgreSQL development with Docker Compose

Compose starts PostgreSQL 16 and the Django app. It applies migrations before serving the app, and the web container health check waits for a successful database query.

```powershell
docker compose up --build -d
docker compose ps
Invoke-WebRequest http://127.0.0.1:8000/healthz/
```

Create an administrator inside the web container if needed:

```powershell
docker compose exec web python manage.py createsuperuser
```

View application logs with `docker compose logs -f web`. Stop the services with `docker compose down`. The named PostgreSQL volume remains in place, so stopping the services does not erase database records.

## Tests and quality checks

Run these from an activated virtual environment before pushing:

```powershell
ruff check .
black --check .
python manage.py makemigrations --check --dry-run
python -m pytest --cov=apps --cov-fail-under=70
pip-audit -r requirements/prod.txt
npm run css:build
node --check static/js/app.js
docker build -t fintrack:local .
```

CI also runs Django's production security checks and starts the Compose stack against PostgreSQL to smoke-test `/healthz/` and `/`.

### Production security check (PowerShell)

Use a temporary, non-production key and a local allowed host. Do not put a real production secret in a terminal transcript or commit it to the repository.

```powershell
$env:DJANGO_SETTINGS_MODULE = "config.settings.prod"
$env:SECRET_KEY = "temporary-phase5-check-key-not-for-production-0123456789-abcdefghijklmnopqrstuvwxyz"
$env:ALLOWED_HOSTS = "localhost,127.0.0.1"
$env:DATABASE_URL = "sqlite:///db.sqlite3"
python manage.py check --deploy
Remove-Item Env:DJANGO_SETTINGS_MODULE, Env:SECRET_KEY, Env:ALLOWED_HOSTS, Env:DATABASE_URL
```

This command should complete without deployment security warnings. Use the same check with a CI-only key and the PostgreSQL service in GitHub Actions.

## Deployment configuration

Production uses `config.settings.prod`, Gunicorn, PostgreSQL, HTTPS, secure session and CSRF cookies, HSTS, and a non-root container user. Provide environment variables through the hosting platform's secret manager:

- `DJANGO_SETTINGS_MODULE=config.settings.prod`
- `SECRET_KEY` (generate a unique random value for production)
- `DATABASE_URL` (PostgreSQL connection string with TLS where supported)
- `ALLOWED_HOSTS` (comma-separated service and custom domains)
- `CSRF_TRUSTED_ORIGINS` (comma-separated HTTPS origins)
- SMTP settings when real password-reset email delivery is enabled
- `SENTRY_DSN` when error reporting is configured

The Render blueprint uses `/healthz/` for its health probe. Do not deploy with the sample `.env` values. Keep `.env`, database files, and production secrets out of Git.

## Security notes

- `/healthz/` is unauthenticated by design and returns `200` only when the database responds to `SELECT 1`; otherwise it returns `503`.
- Login failures are rate-limited by django-axes.
- The production Axes client-IP resolver prefers Cloudflare's `CF-Connecting-IP` header on Render. Before enabling a different host or proxy chain, verify which client-IP headers it overwrites; do not trust an unsanitized `X-Forwarded-For` value.
- CSV text fields are escaped against spreadsheet formula injection.
- The sample environment file is for local development only.
