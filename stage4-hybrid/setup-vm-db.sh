#!/usr/bin/env bash
set -euo pipefail

# Stage 4: Configure the Stage 1 VM PostgreSQL server to accept connections
# from Kubernetes Pods running in Minikube via the VM's IP address.

PG_CONF=$(ls /etc/postgresql/*/main/postgresql.conf | head -n 1)
PG_HBA=$(ls /etc/postgresql/*/main/pg_hba.conf | head -n 1)

if [ -z "$PG_CONF" ] || [ -z "$PG_HBA" ]; then
  echo "PostgreSQL config files not found under /etc/postgresql/" >&2
  exit 1
fi

# Listen on all interfaces so Kubernetes / Minikube can reach the VM IP on port 5432
sudo sed -i "s/^#\?listen_addresses\s*=.*/listen_addresses = '*'/" "$PG_CONF"

# Allow clinic_user to connect to clinic_db from Minikube & local subnets
for subnet in "192.168.49.0/24" "192.168.247.0/24" "172.17.0.0/16" "10.244.0.0/16"; do
  rule="host    clinic_db       clinic_user     ${subnet}        scram-sha-256"
  if ! sudo grep -Fq "$rule" "$PG_HBA"; then
    echo "$rule" | sudo tee -a "$PG_HBA" >/dev/null
  fi
done

if command -v ufw >/dev/null 2>&1 && sudo ufw status | grep -q "Status: active"; then
  sudo ufw allow from 192.168.49.0/24 to any port 5432 proto tcp
fi

sudo systemctl restart postgresql
sudo systemctl is-active postgresql
ss -tlnp | grep 5432 || true
