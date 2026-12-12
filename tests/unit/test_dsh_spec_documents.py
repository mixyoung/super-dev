"""Exercise the native Spec path against actual confirmed synthetic documents."""

import pytest

from fundev.integrations import dsh_plugin_bridge as bridge
from fundev.review_state import load_workflow_state
from fundev.specs import ChangeManager, SpecValidator
from fundev.specs.models import ChangeStatus, TaskStatus
from fundev.workflow_guard import save_bound_docs_confirmation

PRD = """# 任务清单

## 功能需求

### Requirement: TASK-01
系统必须保存新建任务。

#### Scenario: 新建
- GIVEN 清单为空
- WHEN 用户添加任务
- THEN 任务被保存并显示

### Requirement: TASK-02
系统必须保留任务完成状态。
- Depends on: TASK-01

#### Scenario: 完成
- GIVEN 清单存在任务
- WHEN 用户标记完成
- THEN 完成状态被保存
"""


def call(project, op, mode="standard", **fields):
    return bridge.apply_request(
        {"project": str(project), "session": "spec-doc-fixture", "mode": mode, "op": op, **fields}
    )


def prepare(project, mode="standard", prd=PRD):
    (project / "fundev.yaml").write_text(
        "name: fixture\nplatform: cli\nfrontend: none\nbackend: python\n", encoding="utf-8"
    )
    item = call(project, "start", mode)["item"]
    (project / "output").mkdir()
    for kind in ("research", "prd", "architecture", "uiux"):
        (project / "output" / f"{item}-{kind}.md").write_text(
            prd if kind == "prd" else f"# {kind}\n仅在当前项目保存任务，未验证不算通过。\n",
            encoding="utf-8",
        )
    save_bound_docs_confirmation(project, {"status": "confirmed", "actor": "synthetic-operator"})
    return item


def files(project):
    return {
        p.relative_to(project).as_posix(): p.read_bytes() for p in project.rglob("*") if p.is_file()
    }


@pytest.mark.parametrize("mode", ["standard", "jam"])
def test_native_spec_has_business_scenarios_references_and_real_dependencies(tmp_path, mode):
    item = prepare(tmp_path, mode)
    assert call(tmp_path, "spec", mode, item=item)["policy"] == "implement"
    change = ChangeManager(tmp_path).load_change(item)
    assert [r.name for r in change.spec_deltas[0].requirements] == ["TASK-01", "TASK-02"]
    assert change.spec_deltas[0].requirements[1].scenarios[0].when == "用户标记完成"
    implementation = change.get_task_by_id("1.2")
    assert implementation.dependencies == ["1.1"]
    assert implementation.spec_refs == [f"{item}::TASK-02"]
    assert change.get_task_by_id("3.2").dependencies == ["1.2"]
    release = change.get_task_by_id("4.1")
    assert "CHANGELOG" in release.title and release.dependencies == ["3.1", "3.2"]
    assert all(task.status.value == "pending" for task in change.tasks)
    assert SpecValidator(tmp_path).validate_change(item).is_valid
    content = (tmp_path / ".fundev/changes" / item / "specs" / item / "spec.md").read_text(
        encoding="utf-8"
    )
    assert "系统必须保存新建任务" in content and "待填写结构" not in content
    assert load_workflow_state(tmp_path)["flow_variant"] == mode


@pytest.mark.parametrize(
    "prd",
    [
        "# Only a title\n",
        PRD.replace("- THEN 完成状态被保存", ""),
        PRD.replace("Depends on: TASK-01", "Depends on: TASK-99"),
        PRD.replace("系统必须保存新建任务。", "系统必须保存新建任务。\n- Depends on: TASK-02"),
    ],
)
def test_ambiguous_or_invalid_document_does_not_create_an_executable_shell(tmp_path, prd):
    item = prepare(tmp_path, prd=prd)
    before = files(tmp_path)
    with pytest.raises(ValueError):
        call(tmp_path, "spec", item=item)
    assert files(tmp_path) == before
    assert not (tmp_path / ".fundev/changes" / item).exists()


