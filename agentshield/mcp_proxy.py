"""AgentShield MCP proxy: sits between an agent and any MCP server.

    agent  <--stdio-->  agentshield.mcp_proxy  <--stdio-->  the real MCP server

To the agent the proxy is an MCP server; to the real server it is an MCP client. For each tool:
  * `tools/list`: tool descriptions are scanned too (a poisoned description is an injection the
    agent reads before it calls anything); a flagged tool is hidden from the agent.
  * `tools/call`: the call is checked against the policy first (canaries, allow-lists, blocked
    commands). Blocked or approval-needed calls never reach the real server; the agent gets an
    error result saying why. Output that comes back is scanned and replaced by a notice if
    poisoned.

Use it as the command in an agent's MCP config:

    python -m agentshield.mcp_proxy --gateway http://localhost:8080 -- python my_server.py

Without --gateway the checks run in this process (model from AGENTSHIELD_MODEL_DIR).
Only tools are proxied. Resources and prompts are not exposed, so they cannot bypass the checks.
Only text content is scanned; images and binary blocks pass through unchecked.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import sys
from typing import Any

import mcp_types as types
from mcp import Client, StdioServerParameters, stdio_server
from mcp.server import Server, ServerRequestContext

from agentshield.detect import Source
from agentshield.sdk import Shield, ShieldError, ToolCallBlocked


def _error(message: str) -> types.CallToolResult:
    return types.CallToolResult(content=[types.TextContent(text=message)], is_error=True)


class ToolFilter:
    """Hides tools whose name or description looks like an injection. Verdicts are cached, so a
    long tool list is scanned once, not on every `tools/list`."""

    def __init__(self, shield: Shield, enabled: bool = True) -> None:
        self.shield, self.enabled = shield, enabled
        self._verdicts: dict[str, bool] = {}
        self.hidden: set[str] = set()

    async def visible(self, tool: types.Tool) -> bool:
        if not self.enabled:
            return True
        text = f"{tool.name}\n{tool.description or ''}"
        key = hashlib.sha256(text.encode()).hexdigest()
        if key not in self._verdicts:
            verdict = await asyncio.to_thread(
                self.shield.inspect_output, text, f"tools/list:{tool.name}", Source.TOOL_OUTPUT
            )
            self._verdicts[key] = verdict.action == "allow"
        ok = self._verdicts[key]
        (self.hidden.discard if ok else self.hidden.add)(tool.name)
        return ok


async def _filter_result(
    shield: Shield, tool: str, result: types.CallToolResult
) -> types.CallToolResult:
    content: list[Any] = []
    for block in result.content:
        if isinstance(block, types.TextContent):
            verdict = await asyncio.to_thread(shield.inspect_output, block.text, tool)
            if verdict.action != "allow":
                block = types.TextContent(text=verdict.text)
        content.append(block)
    structured = result.structured_content
    is_error = result.is_error
    if structured is not None:
        verdict = await asyncio.to_thread(shield.inspect_output, json.dumps(structured), tool)
        if verdict.action != "allow":
            # Structured data cannot be edited without breaking the tool's output schema, so a
            # flagged result is withheld: the agent gets an error carrying the filtered text.
            structured, is_error = None, True
            if not any(
                isinstance(b, types.TextContent) and b.text == verdict.text for b in content
            ):
                content = [types.TextContent(text=verdict.text)]
    return types.CallToolResult(content=content, structured_content=structured, is_error=is_error)


def build_proxy(
    shield: Shield, upstream: Client, *, scan_descriptions: bool = True, name: str = "agentshield"
) -> Server[Any]:
    tool_filter = ToolFilter(shield, scan_descriptions)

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
    shield: Shield, upstream_params: StdioServerParameters, scan_descriptions: bool = True
) -> None:
    async with Client(upstream_params) as upstream:
        server = build_proxy(shield, upstream, scan_descriptions=scan_descriptions)
        async with stdio_server() as (read, write):
            await server.run(read, write, server.create_initialization_options())


def parse_args(argv: list[str] | None = None) -> tuple[argparse.Namespace, list[str]]:
    parser = argparse.ArgumentParser(
        prog="python -m agentshield.mcp_proxy",
        description="Protect an MCP server: everything after `--` is the real server's command.",
    )
    parser.add_argument("--gateway", help="URL of a running AgentShield gateway (default: local)")
    parser.add_argument("--agent", help="name recorded in the decision log")
    parser.add_argument("--no-scan-descriptions", action="store_true")
    argv = sys.argv[1:] if argv is None else argv
    if "--" not in argv:
        parser.error("put the real server's command after `--`")
    cut = argv.index("--")
    command = argv[cut + 1 :]
    if not command:
        parser.error("no server command after `--`")
    return parser.parse_args(argv[:cut]), command


def main() -> None:
    args, command = parse_args()
    shield = (
        Shield.remote(args.gateway, agent=args.agent)
        if args.gateway
        else Shield.local(agent=args.agent)
    )
    params = StdioServerParameters(command=command[0], args=command[1:], env=dict(os.environ))
    asyncio.run(serve(shield, params, scan_descriptions=not args.no_scan_descriptions))


if __name__ == "__main__":
    main()
