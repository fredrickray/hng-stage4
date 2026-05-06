# SwiftDeploy - Stage 4B

`swiftdeploy` is a manifest-driven deployment CLI for local container orchestration with observability, policy enforcement, and auditing.

`manifest.yaml` is the only file edited manually. Generated files (`nginx.conf`, `docker-compose.yml`, `policy-data.json`) are produced by `swiftdeploy init`.

## Project Structure

- `manifest.yaml` - single source of truth
- `swiftdeploy` - executable CLI
- `app/` - Python HTTP API with stable/canary + chaos + `/metrics`
- `templates/` - templates for generated infra files
- `policies/` - OPA Rego policies by domain
- `Dockerfile` - service image
- `capture-artifacts.sh` - helper for screenshot evidence

## Requirements

- Docker + Docker Compose plugin
- Python 3.10+

## API Endpoints

- `GET /` -> welcome payload with mode/version/timestamp
- `GET /healthz` -> status + uptime
- `POST /chaos` (canary only)
  - `{"mode":"slow","duration":N}`
  - `{"mode":"error","rate":0.5}`
  - `{"mode":"recover"}`
- `GET /metrics` (Prometheus format)
  - `http_requests_total{method,path,status_code}`
  - `http_request_duration_seconds` histogram
  - `app_uptime_seconds`
  - `app_mode` (`0=stable`, `1=canary`)
  - `chaos_active` (`0=none`, `1=slow`, `2=error`)

## OPA Policy Design

- OPA sidecar container is generated into compose and attached only to the internal Docker network.
- No host port is exposed for OPA, so it is not reachable from public Nginx ingress.
- CLI does **not** hardcode allow/deny logic; it sends context input to OPA and consumes decision objects.
- Domain policies:
  - `policies/infrastructure.rego` (`pre-deploy`)
  - `policies/canary.rego` (`pre-promote`)
- Threshold values come from `manifest.yaml` and are generated into `policy-data.json` at init time.

## CLI Commands

- `./swiftdeploy init`
  - parses manifest
  - generates `nginx.conf`, `docker-compose.yml`, `policy-data.json`

- `./swiftdeploy validate`
  - checks manifest validity, required fields, local image existence, nginx port availability, and nginx syntax

- `./swiftdeploy deploy`
  - runs `init`
  - performs **pre-deploy** OPA policy query with host stats (disk/cpu/memory)
  - blocks deploy when policy fails, with human-readable reasons
  - deploys and waits for health

- `./swiftdeploy promote [canary|stable]`
  - scrapes `/metrics` for 30s, computes error rate + p99 latency
  - performs **pre-promote** OPA canary safety check
  - blocks promotion when policy fails, with reasons
  - on pass: updates mode in manifest, regenerates compose, restarts app only, confirms mode on `/healthz`

- `./swiftdeploy status`
  - live-refresh dashboard
  - shows req/s + p99 latency
  - shows policy compliance status per domain
  - appends each scrape to `history.jsonl`

- `./swiftdeploy audit`
  - parses `history.jsonl`
  - generates `audit_report.md` (GitHub-flavored markdown)
  - includes timeline + policy violations

- `./swiftdeploy teardown [--clean]`
  - removes stack resources
  - `--clean` also deletes generated configs

## Quick Start

```bash
docker build -t swift-deploy-1-node:latest .
./swiftdeploy validate
./swiftdeploy deploy
./swiftdeploy status
./swiftdeploy promote canary
./swiftdeploy promote stable
./swiftdeploy audit
./swiftdeploy teardown --clean
```

## Screenshot Helper

Run:

```bash
./capture-artifacts.sh
```

It creates `submission-artifacts/<timestamp>/` with logs/config snapshots including:
- validate, deploy, promote outputs
- healthz + metrics snapshots
- status snapshot log
- generated nginx/compose files
- nginx access logs
- audit command output (and copied report if present)
