# Final Demo Script (Table 6), Backup Video (D6) & Viva Q&A Guide (Table 10)

---

## 1. 10-Minute Final Presentation Plan (Exact Table 6 Structure)

| Time | Segment | What to Show / Say |
| :--- | :--- | :--- |
| **1 min** | **Problem Statement** | Clinics need conflict-free appointment booking and a daily view for staff. **CareSlot** has 2 components: Flask + Gunicorn web app (`/` booking + `/admin` daily list) and PostgreSQL 16 (`appointments` table with unique slot constraint). Synthetic demo data only. |
| **2 min** | **Architecture** | Show the unified 4-way + Hybrid Mermaid diagram in [`stage4-hybrid/ARCHITECTURE.md`](../stage4-hybrid/ARCHITECTURE.md). Explain how the same app image (`clinic-app:v1`) switches DB target via `DB_HOST` and why PostgreSQL stays on the VM (stateful durability) while the stateless app runs on Kubernetes. |
| **4 min** | **Live System (Hybrid + Scaling)** | Show `http://192.168.247.137:8081/` (or `http://$(minikube ip):30080/`). Open `/health` to prove `db_host = 192.168.247.137`. Book a new patient slot in the browser, show it inside VM PostgreSQL (`psql`), then run `kubectl scale deployment clinic-app --replicas=4` and show `4/4 Running` Pods. |
| **1 min** | **Self-Healing Test** | Ask the TA to pick any Pod from `kubectl get pods -l app=clinic-app`. Run `kubectl delete pod <TA-chosen-pod>`, immediately run `kubectl get pods -l app=clinic-app -w` to show the ReplicaSet creating a replacement Pod, and refresh the browser / `/health` to prove zero data loss. |
| **2 min** | **Results (Table 7)** | Present Table 7 from [`verification-results.md`](verification-results.md): Stage 2 Containers use the least idle memory (`67.5 MiB`), Stage 3/4 scale to 4 copies with 1 command and self-heal automatically, and Stage 4 Hybrid gives the best balance of data durability + orchestration. |

---

## 2. Backup Video Checklist (D6 — ~3 Minutes)

Record one continuous ~3-minute screen recording before the demo covering:
1. **0:00–0:40 (Stage 1 VM):** `systemctl is-active postgresql clinic-app nginx` + open `http://192.168.247.137/` in browser.
2. **0:40–1:20 (Stage 2 Docker):** `docker ps` + `docker restart clinic-web clinic-db` + open `http://192.168.247.137:8080/` showing persisted data.
3. **1:20–2:05 (Stage 3 K8s):** `kubectl get pods` + delete a Pod (self-healing) + `kubectl scale deployment clinic-app --replicas=4`.
4. **2:05–3:00 (Stage 4 Hybrid):** `curl http://$(minikube ip):30080/health` (`db_host` = VM IP) + book appointment in browser + `sudo -u postgres psql -d clinic_db -c "SELECT * FROM appointments ORDER BY id DESC LIMIT 3;"`.

---

## 3. Sample Viva Q&A (Table 10 — Every Member Must Know These)

1. **Proposal (D1): What is the smallest version of this service that still works?**  
   A single Flask web route (`/` + `POST /book`) and `/health` endpoint connected to one PostgreSQL `appointments` table with the unique `(department, appointment_date, time_slot)` constraint.

2. **Stage 1 & 2: What is the role of the hypervisor? What is the difference between an image and a container?**  
   - **Hypervisor (VMware Workstation / VirtualBox):** Emulates virtual hardware (`vCPU`, RAM, virtual NIC, virtual disk) to run a complete isolated guest OS (Ubuntu 24.04) with its own Linux kernel.  
   - **Image vs. Container:** A Docker **image** (`clinic-app:v1`) is an immutable, read-only layered template containing the app code and dependencies. A **container** (`clinic-web`) is a live, isolated running instance of that image with a writable layer, sharing the host Linux kernel.

