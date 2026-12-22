# Verification Results & Four-Way Measurements — Stages 1 to 4

**Target VM:** `ubuntu-careslot` (`careslot-vm`, Ubuntu 24.04.3 LTS, IP `192.168.247.137`, 4 vCPU, 5120 MiB RAM, 40 GB virtual disk)  
**Workspace on VM:** `~/Cloud_project`

---

## Stage 1: Virtual Machine (Nginx + Gunicorn/Flask + PostgreSQL 16)

- **Services active (`systemctl is-active postgresql clinic-app nginx`):** `active`, `active`, `active`
- **Service restart time to HTTP 200:** `0.41 s` (`413 ms`)
- **Host browser / HTTP check (`http://192.168.247.137/health`):**
  ```json
  {"db_host":"127.0.0.1","hostname":"careslot-vm","status":"healthy","total_appointments":8}
  ```
- **Disk footprint:** `/opt/clinic-app` = `31M`, `/var/lib/postgresql` = `47M` (total VM root used: `1.9G`)
- **Idle process RSS memory:** `gunicorn`: `182.41 MiB`, `postgres`: `136.90 MiB`, `nginx`: `21.30 MiB` (service stack total: `~340.6 MiB`)
- **Application stop test (`sudo systemctl stop clinic-app`):** Nginx returned HTTP `502 Bad Gateway`; service remained down until `sudo systemctl start clinic-app`, after which HTTP `200` resumed with all database rows intact.

---

## Stage 2: Containers (Docker)

- **Images built/pulled:**
  - `clinic-app:v1`: `211MB`
  - `postgres:16-alpine`: `435MB`
  - Total Stage 2 image footprint: `646MB`
- **Docker network (`clinic-net`) & persistent volume (`clinic-pgdata`):**
  - `clinic-db` (`postgres:16-alpine`) on `clinic-net`, port `5432/tcp`
  - `clinic-web` (`clinic-app:v1`) on `clinic-net`, published `0.0.0.0:8080->5000/tcp`
- **Container restart time (`docker restart clinic-db clinic-web`) to HTTP 200:** `1.15 s` (`1147 ms`)
- **Idle container memory (`docker stats --no-stream`):**
  - `clinic-web`: `47.89 MiB`
  - `clinic-db`: `19.64 MiB`
  - Combined container idle memory: **`67.53 MiB`**
- **Volume persistence test (`clinic-pgdata`):**
  1. Booked synthetic record → `total_appointments` increased from `4` to `5`.
  2. Ran `docker restart clinic-db clinic-web`.
  3. Re-checked `http://127.0.0.1:8080/health` → `total_appointments: 5` remained stored.
- **Application stop test (`docker stop clinic-web`):** Host port `8080` refused connections (`curl` exit code `000` / connection refused) until `docker start clinic-web`; `clinic-pgdata` retained all data.
- **Host HTTP check (`http://192.168.247.137:8080/health`):**
  ```json
  {"db_host":"clinic-db","hostname":"6b3b4684af56","status":"healthy","total_appointments":5}
  ```

---

## Stage 3: Kubernetes (Minikube v1.39.0 / Kubernetes v1.37.0)

- **Cluster startup (`minikube start --driver=docker`):** `38.32 s` (`38321 ms`)
- **Manifests rollout (`postgres.yaml` + `clinic-app.yaml`, 2 replicas) to HTTP 200:** `16.87 s` (`16867 ms`)
- **Deployed resources:**
  - `persistentvolumeclaim/clinic-pgdata-pvc` (`Bound`, `1Gi`)
  - `deployment.apps/clinic-db` (`1/1` Ready) + `service/clinic-db` (`ClusterIP 10.105.250.113:5432`)
  - `deployment.apps/clinic-app` (`2/2` initial replicas) + `service/clinic-app-svc` (`NodePort 10.100.25.64:80 -> 30080/TCP`)
- **Initial 2-replica Pods & cgroup idle memory:**
  - `clinic-app-77cb89b8f7-n422m` (`10.244.0.7`): `50.78 MiB` (`53,248,000 B`)
  - `clinic-app-77cb89b8f7-qjcj5` (`10.244.0.8`): `50.23 MiB` (`52,670,464 B`)
  - `clinic-db-75c5fd9f5d-qshc5` (`10.244.0.9`): `107.07 MiB` (`112,271,360 B`)
  - Minikube node container total (`docker stats --no-stream minikube`): `1.336 GiB` (includes K8s control plane + Pods)
- **Disk footprint:** `kicbase:v0.0.51` (`1.89 GB`) + `clinic-app:v1` (`211 MB`) + `postgres:16-alpine` (`435 MB`) + `1 GiB` PVC
- **Self-healing & scaling:** Deleting a running Pod immediately triggered the ReplicaSet to create a replacement Pod while the Service kept returning HTTP `200`; `kubectl scale deployment clinic-app --replicas=4` scaled cleanly to `4/4` Ready Pods.

---

