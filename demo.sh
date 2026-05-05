#!/usr/bin/env bash
# Demo script — calls both endpoints without auth.
# Usage: DEPLOYMENT=werner JOB_ID=JOB-8821 ./demo.sh

set -e

DEPLOYMENT="${DEPLOYMENT:-werner}"
JOB_ID="${JOB_ID:-JOB-8821}"
BASE_URL="${BASE_URL:-http://localhost:8000}"

echo "=== /query ==="
curl -s -X POST "$BASE_URL/query" \
  -H "Content-Type: application/json" \
  -d "{\"question\": \"Why is driver stuck on job $JOB_ID?\", \"deployment_code\": \"$DEPLOYMENT\"}" \
  | python3 -m json.tool

echo ""
echo "=== /incident-summary ==="
curl -s -X POST "$BASE_URL/incident-summary" \
  -H "Content-Type: application/json" \
  -d "{\"deployment_code\": \"$DEPLOYMENT\", \"job_id\": \"$JOB_ID\", \"time_range\": \"last_2_hours\"}" \
  | python3 -m json.tool
