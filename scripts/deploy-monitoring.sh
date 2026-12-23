#!/usr/bin/env bash
set -euo pipefail

echo "=== Adding prometheus-community Helm repo ==="
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update

echo "=== Installing / Upgrading kube-prometheus-stack ==="
kubectl create namespace monitoring --dry-run=client -o yaml | kubectl apply -f -
helm upgrade --install prometheus prometheus-community/kube-prometheus-stack \
  --namespace monitoring \
  -f monitoring/prometheus-values.yaml \
  --wait --timeout 5m

echo "=== Applying ShopFlow ServiceMonitor ==="
kubectl apply -f monitoring/shopflow-servicemonitor.yaml

echo "=== Loading ShopFlow Grafana Dashboard ConfigMap ==="
kubectl create configmap shopflow-grafana-dashboard \
  --namespace monitoring \
  --from-file=shopflow-dashboard.json=monitoring/shopflow-grafana-dashboard.json \
  --dry-run=client -o yaml | kubectl apply -f -
kubectl label configmap shopflow-grafana-dashboard -n monitoring grafana_dashboard=1 --overwrite

echo "=== Monitoring Stack Status ==="
kubectl get pods,svc -n monitoring
