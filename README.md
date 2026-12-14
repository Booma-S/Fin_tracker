# FinTrack

FinTrack is a personal finance tracker for recording expenses and income, setting monthly budgets, and understanding spending patterns. The live app is available at [fintrack-6k0m.onrender.com](https://fintrack-6k0m.onrender.com).

## Features

- Expense and income tracking with search, filters, and CSV export
- Monthly overall and category budgets with spending alerts
- Dashboard summaries, charts, and month-over-month insights
- Custom and built-in categories
- Account-scoped financial data
- Responsive web interface with light and dark themes

## Getting Started

### Prerequisites

- Python 3.12
- Node.js and npm
- Git

Docker Desktop is optional for running the app with PostgreSQL locally.

### Installation

In PowerShell, clone the repository and run:

```powershell
git clone https://github.com/Booma-S/Fin_tracker.git
cd Fin_tracker
py -3.12 -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements/dev.txt
Copy-Item .env.example .env
npm install
npm run css:build
python manage.py migrate
python manage.py runserver
```

Open [http://127.0.0.1:8000/](http://127.0.0.1:8000/). The sample `.env` configures SQLite for local development. Create an administrator with `python manage.py createsuperuser` if needed.

## Usage

Create an account in the app, sign in, then use **Add transaction** to record an expense or income. The dashboard summarizes the current month; the Expenses and Income pages provide filters and CSV export.

To check the server is responding, open `/healthz/`. A healthy response is:

```json
{"status":"ok"}
```

## Configuration

Local settings are read from `.env`. The main variables are:

| Variable | Purpose | Local default |
|---|---|---|
| `SECRET_KEY` | Django signing key | Placeholder in `.env.example`; replace for local use |
| `DEBUG` | Enables development settings | `True` |
| `ALLOWED_HOSTS` | Hosts Django accepts | `localhost,127.0.0.1` |
| `DATABASE_URL` | Database connection | `sqlite:///db.sqlite3` |
| `CSRF_TRUSTED_ORIGINS` | Trusted HTTPS origins in production | Not set locally |
| `SENTRY_DSN` | Optional error reporting | Not set locally |

Production uses `config.settings.prod`. Set production secrets and host values in Render's environment settings, not in Git. `DATABASE_URL` should point to the TLS-enabled PostgreSQL database in Neon.

## Project Structure

| Path | Contents |
|---|---|
| `apps/accounts/` | User accounts, login, and profile |
| `apps/expenses/` | Expense records, forms, filters, and CSV export |
| `apps/income/` | Income records, forms, filters, and CSV export |
| `apps/budgets/` | Monthly budgets and spending progress |
| `apps/categories/` | Built-in and custom categories |
| `apps/dashboard/` | Dashboard views and summary calculations |
| `config/` | Django settings, URL routing, and deployment configuration |
| `templates/` | Django HTML templates |
| `static/` | CSS, JavaScript, and image assets |
| `requirements/` | Python dependency lists |

## Testing

From the activated virtual environment, run:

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

GitHub Actions also checks production settings and runs a Docker Compose smoke test.

## Deployment

The Render configuration is in `render.yaml`; the app uses Gunicorn and Neon PostgreSQL. Configure `DJANGO_SETTINGS_MODULE`, `SECRET_KEY`, `DATABASE_URL`, `ALLOWED_HOSTS`, and `CSRF_TRUSTED_ORIGINS` in Render. `SENTRY_DSN` is optional.

After local checks pass, push the intended commit to `main`. GitHub Actions runs CI, and Render deploys updates from the connected repository. Review both CI and the Render deployment status after pushing.

For local PostgreSQL and app containers:

```powershell
docker compose up --build -d
docker compose ps
docker compose down
```

## Contributing

Report bugs or suggest improvements through the repository's GitHub Issues. For a change, create a branch, make the update, run the checks above, and submit a pull request with a short description and relevant screenshots for UI changes.

## License

This project is licensed under the [MIT License](LICENSE).

## Contact / Acknowledgements

Maintainer: Booma. Use the repository's GitHub Issues for project support. FinTrack is built with Django, Tailwind CSS, Chart.js, PostgreSQL, and Render.
