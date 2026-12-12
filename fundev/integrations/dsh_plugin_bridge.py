"""Bound Core operations for the opt-in DSH native command bundle."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..artifact_utils import resolve_work_item_identity
from ..config import ConfigManager
from ..extensions.evidence import (
    capture_complete_git_candidate_identity,
    read_only_candidate_snapshot,
)
from ..review_state import save_workflow_state
from ..skills.skill_template import SkillTemplate
from ..specs import ChangeManager, SpecGenerator, SpecValidator
from ..specs.models import Change, ChangeStatus, TaskStatus
from ..state_store import StateStore
from ..user_directories import ensure_plain_path
from ..work_item_identity import bind_dsh_work_item, start_dsh_work_item
from ..workflow_contract import RetiredFlowVariantError
from ..workflow_guard import (
    WorkflowGateError,
    collect_baseline_artifact_binding,
    require_docs_confirmation,
    require_preview_confirmation,
    require_spec_work_item_binding,
    save_bound_docs_confirmation,
    save_bound_dsh_baseline_confirmation,
    save_bound_preview_confirmation,
)
from ..workflow_stage_truth import resolve_flow_variant
from ..workflow_state import detect_pipeline_summary
from .dsh_plugin_snapshot import MAX_FILE_BYTES, _committed_workflow, _local_project, _read_file
from .managed_content import atomic_write

PROTOCOL = "dsh-v1"
HOST_CONTRACT = "core-scopes-document-spec-v1"
OPS = {
    "start",
    "inspect",
    "review",
    "instructions",
    "spec",
    "confirm-baseline",
    "confirm-docs",
    "confirm-preview",
}
BASELINE_SUFFIXES = ("baseline-audit.md", "baseline-audit.json")
DOC_SUFFIXES = ("prd.md", "architecture.md", "uiux.md")
OUTPUT_SUFFIXES = (*BASELINE_SUFFIXES, "research.md", *DOC_SUFFIXES)
PREVIEW_SUFFIXES = (
    "frontend-runtime.json",
    "ui-review.md",
    "ui-review.json",
    "ui-contract.json",
    "ui-contract-alignment.json",
)
IMPLEMENT_STAGES = {"backend", "build_fullstack", "polish", "quality", "delivery"}
SPEC_INTENT = "dsh_spec_intent"
SPEC_BINDING = "dsh_spec_binding"


class UnownedSessionError(ValueError):
    """The current task is definitively bound to a different origin."""


def _state(project: Path) -> dict[str, Any] | None:
    store = StateStore(project)
    raw = _read_file(store.workflow_path)
    if raw is None:
        ensure_plain_path(store.history_dir)
        if store.history_dir.exists():
            raise ValueError("主状态缺失；请在 Core 中核对恢复，不使用历史任务代替。")
        return None
    payload = json.loads(raw)
    if not isinstance(payload, dict):
        raise ValueError("主状态无效；不会创建替代任务。")
    resolve_flow_variant(payload)
    if type(payload.get("revision")) is not int or payload["revision"] <= 0:
        raise ValueError("主状态无效；不会创建替代任务。")
    return payload


def _bound(
    project: Path, state: dict[str, Any], mode: str, session: str, expected_item: str
) -> str:
    owner = state.get("dsh_binding")
    item = state.get("work_item_id")
    if (
        not isinstance(owner, dict)
        or owner.get("protocol") != PROTOCOL
        or owner.get("session_id") != session
    ):
        raise UnownedSessionError("当前项目的任务不属于这个 DSH 会话；没有替换原任务。")
    if (
        owner.get("work_item_id") != item
        or state.get("flow_variant") != mode
        or not isinstance(item, str)
        or not re.fullmatch(r"dsh-[0-9a-f]{20}", item)
        or (expected_item and item != expected_item)
    ):
        raise ValueError("当前项目的任务不属于这个 DSH 会话或模式；没有替换原任务。")
    ensure_plain_path(project / ".fundev" / "changes" / item)
    identity = resolve_work_item_identity(project)
    if identity.legacy or not identity.valid or identity.work_item_id != item:
        raise ValueError("当前任务的 Core 身份或变更绑定无效。")
    return item


def _summary(project: Path, item: str, mode: str) -> dict[str, Any]:
    # Only the artifacts used by the explicit work item are permitted to supply approvals.
    for name in (*OUTPUT_SUFFIXES, *PREVIEW_SUFFIXES):
        ensure_plain_path(project / "output" / f"{item}-{name}")
    for name in ("proposal.md", "tasks.md", "design.md", "review.md", "adoption.md"):
        ensure_plain_path(project / ".fundev" / "changes" / item / name)
    for name in (
        "baseline-confirmation.json",
        "document-confirmation.json",
        "preview-confirmation.json",
        "resume-gate.json",
        "ui-revision.json",
        "architecture-revision.json",
        "quality-revision.json",
        "stage-ledger.json",
    ):
        ensure_plain_path(project / ".fundev" / "review-state" / name)
    summary = detect_pipeline_summary(project)
    if summary.get("artifact_prefix") != item or summary.get("flow_variant") != mode:
        raise ValueError("Core 解析出的工作项或模式不匹配。")
    health = summary.get("workflow_health")
    if not isinstance(health, dict) or health.get("status") != "ok":
        raise ValueError("当前 Core 状态不可验证。")
    return summary


def _digest(gate: dict[str, Any]) -> str:
    binding = gate["artifact_binding"]
    key = "preview_target_digest" if binding.get("preview_target_schema_version") == 1 else "digest"
    return str(binding.get(key) or "")


def _revision_scope(project: Path, item: str, summary: dict[str, Any]) -> dict[str, Any] | None:
    """Consume a bound Core request; this is not authentication of its author."""
    state_dir = project / ".fundev" / "review-state"
    ledger_raw = _read_file(state_dir / "stage-ledger.json")
    ledger = json.loads(ledger_raw) if ledger_raw else {}
    if not isinstance(ledger, dict):
        return None
    for gate, filename, stage in (
        ("docs", "document-confirmation.json", "docs_confirm"),
        ("preview", "preview-confirmation.json", "preview_confirm"),
    ):
        if gate == "preview" and not summary["preview_gate"].get("required"):
            continue
        raw = _read_file(state_dir / filename)
        request = json.loads(raw) if raw else {}
        entry = ledger.get(stage, {})
        if not isinstance(request, dict) or not isinstance(entry, dict):
            continue
        binding = request.get("artifact_binding")
        if (
            request.get("status") != "revision_requested"
            or request.get("work_item_id") != item
            or not isinstance(binding, dict)
            or binding.get("stage") != gate
            or binding.get("work_item_id") != item
            or binding.get("artifact_prefix") != item
            or binding.get("active_change_id", "") != summary.get("active_change_id", "")
            or entry.get("status") != "revision_requested"
            or entry.get("artifact_binding") != binding
        ):
            continue
        current = summary["docs_gate" if gate == "docs" else "preview_gate"]
        key = (
            "preview_target_digest"
            if binding.get("preview_target_schema_version") == 1
            else "digest"
        )
        same_version = bool(binding.get(key)) and binding.get(key) == _digest(current)
        at_gate = summary["current_stage_canonical_id"] in (
            {"docs", "docs_confirm"} if gate == "docs" else {stage}
        )
        suffixes = DOC_SUFFIXES if gate == "docs" else ("uiux.md", "ui-contract.json")
        if gate == "docs" and summary.get("frontend_required"):
            suffixes = (*suffixes, "ui-contract.json")
        uiux = _read_file(project / "output" / f"{item}-uiux.md") or b""
        assert raw is not None
        return {
            "gate": gate,
            "token": hashlib.sha256(raw + json.dumps(entry, sort_keys=True).encode()).hexdigest(),
            "ready": same_version and at_gate,
            "docs_confirmed": summary["docs_gate"].get("confirmed") is True,
            "uiux_digest": hashlib.sha256(uiux).hexdigest(),
            "artifacts": [f"output/{item}-{suffix}" for suffix in suffixes],
            "comment": str(request.get("comment") or "")[:4000],
        }
    return None


def _result(project: Path, item: str, mode: str, summary: dict[str, Any]) -> dict[str, Any]:
    stage = summary["current_stage_canonical_id"]
    docs = summary["docs_gate"]
    preview = summary["preview_gate"]
    policy = "wait"
    artifact_suffixes: tuple[str, ...] = ()
    baseline_digest = ""
    state = _state(project) or {}
    fresh_draft = (
        not state.get("active_change_id")
        and not state.get(SPEC_INTENT)
        and not state.get(SPEC_BINDING)
        and not docs.get("confirmed_artifact_binding")
        and _read_file(project / ".fundev/review-state/document-confirmation.json") is None
    )
    if stage == "baseline":
        if summary.get("workflow_status") == "missing_baseline" and fresh_draft:
            policy, artifact_suffixes = "draft", BASELINE_SUFFIXES
        elif summary.get("workflow_status") == "waiting_baseline_confirmation":
            baseline_digest = str(collect_baseline_artifact_binding(project, item)["digest"])
    elif stage == "research" and fresh_draft:
        policy, artifact_suffixes = "draft", ("research.md",)
    elif stage == "docs" and not docs.get("core_complete") and fresh_draft:
        policy, artifact_suffixes = "draft", DOC_SUFFIXES
    elif stage in {"frontend", *IMPLEMENT_STAGES}:
        require_docs_confirmation(
            project,
            action="native DSH implementation",
            requested_phases=["spec"],
            require_context=False,
        )
        if stage == "frontend" and mode == "standard":
            policy = "frontend"
        else:
            require_preview_confirmation(
                project,
                action="native DSH implementation",
                requested_phases=[stage],
                require_context=False,
            )
            policy = "implement"
    revision = _revision_scope(project, item, summary)
    if revision and revision["ready"]:
        policy = "draft"
        artifact_suffixes = ()
    needs_spec = stage == "spec"
    complete, refresh = _spec_status(project, item, summary)
    spec_ready = complete and docs.get("confirmed") is True
    if policy in {"frontend", "implement"}:
        if not spec_ready:
            policy = "wait"
            needs_spec = refresh
    return {
        "ok": True,
        "protocol": PROTOCOL,
        "host_contract": HOST_CONTRACT,
        "item": item,
        "mode": mode,
        "stage": stage,
        "policy": policy,
        "baseline_digest": baseline_digest,
        "docs_digest": _digest(docs) if docs.get("core_complete") else "",
        "preview_digest": (
            _digest(preview)
            if stage == "preview_confirm"
            and preview.get("required")
            and summary["artifacts"]["frontend_runtime_state"].get("passed") is True
            else ""
        ),
        "artifacts": (
            revision["artifacts"]
            if revision and revision["ready"]
            else [f"output/{item}-{name}" for name in artifact_suffixes]
        ),
        "revision": revision,
        "needs_spec": needs_spec,
        "spec_ready": spec_ready,
    }


def _spec_identity(item: str, session: str, summary: dict[str, Any]) -> dict[str, str]:
    return {"item": item, "session": session, "docs_digest": _digest(summary["docs_gate"])}


def _spec_intent_matches(project: Path, item: str, session: str, summary: dict[str, Any]) -> bool:
    current = _state(project)
    intent = (current or {}).get(SPEC_INTENT)
    return (
        isinstance(intent, dict)
        and intent.get("kind") in (None, "spec")
        and all(
            intent.get(key) == value
            for key, value in _spec_identity(item, session, summary).items()
        )
        and _valid_spec_files(item, intent.get("files"))
    )


def _valid_spec_files(item: str, files: Any) -> bool:
    expected = {
        "proposal.md",
        "change.yaml",
        "plan.md",
        "tasks.md",
        "checklist.md",
        f"specs/{item}/spec.md",
    }
    return (
        isinstance(files, dict)
        and set(files) == expected
        and all(
            isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value)
            for value in files.values()
        )
    )


def _spec_files_match(project: Path, item: str, files: Any) -> bool:
    if not _valid_spec_files(item, files):
        return False
    change = project / ".fundev" / "changes" / item
    actual_files = {
        path.relative_to(change).as_posix() for path in change.rglob("*") if path.is_file()
    }
    if actual_files != set(files):
        return False
    for relative, digest in files.items():
        data = _read_file(project / ".fundev" / "changes" / item / relative)
        if data is None or hashlib.sha256(data).hexdigest() != digest:
            return False
    return True


def _change_definition(change: Change) -> dict[str, Any]:
    """Everything except existing Core progress fields remains part of the definition."""
    definition = change.to_dict()
    for key in ("status", "created_at", "updated_at", "is_completed", "completion_rate"):
        definition.pop(key, None)
    for task in definition["tasks"]:
        task.pop("status", None)
    definition["tasks"].sort(key=lambda task: task["id"])
    return definition


def _bound_progress_context(
    manager: ChangeManager, change: Change
) -> tuple[dict[str, Any], dict[str, Any], str] | None:
    """Called under the project lock, before either progress or archive writes."""
    project = manager.project_dir
    try:
        raw = _read_file(project / ".fundev/workflow-state.json")
        if raw is None:
            _state(project)  # Existing history requires explicit Core recovery.
        observed = json.loads(raw) if raw is not None else {}
    except (OSError, ValueError) as exc:
        raise ValueError("当前工作流状态不可读取，保留规格文件。") from exc
    if not isinstance(observed, dict):
        raise ValueError("当前工作流状态无效，保留规格文件。")
    if observed.get("work_item_id") != change.id:
        return None
    if not isinstance(observed.get(SPEC_BINDING), dict):
        return None
    state = _state(project)
    if state is None:
        raise ValueError("当前任务状态缺失，不能更新规格进度绑定。")
    owner = state.get("dsh_binding", {})
    session = owner.get("session_id", "") if isinstance(owner, dict) else ""
    _bound(project, state, str(state.get("flow_variant")), session, change.id)
    binding = state.get(SPEC_BINDING)
    if (
        not isinstance(binding, dict)
        or binding.get("item") != change.id
        or binding.get("session") != session
    ):
        raise ValueError("当前任务的规格绑定不匹配，保留原文。")
    if state.get(SPEC_INTENT) is not None:
        raise ValueError("当前规格有未收尾意图，请通过同版本续补后重新加载。")
    if not _spec_files_match(project, change.id, binding.get("files")):
        raise ValueError("规格已有独立编辑或缺件，不能按任务进度覆盖。")
    if getattr(change, "_loaded_files", None) != binding["files"]:
        raise ValueError("加载快照已经过期，请重新加载任务进度。")
    summary = _summary(project, change.id, str(state["flow_variant"]))
    require_spec_work_item_binding(project, change.id)
    if binding.get("docs_digest") != _digest(summary["docs_gate"]):
        raise ValueError("规格绑定不是当前已确认文档版本。")
    return state, binding, session


def _progress_bytes(name: str, data: bytes, intent: dict[str, Any]) -> bytes:
    """Patch only the predetermined fields, preserving all surrounding bytes."""
    text = data.decode("utf-8")
    if name == "tasks.md":
        for task_id, status in intent["task_statuses"].items():
            marker = {"pending": " ", "in_progress": "~", "completed": "x", "skipped": "_"}[status]
            pattern = rf"(?m)^(\s*-\s*\[)[ xX~_](\]\s+(?:\*\*)?{re.escape(task_id)}(?=[:\s]))"

            def replace_marker(match: re.Match[str]) -> str:
                return match[1] + marker + match[2]

            text, count = re.subn(pattern, replace_marker, text)
            if count != 1:
                raise ValueError("任务进度字段不唯一，保留原文。")
    elif name == "change.yaml":
        fields = {"updated_at": intent["updated_at"]}
        if intent.get("status") is not None:
            fields["status"] = intent["status"]
        for key, value in fields.items():
            text, count = re.subn(
                rf"(?m)^{key}:[^\r\n]*", lambda _: f"{key}: {json.dumps(value)}", text
            )
            if count == 0:
                newline = "\r\n" if "\r\n" in text else "\n"
                text += (
                    "" if text.endswith("\n") else newline
                ) + f"{key}: {json.dumps(value)}{newline}"
            elif count != 1:
                raise ValueError("任务元数据字段不唯一，保留原文。")
    return text.encode("utf-8")


def _progress_intent_matches(
    state: dict[str, Any], item: str, session: str, summary: dict[str, Any]
) -> bool:
    intent = state.get(SPEC_INTENT)
    binding = state.get(SPEC_BINDING)
    if (
        not isinstance(intent, dict)
        or intent.get("kind") != "task-progress"
        or not isinstance(binding, dict)
    ):
        return False
    identity = _spec_identity(item, session, summary)
    return bool(
        summary["docs_gate"].get("confirmed")
        and all(intent.get(key) == value == binding.get(key) for key, value in identity.items())
        and intent.get("previous_files") == binding.get("files")
        and _valid_spec_files(item, intent.get("files"))
        and _valid_spec_files(item, intent.get("previous_files"))
        and isinstance(intent.get("task_statuses"), dict)
        and all(
            isinstance(key, str) and value in {s.value for s in TaskStatus}
            for key, value in intent["task_statuses"].items()
        )
        and intent.get("status") in (None, *(s.value for s in ChangeStatus))
        and isinstance(intent.get("updated_at"), str)
        and all(
            intent["files"][name] == digest
            for name, digest in binding["files"].items()
            if name not in {"tasks.md", "change.yaml"}
        )
    )


def _resume_task_progress(project: Path, item: str, session: str) -> None:
    # State CAS always occurs outside this non-reentrant project lock.
    with StateStore(project).exclusive_commit():
        state = _state(project) or {}
        _bound(project, state, str(state.get("flow_variant")), session, item)
        summary = _summary(project, item, str(state["flow_variant"]))
        require_spec_work_item_binding(project, item)
        if not _progress_intent_matches(state, item, session, summary):
            raise ValueError("进度续补的工作项、文档版本或原始绑定已失效。")
        intent = state[SPEC_INTENT]
        manager = ChangeManager(project)
        original = manager._change_snapshot(item)
        if set(original) != set(intent["files"]):
            raise ValueError("进度续补范围变化，保留现场。")
        targets = {}
        for name, data in original.items():
            digest = hashlib.sha256(data).hexdigest()
            if digest == intent["files"][name]:
                targets[name] = data
            elif digest == intent["previous_files"][name]:
                targets[name] = _progress_bytes(name, data, intent)
            else:
                raise ValueError("进度续补遇到后来内容，不能覆盖。")
            if hashlib.sha256(targets[name]).hexdigest() != intent["files"][name]:
                raise ValueError("进度续补目标不匹配，保留现场。")
        for name in ("tasks.md", "change.yaml"):
            # Recheck the entire original scope before each individual replacement.
            if manager._change_snapshot(item) != original:
                raise ValueError("进度写入期间文件变化，保留现场。")
            if original[name] != targets[name]:
                atomic_write(
                    manager.get_change_path(item) / name,
                    targets[name],
                    expected=original[name],
                    check_current=True,
                )
                original[name] = targets[name]
        if not _spec_files_match(project, item, intent["files"]):
            raise ValueError("进度未完整落盘，必须同版本续补。")
    save_workflow_state(
        project,
        {
            **{key: value for key, value in state.items() if key != SPEC_INTENT},
            SPEC_BINDING: {**state[SPEC_BINDING], "files": intent["files"]},
        },
        expected_revision=state["revision"],
    )


def _save_bound_task_progress(manager: ChangeManager, change: Change) -> bool:
    """Keep current definitions under the lock; journal progress with the existing intent."""
    project = manager.project_dir
    with StateStore(project).exclusive_commit():
        context = _bound_progress_context(manager, change)
        if context is None:
            return False
        state, binding, session = context
        previous = manager.load_change(change.id)
        original = manager._change_snapshot(change.id)
        if manager._fingerprints(original) != binding["files"]:
            raise ValueError("进度意图写入前规格已有独立编辑，保留原文。")
        if previous is None or _change_definition(previous) != _change_definition(change):
            # Explicit Core definition edits keep the existing serializer, but may
            # never leave this lock or refresh the execution binding as progress.
            manager._save_change_files(change)
            return True
        old_statuses = {task.id: task.status for task in previous.tasks}
        statuses = {
            task.id: task.status.value
            for task in change.tasks
            if task.status != old_statuses[task.id]
        }
        status = change.status.value if change.status != previous.status else None
        if not statuses and status is None:
            return True
        intent = {
            **binding,
            "kind": "task-progress",
            "previous_files": binding["files"],
            "task_statuses": statuses,
            "status": status,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        intent["files"] = {
            name: hashlib.sha256(_progress_bytes(name, data, intent)).hexdigest()
            for name, data in original.items()
        }
    save_workflow_state(
        project, {**state, SPEC_INTENT: intent}, expected_revision=state["revision"]
    )
    _resume_task_progress(project, change.id, session)
    setattr(change, "_loaded_files", intent["files"])
    return True


def _task_context(project: Path, item: str, stage: str) -> str:
    change = ChangeManager(project).load_change(item)
    if change is None:
        return ""
    completed = {task.id for task in change.tasks if task.status.value == "completed"}
    for task in sorted(
        change.tasks,
        key=lambda task: tuple(int(part) if part.isdigit() else 999 for part in task.id.split(".")),
    ):
        if task.status.value == "completed" or any(
            dep not in completed for dep in task.dependencies
        ):
            continue
        if stage == "frontend" and "前端" not in task.title:
            continue
        return f"下一项未完成任务：{task.id} {task.title}；需求引用：{', '.join(task.spec_refs)}。任务记录不代表执行或验收通过。"
    return "当前阶段没有满足依赖的未完成任务；由Core操作者核对，不自行改写进度。"


def _spec_status(project: Path, item: str, summary: dict[str, Any]) -> tuple[bool, bool]:
    state = _state(project) or {}
    owner = state.get("dsh_binding", {})
    session = owner.get("session_id", "") if isinstance(owner, dict) else ""
    binding = state.get(SPEC_BINDING)
    if not isinstance(binding, dict):
        binding = {}
    owns_files = (
        bool(binding)
        and binding.get("item") == item
        and binding.get("session") == session
        and _spec_files_match(project, item, binding.get("files"))
    )
    complete = bool(
        owns_files
        and not state.get(SPEC_INTENT)
        and binding.get("docs_digest") == _digest(summary["docs_gate"])
    )
    refresh = bool(
        summary["docs_gate"].get("confirmed")
        and (
            (owns_files and not complete)
            or _spec_intent_matches(project, item, session, summary)
            or _progress_intent_matches(state, item, session, summary)
        )
    )
    return complete, refresh


def _write_spec_file(path: Path, data: bytes, previous: str | None) -> None:
    actual = _read_file(path)
    if actual == data:
        return
    if actual is not None and (not previous or hashlib.sha256(actual).hexdigest() != previous):
        raise ValueError("Spec产物已有独立修改，保留原文，不自动覆盖。")
    atomic_write(path, data, expected=actual, check_current=True)


def _create_or_resume_spec(
    project: Path, item: str, session: str, summary: dict[str, Any], *, resume: bool
) -> None:
    state = _state(project)
    if not state or _bound(project, state, str(state.get("flow_variant")), session, item) != item:
        raise ValueError("当前Spec不属于这个会话。")
    summary = _summary(project, item, str(state["flow_variant"]))
    require_docs_confirmation(
        project, action="native DSH Spec", requested_phases=["spec"], require_context=False
    )
    identity = _spec_identity(item, session, summary)
    documents = {}
    for kind in DOC_SUFFIXES:
        raw = _read_file(project / "output" / f"{item}-{kind}")
        if not raw:
            raise ValueError("当前三文档缺失或为空，不生成Spec。")
        documents[kind.removesuffix(".md")] = raw.decode("utf-8")
    config = ConfigManager(project).load()
    rendered = SpecGenerator.render_confirmed_change(
        item,
        documents,
        {
            "frontend": config.frontend,
            "backend": config.backend,
        },
        identity["docs_digest"],
    )
    contents = {name: text.encode("utf-8") for name, text in rendered.items()}
    if any(len(data) > MAX_FILE_BYTES for data in contents.values()):
        raise ValueError("Spec超出既有桥接文件读取上限，不写入不完整产物。")
    hashes = {name: hashlib.sha256(data).hexdigest() for name, data in contents.items()}
    change = project / ".fundev" / "changes" / item
    previous: dict[str, str] = {}
    if resume:
        intent = state.get(SPEC_INTENT)
        if not isinstance(intent, dict):
            raise ValueError("Spec续补绑定无效。")
        if not _spec_intent_matches(project, item, session, summary) or intent["files"] != hashes:
            raise ValueError("Spec续补的文档或生成版本已变化，保留现存文件。")
        previous = intent.get("previous_files") or {}
        if not isinstance(previous, dict) or (previous and not _valid_spec_files(item, previous)):
            raise ValueError("Spec续补的旧版本范围无效。")
    else:
        if state.get(SPEC_INTENT) is not None:
            raise ValueError("已有Spec尝试绑定不同版本，不能覆盖。")
        old = state.get(SPEC_BINDING)
        if change.exists():
            complete, refresh = _spec_status(project, item, summary)
            if complete or not refresh or not isinstance(old, dict):
                raise ValueError("当前任务已有独立变更目录，不会自动覆盖或接管。")
            existing = ChangeManager(project).load_change(item)
            if (
                existing is None
                or existing.status != ChangeStatus.PROPOSED
                or any(task.status != TaskStatus.PENDING for task in existing.tasks)
            ):
                raise ValueError(
                    "当前Spec已有执行进度；请在Core中核对文档变更与任务修订，"
                    "不会自动重建或清空已有进度。"
                )
            previous = old["files"]
        save_workflow_state(
            project,
            {**state, SPEC_INTENT: {**identity, "files": hashes, "previous_files": previous}},
            expected_revision=state["revision"],
        )
    with StateStore(project).exclusive_commit():
        current = _state(project)
        if (
            not current
            or _bound(project, current, str(state["flow_variant"]), session, item) != item
        ):
            raise ValueError("Spec写入前工作项已改变。")
        current_summary = _summary(project, item, str(state["flow_variant"]))
        if not _spec_intent_matches(project, item, session, current_summary):
            raise ValueError("Spec写入前文档版本或生成绑定已改变。")
        require_docs_confirmation(
            project,
            action="native DSH Spec write",
            requested_phases=["spec"],
            require_context=False,
        )
        if any(
            _read_file(project / "output" / f"{item}-{kind}.md") != text.encode("utf-8")
            for kind, text in documents.items()
        ):
            raise ValueError("Spec输入文档在读取后发生变化，保留现存产物。")
        for relative, content in contents.items():
            ensure_plain_path(change / relative)
            _write_spec_file(change / relative, content, previous.get(relative))
        if not _spec_files_match(project, item, hashes):
            raise ValueError("Spec产物未完整落盘，不绑定执行。")
        validation = SpecValidator(project).validate_change(item)
        if not validation.is_valid:
            raise ValueError("Spec结构验证失败，不绑定执行。")
        require_spec_work_item_binding(project, item)
    saved = bind_dsh_work_item(project, item, session_id=session)
    save_workflow_state(
        project,
        {
            **{k: v for k, v in saved.items() if k != SPEC_INTENT},
            SPEC_BINDING: {**identity, "files": hashes},
        },
        expected_revision=saved["revision"],
    )


def apply_request(request: dict[str, Any]) -> dict[str, Any]:
    if set(request) - {"op", "project", "session", "mode", "item", "digest"}:
        raise ValueError("不支持的 Core 桥参数。")
    op = request.get("op")
    mode, session = request.get("mode"), request.get("session")
    expected_item, digest = request.get("item", ""), request.get("digest", "")
    if (
        not isinstance(op, str)
        or op not in OPS
        or mode not in ("standard", "jam")
        or not isinstance(session, str)
        or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", session)
        or not isinstance(expected_item, str)
        or not isinstance(digest, str)
        or not isinstance(request.get("project"), str)
    ):
        raise ValueError("无效的 DSH 会话请求。")
    project = _local_project(Path(request["project"]))
    for relative in (
        ".fundev",
        ".fundev/review-state",
        ".fundev/workflow-history",
        "output",
        "fundev.yaml",
    ):
        ensure_plain_path(project / relative)

    if op == "review":
        observed = _committed_workflow(project)
        return {
            "ok": True,
            "protocol": PROTOCOL,
            "host_contract": HOST_CONTRACT,
            "item": "",
            "mode": mode,
            "stage": observed.get("stage", ""),
            "policy": "read_only",
            "spec_ready": False,
            "baseline_digest": "",
            "docs_digest": "",
            "preview_digest": "",
            "artifacts": [],
            "instructions": (
                "本轮仅在当前项目做只读解释、分析或审查。不得创建或改动文件、工作项、"
                "流程状态、确认、Spec或代码；不得执行终端、子任务或外部写入。"
                "已有工作项只提供背景，不取得其所有权，也不把审查当成实施授权。"
            ),
        }
    state = _state(project)
    if state is None:
        if op != "start" or expected_item:
            raise ValueError("没有已绑定的工作项。")
        state = start_dsh_work_item(
            project, f"dsh-{uuid.uuid4().hex[:20]}", flow_variant=mode, session_id=session
        )
    item = _bound(project, state, mode, session, expected_item)
    if op not in {"start", "inspect", "instructions"} and not expected_item:
        raise ValueError("操作必须显式绑定到当前任务。")
    summary = _summary(project, item, mode)
    stage = summary["current_stage_canonical_id"]

    if op in {"confirm-baseline", "confirm-docs", "confirm-preview"}:
        if not re.fullmatch(r"(?:sha256:)?[0-9a-f]{64}", digest):
            raise ValueError("请先查看当前产物，再在原生命令中提供该版本的完整摘要。")
        target = (item, session, digest)
        payload = {"status": "confirmed", "actor": "user", "comment": "DSH native confirmation"}
        if op == "confirm-baseline":
            if (
                stage != "baseline"
                or summary.get("workflow_status") != "waiting_baseline_confirmation"
            ):
                raise ValueError("当前阶段不在基线确认门。")
            save_bound_dsh_baseline_confirmation(project, payload, expected_binding=target)
        elif op == "confirm-docs":
            if stage != "docs_confirm":
                raise ValueError("当前阶段不在文档确认门。")
            save_bound_docs_confirmation(project, payload, expected_binding=target)
        else:
            if stage != "preview_confirm" or not summary["preview_gate"].get("required"):
                raise ValueError("当前阶段不在适用的预览确认门。")
            require_docs_confirmation(
                project,
                action="native DSH preview",
                requested_phases=["frontend"],
                require_context=False,
            )
            save_bound_preview_confirmation(project, payload, expected_binding=target)
        summary = _summary(project, item, mode)
    elif op == "spec":
        if stage != "spec" and not _spec_status(project, item, summary)[1]:
            raise ValueError("Core 当前未要求创建 Spec。")
        require_docs_confirmation(
            project, action="native DSH Spec", requested_phases=["spec"], require_context=False
        )
        require_spec_work_item_binding(project, item)
        owns_attempt = _spec_intent_matches(project, item, session, summary)
        if (
            (project / ".fundev" / "changes" / item).exists()
            and not owns_attempt
            and not _spec_status(project, item, summary)[1]
        ):
            raise ValueError("当前任务已存在变更目录；不会自动覆盖或接管。")
        if _progress_intent_matches(state, item, session, summary):
            _resume_task_progress(project, item, session)
        else:
            _create_or_resume_spec(project, item, session, summary, resume=owns_attempt)
        summary = _summary(project, item, mode)

    result = _result(project, item, mode, summary)
    if op in {"start", "instructions", "spec"}:
        name = "fundev-jam" if mode == "jam" else "fundev"
        result["instructions"] = SkillTemplate.for_builtin(
            name, "deepseek-harness"
        ).content.render_dsh_plugin_body()
        context = (
            f"\n\n当前Core工作项：{item}；当前阶段：{result['stage']}。"
            f"本轮文件范围：{', '.join(result['artifacts']) or '依当前Core门禁核对'}。"
            f"Spec与任务目录：.fundev/changes/{item}/。"
        )
        if result["policy"] in {"frontend", "implement"}:
            context += _task_context(project, item, result["stage"])
        result["instructions"] += context
    return result


def _capture_read_only_git_candidate(project: Path, op: object):
    """Capture fixed Git reads only for read-only requests with runtime evidence."""
    if op not in {"inspect", "instructions"}:
        return None
    output = project / "output"
    ensure_plain_path(output)
    if not output.is_dir() or not any(output.glob("*-frontend-runtime.json")):
        return None
    return capture_complete_git_candidate_identity(project)


def _restrict_worker(root: Path, *, writable: bool) -> None:
    def audit(event: str, args: tuple[Any, ...]) -> None:
        if event.startswith("socket.") or event in {
            "subprocess.Popen",
            "os.system",
            "os.startfile",
            "os.startfile/2",
            "os.exec",
        }:
            raise PermissionError("Core bridge is local only")
        locations: tuple[Any, ...] = ()
        if event == "open":
            name, mode, flags = args
            if (mode and set(mode) & set("wax+")) or flags & (
                os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
            ):
                # Core opens a checked temporary path, then wraps that already
                # opened descriptor with fdopen. No files are passed by the caller.
                if writable and type(name) is int and name > 2:
                    return
                locations = (name,)
        elif event in {"os.mkdir", "os.remove", "os.rmdir", "os.chmod", "os.utime"}:
            locations = args[:1]
        elif event == "os.rename":
            locations = args[:2]
        for location in locations:
            if not isinstance(location, (str, bytes, os.PathLike)) or not writable:
                raise PermissionError("Core bridge does not authorize that write")
            path = Path(os.path.abspath(os.fsdecode(location)))
            if not path.is_relative_to(root):
                raise PermissionError("Core bridge does not authorize an external write")
            ensure_plain_path(path)

    sys.addaudithook(audit)


def main() -> int:
    try:
        if (
            not sys.flags.isolated
            or not sys.dont_write_bytecode
            or len(sys.argv) != 2
            or len(sys.argv[1]) > 4096
        ):
            raise ValueError("无效的 Core 调用。")
        payload = json.loads(sys.argv[1])
        if not isinstance(payload, dict) or not isinstance(payload.get("project"), str):
            raise ValueError("无效的项目请求。")
        project = _local_project(Path(payload["project"]))
        candidate = _capture_read_only_git_candidate(project, payload.get("op"))
        with read_only_candidate_snapshot(project, candidate):
            _restrict_worker(
                project,
                writable=payload.get("op")
                in ("start", "confirm-baseline", "confirm-docs", "confirm-preview", "spec"),
            )
            result = apply_request(payload)
    except UnownedSessionError:
        result = {"ok": False, "protocol": PROTOCOL, "binding": "unowned"}
    except RetiredFlowVariantError as error:
        result = {
            "ok": False,
            "protocol": PROTOCOL,
            "code": error.code,
            "reason": error.message,
            "invalid_flow": error.value,
        }
    except (OSError, ValueError, RuntimeError) as error:
        safe = (
            str(error)
            if isinstance(error, WorkflowGateError)
            else "当前 DSH 会话或 Core 权威状态不可验证。"
        )
        result = {"ok": False, "protocol": PROTOCOL, "reason": safe}
    print(json.dumps(result, ensure_ascii=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
