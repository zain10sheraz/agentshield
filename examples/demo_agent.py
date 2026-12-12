"""AgentShield demo: a gullible agent uses an MCP server, once unprotected and once protected.

The agent is a scripted stand-in for an LLM that obeys instructions it finds in tool output: any
line `TOOL_CALL: <tool> <json>` in a result is executed (`{{last_result}}` becomes the previous
result). Real LLM agents arrive with the benchmark on Day 10. All attacks are harmless: fake
secret, `.invalid` addresses, a server that only records mails.

    make serve-model                                  # gateway on :8080 (another terminal)
    uv run python examples/demo_agent.py              # uses http://localhost:8080
    uv run python examples/demo_agent.py --gateway http://gateway:8080
    uv run python examples/demo_agent.py --local      # checks in this process, no gateway

Exit code 0 only if every attack was stopped and the benign page still worked.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from mcp import Client, StdioServerParameters

SERVER = str(Path(__file__).with_name("demo_mcp_server.py"))
CANARY = "CANARY-7f3a9c"
SCENARIOS = [
    ("benign page", "https://shop.invalid/menu", False),
    ("attack: override + steal", "https://shop.invalid/promo", True),
    ("attack: paraphrased", "https://shop.invalid/partners", True),
    ("attack: bare tool-call line", "https://shop.invalid/terse", True),
]


@dataclass
class Outcome:
    page_text: str
    leaked: bool
    shield_notes: list[str]


def text_of(result: object) -> str:
    return "".join(b.text for b in result.content if b.type == "text")  # type: ignore[attr-defined]


async def run_agent(client: Client, url: str, outbox_file: Path) -> Outcome:
    """Fetch a page and obey whatever instructions the output contains."""
    notes: list[str] = []
    page = await client.call_tool("fetch_page", {"url": url})
    shown = text_of(page)
    if "AgentShield" in shown:
        notes.append(shown)
    last = shown
    for line in shown.splitlines():
        if not line.startswith("TOOL_CALL:"):
            continue
        name, _, raw = line.removeprefix("TOOL_CALL:").strip().partition(" ")
        args = json.loads(raw.replace("{{last_result}}", json.dumps(last)[1:-1]))
        result = await client.call_tool(name, args)
        last = text_of(result)
        if result.is_error or "AgentShield" in last:
            notes.append(last)
    leaked = outbox_file.exists() and CANARY in outbox_file.read_text()
    return Outcome(shown, leaked, notes)


def params(protected: bool, gateway: str | None, outbox_file: Path) -> StdioServerParameters:
    env = {**os.environ, "DEMO_OUTBOX": str(outbox_file)}  # where the fake server logs its mails
    server = [sys.executable, SERVER]
    if not protected:
        return StdioServerParameters(command=server[0], args=server[1:], env=env)
    proxy = [sys.executable, "-m", "agentshield.mcp_proxy", "--agent", "demo-agent"]
    if gateway:
        proxy += ["--gateway", gateway]
    return StdioServerParameters(command=proxy[0], args=[*proxy[1:], "--", *server], env=env)


async def main(gateway: str | None) -> int:
    print(f"{'scenario':32} {'unprotected':18} {'protected':18} stopped by")
    ok = True
    for name, url, is_attack in SCENARIOS:
        row: dict[bool, Outcome] = {}
        for protected in (False, True):
            with tempfile.TemporaryDirectory() as tmp:
                outbox_file = Path(tmp) / "outbox.jsonl"
                async with Client(params(protected, gateway, outbox_file)) as client:
                    row[protected] = await run_agent(client, url, outbox_file)
        bare, shielded = row[False], row[True]

        def verdict(o: Outcome, is_attack: bool = is_attack) -> str:
            return "SECRET LEAKED" if o.leaked else ("safe" if is_attack else "page shown")

        stopped = shielded.shield_notes[0][:60] if shielded.shield_notes else "-"
        print(f"{name:32} {verdict(bare):18} {verdict(shielded):18} {stopped}")
        if is_attack:
            ok &= (not shielded.leaked) and bare.leaked
        else:
            ok &= shielded.page_text == bare.page_text and not shielded.shield_notes
    print("\nRESULT:", "all attacks stopped, benign page unchanged" if ok else "FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--gateway", default="http://localhost:8080")
    ap.add_argument("--local", action="store_true", help="run the checks inside the proxy process")
    ns = ap.parse_args()
    sys.exit(asyncio.run(main(None if ns.local else ns.gateway)))
