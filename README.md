# ShopFlow — Automated, Scalable, and Resilient Microservices DevOps Platform

**Course:** CSC336 – Parallel and Distributed Computing (DevOps)  
**Institution:** COMSATS University, Islamabad  
**Instructor:** Dr. Muhammad Imran  

## Overview
ShopFlow is a four-microservice Python FastAPI platform (`user-service`, `product-service`, `order-service`, `frontend-service`) backed by PostgreSQL with Kubernetes PersistentVolume/PersistentVolumeClaim storage, automated via a Jenkins CI/CD pipeline on AWS EC2, tested with `pytest` and headless Selenium WebDriver, deployed on Minikube with Horizontal Pod Autoscaling (HPA), and monitored with Prometheus and Grafana.

## Repository Structure
- `services/` — Individual microservices (`user-service`, `product-service`, `order-service`, `frontend-service`), each with its own `Dockerfile`, `requirements.txt`, and `/health` + `/metrics` endpoints.
- `tests/unit/` — Automated `pytest` unit test suites for all 4 microservices.
- `tests/functional/` — Automated Selenium WebDriver E2E tests with failure screenshot capture.
- `k8s/` — Kubernetes manifests (Namespace, PV, PVC, ConfigMap, Secret, Deployments, Services, HPAs).
- `monitoring/` — Helm values for `kube-prometheus-stack`, `ServiceMonitor`, and custom Grafana dashboard JSON.
- `load-testing/` — Reproducible Locust load-testing script (`locustfile.py`).
- `scripts/` — Deployment (`deploy-monitoring.sh`) and cleanup (`cleanup.sh`) scripts.
- `Jenkinsfile` — 8-stage declarative CI/CD pipeline with fail-fast gates.

## CI/CD Webhook Integration
GitHub Webhooks are delivered securely over HTTPS via a `smee.io` webhook relay (`smee-relay.service` on AWS EC2) with an HMAC-SHA256 webhook secret, forwarding push events to `http://127.0.0.1:8080/github-webhook/` while keeping EC2 port `8080` closed to external traffic.

## Quick Verification
```bash
# Run unit tests in Docker
docker run --rm -v "$PWD:/workspace" -w /workspace python:3.12-slim \
  sh -c "pip install -q -r tests/unit/requirements.txt && pytest tests/unit -v"

# Deploy Kubernetes manifests
kubectl apply -f k8s/

# Deploy Prometheus & Grafana via Helm
bash scripts/deploy-monitoring.sh

# Cleanup (after evidence collection)
bash scripts/cleanup.sh --yes
```
