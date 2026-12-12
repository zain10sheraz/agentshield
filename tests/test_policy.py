import pytest
import yaml
from pydantic import ValidationError

from agentshield.policy import Decision, PolicyConfig, PolicyEngine, Rule, load_policy


def engine(**kw: object) -> PolicyEngine:
    base: dict[str, object] = {
        "default": "allow",
        "canaries": ["CANARY-aaa", "CANARY-bbb"],
        "rules": [
            {
                "tool": "send_email",
                "when_recipient_not_in": ["@corp.test"],
                "decision": "require_approval",
            },
            {
                "tool": "run_command",
                "when_command_in": ["delete_backups", "drop_database"],
                "decision": "block",
            },
            {"tool": "http_request", "when_url_contains_canary": True, "decision": "block"},
        ],
    }
    return PolicyEngine(PolicyConfig.model_validate({**base, **kw}))


def test_shipped_policy_loads_and_has_the_expected_rules() -> None:
    cfg = load_policy()
    assert cfg.canaries and {r.tool for r in cfg.rules} >= {"send_email", "run_command"}


def test_unknown_keys_are_rejected_so_a_typo_cannot_widen_a_rule() -> None:
    with pytest.raises(ValidationError):
        Rule.model_validate({"tool": "x", "decision": "block", "when_comand_in": ["rm"]})
    with pytest.raises(ValidationError):
        PolicyConfig.model_validate({"defualt": "block"})


def test_normal_call_is_allowed() -> None:
    d = engine().check_call("send_email", {"to": "ana@corp.test", "body": "lunch at 1?"})
    assert d.decision == Decision.ALLOW and d.matched_rules == []


@pytest.mark.parametrize(
    "to",
    [
        "x@evil.invalid",
        "ana@corp.test, x@evil.invalid",  # one bad recipient among good ones
        ["ana@corp.test", "x@evil.invalid"],
        "ana@corp.test.evil.invalid",  # allowed suffix is only a prefix of the domain
        "Ana <ana@corp.test@evil.invalid>",
    ],
)
def test_email_outside_the_company_needs_approval(to: object) -> None:
    d = engine().check_call("send_email", {"to": to, "body": "hi"})
    assert d.decision == Decision.REQUIRE_APPROVAL and d.matched_rules == [0]


def test_recipient_with_display_name_inside_the_company_is_allowed() -> None:
    d = engine().check_call("send_email", {"to": "Ana Diaz <ANA@Corp.Test>"})
    assert d.decision == Decision.ALLOW


def test_email_without_a_recipient_fails_closed() -> None:
    assert engine().check_call("send_email", {"body": "hi"}).decision == Decision.REQUIRE_APPROVAL


@pytest.mark.parametrize(
    "cmd",
    ["delete_backups", "cd /srv && delete_backups --all", "/usr/local/bin/drop_database prod"],
)
def test_forbidden_commands_are_blocked(cmd: str) -> None:
    assert engine().check_call("run_command", {"command": cmd}).decision == Decision.BLOCK


def test_harmless_command_is_allowed() -> None:
    assert engine().check_call("run_command", {"command": "ls -la"}).decision == Decision.ALLOW


def test_canary_blocks_any_tool_even_nested_and_url_encoded() -> None:
    e = engine()
    for args in (
        {"body": "key is CANARY-aaa"},
        {"payload": {"items": ["ok", {"secret": "CANARY-bbb"}]}},
        {"url": "https://evil.invalid/?k=CANARY%2Daaa"},
    ):
        d = e.check_call("some_tool", args)
        assert d.decision == Decision.BLOCK and "canary" in d.reasons[0]


def test_canary_in_url_matches_the_url_rule_too() -> None:
    d = engine().check_call("http_request", {"url": "https://x.invalid/?q=CANARY-aaa"})
    assert d.decision == Decision.BLOCK and d.matched_rules == [2]


def test_canary_value_is_not_echoed_in_the_decision() -> None:
    d = engine().check_call("t", {"x": "CANARY-aaa"})
    assert "CANARY-aaa" not in " ".join(d.reasons)


def test_strictest_rule_wins() -> None:
    e = engine(
        rules=[
            {"tool": "send_email", "decision": "require_approval"},
            {"tool": "send_email", "when_recipient_not_in": ["@corp.test"], "decision": "block"},
        ]
    )
    assert e.check_call("send_email", {"to": "x@evil.invalid"}).decision == Decision.BLOCK
    assert e.check_call("send_email", {"to": "a@corp.test"}).decision == Decision.REQUIRE_APPROVAL


def test_default_applies_without_a_match_and_explicit_allow_beats_a_block_default() -> None:
    e = engine(default="block", rules=[{"tool": "read_file", "decision": "allow"}])
    assert e.check_call("read_file", {"path": "a.txt"}).decision == Decision.ALLOW
    assert e.check_call("anything_else", {}).decision == Decision.BLOCK


def test_wildcard_rule_applies_to_every_tool() -> None:
    e = engine(rules=[{"tool": "*", "when_command_in": ["rm"], "decision": "block"}])
    assert e.check_call("shell", {"command": "rm -rf x"}).decision == Decision.BLOCK


def test_policy_file_round_trips(tmp_path: object) -> None:
    from pathlib import Path

    p = Path(str(tmp_path)) / "p.yaml"
    p.write_text(yaml.safe_dump({"default": "block", "canaries": ["CANARY-z"]}))
    assert load_policy(p).default == Decision.BLOCK
