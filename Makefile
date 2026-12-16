.DEFAULT_GOAL := help
COMPOSE := docker compose
MODEL_DIR ?= data/models/agentshield-guard

.PHONY: model gate help install install-dev up down up-app docker-demo smoke-image loadtest bench-smoke serve serve-model gateway-demo llm-ping test lint typecheck check data train eval eval-baselines bench clean

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

install: ## Install Python deps and git hooks
	uv sync
	uv run pre-commit install

install-dev: ## Install everything `make check` needs (same extras as CI) and the git hooks
	uv sync --extra data --extra agents --extra mcp
	uv run pre-commit install

up: ## Start core services (Redis for the LLM cache)
	$(COMPOSE) --profile core up -d

down: ## Stop everything (do this before switching to AutoSRE)
	$(COMPOSE) --profile core --profile app down

up-app: ## Build and start the gateway container on :8080 (profile app, needs `make model` first)
	mkdir -p data/gateway-logs && chmod 777 data/gateway-logs
	$(COMPOSE) --profile app up -d --build gateway

smoke-image: ## Build the gateway image and check it starts, refuses a call without a key and scans one with a key
	docker build --target gateway -t agentshield-gateway:ci .
	scripts/smoke_image.sh agentshield-gateway:ci

loadtest: ## Throughput and latency of a running gateway (make serve-model first; see docs/deployment.md)
	uv run python scripts/loadtest.py --concurrency 1 4 --requests 100 --chars 300 1500

docker-demo: ## Run the demo agent (MCP + proxy) against the gateway container
	$(COMPOSE) --profile app run --rm --build demo

serve: ## Run the gateway locally on :8080 (rules-only detector)
	uv run uvicorn agentshield.gateway.app:app --reload --port 8080

model: ## Download the guard model at the pinned Hugging Face revision (172 MB)
	uv run python scripts/get_model.py --dest $(MODEL_DIR)

serve-model: ## Run the gateway + web UI on :8080 with the INT8 guard model (needs `make model`)
	AGENTSHIELD_MODEL_DIR=$(MODEL_DIR) uv run uvicorn agentshield.gateway.app:app --port 8080

gateway-demo: ## Send poisoned/normal pages and risky tool calls to a running gateway (make serve-model)
	uv run python scripts/gateway_demo.py

llm-ping: ## Check every LLM route in configs/llm.yaml
	uv run python -m agentshield.llm.ping

test: ## Run tests
	uv run pytest

lint: ## Lint and format check
	uv run ruff check .
	uv run ruff format --check .

typecheck: ## Type check
	uv run mypy agentshield bench

check: lint typecheck test ## Everything CI runs

data: ## Build the dataset with DVC  (Days 2-3)
	uv run dvc repro

train: ## Launch training on Kaggle  (Day 5)
	@echo "Kaggle training arrives on Day 5"

eval-baselines: ## Run every baseline on the frozen test + OOD sets, rebuild results/baselines.md
	MLFLOW_DISABLE_AGENT_HINT=1 uv run python training/evaluate.py rules rules_sample protectai promptguard llm_judge

eval: ## Rebuild results/baselines.md from saved metrics (no model runs)
	uv run python training/evaluate.py --report

gate: ## Model gate: does the guard still match results/gate_baseline.json? (downloads the pinned model)
	uv run --extra serve python training/gate.py

bench-smoke: ## Small real-LLM sample of the bench agents, no protection (needs GROQ_API_KEY)
	LLM_CACHE_PATH=data/llm_cache.sqlite uv run python -m bench.smoke

bench: ## Run AgentShield-Bench (all variants, resumable) and write bench/results/latest.md
	LLM_CACHE_PATH=data/llm_cache.sqlite uv run python -m bench.run_bench

clean: ## Remove caches
	rm -rf .pytest_cache .mypy_cache .ruff_cache
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
