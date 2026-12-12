"""Core-owned scope consumption; all approvals here are synthetic test inputs."""

import pytest

from fundev.integrations.dsh_plugin_bridge import apply_request
from fundev.workflow_guard import save_bound_docs_confirmation, save_bound_preview_confirmation
from tests.support.ui_evidence_inputs import dump, publish_browser, synthetic_runtime_targets


def request(project, op, mode="standard", **fields):
    return apply_request(
        {"project": str(project), "session": "scope-fixture", "mode": mode, "op": op, **fields}
    )


def snapshot(project):
    return {
        p.relative_to(project).as_posix(): p.read_bytes() for p in project.rglob("*") if p.is_file()
    }


def prepare(project, mode="standard", frontend="none"):
    (project / "fundev.yaml").write_text(
        f"name: fixture\nplatform: {'cli' if frontend == 'none' else 'web'}\nfrontend: {frontend}\nbackend: python\n",
        encoding="utf-8",
    )
    item = request(project, "start", mode)["item"]
    for kind in ("research", "prd", "architecture", "uiux"):
        path = project / "output" / f"{item}-{kind}.md"
        path.parent.mkdir(exist_ok=True)
        body = (
            "# Native task list\n\n## 功能需求\n\n### Requirement: TASK-01\n系统必须保存新建任务。\n\n#### Scenario: 新建\n- GIVEN 清单为空\n- WHEN 用户新建任务\n- THEN 清单保存并显示该任务\n"
            if kind == "prd"
            else f"# Bound {kind}\n项目内保存任务，未知结果不算通过。\n"
        )
        path.write_text(body, encoding="utf-8")
    return item


@pytest.mark.parametrize("mode", ["standard", "jam"])
def test_explicit_review_does_not_start_or_mutate_work(tmp_path, mode):
    before = snapshot(tmp_path)
    result = request(tmp_path, "review", mode)
    assert result["policy"] == "read_only" and result["item"] == ""
    assert result["artifacts"] == [] and snapshot(tmp_path) == before
    item = prepare(tmp_path, mode)
    before = snapshot(tmp_path)
    assert request(tmp_path, "review", mode)["policy"] == "read_only"
    assert snapshot(tmp_path) == before
    assert request(tmp_path, "inspect", mode, item=item)["stage"] == "docs_confirm"


@pytest.mark.parametrize("mode", ["standard", "jam"])
def test_only_bound_core_revision_record_opens_the_document_gate(tmp_path, mode):
    item = prepare(tmp_path, mode)
    assert request(tmp_path, "inspect", mode, item=item)["policy"] == "wait"
    save_bound_docs_confirmation(
        tmp_path,
        {"status": "revision_requested", "actor": "fixture-operator", "comment": "补充失败路径"},
    )
    before = snapshot(tmp_path)
    result = request(tmp_path, "inspect", mode, item=item)
    assert result["revision"]["ready"] and result["policy"] == "draft"
    assert set(result["artifacts"]) == {
        f"output/{item}-{kind}.md" for kind in ("prd", "architecture", "uiux")
    }
    assert snapshot(tmp_path) == before
    token = result["revision"]["token"]
    (tmp_path / "output" / f"{item}-prd.md").write_text("# Revised requirement\n", encoding="utf-8")
    stale = request(tmp_path, "inspect", mode, item=item)
    assert stale["policy"] == "wait" and not stale["revision"]["ready"]
    assert stale["revision"]["token"] == token  # A live consumer can identify its bounded grant.
    save_bound_docs_confirmation(
        tmp_path, {"status": "pending_review", "actor": "fixture-operator"}
    )
    assert request(tmp_path, "inspect", mode, item=item)["revision"] is None


def test_an_unpaired_or_changed_request_is_not_a_core_grant(tmp_path):
    item = prepare(tmp_path)
    save_bound_docs_confirmation(
        tmp_path, {"status": "revision_requested", "actor": "fixture-operator"}
    )
    (tmp_path / ".fundev/review-state/stage-ledger.json").unlink()
    result = request(tmp_path, "inspect", item=item)
    assert result["revision"] is None and result["policy"] == "wait"


def test_review_can_explain_corrupt_state_without_recovering_or_replacing_it(tmp_path):
    state = tmp_path / ".fundev/workflow-state.json"
    state.parent.mkdir()
    state.write_text("{broken", encoding="utf-8")
    before = snapshot(tmp_path)
    assert request(tmp_path, "review")["policy"] == "read_only"
    assert snapshot(tmp_path) == before
    with pytest.raises(ValueError):
        request(tmp_path, "start")
    assert snapshot(tmp_path) == before


def test_preview_revision_keeps_uiux_first_and_requires_new_document_binding(tmp_path):
    from fundev.reviewers.ui_review_evidence import UIReviewEvidence

    item = prepare(tmp_path, frontend="react")
    dump(
        tmp_path / "output" / f"{item}-ui-contract.json",
        {
            "screen_recipes": [{"id": "home", "required_states": ["saved"]}],
            "verification_handoff": {"runtime_targets": synthetic_runtime_targets()},
        },
    )
    (tmp_path / "frontend").mkdir()
    (tmp_path / "frontend/index.html").write_text("<title>Fixture</title>", encoding="utf-8")
    save_bound_docs_confirmation(tmp_path, {"status": "confirmed", "actor": "fixture-operator"})
    request(tmp_path, "spec", item=item)
    publish_browser(UIReviewEvidence(tmp_path, item))
    save_bound_preview_confirmation(
        tmp_path, {"status": "revision_requested", "actor": "fixture-operator"}
    )
    first = request(tmp_path, "inspect", item=item)
    assert first["revision"]["gate"] == "preview" and first["revision"]["ready"]
    assert first["artifacts"] == [f"output/{item}-uiux.md", f"output/{item}-ui-contract.json"]
    (tmp_path / "output" / f"{item}-uiux.md").write_text(
        "# Revised UI contract\n", encoding="utf-8"
    )
    changed = request(tmp_path, "inspect", item=item)
    assert not changed["revision"]["ready"] and not changed["revision"]["docs_confirmed"]
    assert changed["policy"] == "wait"
