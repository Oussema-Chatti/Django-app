# Local cloud stack

This is a learning deployment for the Fintrack Django site and API. The Expo app
uses the same Django API. Docker Compose remains the quick local development
option; this Kubernetes setup adds a reverse proxy/load balancer, isolated
network access, and metrics.

## Components

- Docker builds the Django image as `fintrack:dev`.
- Kubernetes runs two Django web/API pods and one PostgreSQL StatefulSet with a
  persistent volume claim.
- F5 NGINX Ingress Controller handles incoming HTTP traffic and distributes
  requests to ready Django pods.
- NetworkPolicies limit app ingress to NGINX and Prometheus, app egress to
  PostgreSQL, DNS, HTTPS, and SMTP, and PostgreSQL ingress to the app pods.
- `django-prometheus` exposes application and database metrics on `/metrics`.
- Prometheus and Grafana are installed with `kube-prometheus-stack`.
- Ansible runs the local Docker, Helm, and kubectl commands as one repeatable
  deployment workflow.

The app's `/health/live/` endpoint checks that Django is alive. `/health/`
checks database readiness. Kubernetes applies database migrations once before
each new app ReplicaSet starts; a PostgreSQL advisory lock serializes concurrent
migration attempts.

## Prerequisites

Use WSL with Docker Desktop WSL integration enabled. Install Ansible, Docker
CLI, kubectl, and Helm in that WSL distribution, and make sure `kubectl
config current-context` selects the local Docker Desktop Kubernetes cluster.
The cluster must have enough memory for the monitoring stack; give Docker
Desktop at least 6 GB if possible.

The Kubernetes cluster must enforce NetworkPolicies for those rules to take
effect. Check the CNI documentation for your cluster; NetworkPolicy objects by
themselves do not enforce traffic rules.

## Deploy from WSL

From the WSL terminal:

```bash
cd /mnt/c/Users/ousse/Desktop/django-app
python3 -m venv .venv-ansible
source .venv-ansible/bin/activate
python -m pip install ansible
ansible-playbook -i localhost, deploy/ansible/deploy.yml
```

The playbook uses the existing `.env` to create or update the Kubernetes Secret
`fintrack-env`. It suppresses output for that task. Keep `.env` out of Git.
The deployment targets the existing `default` namespace, preserving the
existing PostgreSQL claim and its data. It does not delete or recreate the
database volume.

PostgreSQL reads `POSTGRES_DB`, `POSTGRES_USER`, and `POSTGRES_PASSWORD` only
when the data directory is initialized for the first time. Keep those values
consistent with the existing database; changing `.env` alone does not rotate
the password stored in an already initialized database.

## Open the web app and metrics

Check the NGINX service address and app readiness:

```bash
kubectl get pods -n default
kubectl get svc -n nginx-ingress
kubectl get ingress -n default
```

If Docker Desktop does not assign a usable LoadBalancer address, run this in a
Windows PowerShell window (leave it running). Replace the service name with the
controller service listed by `kubectl get svc -n nginx-ingress` if it differs:

```bash
kubectl port-forward --address 0.0.0.0 -n nginx-ingress svc/nginx-ingress-nginx-ingress-controller 8080:80
```

Open `http://localhost:8080`. For phone access on the same Wi-Fi, replace
`localhost` with the computer's LAN IP and set `EXPO_PUBLIC_API_BASE_URL` in
`mobile/.env` to `http://<computer-lan-ip>:8080` (the app adds `/api/v1` to API
requests). Add that same LAN IP to `DJANGO_ALLOWED_HOSTS` in `.env`, then rerun
the playbook so Kubernetes receives the update. Restart Expo after changing its
environment file. Your firewall must allow inbound traffic on port 8080.

Forward Grafana locally:

```bash
kubectl port-forward -n monitoring svc/fintrack-monitoring-grafana 3000:80
```

Open `http://localhost:3000`. The initial Grafana admin password is stored in
the Kubernetes Secret `fintrack-monitoring-grafana` under `admin-password`;
retrieve it locally with:

```bash
kubectl get secret -n monitoring fintrack-monitoring-grafana -o jsonpath='{.data.admin-password}' | base64 -d
```

Prometheus is available through a local forward at `http://localhost:9090`:

```bash
kubectl port-forward -n monitoring svc/fintrack-monitoring-kube-prometheus-prometheus 9090:9090
```

The chart prevents public Ingress access to `/metrics`; Prometheus scrapes the
internal Kubernetes Service directly.

## Useful troubleshooting

```bash
kubectl get pods -A
kubectl describe pod -n default <pod-name>
kubectl logs -n default deploy/fintrack --all-containers=true --tail=100
kubectl get networkpolicy -n default
helm status fintrack -n default
```

If web access works but the phone cannot connect, check that the phone and
computer share a network, use the computer's current LAN IP, and confirm that
the firewall allows the selected port. If pods cannot reach PostgreSQL, inspect
the policy enforcement support of the active CNI.
