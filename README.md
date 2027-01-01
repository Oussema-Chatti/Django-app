# Fintrack

[![CI](https://github.com/Oussema-Chatti/Django-app/actions/workflows/ci.yml/badge.svg)](https://github.com/Oussema-Chatti/Django-app/actions/workflows/ci.yml)

A personal finance app with a Django website and API, an Expo mobile app, and the
infrastructure to run it: Kubernetes, Terraform on AWS, monitoring, and tested
database backups.

![Adding a transaction and seeing the account balance change](docs/images/demo.gif)

*Recorded on the AWS deployment, with made-up data.*

## What it does

- Tracks income, spending, budgets, and a monthly plan that repeats
- Keeps balances for bank accounts, savings, and cash, without asking for card or
  account numbers
- Imports transactions from banks through Enable Banking, in a background worker
- Reads receipt photos in English, French, and Arabic (mobile app)

| Overview | Accounts |
| --- | --- |
| ![Overview](docs/images/dashboard.png) | ![Accounts](docs/images/accounts.png) |

## Architecture on AWS

```mermaid
flowchart LR
    visitor([Visitor]) -->|HTTP| nginx
    dev([Developer]) -->|Terraform| aws
    dev -->|image and Helm, over SSH| k3s

    subgraph aws[AWS]
        subgraph k3s[EC2 server running k3s]
            nginx[NGINX ingress] --> web[Django web and API]
            web --> db[(PostgreSQL)]
            web --> redis[(Redis)]
            worker[Bank sync worker] --> db
            backup[Backup pod] --> db
        end
        backup -->|AWS role, no keys| s3[(S3 backups)]
    end

    worker --> bank[Enable Banking]
```

The same Helm chart also runs on a local cluster, where Ansible adds Prometheus
and Grafana.

## Design decisions

| Decision | Reason | Trade-off |
| --- | --- | --- |
| k3s on one EC2 server instead of EKS | No control plane fee, and the same chart works on both | One server is a single point of failure |
| PostgreSQL in the cluster instead of RDS | Lower cost | Backups and upgrades are my job, so CI tests a real restore |
| No NAT gateway, and the Kubernetes API is not public | Cheaper and a smaller attack surface | Administration goes through an SSH tunnel |
| Network policies between pods | The web app cannot reach AWS credentials, and only the app, worker, and backups reach the database | More rules to maintain |
| Bank syncs in a worker with a queue in PostgreSQL | A slow bank cannot block web requests, and no extra queue service is needed | Not meant for very high volumes |
| Images are published only after every check passes | What was scanned is exactly what is released | Publishing waits for the slowest check |

## CI

Every push runs linting, tests against PostgreSQL and Redis, a mobile type check,
Helm and Terraform checks, a backup and restore test, and a vulnerability scan of
the image. On `main`, the scanned image is then published to GitHub Container
Registry.

## Limits

The AWS deployment is a demo for sandbox accounts. It uses plain HTTP, so only
the administrator's IP address can open it. Prometheus and Grafana run only on
the local cluster.

## Documentation

- [Run it on AWS](docs/aws.md)
- [Run it on a local Kubernetes cluster](docs/cloud-stack.md)
- [Back up and restore](docs/backups.md)
- [Mobile API](docs/mobile-api.md)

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
