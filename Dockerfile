# CPU-only images for AgentShield. Two targets share one base:
#   gateway  the HTTP gateway (policy + layered detector + INT8 guard model); target <= 1 GB
#   demo     gateway code + the MCP proxy, a fake MCP server and a demo agent
# The guard model is NOT baked in: mount it at /models/guard (see docker-compose.yml). That keeps
# the image small and lets you swap model versions without a rebuild.

FROM python:3.12-slim AS base
COPY --from=ghcr.io/astral-sh/uv:0.5 /uv /usr/local/bin/uv
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/app UV_NO_CACHE=1
WORKDIR /app
COPY docker/gateway-requirements.txt /tmp/gateway-requirements.txt
RUN uv pip install --system -r /tmp/gateway-requirements.txt
COPY agentshield ./agentshield
COPY configs/policy.yaml ./configs/policy.yaml
RUN useradd --create-home --uid 10001 shield && mkdir /logs && chown shield /logs
USER shield

FROM base AS gateway
ENV AGENTSHIELD_MODEL_DIR=/models/guard AGENTSHIELD_DECISION_LOG=/logs/decisions.jsonl
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=5s --start-period=30s --retries=6 \
  CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8080/health', timeout=4)"
CMD ["uvicorn", "agentshield.gateway.app:app", "--host", "0.0.0.0", "--port", "8080"]

FROM base AS demo
USER root
COPY docker/demo-requirements.txt /tmp/demo-requirements.txt
RUN uv pip install --system -r /tmp/demo-requirements.txt
COPY examples ./examples
USER shield
CMD ["python", "examples/demo_agent.py", "--gateway", "http://gateway:8080"]
