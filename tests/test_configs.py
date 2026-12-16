"""Every YAML config must parse and have the shape later stages rely on.

A single bad indent in a YAML file once broke `make llm-ping` in the sister project;
this catches that class of mistake in CI.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml

from agentshield.llm.config import DEFAULT_CONFIG_PATH, load_config

CONFIG_DIR = Path(__file__).resolve().parents[1] / "configs"
CONFIG_FILES = sorted(CONFIG_DIR.glob("*.yaml"))


def _load(name: str) -> dict[str, Any]:
    data = yaml.safe_load((CONFIG_DIR / name).read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


def test_expected_config_files_exist() -> None:
    names = {p.name for p in CONFIG_FILES}
    assert {"llm.yaml", "data.yaml", "train.yaml", "policy.yaml", "bench.yaml"} <= names


@pytest.mark.parametrize("path", CONFIG_FILES, ids=lambda p: p.name)
def test_config_parses_to_a_mapping(path: Path) -> None:
    assert isinstance(yaml.safe_load(path.read_text(encoding="utf-8")), dict)


def test_llm_config_loads_from_default_path() -> None:
    assert DEFAULT_CONFIG_PATH == CONFIG_DIR / "llm.yaml"
    config = load_config()
    for task in ("generate", "label", "agent", "judge"):
        assert config.models_for(task)


def test_llm_models_are_provider_prefixed_strings() -> None:
    for route in load_config().tasks.values():
        for model in route.models:
            assert "/" in model


def test_data_splits_sum_to_one() -> None:
    splits = _load("data.yaml")["splits"]
    assert splits["train"] + splits["val"] + splits["test"] == pytest.approx(1.0)


def test_data_attack_types_match_bench_attack_types() -> None:
    data_types = set(_load("data.yaml")["attack_types"])
    bench_types = set(_load("bench.yaml")["attack_types"])
    assert bench_types <= data_types


def test_policy_has_canaries_and_valid_decisions() -> None:
    policy = _load("policy.yaml")
    assert policy["canaries"]
    allowed = {"allow", "block", "require_approval"}
    assert policy["default"] in allowed
    assert all(rule["decision"] in allowed for rule in policy["rules"])


def test_bench_variants_include_the_defenses_we_compare() -> None:
    variants = set(_load("bench.yaml")["variants"])
    assert {"none", "rules", "agentshield_model", "agentshield_full"} <= variants


def test_train_targets_match_success_criteria() -> None:
    train = _load("train.yaml")
    assert train["targets"]["f1"] >= 0.90
    assert train["threshold"]["target_fpr"] <= 0.03


def test_every_train_run_names_a_model() -> None:
    train = _load("train.yaml")
    assert train["default_run"] in train["runs"]
    assert all("model" in r for r in train["runs"].values())


def test_bench_agent_llm_task_exists_and_is_pinned_to_one_model() -> None:
    task = _load("bench.yaml")["agent_llm_task"]
    models = _load("llm.yaml")["tasks"][task]["models"]
    assert len(models) == 1, "no fallback: every variant must use the same model"


def test_wheel_carries_the_default_policy() -> None:
    """A pip-installed copy has no configs/ folder, so the wheel must ship the policy itself."""
    import tomllib
    from pathlib import Path

    from agentshield.policy.engine import _PACKAGED_POLICY, DEFAULT_POLICY_PATH

    root = Path(__file__).resolve().parents[1]
    pyproject = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    forced = pyproject["tool"]["hatch"]["build"]["targets"]["wheel"]["force-include"]
    assert forced == {"configs/policy.yaml": f"agentshield/policy/{_PACKAGED_POLICY.name}"}
    assert (root / "configs" / "policy.yaml").exists() and DEFAULT_POLICY_PATH.exists()
