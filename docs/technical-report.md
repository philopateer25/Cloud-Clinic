# CET 322 Technical Report — One Service, Four Ways (Track C: CareSlot Clinic)

**Course:** CET 322 Introduction to Cloud Computing (Fall 2026)  
**Track:** Track C — Healthcare Clinic Appointments (*CareSlot*)  
**Target Environment:** `ubuntu-careslot` (Ubuntu 24.04.3 LTS, 4 vCPU, 5 GiB RAM, IP `192.168.247.137`)  
**Data Notice:** Synthetic demo data only (`Demo Patient A-01`, etc.); no real patient or personal records are used.

---

## 1. Problem Statement & System Scope

Small outpatient clinics often rely on manual booking sheets, leading to double-booked time slots and poor visibility into daily patient flow. **CareSlot** solves this with a minimal, realistic two-component cloud service:

1. **Web Application (`app/app.py` + `templates/`):** A Python **Flask** + **Gunicorn** service exposing:
   - Public patient time-slot booking (`GET /`, `POST /book`) with database-enforced double-booking prevention (`UNIQUE (department, appointment_date, time_slot)`).
   - Authenticated Clinic Admin daily dashboard (`GET /login`, `GET /admin`, status updates `Scheduled` → `Checked-In` → `Completed`, and cancellations).
   - JSON endpoints: `/health` (for Kubernetes/Docker probes and verification) and `/api/appointments` (admin-protected).
2. **Data Store (PostgreSQL 16):** Stores the `appointments` table in `clinic_db`, configured purely via environment variables (`DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`) so the exact same application code runs unchanged across all four deployment models.

---

## 2. System Architecture (Four Models & Hybrid Design)

```mermaid
flowchart TB
    subgraph S1["Stage 1: Virtual Machine"]
        S1B["Host Browser :80"] --> S1N["Nginx Reverse Proxy"] --> S1A["Gunicorn + Flask\n(systemd :5000)"] --> S1D[("PostgreSQL 16\n127.0.0.1:5432")]
    end

    subgraph S2["Stage 2: Docker Containers (clinic-net)"]
        S2B["Host Browser :8080"] --> S2A["clinic-web\n(clinic-app:v1)"] --> S2D[("clinic-db\npostgres:16-alpine")]
        S2D --- S2V[("clinic-pgdata\nDocker Volume")]
    end

    subgraph S3["Stage 3: Kubernetes (Minikube)"]
        S3B["Browser :30080"] --> S3S["clinic-app-svc\n(NodePort)"]
        S3S --> S3P1["Pod 1\n(clinic-app:v1)"]
        S3S --> S3P2["Pod 2..4\n(clinic-app:v1)"]
        S3P1 --> S3DS["clinic-db\n(ClusterIP :5432)"]
        S3P2 --> S3DS
        S3DS --> S3DB[("clinic-db Pod")] --- S3PVC[("clinic-pgdata-pvc\n1Gi PVC")]
    end

    subgraph S4["Stage 4: Hybrid Architecture"]
        S4B["Browser :30080 / :8081"] --> S4S["K8s clinic-app-svc\n(NodePort)"]
        S4S --> S4P1["K8s Pod 1\n(clinic-app:v1)"]
        S4S --> S4P2["K8s Pod 2..4\n(clinic-app:v1)"]
        S4P1 -->|"TCP 192.168.247.137:5432"| S4VM[("Stage 1 VM PostgreSQL\nclinic_db :5432")]
        S4P2 -->|"TCP 192.168.247.137:5432"| S4VM
    end
```

### Hybrid Component Placement Rationale
- **Stateful Database on the VM (Stage 1):** PostgreSQL (`clinic_db`) stays on the Ubuntu VM because databases require durable storage, predictable disk I/O, and isolation from stateless Pod restarts. Deleting Pods or resetting the Minikube cluster leaves all clinic appointments untouched on the VM.
- **Containerized Stateless App (Stage 2):** Packaging Flask + Gunicorn into `clinic-app:v1` guarantees identical Python/system dependencies across replicas and routes DB traffic dynamically via `DB_HOST`.
- **Kubernetes Orchestration (Stage 3):** Running the stateless web tier as a `Deployment` behind `clinic-app-svc` provides automatic self-healing and one-command horizontal scaling (`2 → 4` replicas).

---

## 3. Implementation Across Stages 1–4

