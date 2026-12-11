.DEFAULT_GOAL := help
COMPOSE := docker compose

.PHONY: help install up down serve llm-ping test lint typecheck check data train eval eval-baselines bench clean

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

install: ## Install Python deps and git hooks
	uv sync
	uv run pre-commit install

up: ## Start core services (Redis for the LLM cache)
	$(COMPOSE) --profile core up -d

down: ## Stop everything (do this before switching to AutoSRE)
	$(COMPOSE) --profile core --profile app down

serve: ## Run the gateway locally on :8080
	uv run uvicorn agentshield.gateway.app:app --reload --port 8080

llm-ping: ## Check every LLM route in configs/llm.yaml
	uv run python -m agentshield.llm.ping

test: ## Run tests
	uv run pytest

lint: ## Lint and format check
	uv run ruff check .
	uv run ruff format --check .

typecheck: ## Type check
	uv run mypy agentshield

check: lint typecheck test ## Everything CI runs

data: ## Build the dataset with DVC  (Days 2-3)
	uv run dvc repro

train: ## Launch training on Kaggle  (Day 5)
	@echo "Kaggle training arrives on Day 5"

eval-baselines: ## Run every baseline on the frozen test + OOD sets, rebuild results/baselines.md
	MLFLOW_DISABLE_AGENT_HINT=1 uv run python training/evaluate.py rules rules_sample protectai promptguard llm_judge

eval: ## Rebuild results/baselines.md from saved metrics (no model runs)
	uv run python training/evaluate.py --report

bench: ## Run AgentShield-Bench  (Day 11)
	@echo "Benchmark arrives on Day 11"

clean: ## Remove caches
	rm -rf .pytest_cache .mypy_cache .ruff_cache
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
