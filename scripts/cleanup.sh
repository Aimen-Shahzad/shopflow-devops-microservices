#!/usr/bin/env bash
set -euo pipefail

if [[ "${1:-}" != "--yes" ]]; then
  echo "Usage: bash scripts/cleanup.sh --yes"
  echo "This script removes ShopFlow Docker containers/images, Kubernetes app resources, PV/PVC, and Prometheus/Grafana monitoring."
  exit 1
fi

echo "=== 1. Removing ShopFlow Kubernetes application resources ==="
kubectl delete -f k8s/07-hpa.yaml --ignore-not-found=true
kubectl delete -f k8s/06-frontend-service.yaml --ignore-not-found=true
kubectl delete -f k8s/05-order-service.yaml --ignore-not-found=true
kubectl delete -f k8s/04-product-service.yaml --ignore-not-found=true
kubectl delete -f k8s/03-user-service.yaml --ignore-not-found=true
kubectl delete -f k8s/02-postgres.yaml --ignore-not-found=true
kubectl delete -f k8s/01-postgres-pv-pvc.yaml --ignore-not-found=true
kubectl delete -f k8s/00-namespace.yaml --ignore-not-found=true

echo "=== 2. Removing Prometheus & Grafana monitoring resources ==="
kubectl delete -f monitoring/shopflow-servicemonitor.yaml --ignore-not-found=true
kubectl delete configmap shopflow-grafana-dashboard -n monitoring --ignore-not-found=true
helm uninstall prometheus -n monitoring 2>/dev/null || true
kubectl delete namespace monitoring --ignore-not-found=true

echo "=== 3. Stopping and removing ShopFlow CI/application Docker containers ==="
docker ps -a --format '{{.Names}}' | grep -E '^(ci-|shopflow-)' | xargs -r docker rm -f || true

echo "=== 4. Removing locally built ShopFlow Docker images ==="
docker images --format '{{.Repository}}:{{.Tag}}' | grep -E 'aimenshahzad/shopflow-' | xargs -r docker rmi -f || true

echo "=== Cleanup completed (existing Minikube profile/volume and unrelated images preserved) ==="