- **Stage 1 (`stage1-vm/`):** Ubuntu 24.04 VM running PostgreSQL (`init_db.sql`), Gunicorn via `systemd` (`clinic-app.service` on `127.0.0.1:5000`), and Nginx (`nginx-clinic.conf`) proxying port `80` to the host browser.
- **Stage 2 (`stage2-containers/`):** Custom `app/Dockerfile` (`python:3.12-slim`) built into `clinic-app:v1`; `compose.yaml` and `docker-commands.sh` run `clinic-web` and `clinic-db` (`postgres:16-alpine`) on bridge network `clinic-net` with persistent volume `clinic-pgdata` and host port `8080:5000`.
- **Stage 3 (`stage3-kubernetes/`):** Minikube (`--driver=docker`) runs `postgres.yaml` (`clinic-pgdata-pvc` 1Gi + `clinic-db` Deployment + ClusterIP Service) and `clinic-app.yaml` (`clinic-app` Deployment with 2 replicas, `/health` probes, resource limits, and `clinic-app-svc` NodePort `30080`).
- **Stage 4 (`stage4-hybrid/`):** `setup-vm-db.sh` configures VM PostgreSQL (`listen_addresses = '*'`, `pg_hba.conf` rules for `192.168.49.0/24` and Docker/Pod CIDRs). `hybrid-commands.sh` removes the in-cluster `clinic-db` and deploys `clinic-app-hybrid.yaml` with `DB_HOST=192.168.247.137`.

---

## 4. Verification & Live Evidence

All four stages were executed and verified on `192.168.247.137`:
- **Stage 1:** `systemctl is-active postgresql clinic-app nginx` → all `active`; `http://192.168.247.137/health` returned `200 OK` (`db_host: "127.0.0.1"`).
- **Stage 2:** Booked appointment, ran `docker restart clinic-db clinic-web`, confirmed `total_appointments` persisted in `clinic-pgdata` at `http://192.168.247.137:8080/health`.
- **Stage 3:** Verified 2/2 Pods Ready, deleted a Pod live (replaced immediately by ReplicaSet), and scaled `2 → 4` replicas cleanly.
- **Stage 4 (Hybrid):** Booked `Demo Patient HYB-134804` via Kubernetes NodePort (`http://192.168.49.2:30080`), verified row `#5` directly in VM `psql`, deleted Pod `clinic-app-bb5644495-8pg9f` live (replaced by `clinic-app-bb5644495-gmcf9` with `total_appointments: 8` unchanged), and scaled `2 → 4` replicas.

> **Report Export Checklist — Screenshots to Embed Before PDF Submission:**  
> 1. *Stage 1:* Browser at `http://192.168.247.137/` + `systemctl status clinic-app nginx postgresql`  
> 2. *Stage 2:* `docker ps` + `docker stats --no-stream` + browser at `http://192.168.247.137:8080/`  
> 3. *Stage 3:* `kubectl get pods,svc` before/after `kubectl delete pod` and after `kubectl scale --replicas=4`  
> 4. *Stage 4:* `./stage4-hybrid/hybrid-commands.sh` output showing `db_host: 192.168.247.137`, `psql` query result, and browser at `http://192.168.247.137:8081/admin`

---

## 5. Four-Way Comparison & Measurements (Table 7)

All measurements below were recorded directly on `careslot-vm` (`192.168.247.137`; full raw outputs in [`verification-results.md`](verification-results.md)):

| Metric | Stage 1: VM | Stage 2: Containers | Stage 3: Kubernetes | Stage 4: Hybrid |
| :--- | :--- | :--- | :--- | :--- |
| **Time to start the service** | `0.41 s` (`systemd` restart; ~`45 s` VM boot) | `1.15 s` (`docker restart` DB + app) | `16.87 s` rollout (`+38.32 s` Minikube start) | `6.69 s` app rollout (`+38.32 s` cluster start; VM DB already up) |
| **Disk space used** | `31 MB` app + `47 MB` DB (`1.9 GB` VM OS) | `646 MB` images (`211 MB` + `435 MB`) | `2.54 GB` images (`1.89 GB` `kicbase` + `646 MB`) + `1 GiB` PVC | `2.10 GB` (`1.89 GB` `kicbase` + `211 MB` app) + `47 MB` VM DB |
| **Memory used when idle** | `~340.6 MiB` RSS (`182.4` app + `136.9` DB + `21.3` Nginx) | **`~67.5 MiB`** (`47.89` web + `19.64` DB) | `~208 MiB` Pods (`1.336 GiB` Minikube node total) | `~99.2 MiB` app Pods + `136.9 MiB` VM DB (`~1.34 GiB` Minikube node) |
| **Behaviour when app is stopped** | `systemctl stop` → Nginx `502 Bad Gateway`; manual recovery | `docker stop` → connection refused; `unless-stopped` only restarts crashes | `kubectl delete pod` → ReplicaSet self-heals Pod; Service stays up; PVC intact | `kubectl delete pod` → ReplicaSet self-heals Pod; VM DB stays isolated & intact |
| **Effort to run 4 copies** | High (manual ports + Nginx `upstream`) | Medium (`--scale` + reverse proxy) | **Minimal:** 1 command (`kubectl scale --replicas=4`) | **Minimal:** 1 command (`kubectl scale --replicas=4`) |

