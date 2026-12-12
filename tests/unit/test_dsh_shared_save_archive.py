"""Shared save/CLI boundaries in owned projects; normal edits and caught I/O only."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event

import pytest
import yaml

from fundev.cli import FundevCLI
from fundev.integrations import dsh_plugin_bridge as bridge
from fundev.review_state import load_workflow_state
from fundev.specs import manager as module
from fundev.specs.models import ChangeStatus, TaskStatus
from fundev.state_store import StateLockTimeoutError, StateStore
from tests.unit import test_dsh_progress_transactions as progress_fixtures
from tests.unit.test_dsh_spec_documents import call, files

current = progress_fixtures.current
ordinary = progress_fixtures.ordinary
pending = progress_fixtures.pending


def lock_is_held(project):
    try:
        with StateStore(project, lock_timeout_seconds=0).exclusive_commit():
            return False
    except StateLockTimeoutError:
        return True


def test_current_definition_serializer_stays_inside_original_project_lock(current, monkeypatch):
    project, item, manager = current
    change = manager.load_change(item)
    change.get_task_by_id("1.1").description += " Explicit Core definition"
    binding = load_workflow_state(project)[bridge.SPEC_BINDING]
    save = manager._save_change_files

    def check_before_write(change, **kwargs):
        with ThreadPoolExecutor(max_workers=1) as pool:
            assert pool.submit(lock_is_held, project).result(timeout=3)
        return save(change, **kwargs)

    monkeypatch.setattr(manager, "_save_change_files", check_before_write)
    manager.save_change(change)
    assert "Explicit Core definition" in manager.load_change(item).get_task_by_id("1.1").description
    assert load_workflow_state(project)[bridge.SPEC_BINDING] == binding
    assert not call(project, "inspect", item=item)["spec_ready"]


def test_stale_definition_edit_cannot_overwrite_new_core_progress(current):
    project, item, manager = current
    old = manager.load_change(item)
    old.get_task_by_id("1.1").description += " Older loaded definition"
    manager.save_change(pending(manager, item))
    before = files(project)
    with pytest.raises(ValueError, match="加载快照"):
        manager.save_change(old)
    assert files(project) == before
    assert manager.load_change(item).get_task_by_id("1.1").status == TaskStatus.COMPLETED
    assert call(project, "inspect", item=item)["spec_ready"]


def test_legal_interleaving_keeps_new_progress_when_old_definition_waits(current, monkeypatch):
    project, item, manager = current
    old = manager.load_change(item)
    old.get_task_by_id("1.1").description += " Older concurrent definition"
    progress = pending(manager, item)
    ready, attempted = Event(), Event()
    write = bridge.atomic_write

    def metadata_boundary(path, data, **kwargs):
        if path.name == "change.yaml":
            ready.set()
            assert attempted.wait(3)
        return write(path, data, **kwargs)

    def definition_writer():
        assert ready.wait(3)
        attempted.set()
        manager.save_change(old)

    monkeypatch.setattr(bridge, "atomic_write", metadata_boundary)
    with ThreadPoolExecutor(max_workers=2) as pool:
        later = pool.submit(definition_writer)
        first = pool.submit(manager.save_change, progress)
        first.result(timeout=8)
        with pytest.raises(ValueError, match="加载快照|未收尾"):
            later.result(timeout=8)
    saved = manager.load_change(item)
    assert saved.get_task_by_id("1.1").status == TaskStatus.COMPLETED
    assert "Older concurrent definition" not in saved.get_task_by_id("1.1").description
    assert saved.get_task_by_id("1.2").dependencies == ["1.1"]
    assert call(project, "inspect", item=item)["spec_ready"]


def test_unbound_definition_keeps_the_existing_serializer_path(ordinary, monkeypatch):
    project, item, manager, _ = ordinary
    change = manager.load_change(item)
    change.title = "Normal shared edit"
    save = manager._save_change_files

    def check_before_write(change, **kwargs):
        with ThreadPoolExecutor(max_workers=1) as pool:
            assert not pool.submit(lock_is_held, project).result(timeout=3)
        return save(change, **kwargs)

    monkeypatch.setattr(manager, "_save_change_files", check_before_write)
    manager.save_change(change)
    assert manager.load_change(item).title == "Normal shared edit"


def test_flow_yaml_archive_roundtrips_effective_and_user_metadata(ordinary):
    project, item, manager, specs = ordinary
    metadata = {
        "id": item,
        "title": "Legacy inline metadata",
        "status": "proposed",
        "created_at": "2026-11-20T09:00:00+00:00",
        "user_notes": {"keep": ["one", "two"]},
    }
    path = manager.get_change_path(item) / "change.yaml"
    path.write_text(yaml.safe_dump(metadata, default_flow_style=True), encoding="utf-8")
    before = manager._change_snapshot(item)
    result = manager.archive_change(item, specs)
    archived = project / ".fundev/archive" / item
    saved = yaml.safe_load((archived / "change.yaml").read_bytes())
    assert result.status == ChangeStatus.ARCHIVED and saved["status"] == "archived"
    assert all(saved[key] == value for key, value in metadata.items() if key != "status")
    assert saved["updated_at"]
    assert all(
        (archived / name).read_bytes() == data
        for name, data in before.items()
        if name != "change.yaml"
    )
    assert [r.name for r in specs.load_spec("tasks").requirements] == ["Existing", "Added"]


@pytest.mark.parametrize("target", ["unparseable", "id", "status", "user_notes"])
def test_invalid_archive_metadata_target_is_rejected_before_business_writes(
    ordinary, monkeypatch, target
):
    project, item, manager, specs = ordinary
    dump = module.yaml.safe_dump
    changed = False

    def one_fault(data, **kwargs):
        nonlocal changed
        if isinstance(data, dict) and data.get("status") == "archived" and not changed:
            changed = True
            if target == "unparseable":
                return "{incomplete: ["
            data = {**data, target: "incorrect fixture target"}
        return dump(data, **kwargs)

    monkeypatch.setattr(module.yaml, "safe_dump", one_fault)
    before = files(project)
    with pytest.raises((ValueError, yaml.YAMLError)):
        manager.archive_change(item, specs)
    assert files(project) == before


@pytest.mark.parametrize("failure", ["mkdir", "write", "activate"])
@pytest.mark.parametrize("cleanup_fails", [False, True])
def test_backup_preparation_failure_never_changes_business_or_blocks_retry(
    ordinary, monkeypatch, failure, cleanup_fails
):
    project, item, manager, specs = ordinary
    original = manager._change_snapshot(item)
    original_spec = specs.get_spec_path("tasks").read_bytes()
    write, rename = Path.write_bytes, module.os.rename

    def interrupted_write(path, data):
        if any(part.startswith(".archive-preparing-") for part in path.parts):
            write(path, data[:3])
            raise OSError("fixture backup preparation write")
        return write(path, data)

    def interrupted_rename(source, target):
        if source.name.startswith(".archive-preparing-"):
            raise OSError("fixture backup activation")
        return rename(source, target)

    def interrupted_mkdir(*args, **kwargs):
        raise OSError("fixture backup directory")

    def cleanup_error(path):
        raise OSError("fixture preparation cleanup")

    with monkeypatch.context() as scoped:
        if failure == "write":
            scoped.setattr(Path, "write_bytes", interrupted_write)
        if failure == "activate":
            scoped.setattr(module.os, "rename", interrupted_rename)
        if failure == "mkdir":
            scoped.setattr(module.tempfile, "mkdtemp", interrupted_mkdir)
        if cleanup_fails:
            scoped.setattr(module.shutil, "rmtree", cleanup_error)
        with pytest.raises((OSError, RuntimeError), match="fixture|业务文件未改"):
            manager.archive_change(item, specs)
    assert manager._change_snapshot(item) == original
    assert specs.get_spec_path("tasks").read_bytes() == original_spec
    assert not list((project / ".fundev/archive").glob(".archive-rollback-*"))
    manager.archive_change(item, specs)
    assert [r.name for r in specs.load_spec("tasks").requirements] == ["Existing", "Added"]


@pytest.mark.parametrize("failure", ["remove", "inspect"])
def test_committed_archive_cleanup_failure_returns_archived_result(ordinary, monkeypatch, failure):
    project, item, manager, specs = ordinary
    committed = Event()
    rename, exists = module.os.rename, Path.exists

    def cleanup_error(path):
        raise OSError("fixture committed cleanup")

    def inspect_error(path):
        if committed.is_set() and path.name.startswith(".archive-"):
            raise OSError("fixture cleanup inspection")
        return exists(path)

    def archive_move(source, target):
        rename(source, target)
        if source == manager.get_change_path(item):
            committed.set()

    with monkeypatch.context() as scoped:
        if failure == "remove":
            scoped.setattr(module.shutil, "rmtree", cleanup_error)
        else:
            scoped.setattr(module.os, "rename", archive_move)
            scoped.setattr(Path, "exists", inspect_error)
        result = manager.archive_change(item, specs)
    assert result.status == ChangeStatus.ARCHIVED
    assert "cleanup" in result._archive_cleanup_pending
    assert (project / ".fundev/archive" / item / "change.yaml").is_file()
    assert not manager.get_change_path(item).exists()
    assert len(specs.load_spec("tasks").requirements) == 2
    if failure == "remove":
        assert not list((project / ".fundev/archive").glob(".archive-rollback-*"))


def test_rolled_back_archive_cleanup_residue_does_not_block_a_normal_retry(ordinary, monkeypatch):
    project, item, manager, specs = ordinary
    original, old_spec = manager._change_snapshot(item), specs.get_spec_path("tasks").read_bytes()
    write = module.atomic_write

    def failed_metadata(path, data, **kwargs):
        if path.name == "change.yaml":
            raise OSError("fixture metadata write")
        return write(path, data, **kwargs)

    def cleanup_error(path):
        raise OSError("fixture rollback cleanup")

    with monkeypatch.context() as scoped:
        scoped.setattr(module, "atomic_write", failed_metadata)
        scoped.setattr(module.shutil, "rmtree", cleanup_error)
        with pytest.raises(RuntimeError, match="业务文件已回退"):
            manager.archive_change(item, specs)
    assert manager._change_snapshot(item) == original
    assert specs.get_spec_path("tasks").read_bytes() == old_spec
    manager.archive_change(item, specs)
    assert len(specs.load_spec("tasks").requirements) == 2


@pytest.mark.parametrize("committed", [False, True])
def test_failed_backup_retirement_can_remove_only_its_verified_backup(
    ordinary, monkeypatch, committed
):
    project, item, manager, specs = ordinary
    original, old_spec = manager._change_snapshot(item), specs.get_spec_path("tasks").read_bytes()
    rename, write = module.os.rename, module.atomic_write

    def retirement_error(source, target):
        if source.name.startswith(".archive-rollback-"):
            raise OSError("fixture backup retirement")
        return rename(source, target)

    def failed_metadata(path, data, **kwargs):
        if path.name == "change.yaml":
            raise OSError("fixture metadata write")
        return write(path, data, **kwargs)

    with monkeypatch.context() as scoped:
        scoped.setattr(module.os, "rename", retirement_error)
        if committed:
            result = manager.archive_change(item, specs)
            assert result.status == ChangeStatus.ARCHIVED
            assert not getattr(result, "_archive_cleanup_pending", "")
        else:
            scoped.setattr(module, "atomic_write", failed_metadata)
            with pytest.raises(OSError, match="fixture metadata write"):
                manager.archive_change(item, specs)
    assert not list((project / ".fundev/archive").glob(".archive-rollback-*"))
    if not committed:
        assert manager._change_snapshot(item) == original
        assert specs.get_spec_path("tasks").read_bytes() == old_spec
        manager.archive_change(item, specs)
    assert len(specs.load_spec("tasks").requirements) == 2


def test_real_rollback_io_failure_retains_original_backup_and_blocks_retry(ordinary, monkeypatch):
    project, item, manager, specs = ordinary
    path = specs.get_spec_path("tasks")
    original = path.read_bytes()
    write = module.atomic_write

    def io_failure(target, data, **kwargs):
        if target.name == "change.yaml":
            raise OSError("fixture metadata failure")
        if target == path and data == original:
            raise OSError("fixture rollback write failure")
        return write(target, data, **kwargs)

    with monkeypatch.context() as scoped:
        scoped.setattr(module, "atomic_write", io_failure)
        with pytest.raises(RuntimeError, match="fixture rollback write failure"):
            manager.archive_change(item, specs)
    backups = list((project / ".fundev/archive").glob(".archive-rollback-*"))
    assert len(backups) == 1
    assert (backups[0] / path.relative_to(project)).read_bytes() == original
    before = files(project)
    with pytest.raises(ValueError, match="回退尚未完成"):
        manager.archive_change(item, specs)
    assert files(project) == before


def test_cleanup_preserves_later_content_in_its_own_backup(ordinary, monkeypatch):
    project, item, manager, specs = ordinary
    rename = module.os.rename

    def later_note(source, target):
        rename(source, target)
        if source == manager.get_change_path(item):
            backup = next((project / ".fundev/archive").glob(".archive-rollback-*"))
            (backup / "later-user-note.md").write_text("Keep this later note", encoding="utf-8")

    monkeypatch.setattr(module.os, "rename", later_note)
    result = manager.archive_change(item, specs)
    assert result.status == ChangeStatus.ARCHIVED
    assert "后来内容" in result._archive_cleanup_pending
    backup = next((project / ".fundev/archive").glob(".archive-rollback-*"))
    assert (backup / "later-user-note.md").read_text(encoding="utf-8") == "Keep this later note"


def test_archive_never_cleans_an_old_preparation_directory(ordinary):
    project, item, manager, specs = ordinary
    old = project / ".fundev/archive" / f".archive-preparing-{item}-old-user-content"
    old.mkdir(parents=True)
    note = old / "user-note.md"
    note.write_text("Keep old user content", encoding="utf-8")
    manager.archive_change(item, specs)
    assert note.read_text(encoding="utf-8") == "Keep old user content"


def test_actual_cli_reports_committed_cleanup_as_success(ordinary, monkeypatch, capsys):
    project, item, _, specs = ordinary
    monkeypatch.chdir(project)

    def cleanup_error(path):
        raise OSError("fixture CLI cleanup")

    monkeypatch.setattr(module.shutil, "rmtree", cleanup_error)
    assert FundevCLI().run(["spec", "archive", item, "--yes"]) == 0
    output = capsys.readouterr().out
    assert "归档已提交" in output and "清理待做" in output and "归档失败" not in output
    assert len(specs.load_spec("tasks").requirements) == 2
