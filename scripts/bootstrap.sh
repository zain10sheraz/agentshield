#!/usr/bin/env bash
# One-time setup: checks tools and tokens, creates .env, installs deps.
set -euo pipefail

cd "$(dirname "$0")/.."

echo "== AgentShield bootstrap =="

missing=0
for tool in git docker uv make gh; do
  if command -v "$tool" >/dev/null 2>&1; then
    echo "  ok       $tool"
  else
    echo "  MISSING  $tool"
    missing=1
  fi
done
[ "$missing" -eq 1 ] && { echo "Install the missing tools first."; exit 1; }

if [ -f "$HOME/.kaggle/kaggle.json" ]; then
  echo "  ok       ~/.kaggle/kaggle.json"
else
  echo "  LATER    ~/.kaggle/kaggle.json not found (needed from Day 1, see the plan's Setup section)"
fi

if docker ps --format '{{.Names}}' 2>/dev/null | grep -q '^autosre-'; then
  echo "  NOTE     AutoSRE containers are running. Stop them (make down in ~/projects/autosre)"
  echo "           before starting AgentShield's, to stay within 8 GB."
fi

if [ ! -f .env ]; then
  cp .env.example .env
  echo "  created .env -> add GEMINI_API_KEY, GROQ_API_KEY (copy from AutoSRE) and HF_TOKEN"
else
  echo "  .env already exists"
fi

uv sync
if [ -d .git ]; then
  uv run pre-commit install
else
  echo "  (after 'git init -b main', run 'uv run pre-commit install')"
fi

echo
echo "Next: fill in .env, then: make up && make llm-ping && make test"
