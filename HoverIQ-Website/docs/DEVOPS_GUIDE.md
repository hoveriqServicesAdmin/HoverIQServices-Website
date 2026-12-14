# HoverIQ website: DevOps guide

This guide covers how the application is packaged, configured, deployed and operated: on Docker Desktop with Compose, on Docker Desktop's built-in Kubernetes, and on cloud Kubernetes (AKS, EKS or on-premises), with GitHub Actions for CI/CD.

Contents

1. Architecture at a glance
2. Prerequisites
3. Configuration
4. Run locally without Docker
5. Docker Desktop with Docker Compose
6. Docker Desktop Kubernetes with Helm
7. Cloud Kubernetes (staging and production)
8. CI/CD pipeline
9. Database: persistence, backups, restore, schema changes
10. Email delivery
11. Claude (Anthropic API) set-up
12. Background jobs and scheduled tasks
13. Monitoring, logs and health checks
14. Security checklist
15. Troubleshooting
16. Operations cheat sheet
17. Differences from the design document

---

## 1. Architecture at a glance

```
                      ┌───────────────┐
 Browser ── HTTPS ──▶ │ nginx/Ingress │ ── SSE stream (no buffering) ──┐
                      └──────┬────────┘                                │
                             ▼                                         ▼
                      ┌───────────────┐   enqueue (DB)   ┌──────────────────┐
                      │ web (Gunicorn │ ───────────────▶ │ worker           │
                      │ + Flask)      │                  │ emails, resume   │
                      └──────┬────────┘                  │ parsing, scoring,│
                             │                           │ estimates, PDFs  │
                             ▼                           └───────┬──────────┘
                      ┌───────────────┐                          │ SMTP
                      │ PostgreSQL 16 │◀─────────────────────────┘
                      │ (StatefulSet) │                   businessops@hoveriq.co.in
                      └──────┬────────┘
                             ▼
                     Persistent volume (pgdata)    Shared volume "files" (/data): images, CVs, PDFs
```

| Container | Image | Command | Purpose | Storage |
| --- | --- | --- | --- | --- |
| `web` | `hoveriq/web` | `web` | Gunicorn (gthread workers) serving Flask | `files` volume at `/data` |
| `worker` | `hoveriq/web` | `worker` | Runs queued jobs: emails, resume parsing, match scoring, estimate generation and PDFs | `files` |
| `scheduler` (Compose) / CronJobs (K8s) | `hoveriq/web` | `scheduler` | Nightly: close expired jobs, rescore candidates, delete expired CVs | `files` |
| `migrate` | `hoveriq/web` | `migrate` | One-off: create tables, load initial content, create first admin | `files` |
| `db` | `postgres:16-alpine` | default | All data | **`pgdata` persistent volume** |
| `nginx` (Compose only) | `nginx:1.27-alpine` | default | Reverse proxy, gzip, SSE pass-through | none |
| `mailpit`, `pgadmin` (dev only) | | | Catch emails, browse DB | none |

The same image runs every role; the entrypoint argument (`web`, `worker`, `migrate`, `scheduler`) chooses the behaviour.

## 2. Prerequisites

| Tool | Version | Used for |
| --- | --- | --- |
| Docker Desktop | 4.30+ (Engine 26+) with Compose v2 | Compose and local Kubernetes |
| Kubernetes | Docker Desktop: Settings → Kubernetes → Enable | Local cluster |
| kubectl | 1.29+ | Cluster access |
| Helm | 3.14+ | Packaging and deployment |
| Skaffold (optional) | 2.13+ | Live reload on local Kubernetes |
| GNU make | any | Shortcuts (on Windows use Git Bash or WSL) |
| Python | 3.12 | Running tests outside Docker |

On Windows, run the `make` commands from **WSL 2** or **Git Bash**. Every target is a thin wrapper, so you can also copy the underlying command from the `Makefile`.

## 3. Configuration

Configuration has four layers; a higher layer wins.

