#!/usr/bin/env bash
# Tear down local hybrid deployment: k8s app manifests + docker-compose infra.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$SCRIPT_DIR/.."

kubectl config use-context rancher-desktop

# ── 1. k8s 리소스 삭제 ────────────────────────────────────────────────────────
echo "Removing k8s resources..."
kubectl delete -f "$ROOT/kubernetes/hpa.yaml"        --ignore-not-found
kubectl delete -f "$ROOT/kubernetes/service.yaml"    --ignore-not-found
kubectl delete -f "$ROOT/kubernetes/deployment.yaml" --ignore-not-found
kubectl delete configmap agent-be-config             --ignore-not-found
kubectl delete secret   agent-be-secrets             --ignore-not-found

# ── 2. 인프라 종료 (Redis + Kafka) ────────────────────────────────────────────
echo "Stopping infra (Redis + Kafka)..."
docker-compose -f "$ROOT/docker-compose.infra.yml" down

# ── 3. 이미지 제거 (k3s 런타임이 dockerd이므로 docker rmi) ───────────────────
echo "Removing agent-be:latest..."
docker rmi agent-be:latest --force 2>/dev/null || true

echo ""
echo "Teardown complete."
