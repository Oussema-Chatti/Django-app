# Django-app
a simple app to keep track of my spending

## Run locally without Docker

Debug mode is off by default, so turn it on for local development:

```powershell
$env:DJANGO_DEBUG = "true"
python -m pip install -r requirements-dev.txt
python manage.py migrate
python manage.py runserver
```

Bank syncs run in a separate worker. To use them, run this in a second terminal,
with `DJANGO_DEBUG` set there too:

```powershell
python manage.py sync_banks
```

Run the tests with `python manage.py test` in the same terminal.

Docker Compose backs up the database every day. See
[docs/backups.md](docs/backups.md) for where the files go and how to restore one.

To deploy with Kubernetes, HTTPS, and Sentry, see [docs/cloud-stack.md](docs/cloud-stack.md).
To run it on AWS with Terraform, see [docs/aws.md](docs/aws.md).
