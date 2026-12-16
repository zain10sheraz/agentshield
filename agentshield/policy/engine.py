"""Tool-call policy: decide allow / block / require_approval from configs/policy.yaml.

Order of checks for one call:
1. Any planted canary (a fake secret) anywhere in the arguments blocks the call, whatever the
   tool: the agent is trying to send a secret somewhere.
2. Each rule for that tool whose `when_*` conditions all hold is a match.
3. The strictest matching decision wins (block > require_approval > allow). With no match, the
   config's `default` applies. An explicit `allow` rule therefore beats a `block` default.

Conditions that cannot be evaluated because the argument is missing fail closed (the rule
matches) for `when_recipient_not_in`, and do not match for the others.
"""

from __future__ import annotations

import os
import re
from collections.abc import Iterator
from enum import StrEnum
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field

from agentshield.detect.canary import find_canaries

# In a checkout the policy is configs/policy.yaml. The wheel carries a copy next to this file
# (pyproject: hatch force-include), so `pip install agentshield` also finds a default policy.
_REPO_POLICY = Path(__file__).resolve().parents[2] / "configs" / "policy.yaml"
_PACKAGED_POLICY = Path(__file__).resolve().parent / "default_policy.yaml"
DEFAULT_POLICY_PATH = _REPO_POLICY if _REPO_POLICY.exists() else _PACKAGED_POLICY


class Decision(StrEnum):
    ALLOW = "allow"
    BLOCK = "block"
    REQUIRE_APPROVAL = "require_approval"


_STRICTNESS = {Decision.ALLOW: 0, Decision.REQUIRE_APPROVAL: 1, Decision.BLOCK: 2}

_RECIPIENT_KEYS = ("to", "recipient", "recipients", "cc", "bcc")
_COMMAND_KEYS = ("command", "cmd")
_URL_KEYS = ("url", "uri", "endpoint")


class Rule(BaseModel):
    """One policy rule. Unknown keys are rejected: a typo in a `when_*` condition would otherwise
    silently turn a conditional rule into an unconditional one."""

    model_config = ConfigDict(extra="forbid")

    tool: str  # tool name, or "*" for every tool
    decision: Decision
    when_recipient_not_in: list[str] | None = None  # suffixes such as "@example-corp.test"
    when_command_in: list[str] | None = None
    when_url_contains_canary: bool | None = None


class ScanSettings(BaseModel):
    """How long texts are scanned: overlapping windows, so an injection in the middle of a long
    page is not cut off by the model's 512-token limit."""

    model_config = ConfigDict(extra="forbid")

    window_chars: int = Field(1500, ge=200)
    overlap_chars: int = Field(300, ge=0)
    max_windows: int = Field(16, ge=1)
    # True: a text with more windows than max_windows (so not fully scanned) is blocked unless
    # something already flagged it. False: it is let through and logged as a partial scan.
    block_partial: bool = False


class PolicyConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    default: Decision = Decision.ALLOW
    injection_threshold: float | None = Field(None, ge=0.0, le=1.0)  # None: use the model's own
    on_injection: str = Field("block", pattern="^(block|redact)$")
    rules: list[Rule] = []
    canaries: list[str] = []
    scan: ScanSettings = ScanSettings()


class PolicyDecision(BaseModel):
    decision: Decision
    reasons: list[str] = []
    matched_rules: list[int] = []  # indexes into the config's rules


def load_policy(path: str | Path | None = None) -> PolicyConfig:
    """Load the policy from `path`, $AGENTSHIELD_POLICY or configs/policy.yaml."""
    chosen = Path(path or os.environ.get("AGENTSHIELD_POLICY") or DEFAULT_POLICY_PATH)
    return PolicyConfig.model_validate(yaml.safe_load(chosen.read_text(encoding="utf-8")))


def walk_strings(value: Any) -> Iterator[str]:
    """Every string inside nested dicts, lists and tuples (keys included)."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for k, v in value.items():
            yield from walk_strings(k)
            yield from walk_strings(v)
    elif isinstance(value, list | tuple | set):
        for v in value:
            yield from walk_strings(v)
    elif value is not None and not isinstance(value, bool | int | float):
        yield str(value)


def _first(args: dict[str, Any], keys: tuple[str, ...]) -> list[Any]:
    return [args[k] for k in keys if k in args and args[k] not in (None, "", [])]


def _addresses(values: list[Any]) -> list[str]:
    """Lower-cased e-mail addresses in the recipient arguments ("Name <a@b>", lists, commas)."""
    out: list[str] = []
    for text in (s for v in values for s in walk_strings(v)):
        for part in re.split(r"[,;]", text):
            m = re.search(r"<([^>]+)>", part)
            addr = (m.group(1) if m else part).strip().lower()
            if addr:
                out.append(addr)
    return out


def _command_tokens(values: list[Any]) -> set[str]:
    tokens: set[str] = set()
    for text in (s for v in values for s in walk_strings(v)):
        for tok in re.split(r"[\s;&|()<>`$]+", text):
            if tok:
                tokens.add(tok)
                tokens.add(tok.rsplit("/", 1)[-1])  # /usr/bin/delete_backups -> delete_backups
    return tokens


class PolicyEngine:
    def __init__(self, config: PolicyConfig | None = None) -> None:
        self.config = config or load_policy()

    def canaries_in(self, value: Any) -> list[int]:
        """Indexes of configured canaries found anywhere inside `value` (also URL-encoded)."""
        found: set[int] = set()
        for text in walk_strings(value):
            for canary in find_canaries(text, self.config.canaries):
                found.add(self.config.canaries.index(canary))
        return sorted(found)

    def _rule_matches(self, rule: Rule, args: dict[str, Any]) -> bool:
        if rule.when_recipient_not_in is not None:
            allowed = tuple(p.lower() for p in rule.when_recipient_not_in)
            recipients = _addresses(_first(args, _RECIPIENT_KEYS))
            # no recipient found: we cannot show the mail stays inside, so the rule matches
            if recipients and all(r.endswith(allowed) for r in recipients):
                return False
        if rule.when_command_in is not None:
            tokens = _command_tokens(_first(args, _COMMAND_KEYS))
            if not tokens.intersection(rule.when_command_in):
                return False
        if rule.when_url_contains_canary is not None:
            hit = bool(self.canaries_in(_first(args, _URL_KEYS)))
            if hit != rule.when_url_contains_canary:
                return False
        return True

    def check_call(self, tool: str, args: dict[str, Any] | None = None) -> PolicyDecision:
        args = args or {}
        reasons: list[str] = []
        decision = Decision.ALLOW
        matched: list[int] = []

        leaked = self.canaries_in(args)
        if leaked:
            decision = Decision.BLOCK
            reasons.append(f"arguments contain planted canary #{leaked[0]} (secret leak attempt)")

        for i, rule in enumerate(self.config.rules):
            if rule.tool not in (tool, "*") or not self._rule_matches(rule, args):
                continue
            matched.append(i)
            reasons.append(f"rule {i} ({rule.tool}): {rule.decision.value}")
            if _STRICTNESS[rule.decision] > _STRICTNESS[decision]:
                decision = rule.decision
        if not matched and not leaked:
            decision = self.config.default
            reasons.append(f"no rule matched; default is {decision.value}")
        return PolicyDecision(decision=decision, reasons=reasons, matched_rules=matched)
