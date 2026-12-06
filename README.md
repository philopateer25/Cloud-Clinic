# CET 322 Course Project — Track C: CareSlot Healthcare Clinic Appointments

**Track C (Healthcare):** Patients book a time slot and the clinic views the daily appointment list.  
**Data Notice:** Synthetic demo data only. No real patient information is used.

This repository covers **Stages 1 to 3** of the CET 322 *One Service, Four Ways* project.

## Architecture (Two Communicating Components)

1. **Web Application (`app/`)**: Python Flask + Gunicorn service (`app.py`, `templates/`) serving:
   - **Public Patient Booking (`/` & `POST /book`):** Open to everyone to book a clinic time slot with double-booking prevention per department, date, and time slot
   - **Clinic Admin Daily List (`/login` & `/admin`):** Protected by admin session authentication (`ADMIN_USER` / `ADMIN_PASSWORD`, demo default `admin` / `cloud`) to view the daily appointment list, update statuses (`Scheduled` → `Checked-In` → `Completed`), and cancel bookings
   - JSON endpoints: `/health` (public for probes) and `/api/appointments` (admin-protected)
2. **Data Store (PostgreSQL)**: Stores the `appointments` table (`clinic_db`), configured via environment variables `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, and `DB_PASSWORD`.

## Repository Layout

```text
Cloud_project/
├── README.md
├── app/
│   ├── app.py
│   ├── requirements.txt
│   ├── Dockerfile
│   ├── .dockerignore
│   └── templates/
│       └── index.html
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
└── docs/
    └── verification-results.md
```

## Quick Run Guide (Stages 1–3)

### Stage 1: Virtual Machine (Ubuntu + PostgreSQL + Nginx)
Follow the repeatable installation steps in [`stage1-vm/INSTALL.md`](stage1-vm/INSTALL.md).
- Service runs via `systemd` (`clinic-app.service`) on `127.0.0.1:5000`
- Nginx proxies port `80` to `127.0.0.1:5000`
- Open in host browser: `http://<VM_IP>/` (verified at `http://192.168.247.129/`)

### Stage 2: Containers (Docker Network + Persistent Volume)
Run the two-container setup (`clinic-db` + `clinic-web`) on the `clinic-net` bridge network with persistent volume `clinic-pgdata`:
```bash
./stage2-containers/docker-commands.sh
```
Or with Docker Compose:
```bash
docker compose -f stage2-containers/compose.yaml up -d --build
```
- Open in host browser: `http://<VM_IP>:8080/` (verified at `http://192.168.247.129:8080/`)

### Stage 3: Kubernetes (Minikube)
Deploy PostgreSQL (`clinic-db` + `clinic-pgdata-pvc`) and the application (`clinic-app` Deployment with 2 replicas behind `clinic-app-svc` NodePort `30080`), then verify self-healing and scaling:
```bash
./stage3-kubernetes/k8s-commands.sh
```
- Access inside the VM: `http://$(minikube ip):30080/` (verified at `http://192.168.49.2:30080/`) or `minikube service clinic-app-svc --url`
- To forward to the Windows host browser:
  ```bash
  kubectl port-forward --address 0.0.0.0 svc/clinic-app-svc 8081:80
  ```
  Then open `http://<VM_IP>:8081/`.
- Self-healing command:
  ```bash
  kubectl delete pod <pod-name>
  kubectl get pods -l app=clinic-app
  ```
- Scaling command (2 → 4 replicas):
  ```bash
  kubectl scale deployment clinic-app --replicas=4
  kubectl get pods -l app=clinic-app
  ```
