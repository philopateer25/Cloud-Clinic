#!/usr/bin/env bash
set -euo pipefail

# Stage 2: Build image, create network & volume, run PostgreSQL + Clinic App containers
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$(cd "$SCRIPT_DIR/../app" && pwd)"

docker build -t clinic-app:v1 "$APP_DIR"

docker network create clinic-net || true
docker volume create clinic-pgdata || true

docker rm -f clinic-db clinic-web >/dev/null 2>&1 || true

docker run -d \
  --name clinic-db \
  --network clinic-net \
  --restart unless-stopped \
  -e POSTGRES_DB=clinic_db \
  -e POSTGRES_USER=clinic_user \
  -e POSTGRES_PASSWORD=clinic_demo_pass \
  -v clinic-pgdata:/var/lib/postgresql/data \
  postgres:16-alpine

echo "Waiting for PostgreSQL container to become ready..."
for i in $(seq 1 30); do
  if docker exec clinic-db pg_isready -U clinic_user -d clinic_db >/dev/null 2>&1; then
    break
  fi
  sleep 1
done

docker run -d \
  --name clinic-web \
  --network clinic-net \
  --restart unless-stopped \
  -p 8080:5000 \
  -e DB_HOST=clinic-db \
  -e DB_PORT=5432 \
  -e DB_NAME=clinic_db \
  -e DB_USER=clinic_user \
  -e DB_PASSWORD=clinic_demo_pass \
  clinic-app:v1

docker ps --filter "name=clinic-"
