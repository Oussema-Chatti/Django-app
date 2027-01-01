# Fintrack: Personal Finance App on Kubernetes and AWS

[![CI](https://github.com/Oussema-Chatti/Django-app/actions/workflows/ci.yml/badge.svg)](https://github.com/Oussema-Chatti/Django-app/actions/workflows/ci.yml)

> A Django finance app with a mobile client, deployed to Kubernetes and AWS with automated checks and restore-tested backups.

## 📋 Overview

- 💰 Track spending, budgets, and account balances on the web or mobile
- ☸️ Runs on Kubernetes with Helm, and on AWS with Terraform
- 🤖 Every push is tested and scanned with GitHub Actions
- 💾 Daily backups are copied to Amazon S3

| Overview | Accounts |
| --- | --- |
| ![Overview](docs/images/dashboard.png) | ![Accounts](docs/images/accounts.png) |

## 🛠️ Technology Stack

| Area | Tools |
| --- | --- |
| **App** | Django, Django REST Framework, React Native (Expo) |
| **Data** | PostgreSQL, Redis |
| **Platform** | Docker, Kubernetes (k3s), Helm, NGINX |
| **Cloud** | AWS (EC2, S3), Terraform, Ansible |
| **CI and monitoring** | GitHub Actions, Trivy, Prometheus, Grafana |

## 🏗️ Architecture

<img src="docs/images/how-it-works.gif" alt="How Fintrack works, step by step" width="560">

## 🚀 Quick Start

You need Docker Desktop.

```bash
git clone https://github.com/Oussema-Chatti/Django-app.git
cd Django-app
cp .env.example .env    # then replace the example secrets
docker compose up --build
```

Open http://localhost:8000. Sign-up codes appear in `docker compose logs web`.

## 📚 Documentation

- [Deploy to AWS](docs/aws.md)
- [Deploy to a local Kubernetes cluster](docs/cloud-stack.md)
- [Design decisions, security, and limits](docs/design.md)
- [Development and testing](docs/development.md)
- [Backups](docs/backups.md)
- [Mobile API](docs/mobile-api.md)
