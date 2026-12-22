#!/usr/bin/env bash
set -euo pipefail

# Stage 4 (Hybrid): PostgreSQL stays on the Ubuntu VM (Stage 1),
# the Flask app runs as containers on Minikube/Kubernetes (Stages 2 + 3).
# Usage: ./hybrid-commands.sh [VM_IP]

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

# 1. Determine the Ubuntu VM's IP address (the one used for the default route)
VM_IP="${1:-$(ip route get 1.1.1.1 | awk '{for(i=1;i<=NF;i++) if($i=="src") {print $(i+1); exit}}')}"
if ! [[ "$VM_IP" =~ ^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
  echo "Could not detect a valid VM IP. Run: $0 <VM_IP>" >&2
  exit 1
fi
echo "Using VM IP for Stage 1 PostgreSQL: $VM_IP"

# helper: read total_appointments from the /health endpoint
total() { curl -s "$SVC_URL/health" | python3 -c 'import sys,json; print(json.load(sys.stdin)["total_appointments"])'; }

# 2. Configure Stage 1 VM PostgreSQL to accept hybrid connections
bash "$SCRIPT_DIR/setup-vm-db.sh"

# 3. Ensure clinic-app:v1 exists locally and Minikube is running with the image loaded
if ! docker image inspect clinic-app:v1 >/dev/null 2>&1; then
  docker build -t clinic-app:v1 "$REPO_DIR/app"
fi
minikube start --driver=docker
minikube image load clinic-app:v1

# 4. Remove Stage 3's in-cluster PostgreSQL so only the VM database is used
#    (this also deletes the Stage 3 PVC and its data - the VM DB is the source of truth now)
kubectl delete -f "$REPO_DIR/stage3-kubernetes/postgres.yaml" --ignore-not-found

# 5. Deploy the hybrid Kubernetes application pointing DB_HOST to VM_IP
sed "s/__VM_IP__/${VM_IP}/g" "$SCRIPT_DIR/clinic-app-hybrid.yaml" | kubectl apply -f -
kubectl rollout status deployment/clinic-app --timeout=120s
kubectl wait --for=delete pod -l 'app=clinic-app,!stage' --timeout=60s >/dev/null 2>&1 || true
kubectl get pods -o wide
kubectl get svc clinic-app-svc

# 6. Verify health and that the pods really talk to the VM database
SVC_URL="http://$(minikube ip):30080"
echo "Hybrid Service URL: $SVC_URL"
for i in $(seq 1 10); do
  if curl -sf "$SVC_URL/health" >/dev/null 2>&1; then break; fi
  sleep 1
done
curl -s "$SVC_URL/health"; echo ""
echo "(db_host in the response above must be $VM_IP)"

# 7. Book an appointment through Kubernetes, then prove it is stored on the VM
TOTAL_BEFORE="$(total)"
curl -s -o /dev/null -X POST "$SVC_URL/book" \
  --data-urlencode "patient_name=Demo Patient HYB-$(date +%H%M%S)" \
  --data-urlencode "department=General Medicine - Dr. Karim" \
  --data-urlencode "appointment_date=$(date +%F)" \
  --data-urlencode "time_slot=15:00" \
  --data-urlencode "reason=Hybrid stage test" || true
TOTAL_AFTER_BOOK="$(total)"
echo "Appointments via K8s: before=$TOTAL_BEFORE after_booking=$TOTAL_AFTER_BOOK"
echo "Rows stored directly in the VM PostgreSQL:"
sudo -u postgres psql -d clinic_db -c "SELECT id, patient_name, appointment_date, time_slot FROM appointments ORDER BY id DESC LIMIT 5;"

# 8. Delete an application Pod: self-healing + data survives on the VM
TARGET_POD="$(kubectl get pods -l app=clinic-app -o jsonpath='{.items[0].metadata.name}')"
echo "Deleting Pod $TARGET_POD..."
kubectl delete pod "$TARGET_POD"
kubectl rollout status deployment/clinic-app --timeout=120s
kubectl get pods -l app=clinic-app -o wide
TOTAL_AFTER_HEAL="$(total)"
echo "Appointments after Pod replacement: $TOTAL_AFTER_HEAL (was $TOTAL_AFTER_BOOK)"
[ "$TOTAL_AFTER_HEAL" = "$TOTAL_AFTER_BOOK" ] && echo "PASS: data persisted on the VM database" || echo "FAIL: data mismatch"

# 9. Scale from 2 to 4 replicas
kubectl scale deployment clinic-app --replicas=4
kubectl rollout status deployment/clinic-app --timeout=120s
kubectl get pods -l app=clinic-app -o wide
for i in 1 2 3 4 5 6; do curl -s "$SVC_URL/health"; echo ""; done
