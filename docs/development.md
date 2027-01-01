# Development

## Run without Docker

Debug mode is off by default, so turn it on for local development:

```powershell
$env:DJANGO_DEBUG = "true"
python -m pip install -r requirements-dev.txt
python manage.py migrate
python manage.py runserver
```

Bank syncs run in a separate worker. To use them, run this in a second terminal, with `DJANGO_DEBUG` set there too:

```powershell
python manage.py sync_banks
```

## Configuration

Settings are environment variables. [.env.example](../.env.example) lists them all.

| Variable | Purpose |
| --- | --- |
| `DJANGO_SECRET_KEY` | Required unless debug mode is on |
| `DJANGO_ALLOWED_HOSTS` | Addresses the site answers to |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | Database |
| `EMAIL_BACKEND`, `EMAIL_HOST` | How sign-up codes are sent |
| `ENABLE_BANKING_APP_ID` | Bank imports (optional) |
| `SENTRY_DSN` | Error reporting (optional) |

Kubernetes settings are in [deploy/fintrack/values.yaml](../deploy/fintrack/values.yaml), and AWS settings in [deploy/aws/variables.tf](../deploy/aws/variables.tf).

## Health and logs

| Endpoint | Purpose |
| --- | --- |
| `/health/live/` | Django is running |
| `/health/` | Django can reach the database |
| `/metrics` | Prometheus metrics, blocked for visitors |

```bash
kubectl get pods
kubectl logs deploy/fintrack --tail=50
kubectl logs deploy/fintrack-worker --tail=50
```

## Testing

```bash
python manage.py test                     # App tests
ruff check .                              # Linting
helm lint --strict deploy/fintrack        # Helm chart
terraform -chdir=deploy/aws test          # Terraform, without an AWS account
```

Every push also runs these checks in CI, along with a mobile type check, an image scan, and a test that deletes data and restores it from a backup.
