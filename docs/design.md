# Design notes

## Decisions

| Decision | Reason | Trade-off |
| --- | --- | --- |
| k3s on one EC2 server instead of EKS | No control plane fee, and the same chart works on both | One server is a single point of failure |
| PostgreSQL in the cluster instead of RDS | Lower cost | Backups and upgrades are my job, so CI tests a real restore |
| No NAT gateway | It would cost more than the server | The server has a public address, limited by a firewall |
| Bank sync queue in PostgreSQL | No extra queue service to run | Not meant for very high volumes |
| Images are published only after every check passes | What was scanned is exactly what is released | Publishing waits for the slowest check |

## Security

- The app, Redis, and backup containers run with a read-only filesystem, and the app image uses a non-root user
- Network policies limit which pods can talk to each other
- Login attempts are rate limited on the website and API, and so are API sign-ups
- New accounts confirm their email with a one-time code
- No AWS keys are stored in the cluster
- CI fails on high or critical vulnerabilities that have a fix
- GitHub Actions are pinned to exact versions

## What I learned

- **A successful deployment is not a working site.** Helm reported success while NGINX was rejecting the app's route, so the deploy script now checks the live site.
- **Startup order matters.** The first backup ran before PostgreSQL was ready and failed. It now waits for the database.
- **Cloud permissions shape the design.** My AWS sandbox blocked new IAM roles, the image registry, and part of S3, so those pieces became optional.
- **A backup only counts once it has been restored.** CI proves it on every push.

## Current limits

- The AWS deployment is a demo. It uses plain HTTP, so only the administrator's IP address can open it
- It runs on one server, so it is not highly available
- Prometheus and Grafana run only on the local cluster
