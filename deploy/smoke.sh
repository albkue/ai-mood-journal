#!/usr/bin/env bash
# Post-deploy smoke test for Coolify staging / production.
# Usage: BASE_URL=https://api.example.com ./deploy/smoke.sh
set -euo pipefail

BASE_URL="${BASE_URL:?Set BASE_URL (e.g. https://api.example.com)}"
SUFFIX="$(date +%s)"
USERNAME="smoke_${SUFFIX}"
EMAIL="${USERNAME}@example.com"
PASSWORD="SmokeTestPassword123!"

echo "1) Checking /health and /ready..."
curl -fsS "${BASE_URL}/health" | grep -q '"healthy"'
curl -fsS "${BASE_URL}/ready" | grep -q '"ready"'

echo "2) Registering smoke user ${USERNAME}..."
curl -fsS -X POST "${BASE_URL}/api/v1/auth/register" \
  -H "Content-Type: application/json" \
  -d "{\"email\":\"${EMAIL}\",\"username\":\"${USERNAME}\",\"password\":\"${PASSWORD}\"}" >/dev/null

echo "3) Logging in..."
TOKEN="$(curl -fsS -X POST "${BASE_URL}/api/v1/auth/login" \
  -H "Content-Type: application/json" \
  -d "{\"username\":\"${USERNAME}\",\"password\":\"${PASSWORD}\"}" | python3 -c "import sys, json; print(json.load(sys.stdin)['access_token'])")"

echo "4) Creating journal entry..."
ENTRY_ID="$(curl -fsS -X POST "${BASE_URL}/api/v1/journal/entries" \
  -H "Authorization: Bearer ${TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{"title":"Smoke test","content":"Feeling happy and grateful today!"}' | python3 -c "import sys, json; print(json.load(sys.stdin)['id'])")"

echo "5) Polling entry ${ENTRY_ID} until analyzed (max 30s)..."
for i in $(seq 1 15); do
  STATUS="$(curl -fsS "${BASE_URL}/api/v1/journal/entries/${ENTRY_ID}" \
    -H "Authorization: Bearer ${TOKEN}" | python3 -c "import sys, json; print(json.load(sys.stdin)['analysis_status'])")"
  if [ "${STATUS}" = "analyzed" ]; then
    echo "   Entry ${ENTRY_ID} analyzed!"
    break
  fi
  sleep 2
done

if [ "${STATUS}" != "analyzed" ]; then
  echo "ERROR: Entry ${ENTRY_ID} stayed in status=${STATUS}" >&2
  exit 1
fi

echo "6) Cleaning up smoke user..."
curl -fsS -X DELETE "${BASE_URL}/api/v1/auth/delete-account" \
  -H "Authorization: Bearer ${TOKEN}" \
  -H "Content-Type: application/json" \
  -d "{\"password\":\"${PASSWORD}\",\"confirm\":\"DELETE\"}" >/dev/null

echo "Smoke test PASSED."
