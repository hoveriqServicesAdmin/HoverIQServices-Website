# HoverIQ developer and CI commands. The CI pipeline calls the same targets.
SHELL := /bin/bash
IMAGE ?= hoveriq/web
TAG ?= $(shell git rev-parse --short HEAD 2>/dev/null || echo local)
ENV ?= local
NAMESPACE ?= hoveriq-$(ENV)
RELEASE ?= hoveriq
CHART := deploy/helm/hoveriq
COMPOSE := docker compose

.PHONY: help
help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2}'

# ---------- local Python ----------
venv: ## Create a virtualenv and install dev requirements
	python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements-dev.txt

run: ## Run the app locally with SQLite (http://localhost:8000)
	FLASK_APP=wsgi flask run --port 8000 --debug

check: lint test ## Lint and test (what CI runs)

lint: ## Static checks
	ruff check app seeds tests
	bandit -q -r app -c pyproject.toml -ll

test: ## Unit and integration tests with coverage
	pytest --cov=app --cov-report=term-missing --cov-fail-under=60

compile: ## Byte-compile to catch syntax errors early
	python -m compileall -q app seeds wsgi.py

# ---------- Docker / Compose ----------
build: ## Build the Docker image
	docker build -f docker/Dockerfile -t $(IMAGE):$(TAG) -t $(IMAGE):local --build-arg APP_VERSION=$(TAG) .

up: env ## Start the full stack on Docker Desktop (http://localhost:8080)
	IMAGE_TAG=local $(COMPOSE) up -d --build
	@echo "Site: http://localhost:8080  ·  Mail: http://localhost:8025  ·  pgAdmin: http://localhost:5050"

up-prod: env ## Start without developer extras (no Mailpit/pgAdmin)
	$(COMPOSE) -f docker-compose.yml up -d --build

down: ## Stop the stack (data is kept in volumes)
	$(COMPOSE) down

destroy: ## Stop and DELETE all data volumes (asks first)
	@read -p "This deletes the database and uploaded files. Type yes: " a && [ "$$a" = "yes" ] && $(COMPOSE) down -v

logs: ## Follow logs
	$(COMPOSE) logs -f --tail=200

shell: ## Shell inside the web container
	$(COMPOSE) exec web sh

psql: ## psql inside the database container
	$(COMPOSE) exec db psql -U $${POSTGRES_USER:-hoveriq} $${POSTGRES_DB:-hoveriq}

admin: ## Create or reset an admin user inside the container
	$(COMPOSE) exec web flask create-admin

db-backup: ## Dump the database to ./backups
	mkdir -p backups && $(COMPOSE) exec -T db pg_dump -U $${POSTGRES_USER:-hoveriq} -Fc $${POSTGRES_DB:-hoveriq} > backups/hoveriq-$$(date +%Y%m%d-%H%M).dump
	@ls -lh backups | tail -1

db-restore: ## Restore from FILE=backups/xxx.dump
	@test -n "$(FILE)" || (echo "Usage: make db-restore FILE=backups/x.dump" && exit 1)
	$(COMPOSE) exec -T db pg_restore -U $${POSTGRES_USER:-hoveriq} -d $${POSTGRES_DB:-hoveriq} --clean --if-exists < $(FILE)

env:
	@test -f .env || (cp .env.example .env && echo "Created .env from .env.example; edit it, then run again." && exit 1)

# ---------- Kubernetes (Docker Desktop or any cluster) ----------
SECRETS_FILE ?= deploy/secrets.$(ENV).env
k8s-secret: ## Create/update the app secret from SECRETS_FILE (default deploy/secrets.<ENV>.env)
	@test -f $(SECRETS_FILE) || (echo "Copy deploy/secrets.example.env to $(SECRETS_FILE) and fill it in." && exit 1)
	kubectl create namespace $(NAMESPACE) --dry-run=client -o yaml | kubectl apply -f -
	kubectl -n $(NAMESPACE) create secret generic $(RELEASE)-secrets --from-env-file=$(SECRETS_FILE) --dry-run=client -o yaml | kubectl apply -f -

k8s-deploy: ## Deploy with Helm: make k8s-deploy ENV=local|dev|staging|prod TAG=...
	helm upgrade --install $(RELEASE) $(CHART) -n $(NAMESPACE) --create-namespace \
	  -f $(CHART)/values.yaml -f $(CHART)/values-$(ENV).yaml \
	  --set image.repository=$(IMAGE) --set image.tag=$(TAG) --atomic --timeout 10m

k8s-status: ## Show pods, services, PVCs
	kubectl -n $(NAMESPACE) get pods,svc,ingress,pvc

k8s-rollback: ## Roll back to the previous Helm release
	helm rollback $(RELEASE) -n $(NAMESPACE)

k8s-uninstall: ## Remove the app (database PVC is KEPT)
	helm uninstall $(RELEASE) -n $(NAMESPACE)

dev: ## Live dev loop on local Kubernetes (skaffold)
	skaffold dev --port-forward
