# CET 322 Course Project — Track C: CareSlot Healthcare Clinic Appointments

**Track C (Healthcare):** Patients book a time slot and the clinic views the daily appointment list.  
**Data Notice:** Synthetic demo data only. No real patient, personal, or student information is used. Default demo credentials (`admin` / `cloud`, `clinic_demo_pass`) are strictly for local lab demonstrations — never commit real secrets.

This repository covers **Stages 1 to 4** of the CET 322 *One Service, Four Ways* project (**VM**, **Containers**, **Kubernetes**, and **Hybrid**).

## Architecture (Two Communicating Components)

1. **Web Application (`app/`)**: Python Flask + Gunicorn service (`app.py`, `templates/`) serving:
   - **Public Patient Booking (`/` & `POST /book`):** Open to everyone to book a clinic time slot with double-booking prevention per department, date, and time slot (`UNIQUE (department, appointment_date, time_slot)`).
   - **Clinic Admin Daily List (`/login` & `/admin`):** Protected by admin session authentication (`ADMIN_USER` / `ADMIN_PASSWORD`, demo default `admin` / `cloud`) to view the daily appointment list, update statuses (`Scheduled` → `Checked-In` → `Completed`), and cancel bookings.
   - **JSON Endpoints:** `/health` (public health & DB connectivity probe) and `/api/appointments` (admin-protected JSON list).
2. **Data Store (PostgreSQL 16)**: Stores the `appointments` table (`clinic_db`), configured dynamically via environment variables `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, and `DB_PASSWORD`.

## Repository Layout

```text
Cloud_project/
├── README.md
├── .gitignore
├── app/
│   ├── app.py
│   ├── requirements.txt
│   ├── Dockerfile
│   ├── .dockerignore
│   └── templates/
│       ├── index.html
│       ├── login.html
│       └── admin.html
├── stage1-vm/
│   ├── INSTALL.md
│   ├── clinic-app.service
│   ├── init_db.sql
│   └── nginx-clinic.conf
├── stage2-containers/
│   ├── compose.yaml
│   └── docker-commands.sh
├── stage3-kubernetes/
│   ├── clinic-app.yaml
│   ├── postgres.yaml
│   └── k8s-commands.sh
├── stage4-hybrid/
│   ├── ARCHITECTURE.md
│   ├── clinic-app-hybrid.yaml
│   ├── setup-vm-db.sh
│   └── hybrid-commands.sh
└── docs/
    ├── verification-results.md
    ├── technical-report.md
    └── demo-and-viva-guide.md
```

## Quick Run Guide (Stages 1–4)

### Stage 1: Virtual Machine (Ubuntu + PostgreSQL + Nginx)
Follow the repeatable installation steps in [`stage1-vm/INSTALL.md`](stage1-vm/INSTALL.md).
- Service runs via `systemd` (`clinic-app.service`) on `127.0.0.1:5000`
- Nginx proxies port `80` to `127.0.0.1:5000`
- Open in host browser: `http://<VM_IP>/` (verified at `http://192.168.247.137/`)

### Stage 2: Containers (Docker Network + Persistent Volume)
Run the two-container setup (`clinic-db` + `clinic-web`) on the `clinic-net` bridge network with persistent volume `clinic-pgdata`:
```bash
chmod +x stage2-containers/docker-commands.sh
./stage2-containers/docker-commands.sh
```
Or with Docker Compose:
```bash
docker compose -f stage2-containers/compose.yaml up -d --build
```
- Open in host browser: `http://<VM_IP>:8080/` (verified at `http://192.168.247.137:8080/`)

### Stage 3: Kubernetes (Minikube)
Deploy PostgreSQL (`clinic-db` + `clinic-pgdata-pvc`) and the application (`clinic-app` Deployment with 2 replicas behind `clinic-app-svc` NodePort `30080`), then verify self-healing and scaling:
```bash
chmod +x stage3-kubernetes/k8s-commands.sh
./stage3-kubernetes/k8s-commands.sh
```
- Access inside the VM: `http://$(minikube ip):30080/` (verified at `http://192.168.49.2:30080/`) or `minikube service clinic-app-svc --url`
- Forward to the Windows host browser:
  ```bash
  kubectl port-forward --address 0.0.0.0 svc/clinic-app-svc 8081:80
  ```
  Then open `http://<VM_IP>:8081/` (verified at `http://192.168.247.137:8081/`).
- Live self-healing test:
  ```bash
  kubectl delete pod <pod-name>
  kubectl get pods -l app=clinic-app -o wide
  ```
- One-command scaling (2 → 4 replicas):
  ```bash
  kubectl scale deployment clinic-app --replicas=4
  kubectl get pods -l app=clinic-app -o wide
  ```

### Stage 4: Hybrid (PostgreSQL on the VM + App on Kubernetes)
The database stays on the Stage 1 Ubuntu VM, while the application runs as the Stage 2 container image (`clinic-app:v1`) on the Stage 3 Minikube cluster. Each Pod reaches PostgreSQL over the network through `DB_HOST=<VM_IP>`. See the four-way and hybrid diagrams plus placement reasoning in [`stage4-hybrid/ARCHITECTURE.md`](stage4-hybrid/ARCHITECTURE.md).

**Prerequisites:** Stage 1 PostgreSQL is installed on the VM (`init_db.sql` applied), and Docker + Minikube + `kubectl` are installed.

```bash
chmod +x stage4-hybrid/*.sh
./stage4-hybrid/hybrid-commands.sh                  # auto-detects the VM IP
./stage4-hybrid/hybrid-commands.sh 192.168.247.137  # or pass VM IP explicitly
```
The script will:
1. Run `setup-vm-db.sh` (PostgreSQL `listen_addresses='*'`, `pg_hba.conf` rules for Minikube/Docker subnets, `ufw` rule if active, restart).
2. Remove the in-cluster Stage 3 database (`postgres.yaml`, including its PVC) so only the VM database is used.
3. Deploy `clinic-app-hybrid.yaml` (2 replicas) with `DB_HOST` set to the VM IP.
4. Book a test appointment through Kubernetes and confirm the row is stored in the VM PostgreSQL.
5. Delete a Pod (self-healing) and confirm the data is unchanged, then scale 2 → 4 replicas.

## Project Documentation & Evidence

- **Architecture Diagrams (All 4 Models + Hybrid):** [`stage4-hybrid/ARCHITECTURE.md`](stage4-hybrid/ARCHITECTURE.md)
- **Live Measurements & Verification Outputs (Table 7):** [`docs/verification-results.md`](docs/verification-results.md)
- **Technical Report (D4, 6 Sections + AI Declaration + D7 Table):** [`docs/technical-report.md`](docs/technical-report.md)
- **Final Demo Script (Table 6), Backup Video & Viva Q&A (Table 10):** [`docs/demo-and-viva-guide.md`](docs/demo-and-viva-guide.md)