## Stage 4: Hybrid (PostgreSQL on VM + App on Minikube)

- **Deployment rollout (`clinic-app-hybrid.yaml`, 2 replicas connecting to `192.168.247.137:5432`) to HTTP 200:** `6.69 s` (`6687 ms`)
- **Health endpoint (`/health` via NodePort `192.168.49.2:30080` and forwarded `192.168.247.137:8081`):**
  ```json
  {"db_host":"192.168.247.137","hostname":"clinic-app-bb5644495-lhjtf","status":"healthy","total_appointments":8}
  ```
- **Idle Pod memory (2 replicas):**
  - `clinic-app-bb5644495-8pg9f`: `50.07 MiB` (`52,498,432 B`)
  - `clinic-app-bb5644495-lhjtf`: `49.09 MiB` (`51,474,432 B`)
  - Plus VM PostgreSQL RSS (`136.90 MiB`) and Minikube node (`~1.34 GiB`).
- **Booking via Kubernetes verified directly in VM PostgreSQL (`psql`):**
  ```text
   id |      patient_name       | appointment_date | time_slot 
  ----+-------------------------+------------------+-----------
    5 | Demo Patient HYB-134804 | 2026-12-18       | 15:00
    4 | Demo Patient D-04       | 2026-12-18       | 11:00
    3 | Demo Patient C-03       | 2026-12-18       | 10:30
    2 | Demo Patient B-02       | 2026-12-18       | 09:30
    1 | Demo Patient A-01       | 2026-12-18       | 09:00
  ```
- **Live Self-healing & data survival test:**
  - Deleted Pod `clinic-app-bb5644495-8pg9f` live.
  - ReplicaSet created replacement Pod `clinic-app-bb5644495-gmcf9` (`10.244.0.14`, `1/1 Running`).
  - `/health` continued returning HTTP `200` with `db_host: "192.168.247.137"` and `total_appointments: 8` (`PASS: data persisted on the VM database`).
- **Scaling 2 → 4 replicas (`kubectl scale deployment clinic-app --replicas=4`):**
  ```text
  NAME                         READY   STATUS    RESTARTS   AGE   IP            NODE
  clinic-app-bb5644495-bzqqs   1/1     Running   0          46s   10.244.0.13   minikube
  clinic-app-bb5644495-gmcf9   1/1     Running   0          7s    10.244.0.14   minikube
  clinic-app-bb5644495-lhjtf   1/1     Running   0          55s   10.244.0.11   minikube
  clinic-app-bb5644495-ls9j7   1/1     Running   0          46s   10.244.0.12   minikube
  ```

---

## Summary Table 7 — Four-Way Measured Comparison

| Metric | Stage 1: VM | Stage 2: Containers | Stage 3: Kubernetes | Stage 4: Hybrid |
| :--- | :--- | :--- | :--- | :--- |
| **Time to start the service** | `0.41 s` (`systemd` restart; ~`45 s` full VM boot) | `1.15 s` (`docker restart clinic-db clinic-web`) | `16.87 s` Pod rollout (`+38.32 s` Minikube start) | `6.69 s` app Pod rollout (`+38.32 s` if Minikube stopped; VM DB already up) |
| **Disk space used** | `31 MB` app + `47 MB` DB (`1.9 GB` VM OS used) | `646 MB` images (`211 MB` app + `435 MB` DB) + volume | `2.54 GB` images (`1.89 GB` `kicbase` + `646 MB` app/DB) + `1 GiB` PVC | `2.10 GB` (`1.89 GB` `kicbase` + `211 MB` app) + `47 MB` VM DB |
| **Memory used when idle** | `~340.6 MiB` RSS (`182.4` Gunicorn + `136.9` Postgres + `21.3` Nginx) | **`~67.5 MiB`** (`47.89 MiB` `clinic-web` + `19.64 MiB` `clinic-db`) | `~208 MiB` Pods (`50.8 + 50.2 + 107.1 MiB`), `1.336 GiB` Minikube node total | `~99.2 MiB` app Pods (`50.1 + 49.1 MiB`) + `136.9 MiB` VM Postgres (`~1.34 GiB` Minikube node) |
| **Behaviour when app is stopped** | `systemctl stop clinic-app` → Nginx returns `502 Bad Gateway`; stays down until started; DB intact | `docker stop clinic-web` → Port `8080` refuses connections; `unless-stopped` auto-restarts crashes only; volume intact | `kubectl delete pod` → ReplicaSet self-heals replacement Pod immediately; Service stays up; PVC intact | `kubectl delete pod` → ReplicaSet self-heals replacement Pod; Service stays up; VM DB intact across cluster loss |
| **Effort to run 4 copies** | High: manual multi-port `systemd` units + Nginx `upstream` config | Medium: `docker compose --scale` + separate reverse proxy / ports | Minimal (1 command): `kubectl scale deployment clinic-app --replicas=4` | Minimal (1 command): `kubectl scale deployment clinic-app --replicas=4` |
