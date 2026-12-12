"""Normal Core saves, deterministic I/O interruptions and stale readers in owned fixtures."""

import pytest

from fundev.integrations import dsh_plugin_bridge as bridge
from fundev.review_state import load_workflow_state, save_workflow_state
from fundev.specs import ChangeManager, SpecManager
from fundev.specs import manager as manager_module
from fundev.specs.models import (
    Change,
    ChangeStatus,
    DeltaType,
    Requirement,
    Spec,
    SpecDelta,
    TaskStatus,
)
from fundev.state_store import StateConflictError
from fundev.workflow_guard import save_bound_docs_confirmation
from tests.unit.test_dsh_spec_documents import call, files, prepare


@pytest.fixture
def current(tmp_path):
    item = prepare(tmp_path)
    call(tmp_path, "spec", item=item)
    manager = ChangeManager(tmp_path)
    return tmp_path, item, manager


def pending(manager, item):
    change = manager.load_change(item)
    change.get_task_by_id("1.1").status = TaskStatus.COMPLETED
    change.status = ChangeStatus.IN_PROGRESS
    return change


def test_two_loaded_core_writers_reject_old_progress_before_any_write(current):
    project, item, manager = current
    first, second = pending(manager, item), pending(manager, item)
    manager.save_change(first)
    second.get_task_by_id("1.2").status = TaskStatus.IN_PROGRESS
    before = files(project)
    with pytest.raises(ValueError, match="加载快照"):
        manager.save_change(second)
    assert files(project) == before
    assert manager.load_change(item).get_task_by_id("1.1").status == TaskStatus.COMPLETED
    reply = call(project, "instructions", item=item)
    assert reply["spec_ready"] and "下一项未完成任务：1.2" in reply["instructions"]


def test_no_change_save_preserves_every_byte_and_revision(current):
    project, item, manager = current
    change = manager.load_change(item)
    before = files(project)
    manager.save_change(change)
    assert files(project) == before


def test_task_only_update_and_reopened_core_save_preserve_raw_definitions(current):
    project, item, manager = current
    original = manager._change_snapshot(item)
    change = manager.load_change(item)
    change.get_task_by_id("1.1").status = TaskStatus.COMPLETED
    manager.save_change(change)
    reopened = manager.load_change(item)
    assert reopened.status == ChangeStatus.PROPOSED
    reopened.get_task_by_id("1.2").status = TaskStatus.IN_PROGRESS
    manager.save_change(reopened)
    saved = manager._change_snapshot(item)
    assert saved["tasks.md"] == original["tasks.md"].replace(b"[ ] **1.1:", b"[x] **1.1:").replace(
        b"[ ] **1.2:", b"[~] **1.2:"
    )
    assert all(
        saved[name] == data
        for name, data in original.items()
        if name not in {"tasks.md", "change.yaml"}
    )
    assert call(project, "inspect", item=item)["spec_ready"]


def test_explicit_definition_save_keeps_old_consumer_without_rebinding(current):
    project, item, manager = current
    binding = load_workflow_state(project)[bridge.SPEC_BINDING]
    change = manager.load_change(item)
    change.get_task_by_id("1.1").description += " Core explicit definition edit"
    manager.save_change(change)
    assert (
        "Core explicit definition edit"
        in manager.load_change(item).get_task_by_id("1.1").description
    )
    assert load_workflow_state(project)[bridge.SPEC_BINDING] == binding
    assert not call(project, "inspect", item=item)["spec_ready"]


def test_edit_between_preflight_and_intent_cannot_gain_a_new_fingerprint(current, monkeypatch):
    project, item, manager = current
    change = pending(manager, item)
    load = manager.load_change

    def edited_during_reload(change_id):
        loaded = load(change_id)
        path = manager.get_change_path(item) / "checklist.md"
        path.write_bytes(path.read_bytes() + b"\nLater checklist\n")
        return loaded

    monkeypatch.setattr(manager, "load_change", edited_during_reload)
    with pytest.raises(ValueError, match="意图写入前"):
        manager.save_change(change)
    assert bridge.SPEC_INTENT not in load_workflow_state(project)
    assert not call(project, "inspect", item=item)["spec_ready"]


