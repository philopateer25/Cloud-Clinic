# Verification Results — Stages 1 to 3

**Target VM:** `Ubuntu 64-bit` (Ubuntu 24.04.3 LTS, IP `192.168.247.129`, 4 vCPU, 5.8 GiB RAM)  
**Workspace on VM:** `/home/ahmed/Cloud_project`

---

## Stage 1: Virtual Machine (Nginx + Gunicorn/Flask + PostgreSQL)

- **Services active (`systemctl is-active postgresql clinic-app nginx`):** `active`, `active`, `active`
- **Host browser / HTTP check (`http://192.168.247.129/health`):**
  ```json
  {"db_host":"127.0.0.1","hostname":"ahmed-VMware-Virtual-Platform","status":"healthy","total_appointments":4}
  ```
- **App directory disk footprint (`/opt/clinic-app`):** `31M`

---

## Stage 2: Containers (Docker)

- **Image built:** `clinic-app:v1` (`edafdd37ac3d`, disk usage `211MB`, content size `52MB`)
- **Database image:** `postgres:16-alpine` (`f2f98726820d`, disk usage `420MB`, content size `117MB`)
- **Docker network (`clinic-net`):**
  - `clinic-db`: `172.18.0.2/16`
  - `clinic-web`: `172.18.0.3/16` (published `0.0.0.0:8080->5000/tcp`)
- **Idle container memory (`docker stats --no-stream`):**
  - `clinic-web`: `46.02MiB`
  - `clinic-db`: `20.61MiB`
- **Volume persistence test (`clinic-pgdata`):**
  1. Booked `Demo Patient E-05` (`14:00`) → `total_appointments` increased from `4` to `5`.
  2. Ran `docker restart clinic-db clinic-web`.
  3. Re-checked `http://127.0.0.1:8080/health` and `/api/appointments` → `total_appointments: 5` and `Demo Patient E-05` remained stored.
- **Host HTTP check (`http://192.168.247.129:8080/health`):**
  ```json
  {"db_host":"clinic-db","hostname":"7c3af2199267","status":"healthy","total_appointments":5}
  ```

---

## Stage 3: Kubernetes (Minikube v1.39.0 / Kubernetes v1.37.0)

- **Deployed resources:**
  - `persistentvolumeclaim/clinic-pgdata-pvc` (`Bound`, `1Gi`)
  - `deployment.apps/clinic-db` (`1/1` Ready) + `service/clinic-db` (`ClusterIP 10.99.96.69:5432`)
  - `deployment.apps/clinic-app` (`2/2` initial replicas) + `service/clinic-app-svc` (`NodePort 10.108.76.21:80 -> 30080/TCP`)
- **Initial 2-replica Pods:**
  - `clinic-app-77cb89b8f7-l7kpw` (`10.244.0.6`)
  - `clinic-app-77cb89b8f7-xzf8f` (`10.244.0.5`)
- **Service URL (`http://192.168.49.2:30080/health`):** Observed responses balanced across both Pod hostnames (`l7kpw` and `xzf8f`).
- **Self-healing verification:**
  1. Booked `Demo Patient K8S-01` (`13:30`) → `total_appointments: 5`.
  2. Deleted Pod `clinic-app-77cb89b8f7-l7kpw`.
  3. ReplicaSet immediately created replacement Pod `clinic-app-77cb89b8f7-dnltl` (`10.244.0.7`, Ready `1/1`).
  4. Verified `Demo Patient K8S-01` remained intact via `/api/appointments`.
- **Scaling verification (`kubectl scale deployment clinic-app --replicas=4`):**
  - Scaled to `4/4` Ready Pods:
    - `clinic-app-77cb89b8f7-dnltl` (`10.244.0.7`)
    - `clinic-app-77cb89b8f7-j4skk` (`10.244.0.9`)
    - `clinic-app-77cb89b8f7-pwwx6` (`10.244.0.8`)
    - `clinic-app-77cb89b8f7-xzf8f` (`10.244.0.5`)
  - Curling `http://192.168.49.2:30080/health` returned `status: healthy`, `total_appointments: 5` across multiple Pod hostnames (`dnltl`, `j4skk`, `pwwx6`).
