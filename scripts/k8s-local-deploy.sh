#!/usr/bin/env bash
# Local hybrid deploy: infra via docker-compose.infra.yml, app in Rancher Desktop k8s.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$SCRIPT_DIR/.."

# ── 1. Rancher Desktop context ─────────────────────────────────────────────────
kubectl config use-context rancher-desktop

# ── 2. k3s 노드 IP 획득 ────────────────────────────────────────────────────────
NODE_IP=$(kubectl get nodes \
  -o jsonpath='{.items[0].status.addresses[?(@.type=="InternalIP")].address}')
echo "k3s node IP: $NODE_IP"
export NODE_IP

# ── 3. 인프라 기동 (Redis + Kafka) ────────────────────────────────────────────
echo "Starting infra (Redis + Kafka)..."
docker-compose -f "$ROOT/docker-compose.infra.yml" up -d
echo "Waiting for Redis..."
until docker-compose -f "$ROOT/docker-compose.infra.yml" exec -T redis \
    redis-cli ping 2>/dev/null | grep -q PONG; do sleep 2; done
echo "Redis ready."

# ── 4. 이미지 빌드 ────────────────────────────────────────────────────────────
# k3s 런타임이 docker://  이므로 docker build 이미지가 곧바로 k8s pod에서 사용 가능.
# import/save/load 불필요.
echo "Building agent-be:latest..."
docker build -t agent-be:latest "$ROOT"
echo "Image ready."

# ── 5. ConfigMap / Secret 적용 ────────────────────────────────────────────────
echo "Applying ConfigMap (NODE_IP=$NODE_IP)..."
envsubst < "$ROOT/kubernetes/configmap.yaml" | kubectl apply -f -

# secret.yaml에 실제 키가 채워져 있는지 확인
if grep -q 'sk-\.\.\.' "$ROOT/kubernetes/secret.yaml"; then
  echo ""
  echo "⚠  kubernetes/secret.yaml의 OPENAI_API_KEY가 placeholder입니다."
  echo "   실제 값을 채운 뒤 다시 실행하세요: kubectl apply -f kubernetes/secret.yaml"
  echo ""
fi
kubectl apply -f "$ROOT/kubernetes/secret.yaml"

# ── 6. 앱 매니페스트 적용 ─────────────────────────────────────────────────────
kubectl apply -f "$ROOT/kubernetes/deployment.yaml"
kubectl apply -f "$ROOT/kubernetes/service.yaml"
kubectl apply -f "$ROOT/kubernetes/hpa.yaml"

# ── 7. 롤아웃 대기 ────────────────────────────────────────────────────────────
kubectl rollout status deployment/agent-be --timeout=120s
kubectl rollout status deployment/agent-be-celery-worker --timeout=120s
kubectl rollout status deployment/agent-be-kafka-worker --timeout=120s

echo ""
echo "Done. Access the API:"
echo "  kubectl port-forward svc/agent-be 8000:80"
echo "  curl http://localhost:8000/v1/health"
