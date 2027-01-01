#!/usr/bin/env bash
# A short walk through the running app: register, sign in, report an issue, read it back.
set -euo pipefail
api=${1:-http://localhost:8000}; web=${2:-http://localhost:5173}
post() { curl -sS --fail-with-body -H 'Content-Type: application/json' "${@:3}" -d "$2" "$api$1"; }

curl -sf "$api/health" | grep -q healthy
curl -sf "$web" | grep -qi '<div id="root">'
curl -sf "$web/api/auth/options" | grep -q resetByEmail   # the web server passes API calls on

post /api/auth/register '{"name":"Smoke Test","email":"smoke@example.com","password":"a-long-password"}' > /dev/null
token=$(post /api/auth/login '{"email":"smoke@example.com","password":"a-long-password"}' | python3 -c 'import json,sys; print(json.load(sys.stdin)["data"]["access_token"])')
id=$(post /api/complaints '{"title":"Broken light","description":"The street light has been out for a week","category":"Broken Streetlight","severity":"MEDIUM","safety_risk":false,"location":{"latitude":17.385,"longitude":78.4867}}' \
  -H "Authorization: Bearer $token" | python3 -c 'import json,sys; print(json.load(sys.stdin)["data"]["id"])')
curl -sf -H "Authorization: Bearer $token" "$api/api/complaints/$id" | grep -q "Broken light"

for _ in 1 2 3 4 5 6; do code=$(curl -s -o /dev/null -w '%{http_code}' -H 'Content-Type: application/json' -d '{"email":"guess@example.com","password":"wrong"}' "$api/api/auth/login"); done
[[ "$code" = 429 ]]   # repeated wrong passwords are stopped
echo "smoke test passed"
