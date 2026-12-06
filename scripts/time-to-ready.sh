#!/usr/bin/env bash
# Measures how long until the service answers /health.
# Usage: start the deployment, then immediately run:
#   ./scripts/time-to-ready.sh http://localhost:8081
URL="${1:?usage: $0 <base-url>}"
start=$(date +%s.%N)
until curl -sf "$URL/health" > /dev/null; do sleep 0.2; done
end=$(date +%s.%N)
echo "Ready after $(echo "$end - $start" | bc) seconds"
