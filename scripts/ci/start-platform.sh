#!/usr/bin/env bash
# Install vCluster Platform into the current kube context and expose it on https://localhost:$PORT.
# Used by CI; also works locally against any throwaway cluster (e.g. kind).
#
#   ADMIN_PASSWORD=... [PLATFORM_VERSION=5.0.1] [PORT=9898] scripts/ci/start-platform.sh
set -euo pipefail

: "${ADMIN_PASSWORD:?set ADMIN_PASSWORD}"
PLATFORM_VERSION="${PLATFORM_VERSION:-5.0.1}"
PORT="${PORT:-9898}"
NAMESPACE=vcluster-platform

echo "Installing vCluster Platform ${PLATFORM_VERSION} into context $(kubectl config current-context)"

# The admin password goes in as a SHA-256 hash from a Secret: the chart's plaintext
# admin.password is deprecated, and this keeps the password off the helm command line.
kubectl create namespace "$NAMESPACE" --dry-run=client -o yaml | kubectl apply -f - >/dev/null
password_hash=$(printf '%s' "$ADMIN_PASSWORD" | openssl dgst -sha256 -r | cut -d' ' -f1)
kubectl -n "$NAMESPACE" create secret generic platform-admin \
  --from-literal=password="$password_hash" --dry-run=client -o yaml | kubectl apply -f - >/dev/null

# loftHost must be set when the platform is reached through a port-forward instead of its
# loft.host tunnel; without it the pod crash-loops with "loft host not set in config".
helm upgrade --install loft vcluster-platform \
  --repo https://charts.loft.sh --version "$PLATFORM_VERSION" \
  --namespace "$NAMESPACE" \
  --set-string admin.passwordSecretRef.name=platform-admin \
  --set-string admin.passwordSecretRef.format=sha256 \
  --set-string config.loftHost=localhost \
  --set-string env.DISABLE_LOFT_ROUTER=true \
  --wait --timeout 10m

kubectl -n "$NAMESPACE" rollout status deploy/loft --timeout=10m

# Runs in the background for the rest of the CI job.
nohup kubectl -n "$NAMESPACE" port-forward svc/loft "$PORT:443" >"${TMPDIR:-/tmp}/platform-port-forward.log" 2>&1 &

for _ in $(seq 1 60); do
  if curl -skf "https://localhost:$PORT/version" >/dev/null; then
    echo "Platform ready at https://localhost:$PORT ($(curl -sk "https://localhost:$PORT/version"))"
    exit 0
  fi
  sleep 5
done
echo "Platform did not become reachable on port $PORT" >&2
kubectl -n "$NAMESPACE" get pods >&2
kubectl -n "$NAMESPACE" logs deploy/loft --tail=50 >&2 || true
exit 1