| Layer | Where | Examples | Changed by |
| --- | --- | --- | --- |
| 1. Code defaults | `app/config.py` | `MAX_UPLOAD_MB=5` | Developers |
| 2. Environment | `.env` (Compose), `values-<env>.yaml` → ConfigMap (Helm) | `APP_ENV`, `SITE_URL`, `SMTP_HOST`, feature flags | DevOps |
| 3. Secrets | `.env` (Compose), Kubernetes Secret `hoveriq-secrets` | `SECRET_KEY`, `POSTGRES_PASSWORD`, `SMTP_PASSWORD`, `ANTHROPIC_API_KEY` | DevOps / CI |
| 4. Business settings | `site_settings` and other tables, edited in `/admin` | businessops address, sprint capacity, GST rules, chat greeting | Admin users at runtime, no redeploy |

The app validates configuration at start-up. In `staging` and `prod` it refuses to start if `SECRET_KEY` is the default, the database is SQLite, or `SMTP_HOST` is empty, and prints the reason in the logs.

### Environment variables

| Variable | Default | Notes |
| --- | --- | --- |
| `APP_ENV` | `local` | `local`, `dev`, `staging`, `prod` |
| `SECRET_KEY` | dev value | **Required** outside local. 50+ random characters |
| `SITE_URL` | `http://localhost:8000` | Used in emails, sitemap, canonical URLs |
| `DATABASE_URL` | – | Full URL; overrides `POSTGRES_*`. `postgresql://user:pass@host:5432/db` |
| `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | – | Used when `DATABASE_URL` is empty. With neither, the app uses SQLite in `instance/` |
| `MAIL_TO_BUSINESSOPS` | `businessops@hoveriq.co.in` | Fallback; the admin setting `mail.businessops` overrides it |
| `MAIL_FROM` | `HoverIQ <no-reply@hoveriq.co.in>` | Sender address |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_USE_TLS`, `SMTP_USE_SSL` | – | Empty host = emails saved to `instance/outbox/*.eml` |
| `ANTHROPIC_API_KEY` | – | Claude for the estimate studio (and optional AI chat) |
| `LLM_MODEL` | `claude-sonnet-5-5` | Any current Claude model ID |
| `LLM_TIMEOUT_S`, `LLM_MAX_INPUT_CHARS` | `90`, `30000` | Fallback to rules after timeout |
| `GOOGLE_MAPS_API_KEY` | – | Without it, offices use the free Google Maps embed |
| `GA_MEASUREMENT_ID` | – | Google Analytics 4, loaded only after cookie consent |
| `FEATURE_CANDIDATE_PORTAL`, `FEATURE_CLIENT_PORTAL`, `FEATURE_AI_ESTIMATE`, `FEATURE_AI_CHAT` | `true`, `true`, `true`, `false` | Feature flags |
| `CLIENT_APPROVAL_REQUIRED` | `false` | New client companies need Sales approval before estimates |
| `BLOCK_FREE_EMAIL_FOR_CLIENTS` | `false` | Reject gmail.com and similar at client sign-up |
| `MAX_UPLOAD_MB` | `5` | CVs and documents |
| `RATE_LIMIT_PER_MIN` | `30` | Per-IP limit for chat and forms (per process) |
| `ESTIMATE_ANIMATION_DELAY_MS` | `120` | Pacing of the rule-based engine so the studio visibly streams |
| `SESSION_COOKIE_SECURE` | `false` | Set `true` behind HTTPS |
| `JOB_MODE` | `thread` | `thread` (in-process, local), `worker` (separate worker container), `inline` (tests) |
| `AUTO_CREATE_TABLES`, `AUTO_SEED` | `true` | Containers set both to `false`; the `migrate` job does this once |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | `admin@hoveriq.co.in`, random | First admin. If no password is given, a random one is logged and written to `instance/initial-admin.txt` |
| `MEDIA_ROOT`, `PRIVATE_ROOT` | `instance/media`, `instance/private` | Containers use `/data/media` and `/data/private` |
| `WEB_CONCURRENCY`, `WEB_THREADS` | `3`, `8` | Gunicorn processes and threads per process |

