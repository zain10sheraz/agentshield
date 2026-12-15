"""scripts/get_model.py: builds the right URLs for the pinned revision (no network)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("get_model", ROOT / "scripts" / "get_model.py")
assert spec and spec.loader
get_model = importlib.util.module_from_spec(spec)
spec.loader.exec_module(get_model)


def test_urls_use_the_pinned_commit_not_a_branch() -> None:
    repo, revision = get_model.pinned()
    assert repo == "ekfevkvk/agentshield-guard"
    assert len(revision) == 40 and set(revision) <= set("0123456789abcdef")
    url = get_model.url_for(repo, revision, "model.int8.onnx")
    assert url == f"https://huggingface.co/{repo}/resolve/{revision}/model.int8.onnx"
    assert "main" not in url


def test_files_match_what_the_runtime_and_gate_need() -> None:
    from agentshield.detect.onnx_model import MODEL_FILES

    assert "guard.json" in get_model.FILES and "tokenizer.json" in get_model.FILES
    assert any(f in get_model.FILES for f in MODEL_FILES)


def test_a_folder_is_current_only_for_the_revision_it_was_downloaded_at(tmp_path: Path) -> None:
    """File sizes alone are not enough: guard v2 and v3 have the same byte size."""
    assert not get_model.is_current(tmp_path, "abc")  # no marker: an old download, refetch
    (tmp_path / get_model.MARKER).write_text("abc\n", encoding="utf-8")
    assert get_model.is_current(tmp_path, "abc")
    assert not get_model.is_current(tmp_path, "def")  # the pin moved: refetch