def test_failed_initial_state_cas_does_not_write_progress_files(current, monkeypatch):
    project, item, manager = current
    original = manager._change_snapshot(item)

    def conflict(*args, **kwargs):
        raise StateConflictError("fixture initial CAS")

    monkeypatch.setattr(bridge, "save_workflow_state", conflict)
    with pytest.raises(StateConflictError):
        manager.save_change(pending(manager, item))
    assert manager._change_snapshot(item) == original
    assert bridge.SPEC_INTENT not in load_workflow_state(project)


@pytest.mark.parametrize("failure", ["unreadable", "empty", "missing_current"])
def test_unreadable_workflow_does_not_fall_back_to_an_unbound_save(current, failure):
    project, item, manager = current
    change = pending(manager, item)
    state = project / ".fundev/workflow-state.json"
    if failure == "unreadable":
        state.write_bytes(b"{incomplete fixture state")
    elif failure == "empty":
        state.write_bytes(b"")
    else:
        state.unlink()
    before = files(project)
    with pytest.raises(ValueError, match="不可读取"):
        manager.save_change(change)
    assert files(project) == before


@pytest.mark.parametrize("failed_file", ["tasks.md", "change.yaml"])
def test_single_atomic_failure_or_between_files_resumes_the_one_update(
    current, monkeypatch, failed_file
):
    project, item, manager = current
    original = manager._change_snapshot(item)
    old_binding = load_workflow_state(project)[bridge.SPEC_BINDING]
    write = bridge.atomic_write

    def interrupted(path, data, **kwargs):
        if path.name == failed_file:
            raise OSError("fixture write interrupted")
        return write(path, data, **kwargs)

    with monkeypatch.context() as scoped:
        scoped.setattr(bridge, "atomic_write", interrupted)
        with pytest.raises(OSError, match="fixture write interrupted"):
            manager.save_change(pending(manager, item))
    state = load_workflow_state(project)
    assert state[bridge.SPEC_INTENT]["kind"] == "task-progress"
    assert state[bridge.SPEC_BINDING] == old_binding
    for name, data in original.items():
        if name not in {"tasks.md", "change.yaml"}:
            assert manager._change_snapshot(item)[name] == data
    waiting = call(project, "inspect", item=item)
    assert waiting["policy"] == "wait" and not waiting["spec_ready"] and waiting["needs_spec"]
    assert call(project, "spec", item=item)["spec_ready"]
    assert bridge.SPEC_INTENT not in load_workflow_state(project)
    saved = manager.load_change(item)
    assert saved.status == ChangeStatus.IN_PROGRESS
    assert saved.get_task_by_id("1.1").status == TaskStatus.COMPLETED
    assert manager._change_snapshot(item)["tasks.md"] == original["tasks.md"].replace(
        b"[ ] **1.1:", b"[x] **1.1:"
    )
    assert saved.get_task_by_id("1.2").dependencies == ["1.1"]


def test_post_files_state_cas_conflict_remains_recoverable_without_losing_new_state(
    current, monkeypatch
):
    project, item, manager = current
    save = bridge.save_workflow_state

    def conflict(path, state, **kwargs):
        if bridge.SPEC_INTENT not in state:
            live = load_workflow_state(path)
            save_workflow_state(
                path,
                {**live, "fixture_concurrent_note": "keep"},
                expected_revision=live["revision"],
            )
        return save(path, state, **kwargs)

    with monkeypatch.context() as scoped:
        scoped.setattr(bridge, "save_workflow_state", conflict)
        with pytest.raises(StateConflictError):
            manager.save_change(pending(manager, item))
    assert not call(project, "inspect", item=item)["spec_ready"]
    assert call(project, "spec", item=item)["spec_ready"]
    assert load_workflow_state(project)["fixture_concurrent_note"] == "keep"


