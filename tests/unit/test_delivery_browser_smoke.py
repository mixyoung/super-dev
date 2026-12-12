"""Real Chromium checks for the isolated release fixture, not model acceptance."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import pytest

from fundev.evidence_contract import EvidenceStatus
from fundev.reviewers.ui_review_evidence import RUNTIME, UIReviewEvidence
from fundev.workflow_guard import (
    WorkflowGateError,
    save_bound_docs_confirmation,
    save_bound_preview_confirmation,
)
from scripts import delivery_smoke_browser as browser_smoke
from scripts.check_delivery_ready import _run_smoke
from tests.support.ui_evidence_inputs import create_ui_project


def _fixture(project: Path, monkeypatch: pytest.MonkeyPatch, *, states=None) -> UIReviewEvidence:
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(project.parent))
    evidence = create_ui_project(project)
    (project / ".release-smoke-fixture").write_text(browser_smoke.FIXTURE_MARKER, encoding="utf-8")
    contract = json.loads(evidence.contract.read_text(encoding="utf-8"))
    contract["screen_recipes"][0]["required_states"] = states or sorted(browser_smoke.STATES)
    evidence.contract.write_text(json.dumps(contract), encoding="utf-8")
    browser_smoke.describe_fixture(project, evidence.prefix)
    save_bound_docs_confirmation(project, {"status": "confirmed", "actor": "pytest-fixture"})
    (project / "output/frontend").mkdir()
    browser_smoke.install_fixture(project, evidence.prefix)
    return UIReviewEvidence(project, evidence.prefix)


def test_real_browser_covers_the_complete_matrix_and_keeps_source_binding(tmp_path, monkeypatch):
    evidence = _fixture(tmp_path, monkeypatch)
    expected = evidence._matrix()
    result = browser_smoke.verify_in_browser(tmp_path, evidence.prefix)
    assert result["status"] == "PASS"
    assert result["pages"] == len(expected)
    record = json.loads((tmp_path / result["record"]).read_text(encoding="utf-8"))
    assert record["producer"]["id"].startswith("playwright-chromium-")
    actual = {(p["screen"], p["viewport"]["device"], p["state"]) for p in record["pages"]}
    assert actual == expected
    for page in record["pages"]:
        screenshot = (tmp_path / page["file"]["path"]).read_bytes()
        assert len(screenshot) > 1000
        assert hashlib.sha256(screenshot).hexdigest() == page["file"]["sha256"]
        assert len(page["loaded_files"]) == 4
    assert UIReviewEvidence(tmp_path, evidence.prefix).result(RUNTIME).status == EvidenceStatus.PASS
    with (tmp_path / "output/frontend/app.js").open("a", encoding="utf-8") as stream:
        stream.write("\n// later edit invalidates the earlier real run\n")
    assert UIReviewEvidence(tmp_path, evidence.prefix).result(RUNTIME).status != EvidenceStatus.PASS


def test_real_javascript_failure_never_publishes_a_pass(tmp_path, monkeypatch):
    evidence = _fixture(tmp_path, monkeypatch, states=["normal"])
    with (tmp_path / "output/frontend/app.js").open("a", encoding="utf-8") as stream:
        stream.write("\nthrow new Error('intentional smoke runtime failure');\n")
    with pytest.raises(RuntimeError, match="intentional smoke runtime failure"):
        browser_smoke.verify_in_browser(tmp_path, evidence.prefix)
    assert not evidence.path(RUNTIME).exists()
    with pytest.raises(WorkflowGateError):
        save_bound_preview_confirmation(
            tmp_path, {"status": "confirmed", "actor": "pytest-fixture"}
        )


def test_unavailable_browser_keeps_preview_blocked(tmp_path, monkeypatch):
    from playwright import sync_api

    evidence = _fixture(tmp_path, monkeypatch, states=["normal"])

    def unavailable():
        raise RuntimeError("test browser unavailable")

    monkeypatch.setattr(sync_api, "sync_playwright", unavailable)
    with pytest.raises(RuntimeError, match="test browser unavailable"):
        browser_smoke.verify_in_browser(tmp_path, evidence.prefix)
    assert not evidence.path(RUNTIME).exists()
    with pytest.raises(WorkflowGateError):
        save_bound_preview_confirmation(
            tmp_path, {"status": "confirmed", "actor": "pytest-fixture"}
        )


def test_fixture_install_rejects_unmarked_projects(tmp_path):
    sentinel = tmp_path / "keep.txt"
    sentinel.write_text("unchanged", encoding="utf-8")
    before = sorted(tmp_path.iterdir())
    with pytest.raises(RuntimeError, match="拒绝修改"):
        browser_smoke.install_fixture(tmp_path, "real-project")
    assert sentinel.read_text(encoding="utf-8") == "unchanged"
    assert sorted(tmp_path.iterdir()) == before


def test_delivery_smoke_runs_real_browser_without_changing_caller_state(tmp_path, monkeypatch):
    from fundev.user_directories import UserDirectoryContext

    real_browser = browser_smoke.verify_in_browser

    def verify_then_write_user_cache(project, prefix):
        home = UserDirectoryContext.current().home.resolve()
        assert not home.is_relative_to(project.resolve()), "runtime home must not be project source"
        result = real_browser(project, prefix)
        cache = home / ".cache" / "after-browser-runtime-cache"
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text("runtime data, not source", encoding="utf-8")
        assert UIReviewEvidence(project, prefix).result(RUNTIME).status == EvidenceStatus.PASS
        return result

    monkeypatch.setattr(browser_smoke, "verify_in_browser", verify_then_write_user_cache)
    state = tmp_path / ".fundev/workflow-state.json"
    state.parent.mkdir()
    original = b'{"sentinel":"real caller state must remain unchanged"}'
    state.write_bytes(original)
    environment, cwd = dict(os.environ), Path.cwd()
    manifest = _run_smoke(tmp_path)
    assert state.read_bytes() == original
    assert dict(os.environ) == environment and Path.cwd() == cwd
    delivery = json.loads(manifest.read_text(encoding="utf-8"))
    assert delivery["status"] == "ready"
    assert delivery["version"] == "0.1.0"
    assert {"VERSION", "CHANGELOG.md", "docs/releases/0.1.0.md"} <= set(delivery["included_files"])
    result = json.loads((manifest.parent / "smoke-result.json").read_text(encoding="utf-8"))
    assert result["status"] == "PASS"
    assert result["browser_runs"]
    for name in ("document-confirmation.json", "preview-confirmation.json"):
        confirmation = manifest.parent / "fixture/.fundev/review-state" / name
        assert (
            json.loads(confirmation.read_text(encoding="utf-8"))["actor"] == "release-smoke-fixture"
        )
    for run in result["browser_runs"]:
        record = json.loads(
            (manifest.parent / "fixture" / run["record"]).read_text(encoding="utf-8")
        )
        assert record["producer"]["kind"] == "browser"
        assert run["pages"] == len(record["pages"]) > 0
