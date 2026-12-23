# ShopFlow Microservices Architecture

## System Overview

ShopFlow is a distributed, cloud-native e-commerce order management system composed of four independent Python FastAPI microservices backed by a persistent PostgreSQL database on Kubernetes (Minikube), automated end-to-end by Jenkins on AWS EC2, and monitored with Prometheus and Grafana.

```mermaid
flowchart LR
    GH["GitHub Repository\n(Aimen-Shahzad)"] -->|Webhook / Push| JK["Jenkins CI/CD\n(AWS EC2)"]
    JK -->|Build & Unit Test| DA["Docker Build Agent\n(pytest)"]
    JK -->|Push Images| DH["DockerHub\n(aimenshahzad/shopflow-*)"]
    JK -->|Selenium E2E Gate| SEL["Selenium Chrome\n(Headless)"]
    JK -->|kubectl apply| K8S["Kubernetes Cluster\n(Minikube on EC2)"]

    subgraph K8S["Kubernetes Cluster (Minikube)"]
        subgraph NS1["Namespace: shopflow"]
            FE["frontend-service\n(FastAPI + SPA :8000)\nNodePort 30080"]
            US["user-service\n(:8001)"]
            PS["product-service\n(:8002) + HPA"]
            OS["order-service\n(:8003) + HPA"]
            PG["PostgreSQL 16\n(:5432)"]
            PVC["PVC -> PV\n(1Gi hostPath)"]
            FE --> US
            FE --> PS
            FE --> OS
            OS --> US
            OS --> PS
            US --> PG
            PS --> PG
            OS --> PG
            PG --> PVC
        end
        subgraph NS2["Namespace: monitoring"]
            PROM["Prometheus\n(ServiceMonitor)"]
            GRAF["Grafana\n(NodePort 30300)"]
            PROM -->|Scrape /metrics & cAdvisor| NS1
            GRAF --> PROM
        end
    end
```

## Microservices Contracts

| Service | Port | Responsibility | Dependencies |
| :--- | :---: | :--- | :--- |
| `frontend-service` | 8000 | Serves responsive SPA and proxies `/api/*` requests | `user-service`, `product-service`, `order-service` |
| `user-service` | 8001 | CRUD for customer/admin accounts (`users` table) | `postgres-service` |
| `product-service` | 8002 | Product catalog, stock updates, CPU-scored recommendations (`products` table) | `postgres-service` |
| `order-service` | 8003 | Validates user, reserves product stock, persists orders (`orders` table) | `user-service`, `product-service`, `postgres-service` |
