#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# 1. Start minikube and load local images
minikube start --driver=docker
minikube image load clinic-app:v1
minikube image load postgres:16-alpine

# 2. Deploy PostgreSQL and Clinic App (2 replicas)
kubectl apply -f "$SCRIPT_DIR/postgres.yaml"
kubectl apply -f "$SCRIPT_DIR/clinic-app.yaml"

kubectl rollout status deployment/clinic-db
kubectl rollout status deployment/clinic-app
kubectl get pods -o wide
kubectl get svc

# 3. Demonstrate self-healing (delete one Pod and observe replacement)
FIRST_POD="$(kubectl get pods -l app=clinic-app -o jsonpath='{.items[0].metadata.name}')"
echo "Deleting Pod $FIRST_POD to test self-healing..."
kubectl delete pod "$FIRST_POD"
kubectl rollout status deployment/clinic-app
kubectl get pods -l app=clinic-app

# 4. Demonstrate scaling from 2 to 4 replicas with one command
kubectl scale deployment clinic-app --replicas=4
kubectl rollout status deployment/clinic-app
kubectl get pods -l app=clinic-app
