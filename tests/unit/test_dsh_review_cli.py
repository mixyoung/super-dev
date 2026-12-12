"""The public review CLI must produce the binding consumed by the native DSH bridge."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from fundev.cli import FundevCLI
from fundev.integrations.dsh_plugin_bridge import apply_request
from fundev.review_state import (
    load_docs_confirmation,
    load_workflow_state,
    save_workflow_state,
)
from fundev.workflow_guard import load_stage_ledger


@pytest.mark.parametrize("mode", ["standard", "jam"])
@pytest.mark.parametrize("frontend", ["none", "react"])
def test_cli_docs_revision_is_bound_without_approving_or_implementing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys, mode: str, frontend: str
):
    project = tmp_path / "project"
    project.mkdir()
    platform = "cli" if frontend == "none" else "web"
    (project / "fundev.yaml").write_text(
        f"name: cli-revision\nplatform: {platform}\nfrontend: {frontend}\nbackend: none\n",
        encoding="utf-8",
    )
    request = {"project": str(project), "session": "native-cli-review", "mode": mode}
    started = apply_request({**request, "op": "start"})
    item = started["item"]
    output = project / "output"
    output.mkdir()
    for suffix in ("research", "prd", "architecture", "uiux"):
        (output / f"{item}-{suffix}.md").write_text(
            f"# Synthetic {suffix}\nTest the existing operator revision entry only.\n",
            encoding="utf-8",
        )
    original_docs = {p.name: p.read_bytes() for p in output.iterdir()}
    original_owner = load_workflow_state(project)["dsh_binding"]
    waiting = apply_request({**request, "op": "inspect", "item": item})
    assert waiting["stage"] == "docs_confirm" and waiting["policy"] == "wait"
    assert waiting["revision"] is None
    monkeypatch.chdir(project)
    cli = FundevCLI()
    capsys.readouterr()

    assert (
        cli.run(
            [
                "review",
                "docs",
                "--status",
                "revision_requested",
                "--actor",
                "synthetic-operator-review",
                "--comment",
                "补充损坏数据备份失败的处理，不代表用户批准。",
                "--json",
            ]
        )
        == 0
    )
    payload = json.loads(capsys.readouterr().out)
    assert payload["status"] == "revision_requested"
    assert payload["actor"] == "synthetic-operator-review"
    assert payload["work_item_id"] == item
    saved = load_docs_confirmation(project)
    assert saved["artifact_binding"]["digest"] == waiting["docs_digest"]
    ledger = load_stage_ledger(project)["docs_confirm"]
    assert ledger["status"] == "revision_requested"
    assert ledger["artifact_binding"] == saved["artifact_binding"]
    assert ledger["actor"] == "synthetic-operator-review"

    revised = apply_request({**request, "op": "inspect", "item": item})
    assert revised["stage"] == "docs_confirm"
    assert revised["policy"] == "draft"
    assert revised["revision"]["ready"] is True
    assert revised["revision"]["docs_confirmed"] is False
    assert revised["spec_ready"] is False
    allowed = {f"output/{item}-{suffix}.md" for suffix in ("prd", "architecture", "uiux")}
    if frontend == "react":
        allowed.add(f"output/{item}-ui-contract.json")
    assert set(revised["artifacts"]) == allowed
    assert not (project / ".fundev/changes").exists()
    assert load_workflow_state(project)["dsh_binding"] == original_owner
    assert {p.name: p.read_bytes() for p in output.iterdir()} == original_docs

    # Independent later edits invalidate the saved request rather than expanding its scope.
    with (output / f"{item}-prd.md").open("a", encoding="utf-8") as stream:
        stream.write("\nIndependent later requirement.\n")
    stale = apply_request({**request, "op": "inspect", "item": item})
    assert stale["revision"]["ready"] is False
    assert stale["policy"] == "wait"
    assert stale["spec_ready"] is False
    assert load_docs_confirmation(project)["status"] == "revision_requested"


@pytest.mark.parametrize("target", ["same", "different-mode", "different-item"])
def test_session_brief_never_transfers_native_execution_bindings(tmp_path: Path, target: str):
    (tmp_path / "fundev.yaml").write_text(
        "name: native-state\nplatform: cli\nfrontend: none\nbackend: python\n",
        encoding="utf-8",
    )
    started = apply_request(
        {
            "project": str(tmp_path),
            "session": "native-presentation-fixture",
            "mode": "standard",
            "op": "start",
        }
    )
    current = load_workflow_state(tmp_path)
    # Opaque synthetic markers test preservation only, not valid Spec execution or approval.
    fields = {
        "dsh_binding": current["dsh_binding"],
        "dsh_spec_intent": {"synthetic_marker": "unfinished-spec-write"},
        "dsh_spec_binding": {"synthetic_marker": "existing-spec-binding"},
    }
    save_workflow_state(tmp_path, {**current, **fields}, expected_revision=current["revision"])
    current = load_workflow_state(tmp_path)
    payload = {
        "work_item_id": started["item"],
        "flow_variant": "jam" if target == "different-mode" else "standard",
        "binding_status": "pre_spec",
        "active_change_id": "",
        "artifact_prefix": started["item"],
        "status": "research",
    }
    cli = FundevCLI()
    if target == "different-item":
        payload["work_item_id"] = "dsh-" + "2" * 20
        with pytest.raises(ValueError, match="artifact_prefix"):
            cli._write_workflow_state(project_dir=tmp_path, payload=payload)
        assert load_workflow_state(tmp_path) == current
        return
    cli._write_workflow_state(project_dir=tmp_path, payload=payload)
    after = load_workflow_state(tmp_path)
    if target == "same":
        assert {key: after[key] for key in fields} == fields
    else:
        assert all(key not in after for key in fields)
    assert after["revision"] == current["revision"] + 1