def test_new_approved_version_refreshes_only_untouched_generated_spec(tmp_path):
    item = prepare(tmp_path)
    call(tmp_path, "spec", item=item)
    (tmp_path / "output" / f"{item}-prd.md").write_text(
        PRD.replace("完成状态被保存", "完成状态与完成时间被保存"), encoding="utf-8"
    )
    assert call(tmp_path, "inspect", item=item)["policy"] == "wait"
    save_bound_docs_confirmation(tmp_path, {"status": "confirmed", "actor": "synthetic-operator"})
    waiting = call(tmp_path, "inspect", item=item)
    assert waiting["needs_spec"] and waiting["policy"] == "wait"
    assert call(tmp_path, "spec", item=item)["policy"] == "implement"
    change = ChangeManager(tmp_path).load_change(item)
    assert "完成时间" in change.spec_deltas[0].requirements[1].scenarios[0].then


@pytest.mark.parametrize("mode", ["standard", "jam"])
@pytest.mark.parametrize("kind", ["uiux", "prd"])
@pytest.mark.parametrize("progress", ["task", "change"])
def test_document_refresh_does_not_reset_existing_progress(tmp_path, mode, kind, progress):
    item = prepare(tmp_path, mode)
    call(tmp_path, "spec", mode, item=item)
    manager = ChangeManager(tmp_path)
    change = manager.load_change(item)
    if progress == "task":
        change.get_task_by_id("1.1").status = TaskStatus.COMPLETED
    else:
        change.status = ChangeStatus.IN_PROGRESS
    manager.save_change(change)
    document = tmp_path / "output" / f"{item}-{kind}.md"
    document.write_text(document.read_text(encoding="utf-8") + "\n补充说明。\n", encoding="utf-8")
    save_bound_docs_confirmation(tmp_path, {"status": "confirmed", "actor": "synthetic-operator"})
    before = files(tmp_path)

    with pytest.raises(ValueError, match="已有执行进度"):
        call(tmp_path, "spec", mode, item=item)

    assert files(tmp_path) == before
    saved = manager.load_change(item)
    assert saved.status == change.status
    assert saved.get_task_by_id("1.1").status == change.get_task_by_id("1.1").status
    assert call(tmp_path, "inspect", mode, item=item)["spec_ready"] is False


def test_independent_task_edit_is_preserved_and_cannot_substitute_for_current_spec(tmp_path):
    item = prepare(tmp_path)
    call(tmp_path, "spec", item=item)
    task_file = tmp_path / ".fundev/changes" / item / "tasks.md"
    task_file.write_text(
        task_file.read_text(encoding="utf-8") + "\n- [ ] **9.1: 用户独有任务**\n", encoding="utf-8"
    )
    before = files(tmp_path)
    assert call(tmp_path, "inspect", item=item)["policy"] == "wait"
    with pytest.raises(ValueError):
        call(tmp_path, "spec", item=item)
    assert files(tmp_path) == before


@pytest.mark.parametrize("mode", ["standard", "jam"])
def test_core_task_progress_keeps_current_spec_and_next_dependency_bound(tmp_path, mode):
    item = prepare(tmp_path, mode)
    call(tmp_path, "spec", mode, item=item)
    original = load_workflow_state(tmp_path)[bridge.SPEC_BINDING]
    preserved = {
        name: (tmp_path / ".fundev/changes" / item / name).read_bytes()
        for name in original["files"]
        if name not in {"tasks.md", "change.yaml"}
    }
    manager = ChangeManager(tmp_path)
    change = manager.load_change(item)
    change.get_task_by_id("1.1").status = TaskStatus.COMPLETED
    change.status = ChangeStatus.IN_PROGRESS
    manager.save_change(change)
    reply = call(tmp_path, "instructions", mode, item=item)
    assert reply["spec_ready"] is True and reply["policy"] == "implement"
    assert "下一项未完成任务：1.2" in reply["instructions"]
    saved = manager.load_change(item)
    assert saved.get_task_by_id("1.2").dependencies == ["1.1"]
    binding = load_workflow_state(tmp_path)[bridge.SPEC_BINDING]
    assert binding["docs_digest"] == original["docs_digest"]
    assert all(
        (tmp_path / ".fundev/changes" / item / name).read_bytes() == data
        for name, data in preserved.items()
    )
    assert binding["files"]["tasks.md"] != original["files"]["tasks.md"]