3. **Stage 3 (Kubernetes): What replaced the deleted Pod? What does the Service do?**  
   - The **ReplicaSet** controller (managed by the `clinic-app` Deployment) continuously reconciles actual Pod count against desired `replicas`; when a Pod is deleted, the ReplicaSet immediately creates a new replacement Pod.  
   - The **Service** (`clinic-app-svc`, `NodePort 30080`) provides a stable virtual IP/port and automatically updates its `Endpoints` to load-balance traffic only across healthy (`Ready`) Pods, hiding changing Pod IPs.

4. **Stage 4 (Hybrid): Why is the database on a VM? How does the K8s application find it?**  
   - The database holds **stateful, persistent data** (`appointments`); keeping it on the VM isolates it from ephemeral Pod/cluster restarts and leverages stable local disk storage.  
   - Kubernetes Pods find it via the `DB_HOST` environment variable set to the VM's IP (`192.168.247.137:5432`) in `clinic-app-hybrid.yaml`, with PostgreSQL configured (`listen_addresses = '*'` and `pg_hba.conf`) to accept connections from the Minikube subnet.

5. **Final Demo & Report: Based on your own Table 7 measurements, which model uses less idle memory and why?**  
   - **Stage 2 (Docker Containers)** uses the least idle memory (`~67.5 MiB` total: `47.89 MiB` for `clinic-web` + `19.64 MiB` for `clinic-db`).  
   - **Why:** Containers share the existing kernel without booting a separate OS/systemd stack (unlike Stage 1 at `~340.6 MiB` RSS) and without running Kubernetes control-plane components (`kube-apiserver`, `etcd`, `kubelet`, CoreDNS, which bring the Minikube node in Stages 3–4 to `1.336 GiB`).

---

## 4. Quick Commands to Run Yourself on `ubuntu-careslot` (`192.168.247.137`)

### Which VM to open in VMware Workstation?
- Open **`ubuntu-careslot`** (sign in with your own VM account; never commit its password).
- Or connect directly from Windows PowerShell:
  ```powershell
  ssh YOUR_VM_USER@192.168.247.137
  ```

### Step-by-Step Verification Commands Inside the VM

```bash
cd ~/Cloud_project
```

1. **Check Stage 1 (VM: Nginx + Gunicorn + PostgreSQL):**
   ```bash
   systemctl is-active postgresql clinic-app nginx   # Verify all 3 VM services are active
   curl -s http://127.0.0.1/health; echo ""         # Test Stage 1 via Nginx (browser: http://192.168.247.137/)
   ```

2. **Check Stage 2 (Docker Containers):**
   ```bash
   docker ps --filter "name=clinic-"                # View running clinic-web and clinic-db containers
   docker stats --no-stream clinic-web clinic-db    # Check live idle RAM usage
   curl -s http://127.0.0.1:8080/health; echo ""    # Test Stage 2 (browser: http://192.168.247.137:8080/)
   ```
   To restart Stage 2 from scratch: `./stage2-containers/docker-commands.sh`

3. **Run Stage 3 (Full Kubernetes inside Minikube):**
   ```bash
   ./stage3-kubernetes/k8s-commands.sh              # Starts Minikube, deploys DB + 2 Pods, tests self-heal & scale 2->4
   ```

4. **Run Stage 4 (Hybrid: PostgreSQL on VM + App on Kubernetes):**
   ```bash
   ./stage4-hybrid/hybrid-commands.sh               # Configures VM DB, removes K8s DB, deploys Hybrid Pods, tests self-heal & scale
   ```

5. **Expose Stage 3/4 to the Windows Browser (`http://192.168.247.137:8081/`):**
   ```bash
   kubectl port-forward --address 0.0.0.0 svc/clinic-app-svc 8081:80
   ```
   *(Keep that terminal open while testing in Windows browser, or press `Ctrl+C` when done.)*

6. **Live Self-Healing & Scaling Commands (for TA Demo):**
   ```bash
   kubectl get pods -l app=clinic-app -o wide                        # List Pods and IPs
   kubectl delete pod <pod-name-chosen-by-TA>                        # Delete Pod live (ReplicaSet replaces it immediately)
   kubectl scale deployment clinic-app --replicas=4                  # Scale 2 -> 4 replicas with 1 command
   sudo -u postgres psql -d clinic_db -c "SELECT * FROM appointments ORDER BY id DESC LIMIT 5;"  # Verify VM DB rows
   ```
