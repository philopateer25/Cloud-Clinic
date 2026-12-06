# Clinic Appointments: One Service, Four Ways

CET322 Introduction to Cloud Computing course project, Track C (Healthcare).
Team: [Team name], ID [Team ID].

Patients book a time slot with a doctor, and the clinic sees the daily list.
The same two components run under four deployment models:

| Stage | Model | Where the app runs | Where the database runs |
| --- | --- | --- | --- |
| 1 | Virtual machine | Ubuntu VM, Gunicorn behind Nginx | Same VM (PostgreSQL 16) |
| 2 | Containers | `app` container | `db` container + `pgdata` volume |
| 3 | Kubernetes | Deployment, 2 replicas, NodePort 30080 | `db` Deployment + PVC |
| 4 | Hybrid | Deployment on minikube, NodePort 30081 | PostgreSQL on the Stage 1 VM |

All data is synthetic. Passwords are passed as environment variables or Kubernetes Secrets and are never committed.
`change-me` below is a placeholder: use your own password everywhere.

## Repository layout

```
app/          Flask app, Dockerfile, seed script (synthetic data)
vm/           systemd unit and Nginx site for Stage 1
k8s/          Stage 3 manifests (PostgreSQL + app)
k8s/hybrid/   Stage 4 manifest (app only, DB_HOST = VM IP)
scripts/      time-to-ready.sh for measurements
docker-compose.yml   optional Stage 2 shortcut
```

## Stage 1: virtual machine

1. VirtualBox: new VM, Ubuntu Server 24.04, 2 CPUs, 2 GB RAM, 20 GB disk.
   - Adapter 1: NAT, port forwarding host 8080 -> guest 80 and host 2222 -> guest 22.
   - Adapter 2: Host-only adapter (`vboxnet0`), static IP `192.168.56.10` (needed for Stage 4).
2. Inside the VM:
   ```bash
   sudo apt update
   sudo apt install -y git nginx postgresql python3-venv
   sudo -u postgres psql -c "CREATE USER clinic WITH PASSWORD 'change-me';"
   sudo -u postgres psql -c "CREATE DATABASE clinic OWNER clinic;"
   git clone <repo-url> ~/clinic-cloud
   cd ~/clinic-cloud/app
   python3 -m venv .venv && . .venv/bin/activate
   pip install -r requirements.txt
   ```
3. Run as a service and put Nginx in front:
   ```bash
   sed "s/USER/$USER/g" ~/clinic-cloud/vm/clinic.service | sudo tee /etc/systemd/system/clinic.service
   sudo systemctl daemon-reload && sudo systemctl enable --now clinic
   sudo cp ~/clinic-cloud/vm/nginx-clinic.conf /etc/nginx/sites-available/clinic
   sudo ln -sf /etc/nginx/sites-available/clinic /etc/nginx/sites-enabled/clinic
   sudo rm -f /etc/nginx/sites-enabled/default
   sudo nginx -t && sudo systemctl reload nginx
   ```
4. Open `http://localhost:8080` in the host browser.

## Stage 2: containers

```bash
docker build -t clinic-app:1.0 ./app
docker network create clinic-net
docker volume create pgdata
docker run -d --name db --network clinic-net \
  -e POSTGRES_USER=clinic -e POSTGRES_DB=clinic -e POSTGRES_PASSWORD=change-me \
  -v pgdata:/var/lib/postgresql/data postgres:16
docker run -d --name app --network clinic-net -p 8081:5000 \
  -e DB_HOST=db -e DB_PASSWORD=change-me clinic-app:1.0
```
Open `http://localhost:8081`. Persistence test: book a slot, run `docker rm -f db`, re-run the `db` command above, refresh: the booking is still there.

## Stage 3: Kubernetes (minikube)

```bash
minikube start --driver=docker --cpus=2 --memory=3072
minikube image load clinic-app:1.0
kubectl create secret generic db-secret --from-literal=password=change-me
kubectl apply -f k8s/postgres.yaml -f k8s/app.yaml
kubectl get pods -o wide
minikube service clinic-app --url
```
- Self-healing: `kubectl delete pod <clinic-app-pod>` then `kubectl get pods -w`.
- Scaling: `kubectl scale deployment clinic-app --replicas=4`.

## Stage 4: hybrid

On the VM, let PostgreSQL accept connections from the host-only network:
```bash
sudo sed -i "s/^#listen_addresses.*/listen_addresses = '*'/" /etc/postgresql/16/main/postgresql.conf
echo "host clinic clinic 0.0.0.0/0 scram-sha-256" | sudo tee -a /etc/postgresql/16/main/pg_hba.conf
sudo systemctl restart postgresql
```
On the host:
```bash
kubectl create namespace hybrid
kubectl -n hybrid create secret generic db-secret --from-literal=password=change-me
kubectl -n hybrid run nettest --rm -it --image=postgres:16 --restart=Never -- pg_isready -h 192.168.56.10
kubectl apply -f k8s/hybrid/app-hybrid.yaml
minikube service clinic-app -n hybrid --url
```
Data test: book a slot, `kubectl -n hybrid delete pods -l app=clinic-app`, wait for new Pods, refresh: the booking is still there.

If the Pods cannot reach `192.168.56.10`, add a VirtualBox NAT rule host 5432 -> guest 5432 and set `DB_HOST` to `host.minikube.internal`.

## Synthetic data

`python seed.py` (with the same `DB_*` variables set) inserts five fake appointments for today.
