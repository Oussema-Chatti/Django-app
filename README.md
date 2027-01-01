# Fintrack: Personal Finance App on Kubernetes and AWS

[![CI](https://github.com/Oussema-Chatti/Django-app/actions/workflows/ci.yml/badge.svg)](https://github.com/Oussema-Chatti/Django-app/actions/workflows/ci.yml)

> A Django finance app with a mobile client, and everything needed to run it: containers, Kubernetes, Terraform on AWS, CI with security scanning, monitoring, and restore-tested backups.

![Adding a transaction and seeing the account balance change](docs/images/demo.gif)

*Recorded on the AWS deployment, with made-up data.*

## 📋 Project Overview

Fintrack started as a small Django app for tracking my spending. It grew into a full cloud project: I containerized it, deployed it to Kubernetes with Helm, added monitoring and automated checks, and then ran it on AWS with Terraform.

**Key Features:**
- 💰 Income, spending, budgets, and a monthly plan that repeats
- 🏦 Balances for bank accounts, savings, and cash, without asking for card or account numbers
- 🔄 Bank imports through Enable Banking, in a background worker with retries
- 📱 Expo mobile app using the same REST API
- 🧾 Receipt reading in English, French, and Arabic
- 🐳 Docker Compose for local development
- ☸️ Kubernetes deployment with a Helm chart
- ☁️ AWS infrastructure created with Terraform
- 🔒 Network policies, a non-root app container, and login rate limits
- 📈 Prometheus metrics and Grafana on the local cluster
- 💾 Daily backups copied to Amazon S3, with a restore tested in CI
- 🤖 GitHub Actions for tests, image scanning, and publishing

| Overview | Accounts |
| --- | --- |
| ![Overview](docs/images/dashboard.png) | ![Accounts](docs/images/accounts.png) |

## 🛠️ Technology Stack

**Application:**
- Python 3.12 and Django 5.2
- Django REST Framework with JWT authentication
- HTMX and server-rendered templates
- React Native with Expo and TypeScript

**Data:**
- PostgreSQL 17
- Redis 8 (rate limits shared between web pods)

**Containers and Orchestration:**
- Docker and Docker Compose
- Kubernetes (Docker Desktop locally, k3s on AWS)
- Helm 3
- NGINX Ingress Controller

**Cloud and Automation:**
- Terraform
- AWS: EC2, VPC, S3, Elastic IP, IAM roles, and optional ECR
- Ansible (local cluster deployment)

**CI/CD and Security:**
- GitHub Actions
- Trivy image scanning
- GitHub Container Registry

**Observability:**
- Prometheus and Grafana (`kube-prometheus-stack`)
- Sentry error reporting, with personal data removed
- Liveness, readiness, and startup probes

## 🏗️ Architecture

![How Fintrack works, step by step](docs/images/how-it-works.gif)

Steps 2 and 3 run on GitHub. Steps 4 and 5 are started by hand: Terraform creates the server, then one script builds the image and installs the app. [See a still version](docs/images/how-it-works.png).

### Component Breakdown

**Web tier:**
- **NGINX**: the only entry point, and it hides `/metrics` from visitors
- **Django**: the website and API. It waits for PostgreSQL and applies migrations before starting
- **Worker**: runs bank imports, so a slow bank cannot block the website

**Data tier:**
- **PostgreSQL**: a StatefulSet with its own volume
- **Redis**: a cache only, so nothing is lost if it restarts
- **Backup**: takes a daily backup, reads it back to check it, and copies it to S3

**Networking:**
- Only the app, worker, and backup pods can reach the database
- On AWS, the web pods cannot reach the server's AWS credentials
- The Kubernetes API is not public. It is reached through an SSH tunnel

### Design Decisions

| Decision | Reason | Trade-off |
| --- | --- | --- |
| k3s on one EC2 server instead of EKS | No control plane fee, and the same chart works on both | One server is a single point of failure |
| PostgreSQL in the cluster instead of RDS | Lower cost | Backups and upgrades are my job, so CI tests a real restore |
| No NAT gateway | It would cost more than the server | The server has a public address, limited by a firewall |
| Bank sync queue in PostgreSQL | No extra queue service to run | Not meant for very high volumes |
| Images are published only after every check passes | What was scanned is exactly what is released | Publishing waits for the slowest check |

## 🚀 Quick Start

### Prerequisites

- Docker Desktop
- For Kubernetes: kubectl, Helm 3, and Ansible
- For AWS: Terraform, the AWS CLI, and an AWS account or sandbox

### Local Development

1. **Clone the repository:**
   ```bash
   git clone https://github.com/Oussema-Chatti/Django-app.git
   cd Django-app
   ```

2. **Create your settings, then replace the example secrets in `.env`:**
   ```bash
   cp .env.example .env
   ```

3. **Start everything:**
   ```bash
   docker compose up --build
   ```
   Access: http://localhost:8000

   Sign-up codes are printed in the logs: `docker compose logs web`

<details>
<summary><b>Run without Docker</b></summary>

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

</details>

### Kubernetes Deployment

```bash
ansible-playbook -i localhost, deploy/ansible/deploy.yml
```

This builds the image and installs NGINX, Prometheus, Grafana, and the app. Full guide, including HTTPS: [docs/cloud-stack.md](docs/cloud-stack.md)

### AWS Deployment

```bash
terraform -chdir=deploy/aws init
terraform -chdir=deploy/aws apply
bash deploy/aws/deploy.sh
```

Read [docs/aws.md](docs/aws.md) first. It covers the SSH key, settings, restricted sandbox accounts, costs, and how to delete everything.

## 📦 Project Structure

```
.
├── core/                       # Django app
│   ├── api/                    # REST API for the mobile app
│   ├── templates/              # Website pages
│   ├── tests/                  # Test suite
│   ├── bank_jobs.py            # Background bank sync queue
│   └── models.py
├── finance_tracker/            # Django settings and Sentry privacy filter
├── mobile/                     # Expo mobile app
│
├── deploy/
│   ├── fintrack/               # Helm chart
│   │   ├── files/              # Backup, restore, and S3 copy scripts
│   │   ├── templates/          # App, worker, database, network policies...
│   │   └── values.yaml
│   ├── aws/                    # Terraform and the AWS deploy script
│   │   ├── network.tf          # VPC and firewall
│   │   ├── server.tf           # EC2, IAM role, and public address
│   │   ├── storage.tf          # S3 backups and optional ECR
│   │   ├── tests/              # Terraform tests that need no AWS account
│   │   └── deploy.sh
│   ├── ansible/                # Local cluster deployment
│   ├── cert-manager/           # HTTPS certificates
│   └── observability/          # Prometheus and Grafana settings
│
├── .github/workflows/ci.yml    # CI pipeline
├── docs/                       # Guides and images
├── compose.yaml                # Local stack
└── Dockerfile
```

## 🎯 Implementation Milestones

### Phase 1: Application and Containers
- ✅ Django app with categories, budgets, and transactions
- ✅ Docker image and Docker Compose stack
- ✅ Helm chart
- ✅ Bank imports through Enable Banking

### Phase 2: Mobile and Observability
- ✅ Expo mobile app and REST API
- ✅ Prometheus metrics and Grafana
- ✅ Ansible deployment to a local cluster

### Phase 3: Security and Reliability
- ✅ GitHub Actions with tests and image scanning
- ✅ HTTPS support, secure defaults, and rate limits
- ✅ Scheduled backups with a tested restore
- ✅ Background worker for bank syncs

### Phase 4: Product Features
- ✅ Redesign, receipts, languages, and profiles
- ✅ Monthly budget sheet
- ✅ Accounts with live balances

### Phase 5: AWS
- ✅ Terraform for the network, server, and storage
- ✅ k3s deployment with one script
- ✅ Backups copied to S3 using an AWS role, without stored keys

## 🔧 Configuration

Settings are environment variables. [.env.example](.env.example) lists them all.

| Variable | Purpose |
| --- | --- |
| `DJANGO_SECRET_KEY` | Required unless debug mode is on |
| `DJANGO_ALLOWED_HOSTS` | Addresses the site answers to |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | Database |
| `EMAIL_BACKEND`, `EMAIL_HOST` | How sign-up codes are sent |
| `ENABLE_BANKING_APP_ID` | Bank imports (optional) |
| `SENTRY_DSN` | Error reporting (optional) |

Kubernetes settings are in [deploy/fintrack/values.yaml](deploy/fintrack/values.yaml), and AWS settings in [deploy/aws/variables.tf](deploy/aws/variables.tf).

## 📊 Monitoring and Health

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

## 🔐 Security Features

- The app, Redis, and backup containers run with a read-only filesystem, and the app image uses a non-root user
- Network policies limit which pods can talk to each other
- Login attempts are rate limited on the website and API, and so are API sign-ups
- New accounts confirm their email with a one-time code
- No AWS keys are stored in the cluster
- CI fails on high or critical vulnerabilities that have a fix
- GitHub Actions are pinned to exact versions

## 🧪 Testing

```bash
python manage.py test                     # App tests
ruff check .                              # Linting
helm lint --strict deploy/fintrack        # Helm chart
terraform -chdir=deploy/aws test          # Terraform, without an AWS account
```

Every push also runs these checks in CI, along with a mobile type check, an image scan, and a test that deletes data and restores it from a backup.

## 📚 Documentation

- [Run it on AWS](docs/aws.md)
- [Run it on a local Kubernetes cluster](docs/cloud-stack.md)
- [Back up and restore](docs/backups.md)
- [Mobile API](docs/mobile-api.md)

## 🎓 Key Learnings

- **A successful deployment is not a working site.** Helm reported success while NGINX was rejecting the app's route, so the deploy script now checks the live site.
- **Startup order matters.** The first backup ran before PostgreSQL was ready and failed. It now waits for the database.
- **Cloud permissions shape the design.** My AWS sandbox blocked new IAM roles, the image registry, and part of S3, so those pieces became optional.
- **A backup only counts once it has been restored.** CI proves it on every push.

## ⚠️ Current Limits

- The AWS deployment is a demo. It uses plain HTTP, so only the administrator's IP address can open it
- It runs on one server, so it is not highly available
- Prometheus and Grafana run only on the local cluster

---

**Built with Django, React Native, Docker, Kubernetes, Helm, Terraform, AWS, Ansible, Prometheus, and GitHub Actions**