### Analysis of Results
- **Lowest Idle Memory — Stage 2 (Docker Containers, `~67.5 MiB`):** Containers share the existing Linux kernel and omit both a full guest OS/systemd stack (Stage 1) and the Kubernetes control plane (`kube-apiserver`, `etcd`, `kubelet`, CoreDNS, which bring the Minikube node in Stages 3–4 to `1.336 GiB`). Additionally, `postgres:16-alpine` uses ~`19.6 MiB` vs. `136.9 MiB` for Ubuntu's native PostgreSQL package.
- **Fastest Scaling & Recovery — Stages 3 & 4 (Kubernetes / Hybrid):** While Stage 1/2 restart a single instance slightly faster (`0.41–1.15 s`), they require manual intervention after `systemctl stop` / `docker stop` and manual load-balancer wiring to run 4 copies. Kubernetes self-heals deleted Pods automatically with zero downtime across replicas and scales `2 → 4` with a single command.
- **Best Production Trade-off — Stage 4 (Hybrid):** Combining VM-hosted stateful storage (PostgreSQL) with Kubernetes-orchestrated stateless containers (`clinic-app:v1`) removes in-cluster PVC fragility while retaining instant horizontal scaling and self-healing.

---

## 6. Conclusion, AI Tool Declaration & Team Contribution (D7)

### Conclusion
Deploying **CareSlot** four ways proved that separating configuration (`DB_HOST`) from code enables seamless portability from bare VM services to containers, Kubernetes, and hybrid cloud architectures. Containers minimize idle resource overhead (`67.5 MiB`), whereas the Stage 4 Hybrid model provides the strongest balance of resilience, scalability, and stateful data safety.

### AI Assistant Usage Declaration
In accordance with CET 322 Academic Integrity guidelines, the team declares that an AI coding assistant (**Antigravity / Gemini**) was used as a productivity aid for Flask template scaffolding, Dockerfile/Kubernetes YAML boilerplate review, script debugging, and VM setup troubleshooting. All architecture decisions, deployments, live measurements (Table 7), and code understanding were verified and executed directly by the team.

### Team Contribution Statement (D7 — Verify roles, names, IDs and actual contributions before submission)

| Member Name | Student ID | Role | Responsibilities & Completed Components | Contribution % |
| :--- | :--- | :--- | :--- | :--- |
| *`<Team Lead>`* | *`<ID>`* | VM & Stage 4 Hybrid | Ubuntu VM setup, Stage 1 systemd/Nginx/PostgreSQL, Stage 4 `setup-vm-db.sh` & `hybrid-commands.sh` | *`<Actual %>`* |
| *`<Member 2>`* | *`<ID>`* | Application & DB | Flask `app.py`, HTML templates, PostgreSQL schema & `/health` endpoint | *`<Actual %>`* |
| *`<Member 3>`* | *`<ID>`* | Stage 2 Containers | `Dockerfile`, `compose.yaml`, `docker-commands.sh`, persistence verification | *`<Actual %>`* |
| *`<Member 4>`* | *`<ID>`* | Stage 3 Kubernetes | `postgres.yaml`, `clinic-app.yaml`, `k8s-commands.sh`, self-healing & scaling tests | *`<Actual %>`* |
| *`<Member 5>`* | *`<ID>`* | QA, Measurements & Report | Table 7 benchmarks, screenshots, backup video (D6), Technical Report (D4) | *`<Actual %>`* |