## 4. Run locally without Docker

```bash
python3 -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env                                     # optional; edit as needed
ADMIN_PASSWORD=ChooseAStrongOne123 flask --app wsgi run --port 8000 --debug
```

- Database: SQLite file `instance/hoveriq.db`, created and seeded automatically.
- Emails: written to `instance/outbox/` as `.eml` files (open with any mail client).
- Background jobs run in a thread inside the web process (`JOB_MODE=thread`).
- Tests: `make check` or `pytest`.

## 5. Docker Desktop with Docker Compose

### First start

```bash
cp .env.example .env
# Edit .env: POSTGRES_PASSWORD, SECRET_KEY, ADMIN_PASSWORD (at minimum)
make up
```

`make up` builds the image and starts, in order: `db` (waits until healthy) → `migrate` (creates tables, seeds content, creates the admin, then exits) → `web`, `worker`, `scheduler` → `nginx`.

| URL | What |
| --- | --- |
| http://localhost:8080 | Website |
| http://localhost:8080/admin | Admin (ADMIN_EMAIL / ADMIN_PASSWORD) |
| http://localhost:8025 | Mailpit: every email the site sends (dev only) |
| http://localhost:5050 | pgAdmin (dev only) |

`docker-compose.override.yml` is applied automatically and adds Mailpit, pgAdmin and a published Postgres port. It also points SMTP at Mailpit, so **no real email leaves your machine**. To run like production (real SMTP, no extras): `make up-prod`.

### Persistence

| Volume | Mounted at | Contains |
| --- | --- | --- |
| `hoveriq_pgdata` | `/var/lib/postgresql/data` in `db` | The whole database |
| `hoveriq_files` | `/data` in web, worker, scheduler, migrate | Uploaded images, CVs, requirement documents, estimate PDFs |

Named volumes survive `make down`, image rebuilds and Docker Desktop restarts. They are deleted only by `make destroy` (asks for confirmation) or `docker compose down -v`.

### Everyday commands

```bash
make logs                         # follow all logs
make shell                        # shell in the web container
make psql                         # SQL prompt
make admin                        # create or reset an admin user
make db-backup                    # pg_dump to ./backups/hoveriq-YYYYMMDD-HHMM.dump
make db-restore FILE=backups/...  # restore a dump
make down                         # stop (keeps data)
```

### Updating code

```bash
git pull
make up          # rebuilds the image; migrate re-runs (idempotent); containers are replaced
```

## 6. Docker Desktop Kubernetes with Helm

