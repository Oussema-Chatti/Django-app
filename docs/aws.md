# Run Fintrack on AWS

Terraform creates one small server running [k3s](https://k3s.io), a lightweight
Kubernetes, and `deploy/aws/deploy.sh` installs the same Helm chart as the local
cluster. It is meant for a sandbox account and **made-up data only**.

```text
Your computer ──SSH tunnel──▶ EC2 server (k3s)
      │                        ├─ NGINX, port 80 ◀── visitors
      │ docker push            ├─ Django and the bank sync worker
      ▼                        ├─ PostgreSQL and Redis
     ECR ────image────────────▶└─ backups ──▶ S3
```

| Choice | Why |
| --- | --- |
| k3s on one server, not EKS | EKS charges for its control plane before running anything. The chart is the same. |
| A public subnet, no NAT gateway | A NAT gateway costs more than the server. The security group limits access. |
| Kubernetes API not exposed | `kubectl` goes through SSH. |
| The server's own AWS role for S3 | No AWS keys are stored in the cluster. Only the backup pod may use the role. |
| PostgreSQL in the cluster, not RDS | Cheaper. The trade-off is that it lives and dies with the server. |

## Before you start

- Check your sandbox's rules: allowed region, server sizes, and whether you can
  create IAM roles.
- **The server, its disk and its public address cost money or credit until you
  destroy them.**
- Install the tools, then open a new Git Bash terminal:

  ```powershell
  winget install Hashicorp.Terraform Amazon.AWSCLI
  ```

- Put the sandbox's credentials in `~/.aws/credentials`. AWS Academy shows them
  under **AWS Details**, and they change every session. `aws sts
  get-caller-identity` should then show the sandbox account.

## Create it

Run these in Git Bash, from the project folder:

```bash
mkdir -p deploy/aws/.local
ssh-keygen -t ed25519 -N '' -f deploy/aws/.local/ssh_key
cp deploy/aws/terraform.tfvars.example deploy/aws/terraform.tfvars
```

Edit `deploy/aws/terraform.tfvars`: set `admin_cidr` to your address, and
for AWS Academy, set `instance_profile_name` to a profile your lab has. If the lab
does not allow ECR, also set `create_registry = false`: the image then goes to the
server over SSH. Then:

```bash
terraform -chdir=deploy/aws init
terraform -chdir=deploy/aws plan     # read what it will create
terraform -chdir=deploy/aws apply
bash deploy/aws/deploy.sh
```

Run `deploy.sh` again to deploy a new version.

The site uses plain HTTP, so only your own address can open it. Sign-up codes are
not emailed. Read them in the log:

```bash
export KUBECONFIG=deploy/aws/.local/kubeconfig   # works while a tunnel is open
ssh -i deploy/aws/.local/ssh_key -fN -L 16443:127.0.0.1:6443 \
  ubuntu@$(terraform -chdir=deploy/aws output -raw server_ip)
kubectl logs -l app.kubernetes.io/name=fintrack --tail=50
```

Check that backups reach S3:

```bash
aws s3 ls "s3://$(terraform -chdir=deploy/aws output -raw backup_bucket)"
```

## Destroy it

This deletes the server, database, images **and backups**:

```bash
terraform -chdir=deploy/aws destroy
```

If you set `backup_bucket`, that bucket is kept. Delete it and its backups with
`aws s3 rb --force s3://<name>`.

If the sandbox wiped the account itself, Terraform still remembers the old
resources. Delete `deploy/aws/terraform.tfstate*` and start again. Only do this
when everything is really gone, or Terraform can no longer clean it up.

## Problems

- **Cannot reach the server over SSH:** your address probably changed. Update
  `admin_cidr` and apply again.
- **`iam:CreateRole` is denied:** set `instance_profile_name`.
- **`ecr:CreateRepository` is denied:** set `create_registry = false`.
- **`s3:GetBucketObjectLockConfiguration` is denied:** Terraform cannot manage
  buckets in this lab. Create one with `aws s3 mb s3://<unique-name>` and set
  `backup_bucket` to its name. If Terraform had already created one, run
  `terraform -chdir=deploy/aws state rm aws_s3_bucket.backups` and use that.
- **`fintrack-backup-0` is not ready:** run `kubectl logs fintrack-backup-0 -c
  offsite`. The server's role may not be allowed to write to S3.
