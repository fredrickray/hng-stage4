#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT_DIR="${ROOT_DIR}/submission-artifacts/$(date +%Y%m%d-%H%M%S)"
mkdir -p "${OUT_DIR}"

log_and_run() {
  local name="$1"
  shift
  local logfile="${OUT_DIR}/${name}.log"
  echo "==> Running: $*"
  (
    set +e
    "$@"
    echo
    echo "[exit_code]=$?"
  ) | tee "${logfile}"
}

echo "Artifacts will be saved in: ${OUT_DIR}"
echo
echo "Prerequisites:"
echo "  1) Docker daemon is running"
echo "  2) image swift-deploy-1-node:latest exists"
echo "     (or run: docker build -t swift-deploy-1-node:latest .)"
echo

log_and_run "01-validate" "${ROOT_DIR}/swiftdeploy" validate
log_and_run "02-init" "${ROOT_DIR}/swiftdeploy" init

cp "${ROOT_DIR}/nginx.conf" "${OUT_DIR}/generated-nginx.conf"
cp "${ROOT_DIR}/docker-compose.yml" "${OUT_DIR}/generated-docker-compose.yml"

log_and_run "03-deploy" "${ROOT_DIR}/swiftdeploy" deploy
log_and_run "04-healthz-after-deploy" curl -sS "http://localhost:8080/healthz"
log_and_run "04b-metrics-after-deploy" curl -sS "http://localhost:8080/metrics"

log_and_run "05-promote-canary" "${ROOT_DIR}/swiftdeploy" promote canary
log_and_run "06-healthz-after-canary" curl -sS "http://localhost:8080/healthz"
log_and_run "06b-status-snapshot" "${ROOT_DIR}/swiftdeploy" status --iterations 3 --interval 2

log_and_run "07-promote-stable" "${ROOT_DIR}/swiftdeploy" promote stable
log_and_run "08-healthz-after-stable" curl -sS "http://localhost:8080/healthz"

log_and_run "09-nginx-access-logs" docker compose -f "${ROOT_DIR}/docker-compose.yml" logs nginx --tail 50
log_and_run "10-audit" "${ROOT_DIR}/swiftdeploy" audit

if [[ -f "${ROOT_DIR}/history.jsonl" ]]; then
  cp "${ROOT_DIR}/history.jsonl" "${OUT_DIR}/history.jsonl"
fi
if [[ -f "${ROOT_DIR}/audit_report.md" ]]; then
  cp "${ROOT_DIR}/audit_report.md" "${OUT_DIR}/audit_report.md"
fi

echo
echo "Done. Capture screenshots from these files/output sections:"
echo "  - 01-validate.log"
echo "  - 03-deploy.log"
echo "  - 05-promote-canary.log + 06-healthz-after-canary.log"
echo "  - generated-nginx.conf"
echo "  - generated-docker-compose.yml"
echo "  - 09-nginx-access-logs.log"
echo "  - 04b-metrics-after-deploy.log"
echo "  - 06b-status-snapshot.log"
echo "  - 10-audit.log (and optionally audit_report.md)"
echo
echo "Artifacts directory: ${OUT_DIR}"