@pytest.mark.parametrize("edited_file", ["plan.md", "tasks.md"])
def test_progress_never_rebinds_or_restores_later_content(current, monkeypatch, edited_file):
    project, item, manager = current
    binding = load_workflow_state(project)[bridge.SPEC_BINDING]
    write = bridge.atomic_write
    edited = manager.get_change_path(item) / edited_file

    def later_content(path, data, **kwargs):
        write(path, data, **kwargs)
        if path.name == "tasks.md":
            edited.write_bytes(edited.read_bytes() + b"\nLater independent content\n")

    with monkeypatch.context() as scoped:
        scoped.setattr(bridge, "atomic_write", later_content)
        with pytest.raises(ValueError, match="文件变化"):
            manager.save_change(pending(manager, item))
    before = files(project)
    with pytest.raises(ValueError, match="后来内容"):
        call(project, "spec", item=item)
    assert files(project) == before
    assert load_workflow_state(project)[bridge.SPEC_BINDING] == binding
    assert not call(project, "inspect", item=item)["spec_ready"]


def test_expired_document_permission_cannot_resume_progress(current, monkeypatch):
    project, item, manager = current

    def fail(*args, **kwargs):
        raise OSError("fixture stop")

    with monkeypatch.context() as scoped:
        scoped.setattr(bridge, "atomic_write", fail)
        with pytest.raises(OSError):
            manager.save_change(pending(manager, item))
    save_bound_docs_confirmation(
        project, {"status": "revision_requested", "actor": "synthetic-operator"}
    )
    before = files(project)
    with pytest.raises((ValueError, RuntimeError)):
        call(project, "spec", item=item)
    assert files(project) == before
    assert not call(project, "inspect", item=item)["spec_ready"]


def test_read_snapshot_detects_change_during_parse(current, monkeypatch):
    _, item, manager = current
    parse = manager._parse_tasks

    def changed(text):
        path = manager.get_change_path(item) / "plan.md"
        path.write_bytes(path.read_bytes() + b"\nlater\n")
        return parse(text)

    monkeypatch.setattr(manager, "_parse_tasks", changed)
    with pytest.raises(ValueError, match="读取期间"):
        manager.load_change(item)


@pytest.fixture
def ordinary(tmp_path):
    manager, specs = ChangeManager(tmp_path), SpecManager(tmp_path)
    specs.save_spec(
        Spec(name="tasks", requirements=[Requirement(name="Existing", description="keep")])
    )
    change = Change(id="normal-archive", title="Normal archive")
    change.spec_deltas = [
        SpecDelta(
            spec_name="tasks",
            delta_type=DeltaType.ADDED,
            requirements=[Requirement(name="Added", description="save tasks")],
        )
    ]
    manager.save_change(change)
    return tmp_path, change.id, manager, specs


@pytest.mark.parametrize("failure", ["first", "metadata", "move", "after_move"])
def test_caught_archive_failures_restore_originals_and_retry_once(ordinary, monkeypatch, failure):
    project, item, manager, specs = ordinary
    original_change = manager._change_snapshot(item)
    original_spec = specs.get_spec_path("tasks").read_bytes()
    write, rename = manager_module.atomic_write, manager_module.os.rename

    def interrupted(path, data, **kwargs):
        if (failure == "first" and path.name == "spec.md") or (
            failure == "metadata" and path.name == "change.yaml"
        ):
            raise OSError("fixture archive write")
        return write(path, data, **kwargs)

    moves = 0

    def failed_move(source, target):
        nonlocal moves
        if source == manager.get_change_path(item):
            moves += 1
        if source == manager.get_change_path(item) and moves == 1:
            if failure == "after_move":
                rename(source, target)
            if failure in {"move", "after_move"}:
                raise OSError("fixture archive move")
        return rename(source, target)

    with monkeypatch.context() as scoped:
        scoped.setattr(manager_module, "atomic_write", interrupted)
        scoped.setattr(manager_module.os, "rename", failed_move)
        with pytest.raises(OSError, match="fixture archive"):
            manager.archive_change(item, specs)
    assert manager._change_snapshot(item) == original_change
    assert specs.get_spec_path("tasks").read_bytes() == original_spec
    manager.archive_change(item, specs)
    assert [r.name for r in specs.load_spec("tasks").requirements] == ["Existing", "Added"]
    with pytest.raises(ValueError, match="目标已存在"):
        manager.archive_change(item, specs)
    assert [r.name for r in specs.load_spec("tasks").requirements] == ["Existing", "Added"]