1. Docker Desktop → Settings → Kubernetes → **Enable Kubernetes** → Apply. Check: `kubectl config use-context docker-desktop && kubectl get nodes`.
2. Build the image (Docker Desktop's cluster can use local images directly, no registry):
   ```bash
   make build TAG=local
   ```
3. Create the secret:
   ```bash
   cp deploy/secrets.example.env deploy/secrets.local.env     # git-ignored; fill in values
   make k8s-secret ENV=local
   ```
4. Deploy:
   ```bash
   make k8s-deploy ENV=local TAG=local
   make k8s-status
   kubectl -n hoveriq-local port-forward svc/hoveriq-web 8080:80
   ```
5. Open http://localhost:8080.

`values-local.yaml` uses `imagePullPolicy: Never` (local image), a single web replica, no Ingress and small volumes.

**Live development loop:** `make dev` runs `skaffold dev`, which rebuilds the image and redeploys the chart on every file save, with port-forwarding to http://localhost:8080.

### What the chart creates

| Object | Name | Notes |
| --- | --- | --- |
| ConfigMap | `hoveriq-config` | From `values.config` |
| Secret | `hoveriq-secrets` | Created by you or CI (or by the chart if `secrets.create=true`) |
| StatefulSet + headless Service | `hoveriq-postgres` | PVC `pgdata-hoveriq-postgres-0` from `volumeClaimTemplates` |
| PVC | `hoveriq-files` | Shared files, annotated `helm.sh/resource-policy: keep` |
| Deployment + Service | `hoveriq-web` | Readiness `/readyz`, liveness `/healthz`, HPA when enabled |
| Deployment | `hoveriq-worker` | Background jobs |
| Job (Helm hook) | `hoveriq-migrate-<revision>` | `post-install` and `pre-upgrade`; a failure aborts the release |
| CronJob | `hoveriq-maintenance` | Nightly housekeeping |
| CronJob + PVC | `hoveriq-db-backup`, `hoveriq-backups` | Daily `pg_dump`, keeps 30 days |
| Ingress | `hoveriq` | When `ingress.enabled`; TLS via cert-manager |
| NetworkPolicy | `hoveriq-postgres-access` | Only app pods can reach Postgres |

**Data safety:** `helm uninstall` never deletes the database PVC (Kubernetes keeps StatefulSet PVCs) nor the files and backup PVCs (`resource-policy: keep`). To delete data you must remove the PVCs explicitly with `kubectl delete pvc`.

## 7. Cloud Kubernetes (staging and production)

### One-time cluster preparation

1. **Ingress controller**: `helm install ingress-nginx ingress-nginx/ingress-nginx -n ingress-nginx --create-namespace`.
2. **cert-manager** for TLS: `helm install cert-manager jetstack/cert-manager -n cert-manager --create-namespace --set crds.enabled=true`, then a `ClusterIssuer` named `letsencrypt-prod`.
3. **Storage classes**:
   - Database: a fast block class (`managed-csi-premium` on AKS, `gp3` on EKS).
   - Files: a **ReadWriteMany** class (`azurefile-csi` on AKS, EFS on EKS) because web and worker pods on different nodes share `/data`. Set in `values-staging.yaml` / `values-prod.yaml`.
4. **Registry**: GitHub Container Registry (default), Azure Container Registry or Docker Hub. Private registry → add `imagePullSecrets`.
5. **DNS**: point `www.hoveriq.co.in` (and `staging.`) at the ingress load balancer IP.

### Using a managed database instead

Set `postgres.enabled=false` and put `DATABASE_URL` in the secret (for example Azure Database for PostgreSQL). Everything else is unchanged.

### Sizing (starting point)

| Environment | Web | Worker | Postgres | Files |
| --- | --- | --- | --- | --- |
| dev | 1 | 1 | 1 CPU / 1 GiB, 20 GiB | 10 GiB |
| staging | HPA 2–6 | 1 | 1 CPU / 1 GiB, 20 GiB | 10 GiB RWX |
| prod | HPA 3–10 | 2 | 2 CPU / 4 GiB, 100 GiB | 50 GiB RWX |

## 8. CI/CD pipeline

```
commit/PR ─▶ 2. Check ─▶ 3. Build ─▶ 4. Scan ─▶ 5. Push ─▶ 6. Deploy dev (main)
                                                         └▶ tag v*: staging ─▶ (approval) ─▶ production
```

| Workflow | Trigger | Does |
| --- | --- | --- |
| `.github/workflows/ci.yml` | Every PR and push to `main` | Lint (ruff, bandit), 48 tests + coverage, smoke test on a real PostgreSQL service container, hadolint and `helm lint`/`helm template` for all environments, multi-stage Docker build (compiles the app), Trivy scan (fails on critical), SBOM, push `sha-<commit>`, deploy to dev on `main` |
| `.github/workflows/deploy.yml` | Called by CI/Release, or manually (Actions → Deploy → Run) | Syncs the Kubernetes secret, backs up the DB before prod, `helm upgrade --install --atomic`, waits for rollout, smoke tests |
| `.github/workflows/release.yml` | Tag `v1.2.0` | Builds once, pushes `v1.2.0` and `latest`, creates release notes, deploys to staging, then production after approval |

**Build once, deploy many:** the image tested in CI is the exact image promoted to staging and production.

### Making it configurable: GitHub Environments

Create three Environments (Settings → Environments): `dev`, `staging`, `prod`. Add a **required reviewer** to `prod`.

| Kind | Name | Example |
| --- | --- | --- |
| Variable | `NAMESPACE` | `hoveriq-prod` |
| Variable | `VALUES_FILE` | `values-prod.yaml` |
| Variable | `IMAGE` | `ghcr.io/hoveriq/hoveriq-web` |
| Variable (repo) | `REGISTRY`, `REGISTRY_USER` | `ghcr.io` / blank for GHCR |
| Secret | `KUBECONFIG` | `base64 -w0 ~/.kube/config` of a deploy service account |
| Secret | `SECRET_KEY`, `POSTGRES_PASSWORD`, `ADMIN_PASSWORD` | – |
| Secret | `SMTP_USER`, `SMTP_PASSWORD` | Mail provider credentials |
| Secret | `ANTHROPIC_API_KEY`, `GOOGLE_MAPS_API_KEY` | Optional |
| Secret | `REGISTRY_PASSWORD` | Only for a private non-GHCR registry |

Adding a new environment = one GitHub Environment + one `values-<env>.yaml`. The workflows do not change.

### Deploying to Docker Desktop from CI

A cloud runner cannot reach a laptop. Either use `make k8s-deploy ENV=local` (same Helm command as CI), or install a **self-hosted runner** on the machine and run the Deploy workflow with a `KUBECONFIG` for `docker-desktop`.

### Rollback

- Automatic: `--atomic` rolls back a failed release.
- Manual: `make k8s-rollback ENV=prod` or `helm rollback hoveriq <revision> -n hoveriq-prod`.
- Database: schema changes are additive (see 9), so the previous version keeps working after rollback. If data must be restored, use the pre-deploy backup (section 9).

### Azure DevOps equivalent

| GitHub Actions | Azure Pipelines |
| --- | --- |
| `check` job | `Python@0` + `script: make check`, service container `postgres:16-alpine` |
| `docker/build-push-action` | `Docker@2` (buildAndPush) to ACR |
| `trivy-action` | `script: trivy image --exit-code 1 --severity CRITICAL` |
| Environments + approvals | Environments + approvals and checks |
| `deploy.yml` | `HelmDeploy@0` (upgrade, `--atomic`) |

## 9. Database: persistence, backups, restore, schema changes

**Where data lives**: Compose volume `hoveriq_pgdata`; Kubernetes PVC `pgdata-hoveriq-postgres-0`.

**Backups**
- Kubernetes: CronJob `hoveriq-db-backup` daily at 02:00 IST to PVC `hoveriq-backups`, keeping 30 days. Production deploys trigger an extra backup first. Copy dumps off-cluster (for example `az storage blob upload-batch` from a sidecar or a scheduled pipeline).
- Compose: `make db-backup`.
- Run an extra backup now: `kubectl -n hoveriq-prod create job manual-backup --from=cronjob/hoveriq-db-backup`.

**Restore (Kubernetes)**

```bash
kubectl -n hoveriq-prod scale deploy/hoveriq-web deploy/hoveriq-worker --replicas=0
kubectl -n hoveriq-prod cp backups/hoveriq-20261024-2030.dump hoveriq-postgres-0:/tmp/r.dump
kubectl -n hoveriq-prod exec -it hoveriq-postgres-0 -- sh -c 'pg_restore -U hoveriq -d hoveriq --clean --if-exists /tmp/r.dump'
kubectl -n hoveriq-prod scale deploy/hoveriq-web --replicas=3 && kubectl -n hoveriq-prod scale deploy/hoveriq-worker --replicas=2
```

Test a restore on staging once a quarter.

**Schema changes.** Tables are created with SQLAlchemy `create_all` by the `migrate` job. This adds new tables automatically but **does not alter existing tables**. When you add a column to an existing model:

1. Preferred: introduce Alembic (`pip install alembic`, `alembic init migrations`, point `env.py` at `app.db.Base.metadata`), generate a revision, and change the `migrate` entrypoint to run `alembic upgrade head`.
2. Quick path for a nullable column: run `ALTER TABLE ... ADD COLUMN ...` via `make psql` before deploying.

Keep changes backward-compatible for one release (add, backfill, then remove later), so rollbacks stay safe.

## 10. Email delivery

Every enquiry, chat hand-off, demo request, job application (with CV attached), new client account and estimate (with PDF attached) emails `businessops@hoveriq.co.in`; visitors receive acknowledgements.

- Emails are queued in the database (`background_tasks`) and sent by the worker, so pages never wait for SMTP. Failed sends retry 3 times; status is visible in **Admin → Settings → Email log**.
- Use a no-reply sender (`MAIL_FROM`) on your domain. Visitor emails set `Reply-To`, so replying from the businessops inbox goes straight to the visitor.
- Configure **SPF, DKIM and DMARC** for `hoveriq.co.in` at your mail provider (Zoho, Microsoft 365, Amazon SES). Without them, mail may land in spam.
- Test: submit the contact form, then check the Email log (`sent`) and the businessops inbox.

## 11. Claude (Anthropic API) set-up

The estimate studio uses Claude to turn requirements into epics, stories and tasks. Prices are always computed by Python from the rate card.

1. A Claude chat subscription does **not** include API access. Create an organisation in the **Claude Console** (console.anthropic.com), add billing and set a monthly spend limit.
2. Create an API key and store it as `ANTHROPIC_API_KEY` (Compose `.env`, Kubernetes secret, GitHub Environment secret).
3. Optionally set `LLM_MODEL` to the model you want.
4. Verify: run an estimate. The studio badge shows **Claude-assisted**; in Admin → Estimation → Estimates the `engine` column shows `claude`.

If the key is missing, invalid, rate-limited or slow (`LLM_TIMEOUT_S`), the studio switches to the **rule-based estimator** automatically, flags the estimate for analyst review, and uses the higher rule-based contingency. Tune the prompt in **Admin → Estimation → Claude prompts** and the fallback patterns in **Estimation rules**.

## 12. Background jobs and scheduled tasks

| Job | Trigger | Handler |
| --- | --- | --- |
| `send_email` | Any email | `app/services/mailer.py` |
| `parse_resume` | CV upload in the candidate portal | `app/services/resume.py` |
| `score_candidate`, `score_job`, `score_all` | Profile change, job change, admin button | `app/services/matching.py` |
| `run_estimate` | Estimate studio | `app/services/estimator/runner.py` |

The queue is the `background_tasks` table. Workers claim jobs with `SELECT … FOR UPDATE SKIP LOCKED`, so you can run several workers safely. Scale with `worker.replicas`.

Nightly (CronJob `hoveriq-maintenance`, or the Compose `scheduler`): `flask close-expired-jobs`, `flask rescore`, `flask retention` (deletes guest CVs older than `careers.cv_retention_months`).

## 13. Monitoring, logs and health checks

- `/healthz`: process is up (liveness). `/readyz`: database reachable (readiness).
- Logs go to stdout: `make logs`, `kubectl logs deploy/hoveriq-web -f`, or your cluster's log stack (Azure Monitor, CloudWatch, Loki).
- What to watch: 5xx rate, `/readyz` failures, the Email log for `failed`, the Background tasks table for `failed`, estimates with status `failed`, and the business desk's past-SLA counter.
- Recommended additions: Sentry (set up `sentry-sdk[flask]` in `create_app`), uptime monitoring of `/healthz`.

## 14. Security checklist

- [ ] `SECRET_KEY` is unique and long in every environment; secrets are never committed (`.env`, `deploy/secrets.*.env` are git-ignored).
- [ ] HTTPS everywhere; `SESSION_COOKIE_SECURE=true` (sets HSTS too).
- [ ] Change the first admin password after first login; give each person their own admin account and the narrowest role.
- [ ] CSRF tokens on every form and API call; honeypot and per-IP rate limits on public forms and chat.
- [ ] Uploads are checked by extension and file signature, stored with random names outside the web root, and served to admins only through signed links that expire in 10 minutes.
- [ ] Every view of candidate profiles, CVs and estimate PDFs is written to the audit log.
- [ ] Containers run as a non-root user (uid 10001) with all Linux capabilities dropped; NetworkPolicy restricts database access.
- [ ] Trivy blocks images with critical vulnerabilities.
- [ ] Back up daily; test restores quarterly.
- [ ] Review the privacy notice with legal counsel (India DPDP Act, 2023).

## 15. Troubleshooting

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `Refusing to start: fix the configuration problems above` | Missing `SECRET_KEY`, SMTP or Postgres in staging/prod | Read the lines before it in the logs; set the variables |
| Web pod `CrashLoopBackOff`, logs say `Database not reachable` | Postgres not ready or wrong password | `kubectl logs hoveriq-postgres-0`; check `POSTGRES_PASSWORD` in the secret |
| Pages show 500 right after first install | Migrate job still running | `kubectl get jobs`; wait or check `kubectl logs job/hoveriq-migrate-1` |
| Emails not arriving | SMTP settings, spam | Admin → Email log shows the error; check SPF/DKIM; in dev check Mailpit |
| Estimate studio stuck at "Starting…" | Worker not running | `kubectl get deploy hoveriq-worker`; locally `JOB_MODE=thread` |
| Estimate always rule-based | No/invalid API key, timeouts | Worker logs show `Falling back to rules`; check key and spend limit |
| Live progress appears all at once | Proxy buffering SSE | Compose nginx config and Ingress annotations disable buffering; check any extra proxy/CDN |
| Map is blank | Blocked by browser or no key | Without `GOOGLE_MAPS_API_KEY` the iframe embed is used; check the coordinates in Admin → Offices |
| Images missing | Hot-linked image URL unreachable | Upload your own images in Admin (Upload button on image fields) |
| PVC `Pending` | No default storage class / RWX class missing | `kubectl get sc`; set `files.storageClass`, `postgres.storage.storageClass` |
| Two web pods disagree about uploaded files | `files` PVC is RWO on multiple nodes | Use a ReadWriteMany class in staging/prod |
| `ImagePullBackOff` on Docker Desktop | Image not built locally | `make build TAG=local`; values-local uses `pullPolicy: Never` |

## 16. Operations cheat sheet

```bash
# Compose
make up | make down | make logs | make shell | make psql | make admin | make db-backup

# Kubernetes
make k8s-deploy ENV=prod TAG=v1.2.0
make k8s-status ENV=prod
make k8s-rollback ENV=prod
kubectl -n hoveriq-prod exec deploy/hoveriq-web -- flask create-admin
kubectl -n hoveriq-prod exec deploy/hoveriq-web -- flask rescore
kubectl -n hoveriq-prod create job backup-now --from=cronjob/hoveriq-db-backup
kubectl -n hoveriq-prod logs deploy/hoveriq-worker -f
```

Flask CLI (inside any app container, `FLASK_APP=wsgi`): `init-db`, `seed [--force]`, `create-admin`, `worker`, `rescore`, `retention`, `close-expired-jobs`.

## 17. Differences from the design document

These simplify operations without changing behaviour:

| Design document | Implementation | Why |
| --- | --- | --- |
| Redis + RQ queue | PostgreSQL-backed queue (`background_tasks`, `SKIP LOCKED`) | One fewer stateful service to run and back up |
| pgvector embeddings for resume similarity | TF-IDF cosine similarity in Python | No extension or model download; same score component |
| WeasyPrint PDFs | ReportLab PDFs | Pure Python, no system libraries in the image |
| Flask-Admin | Purpose-built admin (generic CRUD + business desk + recruitment) | Matches the design system and role model |
| `estimate_epics/stories/tasks` tables | Backlog stored as JSON on `estimates` | Each version is an immutable snapshot |
| Alembic migrations | `create_all` + migrate job | See section 9 for adding Alembic when columns change |
