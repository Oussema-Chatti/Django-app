#!/usr/bin/env bash
# Builds the app and deploys it to the server that Terraform created.
# Run it again to deploy a new version. See docs/aws.md.
set -euo pipefail

cd "$(dirname "$0")/../.."
aws_dir=deploy/aws
local_dir=$aws_dir/.local
tunnel_port=16443
mkdir -p "$local_dir"
umask 077

output() { terraform -chdir="$aws_dir" output -raw "$1"; }
server_ip="$(output server_ip)"
instance_id="$(output instance_id)"
region="$(output region)"
repository="$(output image_repository)"
bucket="$(output backup_bucket)"
image_tag="$(date -u +%Y%m%d%H%M%S)"

# Only ever talk to this server, never to the cluster kubectl normally uses.
export KUBECONFIG="$local_dir/kubeconfig"

ssh_options=(
    -i "$local_dir/ssh_key" -o ConnectTimeout=10 -o ServerAliveInterval=30
    -o StrictHostKeyChecking=accept-new
    -o UserKnownHostsFile="$local_dir/known_hosts-$instance_id"
)
# shellcheck disable=SC2029  # Arguments are meant to expand here.
on_server() { ssh "${ssh_options[@]}" "ubuntu@$server_ip" "$@"; }

echo "Waiting for the server..."
for attempt in $(seq 30); do
    on_server true 2>/dev/null && break
    if [ "$attempt" = 30 ]; then
        echo "Cannot reach $server_ip over SSH. Did your IP address change?" >&2
        exit 1
    fi
    sleep 5
done
on_server cloud-init status --wait
on_server sudo cat /etc/rancher/k3s/k3s.yaml |
    sed "s/127.0.0.1:6443/127.0.0.1:$tunnel_port/" > "$KUBECONFIG"

# Started directly, not through on_server, so that the trap stops ssh itself.
ssh "${ssh_options[@]}" -N -o ExitOnForwardFailure=yes \
    -L "127.0.0.1:$tunnel_port:127.0.0.1:6443" "ubuntu@$server_ip" &
tunnel_pid=$!
trap 'kill "$tunnel_pid" 2>/dev/null || true' EXIT
for _ in $(seq 30); do
    kubectl get nodes >/dev/null 2>&1 && break
    sleep 1
done
kubectl wait --for=condition=Ready node --all --timeout=120s

echo "Building the image..."
image="${repository:-fintrack}"
docker build --platform linux/amd64 --tag "$image:$image_tag" .
if [ -n "$repository" ]; then
    echo "Pushing the image to ECR..."
    registry="${repository%%/*}"
    registry_password="$(aws ecr get-login-password --region "$region" | tr -d '\r')"
    printf %s "$registry_password" | docker login --username AWS --password-stdin "$registry"
    docker push "$image:$image_tag"
else
    echo "Sending the image to the server. This can take a few minutes..."
    docker save "$image:$image_tag" | gzip |
        on_server "gunzip | sudo k3s ctr images import -"
fi

# Made-up secrets for this deployment only. The project's own .env is not used.
app_env="$local_dir/app.env"
if [ ! -f "$app_env" ]; then
    cat > "$app_env" <<SETTINGS
DJANGO_SECRET_KEY=$(openssl rand -hex 32)
DJANGO_DEBUG=false
POSTGRES_DB=fintrack
POSTGRES_USER=fintrack
POSTGRES_PASSWORD=$(openssl rand -hex 24)
EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend
SETTINGS
fi

apply_secret() { kubectl create secret "$@" --dry-run=client -o yaml | kubectl apply -f -; }
# localhost is the Host header used by the probes.
{
    cat "$app_env"
    echo "DJANGO_ALLOWED_HOSTS=$server_ip,localhost"
} > "$local_dir/secret.env"
apply_secret generic fintrack-env --from-env-file="$local_dir/secret.env"
if [ -n "$repository" ]; then
    # ECR passwords last 12 hours. The server keeps the image after pulling it.
    apply_secret docker-registry fintrack-registry --docker-server="$registry" \
        --docker-username=AWS --docker-password="$registry_password"
fi
# No keys: rclone uses the server's own AWS role.
printf '[offsite]\ntype = s3\nprovider = AWS\nenv_auth = true\nregion = %s\nno_check_bucket = true\n' \
    "$region" > "$local_dir/rclone.conf"
apply_secret generic fintrack-rclone --from-file=rclone.conf="$local_dir/rclone.conf"

echo "Deploying..."
# Binding port 80 on the server keeps visitors' real addresses for rate limits.
helm upgrade --install nginx-ingress oci://ghcr.io/nginx/charts/nginx-ingress \
    --version 2.9.2 --namespace nginx-ingress --create-namespace \
    --set controller.kind=daemonset \
    --set controller.hostPort.enable=true \
    --set controller.service.create=false \
    --set controller.enableSnippets=true \
    --set controller.allowEmptyIngressHost=true \
    --wait --timeout 5m
helm upgrade --install fintrack deploy/fintrack \
    --values "$aws_dir/values.yaml" \
    --set image.repository="$image" \
    --set-string image.tag="$image_tag" \
    --set backup.offsite.destination="offsite:$bucket" \
    --wait --timeout 10m

# Helm cannot tell whether NGINX accepted the route, so open the site itself.
health="$(curl --fail --silent --show-error --max-time 10 \
    --retry 6 --retry-delay 5 --retry-all-errors "http://$server_ip/health/")"
if [[ "$health" != *'"ok"'* ]]; then
    echo "The app was deployed, but http://$server_ip/health/ does not answer correctly." >&2
    exit 1
fi
echo "Ready: http://$server_ip"
