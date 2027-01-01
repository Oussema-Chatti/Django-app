# Database backups

A `backup` service runs next to PostgreSQL in Docker Compose and in Kubernetes.
It takes a backup when it starts, then every 24 hours, and keeps 14 days of
files named `fintrack-<UTC time>.dump`. Each file is read back in full before it
counts as a backup. After a failure it tries again every 5 minutes, and old
backups are never deleted while new ones are failing.

You can lose up to 24 hours of data. Lower the interval to lose less.

**Backups are not encrypted.** They hold everyone's financial data and password
hashes, so protect them like the database. Keep a copy of `.env` somewhere safe
too, such as a password manager: it is not part of the backup.

## Docker Compose

Settings, in `.env`:

| Setting | Default | Meaning |
| --- | --- | --- |
| `BACKUP_PATH` | `./backups` | Folder on your computer |
| `BACKUP_INTERVAL_HOURS` | `24` | Time between backups |
| `BACKUP_KEEP_DAYS` | `14` | Days to keep each file |

The default folder is on the same disk as the database, so it does not protect
against losing that disk. Set `BACKUP_PATH` to another drive.

`docker compose ps` shows the service as `unhealthy` when the newest backup is
more than two hours late.

```bash
# Take a backup now
docker compose exec backup sh /scripts/backup.sh once

# List backups
docker compose exec backup ls -lh /backups

# Prove that a backup restores, without touching the live database
docker compose exec backup sh /scripts/restore.sh --check <file>
```

To restore, stop the app first:

```bash
docker compose stop web worker
docker compose exec backup sh /scripts/restore.sh <file>
docker compose start web worker
```

## Kubernetes

Settings are under `backup` in `deploy/fintrack/values.yaml`. Backups are stored
on their own volume, which stays when the chart is uninstalled. The
`fintrack-backup-0` pod is not ready until its first backup succeeds, and
becomes unready when the newest one is more than two hours late.

```bash
kubectl exec fintrack-backup-0 -c backup -- sh /scripts/backup.sh once
kubectl exec fintrack-backup-0 -c backup -- ls -lh /backups
kubectl exec fintrack-backup-0 -c backup -- sh /scripts/restore.sh --check <file>
```

To restore, stop the app first:

```bash
kubectl scale deployment/fintrack deployment/fintrack-worker --replicas=0
kubectl wait --for=delete pod -l app.kubernetes.io/name=fintrack --timeout=120s
kubectl wait --for=delete pod -l app=fintrack-worker --timeout=120s
kubectl exec fintrack-backup-0 -c backup -- sh /scripts/restore.sh <file>
kubectl scale deployment/fintrack --replicas=2
kubectl scale deployment/fintrack-worker --replicas=1
```

### Copy backups off the cluster

Without this, losing the cluster loses the backups too. Any storage that
[rclone](https://rclone.org/overview/) supports over HTTPS works.

1. Run `rclone config` on your computer. Create a remote for your storage
   provider, then a second remote of type `crypt` on top of it, named `offsite`,
   so the files are encrypted before they leave the cluster. **Store the crypt
   passwords somewhere safe. Without them the copies cannot be read.**
2. Save the configuration in the cluster. `rclone config file` prints its path:

   ```bash
   kubectl create secret generic fintrack-rclone --from-file=rclone.conf=<path>
   ```

3. Set `backup.offsite.enabled` to `true` in `deploy/fintrack/values.yaml` and
   deploy.

Old off-site copies are never deleted automatically. Set an expiry rule at the
storage provider.

To restore one, download it with `rclone copy offsite:<file> .`, copy it in, and
then follow the restore steps above:

```bash
kubectl cp <file> fintrack-backup-0:/backups/<file> -c backup
```

## What a restore does

The backup is loaded into a new database, which then swaps names with the live
one. If loading fails, the live database is not changed. The replaced database
is kept and its name is printed. When you no longer need it, drop it:

```bash
# Docker Compose
docker compose exec db dropdb -U fintrack <name>

# Kubernetes
kubectl exec fintrack-postgres-0 -- dropdb -U fintrack <name>
```

Change `fintrack` if `POSTGRES_USER` is different.

CI makes and restores a backup on every push. Run `--check` on a real backup
every month or so as well.