def test_progress_does_not_overwrite_independent_task_body(tmp_path):
    item = prepare(tmp_path)
    call(tmp_path, "spec", item=item)
    manager = ChangeManager(tmp_path)
    loaded = manager.load_change(item)
    loaded.get_task_by_id("1.1").status = TaskStatus.COMPLETED
    task_file = tmp_path / ".fundev/changes" / item / "tasks.md"
    task_file.write_text(
        task_file.read_text(encoding="utf-8") + "\n独立业务说明\n", encoding="utf-8"
    )
    before = files(tmp_path)
    with pytest.raises(ValueError, match="独立编辑"):
        manager.save_change(loaded)
    assert files(tmp_path) == before
    assert call(tmp_path, "inspect", item=item)["spec_ready"] is False


def test_existing_task_executor_progress_save_keeps_native_resume_valid(tmp_path, monkeypatch):
    from fundev.creators.task_executor import SpecTaskExecutor

    item = prepare(tmp_path)
    call(tmp_path, "spec", item=item)
    executor = SpecTaskExecutor(tmp_path, "fixture")
    monkeypatch.setattr(executor, "_execute_task", lambda task, *args: task.id == "1.1")
    summary = executor.execute(item, {"frontend": "none", "backend": "python"})
    assert summary.completed_tasks == 1
    reply = call(tmp_path, "instructions", item=item)
    assert reply["spec_ready"] is True
    assert "下一项未完成任务：1.2" in reply["instructions"]


@pytest.mark.parametrize("kind", ["prd", "research"])
def test_missing_approved_artifact_does_not_reopen_initial_drafting(tmp_path, kind):
    item = prepare(tmp_path)
    call(tmp_path, "spec", item=item)
    (tmp_path / "output" / f"{item}-{kind}.md").unlink()
    before = files(tmp_path)
    assert call(tmp_path, "inspect", item=item)["policy"] == "wait"
    assert files(tmp_path) == before
    if kind == "prd":
        save_bound_docs_confirmation(
            tmp_path, {"status": "revision_requested", "actor": "synthetic-operator"}
        )
        allowed = call(tmp_path, "inspect", item=item)
        assert allowed["policy"] == "draft" and allowed["revision"]["ready"]


def test_confirmation_change_before_bind_keeps_intent_and_allows_same_version_resume(
    tmp_path, monkeypatch
):
    item = prepare(tmp_path)
    original = bridge.bind_dsh_work_item

    def changed_before_bind(project, change_id, *, session_id):
        save_bound_docs_confirmation(
            project, {"status": "pending_review", "actor": "synthetic-operator"}
        )
        return original(project, change_id, session_id=session_id)

    with monkeypatch.context() as scoped:
        scoped.setattr(bridge, "bind_dsh_work_item", changed_before_bind)
        with pytest.raises(bridge.WorkflowGateError):
            call(tmp_path, "spec", item=item)
    assert load_workflow_state(tmp_path)["active_change_id"] == ""
    proposal = (tmp_path / ".fundev/changes" / item / "proposal.md").read_bytes()
    save_bound_docs_confirmation(tmp_path, {"status": "confirmed", "actor": "synthetic-operator"})
    assert call(tmp_path, "spec", item=item)["policy"] == "implement"
    assert (tmp_path / ".fundev/changes" / item / "proposal.md").read_bytes() == proposal