def test_archive_rollback_preserves_later_edit_retains_backups_and_blocks_retry(
    ordinary, monkeypatch
):
    project, item, manager, specs = ordinary
    spec_file = specs.get_spec_path("tasks")
    write = manager_module.atomic_write

    def changed_before_metadata(path, data, **kwargs):
        if path.name == "change.yaml":
            spec_file.write_bytes(b"# Later writer content\n")
            raise OSError("fixture second write")
        return write(path, data, **kwargs)

    with monkeypatch.context() as scoped:
        scoped.setattr(manager_module, "atomic_write", changed_before_metadata)
        with pytest.raises(RuntimeError, match="备份保留"):
            manager.archive_change(item, specs)
    assert spec_file.read_bytes() == b"# Later writer content\n"
    backups = list((project / ".fundev/archive").glob(".archive-rollback-*"))
    assert len(backups) == 1 and list(backups[0].rglob("spec.md"))
    before = files(project)
    with pytest.raises(ValueError, match="回退尚未完成"):
        manager.archive_change(item, specs)
    assert files(project) == before


@pytest.mark.parametrize("rejected", [False, True])
def test_current_bound_archive_preflights_before_merging(current, rejected):
    project, item, manager = current
    specs = SpecManager(project)
    if rejected:
        path = manager.get_change_path(item) / "plan.md"
        path.write_bytes(path.read_bytes() + b"\nIndependent plan\n")
        before = files(project)
        with pytest.raises(ValueError, match="独立编辑"):
            manager.archive_change(item, specs)
        assert files(project) == before and not specs.get_spec_path(item).exists()
    else:
        archived = manager.archive_change(item, specs)
        assert archived.status == ChangeStatus.ARCHIVED
        assert len(specs.load_spec(item).requirements) == 2
        assert not manager.get_change_path(item).exists()
        assert (project / ".fundev/archive" / item / "plan.md").is_file()
        # An archived change is not an executable current Spec or a phase approval.
        before = files(project)
        with pytest.raises(ValueError, match="绑定无效"):
            call(project, "inspect", item=item)
        assert files(project) == before


def test_bound_archive_move_failure_restores_original_binding_and_retry(current, monkeypatch):
    project, item, manager = current
    specs = SpecManager(project)
    original, state = manager._change_snapshot(item), load_workflow_state(project)

    rename = manager_module.os.rename

    def failed_move(source, target):
        if source == manager.get_change_path(item):
            raise OSError("fixture native move")
        return rename(source, target)

    with monkeypatch.context() as scoped:
        scoped.setattr(manager_module.os, "rename", failed_move)
        with pytest.raises(OSError, match="fixture native move"):
            manager.archive_change(item, specs)
    assert manager._change_snapshot(item) == original
    assert load_workflow_state(project) == state
    assert not specs.get_spec_path(item).exists()
    assert call(project, "inspect", item=item)["spec_ready"]
    manager.archive_change(item, specs)
    assert len(specs.load_spec(item).requirements) == 2


def test_archive_rechecks_the_loaded_version_after_core_preflight(current, monkeypatch):
    project, item, manager = current
    preflight = bridge._bound_progress_context

    def changed_after_preflight(manager, change):
        result = preflight(manager, change)
        path = manager.get_change_path(item) / "checklist.md"
        path.write_bytes(path.read_bytes() + b"\nLater archive edit\n")
        return result

    monkeypatch.setattr(bridge, "_bound_progress_context", changed_after_preflight)
    with pytest.raises(ValueError, match="保护检查后"):
        manager.archive_change(item, SpecManager(project))
    assert not SpecManager(project).get_spec_path(item).exists()
    assert b"Later archive edit" in (manager.get_change_path(item) / "checklist.md").read_bytes()
