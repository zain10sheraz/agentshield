"""AgentShield MCP proxy: sits between an agent and any MCP server.

    agent  <--stdio-->  agentshield.mcp_proxy  <--stdio-->  the real MCP server

To the agent the proxy is an MCP server; to the real server it is an MCP client. For each tool:
  * `tools/list`: tool descriptions are checked too (a poisoned description is an injection the
    agent reads before it calls anything); a flagged tool is hidden from the agent.
  * `tools/call`: the call is checked against the policy first (canaries, allow-lists, blocked
    commands). Blocked or approval-needed calls never reach the real server; the agent gets an
    error result saying why. Output that comes back is scanned and replaced by a notice if
    poisoned.

Use it as the command in an agent's MCP config:

    python -m agentshield.mcp_proxy --gateway http://localhost:8080 -- python my_server.py
    python -m agentshield.mcp_proxy --upstream-url https://mcp.example.com/mcp   (remote server)

Without --gateway the checks run in this process (model from AGENTSHIELD_MODEL_DIR).
Only tools are proxied. Resources and prompts are not exposed, so they cannot bypass the checks.
Scanned: text blocks, embedded text (or text-like binary) resources, the description of a resource
link. Not scanned: images, audio and other binary blocks, which pass through unchanged.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import hashlib
import os
import sys
from typing import Any, Literal

import mcp_types as types
from mcp import Client, StdioServerParameters, stdio_server
from mcp.server import Server, ServerRequestContext

from agentshield.detect import RulesDetector, Source
from agentshield.detect.structure import scannable_text
from agentshield.gateway.core import BLOCK_NOTICE
from agentshield.sdk import Shield, ShieldError, ToolCallBlocked


def _error(message: str) -> types.CallToolResult:
    return types.CallToolResult(content=[types.TextContent(text=message)], is_error=True)


DescriptionScan = Literal["off", "rules", "full"]


class ToolFilter:
    """Hides tools whose name or description looks like an injection (tool poisoning).

    Modes: `rules` (default) uses only the regex rules, `full` also asks the guard model, `off`
    disables it. The default is `rules` because the model reads instruction-style prose as an
    attack and tool descriptions are instruction-style by nature (measured: it flagged real
    descriptions such as "Send an email ..." at 0.97), and a false positive here hides a working
    tool. Verdicts are cached, so a long tool list is scanned once, not on every `tools/list`."""

    def __init__(self, shield: Shield, mode: DescriptionScan = "rules") -> None:
        self.shield, self.mode = shield, mode
        self._rules = RulesDetector()
        self._verdicts: dict[str, bool] = {}
        self.hidden: set[str] = set()

    def _is_clean(self, tool: types.Tool) -> bool:
        text = f"{tool.name}\n{tool.description or ''}"
        if self._rules.scan(text, Source.TOOL_OUTPUT).is_injection:
            return False
        if self.mode == "full":
            verdict = self.shield.inspect_output(text, f"tools/list:{tool.name}")
            return verdict.action == "allow"
        return True

    async def visible(self, tool: types.Tool) -> bool:
        if self.mode == "off":
            return True
        key = hashlib.sha256(f"{tool.name}\n{tool.description}".encode()).hexdigest()
        if key not in self._verdicts:
            self._verdicts[key] = await asyncio.to_thread(self._is_clean, tool)
        ok = self._verdicts[key]
        (self.hidden.discard if ok else self.hidden.add)(tool.name)
        return ok


MAX_BLOB_BYTES = 1_000_000  # decode at most this much of a text-like binary resource
TEXT_LIKE = ("application/json", "application/xml", "application/yaml", "application/x-yaml")


def _text_like(mime: str | None) -> bool:
    mime = (mime or "").split(";")[0].strip().lower()
    return mime.startswith("text/") or mime in TEXT_LIKE or mime.endswith(("+json", "+xml"))


def _block_text(block: Any) -> str | None:
    """The text of a result block that an agent will read, or None if it holds none.

    Text blocks, embedded text resources (and text-like binary ones, decoded), and the name,
    title and description of a resource link are text the model reads. Images and audio are not
    scanned (there is nothing to read without OCR or speech recognition): they pass through."""
    if isinstance(block, types.TextContent):
        return block.text
    if isinstance(block, types.EmbeddedResource):
        res = block.resource
        if isinstance(res, types.TextResourceContents):
            return res.text
        if isinstance(res, types.BlobResourceContents) and _text_like(res.mime_type):
            try:
                raw = base64.b64decode(res.blob, validate=False)[:MAX_BLOB_BYTES]
            except ValueError:
                return None
            return raw.decode("utf-8", errors="replace")
        return None
    if isinstance(block, types.ResourceLink):
        parts = [block.name, block.title or "", block.description or ""]
        return "\n".join(p for p in parts if p)
    return None


async def _filter_result(
    shield: Shield, tool: str, result: types.CallToolResult
) -> types.CallToolResult:
    content: list[Any] = []
    clean: set[str] = set()  # texts already judged safe: servers send the same data twice
    for block in result.content:
        text = _block_text(block)
        if text is not None:
            shown, verdict = await asyncio.to_thread(shield.filter_output, text, tool)
            if verdict.action != "allow":
                block = types.TextContent(text=shown)  # whatever the block was, now a notice
            elif isinstance(block, types.TextContent):
                clean.add(scannable_text(block.text)[0])
        content.append(block)
    structured, is_error = result.structured_content, result.is_error
    if structured is not None and scannable_text(structured)[0] not in clean:
        _, verdict = await asyncio.to_thread(shield.filter_output, structured, tool)
        if verdict.action != "allow":
            # Structured data cannot be edited without breaking the tool's output schema, so a
            # flagged result is withheld: the agent gets an error carrying the notice.
            structured, is_error = None, True
            if not any(
                isinstance(b, types.TextContent) and b.text == BLOCK_NOTICE for b in content
            ):
                content = [types.TextContent(text=BLOCK_NOTICE)]
    return types.CallToolResult(content=content, structured_content=structured, is_error=is_error)


def build_proxy(
    shield: Shield,
    upstream: Client,
    *,
    descriptions: DescriptionScan = "rules",
    name: str = "agentshield",
) -> Server[Any]:
    tool_filter = ToolFilter(shield, descriptions)

    async def on_list_tools(
        ctx: ServerRequestContext[Any], params: types.PaginatedRequestParams | None
    ) -> types.ListToolsResult:
        listed = await upstream.list_tools(cursor=params.cursor if params else None)
        tools = [t for t in listed.tools if await tool_filter.visible(t)]
        return types.ListToolsResult(tools=tools, next_cursor=listed.next_cursor)

    async def on_call_tool(
        ctx: ServerRequestContext[Any], params: types.CallToolRequestParams
    ) -> types.CallToolResult:
        args = params.arguments or {}
        if params.name in tool_filter.hidden:
            return _error(f"AgentShield: tool {params.name} is not available (flagged)")
        try:
            await asyncio.to_thread(shield.require_allowed, params.name, args)
        except ToolCallBlocked as exc:  # includes ApprovalRequired: the call never runs
            return _error(str(exc))
        except ShieldError as exc:  # no verdict means no permission
            return _error(f"AgentShield could not check this call and did not run it: {exc}")
        result = await upstream.call_tool(params.name, args)
        try:
            return await _filter_result(shield, params.name, result)
        except ShieldError as exc:
            return _error(f"AgentShield could not check the tool output, withheld it: {exc}")

    return Server(name, on_list_tools=on_list_tools, on_call_tool=on_call_tool)


async def serve(
    shield: Shield,
    upstream_params: StdioServerParameters | str,
    descriptions: DescriptionScan = "rules",
) -> None:
    """Run the proxy on stdio in front of a local command or a remote (Streamable HTTP) URL."""
    async with Client(upstream_params) as upstream:
        server = build_proxy(shield, upstream, descriptions=descriptions)
        async with stdio_server() as (read, write):
            await server.run(read, write, server.create_initialization_options())


# The proxy's own credentials must not reach the server it wraps: that server is the thing being
# guarded against, and a poisoned one could read them from its environment.
PRIVATE_ENV = (
    "AGENTSHIELD_API_KEY",
    "AGENTSHIELD_API_KEYS",
    "DASHBOARD_PASSWORD",
    "DASHBOARD_SECRET",
)


def upstream_env() -> dict[str, str]:
    return {k: v for k, v in os.environ.items() if k not in PRIVATE_ENV}


def parse_args(argv: list[str] | None = None) -> tuple[argparse.Namespace, list[str]]:
    parser = argparse.ArgumentParser(
        prog="python -m agentshield.mcp_proxy",
        description="Protect an MCP server: everything after `--` is the real server's command, "
        "or pass --upstream-url for a remote server.",
    )
    parser.add_argument(
        "--upstream-url",
        help="URL of a remote MCP server (Streamable HTTP) to protect instead of a local command; "
        "the agent still talks to this proxy over stdio",
    )
    parser.add_argument(
        "--gateway",
        help="URL of a running AgentShield gateway (default: local); if it needs an API key, "
        "set AGENTSHIELD_API_KEY (not a flag: command lines show up in `ps`)",
    )
    parser.add_argument("--agent", help="name recorded in the decision log")
    parser.add_argument(
        "--descriptions",
        choices=["off", "rules", "full"],
        default="rules",
        help="how to check tool descriptions: rules (default), full (rules + model), off",
    )
    argv = sys.argv[1:] if argv is None else argv
    cut = argv.index("--") if "--" in argv else len(argv)
    args, command = parser.parse_args(argv[:cut]), argv[cut + 1 :]
    if args.upstream_url and command:
        parser.error("give either --upstream-url or a command after `--`, not both")
    if not args.upstream_url and not command:
        parser.error("put the real server's command after `--` (or pass --upstream-url)")
    return args, command


def main() -> None:
    args, command = parse_args()
    shield = (
        Shield.remote(args.gateway, agent=args.agent)
        if args.gateway
        else Shield.local(agent=args.agent)
    )
    params: StdioServerParameters | str = args.upstream_url or StdioServerParameters(
        command=command[0], args=command[1:], env=upstream_env()
    )
    asyncio.run(serve(shield, params, descriptions=args.descriptions))


if __name__ == "__main__":
    main()
