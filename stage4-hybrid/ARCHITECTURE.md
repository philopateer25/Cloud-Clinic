# Architecture — Four Deployment Models & Stage 4 Hybrid Design

## 1. Unified Overview: One Service, Four Ways

All four stages run the exact same two-component **CareSlot Clinic** service (`Flask + Gunicorn` web app and `PostgreSQL 16` database), changing only how the components are packaged, networked, and orchestrated:

```mermaid
flowchart TB
    subgraph S1["Stage 1: Virtual Machine"]
        S1B["Browser :80"] --> S1N["Nginx Reverse Proxy"] --> S1A["Gunicorn + Flask\n(systemd :5000)"] --> S1D[("PostgreSQL 16\n127.0.0.1:5432")]
    end

    subgraph S2["Stage 2: Docker Containers (clinic-net)"]
        S2B["Browser :8080"] --> S2A["clinic-web\n(clinic-app:v1)"] --> S2D[("clinic-db\npostgres:16-alpine")]
        S2D --- S2V[("clinic-pgdata\nDocker Volume")]
    end

    subgraph S3["Stage 3: Kubernetes (Minikube)"]
        S3B["Browser :30080"] --> S3S["clinic-app-svc\n(NodePort)"]
        S3S --> S3P1["Pod 1\n(clinic-app:v1)"]
        S3S --> S3P2["Pod 2..4\n(clinic-app:v1)"]
        S3P1 --> S3DS["clinic-db Service\n(ClusterIP :5432)"]
        S3P2 --> S3DS
        S3DS --> S3DB[("clinic-db Pod")] --- S3PVC[("clinic-pgdata-pvc\n1Gi PVC")]
    end

    subgraph S4["Stage 4: Hybrid Architecture"]
        S4B["Browser :30080 / :8081"] --> S4S["K8s clinic-app-svc\n(NodePort)"]
        S4S --> S4P1["K8s Pod 1\n(clinic-app:v1)"]
        S4S --> S4P2["K8s Pod 2..4\n(clinic-app:v1)"]
        S4P1 -->|"TCP VM_IP:5432\n(DB_HOST)"| S4VM[("Stage 1 VM PostgreSQL\nclinic_db :5432")]
        S4P2 -->|"TCP VM_IP:5432\n(DB_HOST)"| S4VM
    end
```

---

## 2. Stage 4 Hybrid Architecture Diagram

```mermaid
flowchart LR
    Browser["Host / Clinic Browser"] -->|"HTTP :30080 / :8081"| Svc["Kubernetes Service\n(clinic-app-svc NodePort)"]
    subgraph K8s["Minikube Kubernetes Cluster (Stage 3)"]
        Svc --> Pod1["Pod 1\n(clinic-app:v1)"]
        Svc --> Pod2["Pod 2\n(clinic-app:v1)"]
        Svc -.->|"Scaled to 4"| Pod3["Pod 3..4\n(clinic-app:v1)"]
    end
    subgraph VM["Ubuntu Virtual Machine (Stage 1)"]
        PG[("PostgreSQL 16\nclinic_db :5432")]
    end
    Pod1 -->|"TCP <VM_IP>:5432\n(DB_HOST)"| PG
    Pod2 -->|"TCP <VM_IP>:5432\n(DB_HOST)"| PG
    Pod3 -.->|"TCP <VM_IP>:5432\n(DB_HOST)"| PG
```

## 3. Component Placement Explanation

- **Database on the Virtual Machine (Stage 1):** PostgreSQL (`clinic_db`) runs directly on the Ubuntu VM because stateful databases benefit from durable local disk storage, predictable I/O, and complete isolation from container or Pod lifecycles. Even if every Kubernetes application Pod is deleted or the cluster restarts, all appointment records remain safely stored on the VM.
- **Application Packaged as a Container Image (Stage 2):** The CareSlot Clinic Flask + Gunicorn web application is packaged in `clinic-app:v1`, guaranteeing identical Python dependencies across every replica and reading its database target dynamically from `DB_HOST` without modifying application code.
- **Application Orchestrated on Kubernetes (Stage 3):** The stateless web tier runs as a Kubernetes `Deployment` behind `clinic-app-svc`. Kubernetes provides automatic self-healing (replacing deleted or crashed Pods in seconds) and single-command horizontal scaling (`2 → 4` replicas), while every Pod connects back to the VM database via `<VM_IP>:5432`.
