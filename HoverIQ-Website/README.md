# HoverIQ website

Corporate website for HoverIQ with a candidate portal, a client portal, an AI-assisted estimate studio, a chat assistant and a full admin, built with Python Flask and PostgreSQL. Everything a visitor sees is stored in database tables and editable from `/admin`.

| What | Where |
| --- | --- |
| Public site | `/`, `/about`, `/about/leadership`, `/about/presence`, `/products`, `/services`, `/careers`, `/contact` |
| Candidate portal | `/careers/me/join`, `/careers/me/` |
| Client portal and estimate studio | `/clients/join`, `/clients/`, `/clients/estimate` |
| Admin | `/admin` (business desk, recruitment, every content table) |
| Health | `/healthz` (liveness), `/readyz` (database) |

## Quick start

**Docker Desktop (recommended)**

```bash
cp .env.example .env          # set POSTGRES_PASSWORD, SECRET_KEY, ADMIN_PASSWORD
make up                       # builds the image, starts PostgreSQL, web, worker, scheduler, nginx
```

Open http://localhost:8080 (site), http://localhost:8080/admin (admin), http://localhost:8025 (all outgoing email, captured by Mailpit).

**Without Docker** (SQLite, emails written to `instance/outbox/`)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
ADMIN_PASSWORD=ChooseAStrongOne123 flask --app wsgi run --port 8000
```

**Kubernetes (Docker Desktop's cluster or a cloud cluster)**

```bash
make build
cp deploy/secrets.example.env deploy/secrets.local.env   # fill in
make k8s-secret ENV=local
make k8s-deploy ENV=local TAG=local
kubectl -n hoveriq-local port-forward svc/hoveriq-web 8080:80
```

## Tests

```bash
make check        # ruff + bandit + pytest with coverage (48 tests)
```

## Guides

- [DevOps guide](docs/DEVOPS_GUIDE.md): containers, persistent volumes, configuration, Compose, Kubernetes, CI/CD, backups, troubleshooting
- [Design guide](docs/DESIGN_GUIDE.md): brand tokens, components, page anatomy, imagery, accessibility, how to extend the UI
- [User guide](docs/USER_GUIDE.md): how visitors, candidates, clients and each admin role use the system

## Project layout

```
app/
  __init__.py            app factory, health checks, error pages
  config.py              settings (env vars), validation
  db.py                  SQLAlchemy engine/session
  models/                content.py, careers.py, business.py (about 45 tables)
  blueprints/            public, careers, candidate, client, api (chat), admin
  services/              mailer, jobs (DB-backed queue), chat, resume, matching, leads
    estimator/           llm (Claude), rules (regex fallback), planner, costing, pdf, runner
  templates/             layouts, components, pages, careers, candidate, client, admin, emails
  static/                css (design system), js (site, chat, wizard, studio), fonts, img
seeds/seed_data.py       initial content (editable afterwards in admin)
tests/                   pytest suite
docker/                  Dockerfile, entrypoint, nginx.conf
deploy/helm/hoveriq/     Helm chart + values-local/dev/staging/prod
.github/workflows/       ci.yml, deploy.yml, release.yml
Makefile, skaffold.yaml, docker-compose*.yml, .env.example
```
