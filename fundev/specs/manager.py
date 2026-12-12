"""
Spec-Driven Development 管理器

开发：Excellent（11964948@qq.com）
功能：管理规范和变更的文件读写
作用：处理 specs/ 和 changes/ 目录的文件操作
创建时间：2025-12-30
"""

import hashlib
import os
import re
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import cast

import yaml  # type: ignore[import-untyped]

from ..integrations.managed_content import atomic_write
from ..state_store import StateStore
from ..user_directories import ensure_plain_path
from .models import (
    Change,
    ChangeStatus,
    DeltaType,
    Proposal,
    Requirement,
    Scenario,
    Spec,
    SpecDelta,
    Task,
    TaskStatus,
)


class SpecManager:
    """规范管理器 - 管理当前规范 (specs/)"""

    def __init__(self, project_dir: Path | str):
        """初始化规范管理器"""
        self.project_dir = Path(project_dir).resolve()
        self.specs_dir = self.project_dir / ".fundev" / "specs"

    def init(self):
        """初始化规范目录"""
        self.specs_dir.mkdir(parents=True, exist_ok=True)
        (self.specs_dir / ".gitkeep").touch()

    def get_spec_path(self, spec_name: str) -> Path:
        """获取规范文件路径"""
        resolved = (self.specs_dir / spec_name / "spec.md").resolve()
        if not str(resolved).startswith(str(self.specs_dir.resolve())):
            raise ValueError(f"Invalid spec name: {spec_name}")
        return self.specs_dir / spec_name / "spec.md"

    def load_spec(self, spec_name: str) -> Spec | None:
        """加载规范"""
        spec_path = self.get_spec_path(spec_name)
        if not spec_path.exists():
            return None

        content = spec_path.read_text(encoding="utf-8")
        return self._parse_spec(spec_name, content)

    def save_spec(self, spec: Spec):
        """保存规范"""
        spec_path = self.get_spec_path(spec.name)
        spec_path.parent.mkdir(parents=True, exist_ok=True)
        spec.updated_at = datetime.now(timezone.utc)
        spec_path.write_text(spec.to_markdown(), encoding="utf-8")

    def list_specs(self) -> list[str]:
        """列出所有规范"""
        if not self.specs_dir.exists():
            return []
        return [
            d.name for d in self.specs_dir.iterdir() if d.is_dir() and not d.name.startswith(".")
        ]

    def delete_spec(self, spec_name: str):
        """删除规范"""
        import shutil

        spec_path = self.get_spec_path(spec_name)
        if spec_path.exists():
            shutil.rmtree(spec_path.parent)

    def _parse_spec(self, spec_name: str, content: str) -> Spec:
        """从 Markdown 解析规范"""
        lines = content.split("\n")

        spec = Spec(name=spec_name)
        current_section = None
        current_req = None

        for line in lines:
            # 解析标题
            if line.startswith("# "):
                spec.title = line[2:].strip()
            elif line.startswith("## Purpose"):
                current_section = "purpose"
            elif line.startswith("## Requirements"):
                current_section = "requirements"
            elif line.startswith("### Requirement:"):
                if current_req:
                    spec.requirements.append(current_req)
                current_req = Requirement(name=line[16:].strip())
                current_section = "requirement"
            elif line.startswith("#### Scenario"):
                if current_req:
                    scenario = Scenario(when=line.split(":", 1)[-1].strip() if ":" in line else "")
                    current_req.scenarios.append(scenario)
            elif current_section == "purpose" and line.strip():
                spec.purpose += line.strip() + "\n"
            elif current_section == "requirement" and current_req:
                if line.strip().startswith(("SHALL", "MUST", "SHOULD", "MAY")):
                    parts = line.strip().split(" ", 1)
                    current_req.keyword = parts[0]
                    current_req.description = parts[1] if len(parts) > 1 else ""
                elif line.startswith("- GIVEN"):
                    if current_req.scenarios:
                        current_req.scenarios[-1].given = line[7:].strip()
                elif line.startswith("- WHEN"):
                    if current_req.scenarios:
                        current_req.scenarios[-1].when = line[6:].strip()
                elif line.startswith("- THEN"):
                    if current_req.scenarios:
                        current_req.scenarios[-1].then = line[6:].strip()

        if current_req:
            spec.requirements.append(current_req)

        spec.purpose = spec.purpose.strip()
        return spec


class ChangeManager:
    """变更管理器 - 管理变更提案 (changes/)"""

    def __init__(self, project_dir: Path | str):
        """初始化变更管理器"""
        self.project_dir = Path(project_dir).resolve()
        self.changes_dir = self.project_dir / ".fundev" / "changes"

    def init(self):
        """初始化变更目录"""
        self.changes_dir.mkdir(parents=True, exist_ok=True)
        (self.changes_dir / ".gitkeep").touch()

    def get_change_path(self, change_id: str) -> Path:
        """获取变更目录路径"""
        resolved = (self.changes_dir / change_id).resolve()
        if not str(resolved).startswith(str(self.changes_dir.resolve())):
            raise ValueError(f"Invalid change ID: {change_id}")
        return self.changes_dir / change_id

    def load_change(self, change_id: str) -> Change | None:
        """加载变更"""
        change_path = self.get_change_path(change_id)
        if not change_path.exists():
            return None
        original = self._change_snapshot(change_id)

        change = Change(id=change_id, title=change_id.replace("-", " ").title())

        # 加载元数据
        meta_path = change_path / "change.yaml"
        if meta_path.exists():
            with open(meta_path, encoding="utf-8") as f:
                metadata = yaml.safe_load(f) or {}
            title = metadata.get("title")
            if isinstance(title, str) and title.strip():
                change.title = title.strip()

            raw_status = str(metadata.get("status", "")).strip().lower()
            for status in ChangeStatus:
                if status.value == raw_status:
                    change.status = status
                    break

            created_at = metadata.get("created_at")
            if isinstance(created_at, str):
                try:
                    change.created_at = datetime.fromisoformat(created_at)
                except ValueError:
                    pass
            updated_at = metadata.get("updated_at")
            if isinstance(updated_at, str):
                try:
                    change.updated_at = datetime.fromisoformat(updated_at)
                except ValueError:
                    pass

        # 加载提案
        proposal_path = change_path / "proposal.md"
        if proposal_path.exists():
            change.proposal = self._parse_proposal(proposal_path.read_text(encoding="utf-8"))

        # 加载任务
        tasks_path = change_path / "tasks.md"
        if tasks_path.exists():
            change.tasks = self._parse_tasks(tasks_path.read_text(encoding="utf-8"))

        # 加载设计笔记
        design_path = change_path / "design.md"
        if design_path.exists():
            change.design_notes = design_path.read_text(encoding="utf-8")

        # 加载规范增量
        specs_deltas_dir = change_path / "specs"
        if specs_deltas_dir.exists():
            change.spec_deltas = self._parse_spec_deltas(specs_deltas_dir)

        if self._change_snapshot(change_id) != original:
            raise ValueError("读取期间规格发生变化，请重新加载。")
        # In-memory read version only; never serialized as another progress ledger.
        setattr(change, "_loaded_files", self._fingerprints(original))
        return change

    @staticmethod
    def _fingerprints(files: dict[str, bytes]) -> dict[str, str]:
        return {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}

    def _change_snapshot(self, change_id: str) -> dict[str, bytes]:
        root = self.get_change_path(change_id)
        ensure_plain_path(root)
        files = {}
        for path in root.rglob("*"):
            ensure_plain_path(path)
            if path.is_file():
                files[path.relative_to(root).as_posix()] = path.read_bytes()
        return files

    def save_change(self, change: Change):
        """保存变更"""
        from ..integrations.dsh_plugin_bridge import _save_bound_task_progress

        if _save_bound_task_progress(self, change):
            return
        self._save_change_files(change)

    def _save_change_files(self, change: Change, *, task_progress_only: bool = False):
        """Serialize through the existing Core path; progress keeps other bytes intact."""
        change_path = self.get_change_path(change.id)
        change_path.mkdir(parents=True, exist_ok=True)
        change.updated_at = datetime.now(timezone.utc)

        # 保存提案
        if change.proposal and not task_progress_only:
            proposal_path = change_path / "proposal.md"
            proposal_path.write_text(change.proposal.to_markdown(), encoding="utf-8")

        # 保存任务
        tasks_path = change_path / "tasks.md"
        tasks_path.write_text(self._format_tasks(change.tasks), encoding="utf-8")

        # 保存设计笔记
        if change.design_notes and not task_progress_only:
            design_path = change_path / "design.md"
            design_path.write_text(change.design_notes, encoding="utf-8")

        # 保存规范增量
        if change.spec_deltas and not task_progress_only:
            for delta in change.spec_deltas:
                delta_path = change_path / "specs" / delta.spec_name / "spec.md"
                delta_path.parent.mkdir(parents=True, exist_ok=True)
                delta_path.write_text(delta.to_markdown(), encoding="utf-8")

        # 保存元数据
        meta_path = change_path / "change.yaml"
        with open(meta_path, "w", encoding="utf-8") as f:
            yaml.dump(
                {
                    "id": change.id,
                    "title": change.title,
                    "status": change.status.value,
                    "created_at": change.created_at.isoformat(),
                    "updated_at": change.updated_at.isoformat(),
                },
                f,
                allow_unicode=True,
            )

    def list_changes(self, status: ChangeStatus | None = None) -> list[Change]:
        """列出所有变更"""
        if not self.changes_dir.exists():
            return []

        changes = []
        for d in self.changes_dir.iterdir():
            if d.is_dir() and not d.name.startswith("."):
                change = self.load_change(d.name)
                if change and (status is None or change.status == status):
                    changes.append(change)

        return sorted(changes, key=lambda c: self._normalize_datetime(c.created_at), reverse=True)

    def delete_change(self, change_id: str):
        """删除变更"""
        change_path = self.get_change_path(change_id)
        if change_path.exists():
            import shutil

            shutil.rmtree(change_path)

    def archive_change(self, change_id: str, spec_manager: SpecManager):
        """Preflight, then merge/move with guarded rollback for caught failures.

        This is not crash recovery. A rollback that encounters later bytes retains
        its original backups and blocks retries instead of overwriting those bytes.
        A successful Change may carry _archive_cleanup_pending for callers to report;
        cleanup failures never turn an already committed archive into a failed save.
        """
        from ..integrations.dsh_plugin_bridge import _bound_progress_context, _progress_bytes

        if spec_manager.project_dir != self.project_dir:
            raise ValueError("归档规范与变更必须属于同一项目。")
        source = self.get_change_path(change_id)
        destination = self.changes_dir.parent / "archive" / change_id
        with StateStore(self.project_dir).exclusive_commit():
            ensure_plain_path(destination)
            if destination.exists():
                raise ValueError("归档目标已存在，不能重复合并。")
            pending = list(destination.parent.glob(f".archive-rollback-{change_id}-*"))
            if pending:
                raise ValueError(
                    f"归档回退尚未完成或备份清理状态未核清，保留备份并阻断重试：{pending}"
                )
            change = self.load_change(change_id)
            if change is None:
                raise FileNotFoundError(f"变更不存在: {change_id}")
            bound = _bound_progress_context(self, change)
            original = self._change_snapshot(change_id)
            if self._fingerprints(original) != getattr(change, "_loaded_files", None):
                raise ValueError("归档保护检查后变更已改变，请重新加载。")
            before: dict[Path, bytes | None] = {}
            targets: dict[Path, bytes] = {}
            specs: dict[str, Spec] = {}
            for delta in change.spec_deltas:
                path = spec_manager.get_spec_path(delta.spec_name)
                ensure_plain_path(path)
                if path not in before:
                    before[path] = path.read_bytes() if path.exists() else None
                    original_spec = before[path]
                    specs[delta.spec_name] = (
                        spec_manager._parse_spec(delta.spec_name, original_spec.decode("utf-8"))
                        if original_spec is not None
                        else Spec(
                            name=delta.spec_name, title=delta.spec_name.replace("-", " ").title()
                        )
                    )
                spec = specs[delta.spec_name]
                if delta.delta_type == DeltaType.ADDED:
                    spec.requirements.extend(delta.requirements)
                elif delta.delta_type == DeltaType.MODIFIED:
                    for new_req in delta.requirements:
                        for i, existing in enumerate(spec.requirements):
                            if existing.name == new_req.name:
                                spec.requirements[i] = new_req
                                break
                        else:
                            spec.requirements.append(new_req)
                elif delta.delta_type == DeltaType.REMOVED:
                    spec.requirements = [
                        req
                        for req in spec.requirements
                        if req.name not in {r.name for r in delta.requirements}
                    ]
                targets[path] = spec.to_markdown().encode("utf-8")
            meta_path = source / "change.yaml"
            before[meta_path] = original.get("change.yaml")
            now = datetime.now(timezone.utc).isoformat()
            original_meta = before[meta_path]
            metadata = (yaml.safe_load(original_meta) or {}) if original_meta else {}
            if not isinstance(metadata, dict):
                raise ValueError("归档元数据必须是可解析的 YAML 映射。")
            expected_metadata = {**metadata, "status": "archived", "updated_at": now}
            if bound is not None and original_meta is not None:
                targets[meta_path] = _progress_bytes(
                    "change.yaml", original_meta, {"status": "archived", "updated_at": now}
                )
            else:
                expected_metadata.update(
                    id=change.id,
                    title=change.title,
                    created_at=metadata.get("created_at", change.created_at.isoformat()),
                )
                targets[meta_path] = yaml.safe_dump(expected_metadata, allow_unicode=True).encode(
                    "utf-8"
                )
            parsed_target = yaml.safe_load(targets[meta_path])
            if (
                not isinstance(parsed_target, dict)
                or parsed_target.get("id") != change.id
                or parsed_target.get("status") != "archived"
                or yaml.safe_dump(parsed_target) != yaml.safe_dump(expected_metadata)
            ):
                raise ValueError("归档元数据目标未通过语义校验，不写入主规范。")
            if self._change_snapshot(change_id) != original:
                raise ValueError("归档预检期间变更已改变，请重新加载。")
            for path, data in before.items():
                if (path.read_bytes() if path.exists() else None) != data:
                    raise ValueError("归档预检期间主规范已改变，请重试。")
            destination.parent.mkdir(parents=True, exist_ok=True)
            prepared = Path(
                tempfile.mkdtemp(prefix=f".archive-preparing-{change_id}-", dir=destination.parent)
            )
            backup = prepared.with_name(
                prepared.name.replace(".archive-preparing-", ".archive-rollback-", 1)
            )
            originals = {
                path.relative_to(self.project_dir).as_posix(): data
                for path, data in before.items()
                if data is not None
            }
            # Preparation leftovers have never contained pending business writes.
            # Only a complete, verified backup becomes a rollback blocker.
            try:
                for name, data in originals.items():
                    saved = prepared / name
                    saved.parent.mkdir(parents=True, exist_ok=True)
                    saved.write_bytes(data)
                self._check_archive_backup(prepared, originals)
                if backup.exists():
                    raise ValueError("本次归档备份目标已存在，保留现场。")
                os.rename(prepared, backup)
            except Exception as failure:
                owned = backup if not prepared.exists() and backup.exists() else prepared
                cleanup = self._cleanup_archive_backup(owned, prepared, originals, partial=True)
                if cleanup:
                    raise RuntimeError(
                        f"归档未开始，业务文件未改；准备备份清理待做：{cleanup}"
                    ) from failure
                raise
            attempted: list[Path] = []
            expected_change = {**original, "change.yaml": targets[meta_path]}
            try:
                for path, data in targets.items():
                    if self._change_snapshot(change_id) != original:
                        raise ValueError("归档期间变更已改变，不能继续合并。")
                    attempted.append(path)
                    atomic_write(path, data, expected=before[path], check_current=True)
                    if path == meta_path:
                        original = expected_change
                if self._change_snapshot(change_id) != expected_change:
                    raise ValueError("归档移动前变更已改变。")
                for path, data in targets.items():
                    if path.read_bytes() != data:
                        raise ValueError("归档移动前主规范已改变。")
                os.rename(source, destination)
            except Exception as failure:
                rollback_errors = []
                try:
                    if not source.exists() and destination.exists():
                        archived = {
                            p.relative_to(destination).as_posix(): p.read_bytes()
                            for p in destination.rglob("*")
                            if p.is_file()
                        }
                        if archived != expected_change:
                            raise ValueError("归档目录出现后来内容。")
                        os.rename(destination, source)
                    if not source.exists():
                        raise ValueError("变更目录位置不确定。")
                except Exception as exc:
                    rollback_errors.append(str(exc))
                for path in reversed(attempted):
                    try:
                        actual = path.read_bytes() if path.exists() else None
                        if actual == before[path]:
                            continue
                        if actual != targets[path] or (path == meta_path and not source.exists()):
                            raise ValueError(f"保留后来内容: {path}")
                        if before[path] is None:
                            path.unlink()
                        else:
                            previous_bytes = before[path]
                            assert previous_bytes is not None
                            atomic_write(path, previous_bytes, expected=actual, check_current=True)
                    except Exception as exc:
                        rollback_errors.append(str(exc))
                if rollback_errors:
                    raise RuntimeError(
                        f"归档回退受阻，备份保留于 {backup}: {'; '.join(rollback_errors)}"
                    ) from failure
                cleanup = self._cleanup_archive_backup(backup, prepared, originals)
                if cleanup:
                    raise RuntimeError(
                        f"归档未提交，业务文件已回退；备份清理待做：{cleanup}"
                    ) from failure
                raise
            change.status = ChangeStatus.ARCHIVED
            cleanup = self._cleanup_archive_backup(backup, prepared, originals)
            if cleanup:
                setattr(change, "_archive_cleanup_pending", cleanup)
            return change

    def _check_archive_backup(
        self, backup: Path, originals: dict[str, bytes], *, partial: bool = False
    ) -> None:
        """Verify this call's exact temporary path and bytes before touching it."""
        ensure_plain_path(backup)
        archive = self.changes_dir.parent / "archive"
        if backup.resolve().parent != archive.resolve():
            raise ValueError("归档备份位置变化，保留现场。")
        allowed_dirs = {p.as_posix() for name in originals for p in Path(name).parents}
        actual = {}
        for path in backup.rglob("*"):
            ensure_plain_path(path)
            name = path.relative_to(backup).as_posix()
            if path.is_file():
                actual[name] = path.read_bytes()
            elif name not in allowed_dirs:
                raise ValueError("归档备份出现后来目录，保留现场。")
        if partial:
            valid = all(
                name in originals and originals[name].startswith(data)
                for name, data in actual.items()
            )
        else:
            valid = actual == originals
        if not valid:
            raise ValueError("归档备份出现后来内容，保留现场。")

    def _cleanup_archive_backup(
        self, backup: Path, prepared: Path, originals: dict[str, bytes], *, partial: bool = False
    ) -> str:
        """Retire only a verified, no-longer-needed backup; return cleanup information."""
        current = backup
        removal_started = False
        try:
            self._check_archive_backup(current, originals, partial=partial)
            if current != prepared:
                ensure_plain_path(prepared)
                if prepared.exists():
                    raise ValueError("原准备路径出现后来内容，保留备份。")
                os.rename(current, prepared)
                current = prepared
            self._check_archive_backup(current, originals, partial=partial)
            removal_started = True
            shutil.rmtree(current)
        except Exception as exc:
            # A rename/removal can have completed before a caught I/O error.
            try:
                if not current.exists() and current == backup and prepared.exists():
                    current = prepared
                if not current.exists():
                    return ""
            except Exception as check_error:
                return f"{current} / {prepared}（{exc}；清理位置未能核实：{check_error}）"
            if not removal_started:
                try:
                    # A failed retirement need not leave a false rollback blocker.
                    # This call knows the business is safe; verify again before removal.
                    self._check_archive_backup(current, originals, partial=partial)
                    shutil.rmtree(current)
                    return ""
                except Exception as cleanup_error:
                    return f"{current}（{exc}；清理仍失败：{cleanup_error}）"
            return f"{current}（{exc}）"
        return ""

    def _parse_proposal(self, content: str) -> Proposal:
        """解析提案"""
        lines = content.split("\n")
        proposal = Proposal(title="", description="")

        current_section = None
        for line in lines:
            if line.startswith("## "):
                current_section = line[3:].lower()
            elif current_section == "description" and line.strip():
                proposal.description += line.strip() + "\n"
            elif current_section == "motivation" and line.strip():
                proposal.motivation += line.strip() + "\n"
            elif current_section == "impact" and line.strip():
                proposal.impact += line.strip() + "\n"
            elif line.startswith("# ") and not proposal.title:
                proposal.title = line[2:].strip()

        proposal.description = proposal.description.strip()
        proposal.motivation = proposal.motivation.strip()
        proposal.impact = proposal.impact.strip()
        return proposal

    def _normalize_datetime(self, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    def _parse_tasks(self, content: str) -> list[Task]:
        """解析任务"""
        tasks: list[Task] = []
        current_task: Task | None = None
        task_pattern = re.compile(
            r"^-\s*\[(?P<marker>[ xX~_])\]\s+\*\*(?P<id>[^:]+):\s*(?P<title>.*?)\*\*\s*$"
        )
        fallback_pattern = re.compile(
            r"^-\s*\[(?P<marker>[ xX~_])\]\s+(?P<id>\d+(?:\.\d+)*)\s*:?\s*(?P<title>.+)$"
        )

        for line in content.split("\n"):
            stripped = line.strip()
            if not stripped:
                continue

            task_match = task_pattern.match(stripped) or fallback_pattern.match(stripped)
            if task_match:
                if current_task:
                    tasks.append(current_task)
                marker = task_match.group("marker")
                status = {
                    " ": TaskStatus.PENDING,
                    "~": TaskStatus.IN_PROGRESS,
                    "x": TaskStatus.COMPLETED,
                    "X": TaskStatus.COMPLETED,
                    "_": TaskStatus.SKIPPED,
                }.get(marker, TaskStatus.PENDING)
                current_task = Task(
                    id=task_match.group("id").strip(),
                    title=task_match.group("title").strip(),
                    status=status,
                )
                continue

            if current_task is None or not stripped.startswith("-"):
                continue

            detail = stripped[1:].strip()
            detail_lower = detail.lower()
            if detail_lower.startswith("refs:"):
                refs_part = detail.split(":", 1)[1].strip() if ":" in detail else ""
                refs = [
                    token.strip().strip("`")
                    for token in refs_part.split(",")
                    if token.strip().strip("`")
                ]
                current_task.spec_refs = refs
                continue

            if detail_lower.startswith("depends on:"):
                depends_part = detail.split(":", 1)[1].strip() if ":" in detail else ""
                dependencies = [token.strip() for token in depends_part.split(",") if token.strip()]
                current_task.dependencies = dependencies
                continue

            if detail_lower.startswith("assigned to:"):
                current_task.assigned_to = detail.split(":", 1)[1].strip() if ":" in detail else ""
                continue

            if current_task.description:
                current_task.description = f"{current_task.description}\n{detail}"
            else:
                current_task.description = detail

        if current_task:
            tasks.append(current_task)

        return tasks

    def _format_tasks(self, tasks: list[Task]) -> str:
        """格式化任务为 Markdown"""
        lines = ["# Tasks", ""]
        groups: dict[str, list[Task]] = {}
        for task in tasks:
            group = task.id.split(".")[0]
            if group not in groups:
                groups[group] = []
            groups[group].append(task)

        def _group_sort_key(value: str) -> tuple[int, int | str]:
            if value.isdigit():
                return (0, int(value))
            return (1, value)

        for group in sorted(groups.keys(), key=_group_sort_key):
            group_name = {
                "1": "1. Planning",
                "2": "2. Frontend",
                "3": "3. Backend",
                "4": "4. Integration & Quality",
                "5": "5. Testing",
                "6": "6. Documentation",
            }.get(group, f"{group}. Other")
            lines.append(f"## {group_name}")
            lines.append("")
            for task in groups[group]:
                lines.append(task.to_markdown())
            lines.append("")

        return "\n".join(lines)

    def _parse_spec_deltas(self, specs_dir: Path) -> list[SpecDelta]:
        """解析规范增量"""
        deltas = []
        for spec_dir in specs_dir.iterdir():
            if spec_dir.is_dir():
                spec_path = spec_dir / "spec.md"
                if spec_path.exists():
                    content = spec_path.read_text(encoding="utf-8")
                    # 解析增量类型
                    delta_type = DeltaType.ADDED
                    for line in content.split("\n"):
                        if line.startswith("## ADDED"):
                            delta_type = DeltaType.ADDED
                            break
                        elif line.startswith("## MODIFIED"):
                            delta_type = DeltaType.MODIFIED
                            break
                        elif line.startswith("## REMOVED"):
                            delta_type = DeltaType.REMOVED
                            break

                    requirements: list[Requirement] = []
                    current_req: Requirement | None = None
                    current_scenario: Scenario | None = None

                    for raw_line in content.split("\n"):
                        line = raw_line.strip()
                        if line.startswith("### Requirement:"):
                            if current_req:
                                requirements.append(current_req)
                            req_name = line[len("### Requirement:") :].strip()
                            current_req = Requirement(name=req_name)
                            current_scenario = None
                            continue

                        if current_req is None:
                            continue

                        if line.startswith(("SHALL ", "MUST ", "SHOULD ", "MAY ")):
                            parts = line.split(" ", 1)
                            current_req.keyword = parts[0]
                            current_req.description = parts[1] if len(parts) > 1 else ""
                            continue

                        if line.startswith("#### Scenario"):
                            current_scenario = Scenario()
                            current_req.scenarios.append(current_scenario)
                            continue

                        if line.startswith("- GIVEN"):
                            if current_scenario is None:
                                current_scenario = Scenario()
                                current_req.scenarios.append(current_scenario)
                            current_scenario.given = line[len("- GIVEN") :].strip()
                            continue

                        if line.startswith("- WHEN"):
                            if current_scenario is None:
                                current_scenario = Scenario()
                                current_req.scenarios.append(current_scenario)
                            current_scenario.when = line[len("- WHEN") :].strip()
                            continue

                        if line.startswith("- THEN"):
                            if current_scenario is None:
                                current_scenario = Scenario()
                                current_req.scenarios.append(current_scenario)
                            current_scenario.then = line[len("- THEN") :].strip()
                            continue

                    if current_req:
                        requirements.append(current_req)

                    deltas.append(
                        SpecDelta(
                            spec_name=spec_dir.name,
                            delta_type=delta_type,
                            description="",
                            requirements=requirements,
                        )
                    )

        return deltas

    # ------------------------------------------------------------------
    # Spec Template Differentiation
    # ------------------------------------------------------------------

    SPEC_TEMPLATES: dict[str, dict[str, str]] = {
        "feature": {
            "title_prefix": "Feature",
            "sections": (
                "## Description\n\n"
                "Describe the new feature and its user-facing value.\n\n"
                "## Motivation\n\n"
                "Why is this feature needed? What problem does it solve?\n\n"
                "## Impact\n\n"
                "Which modules / APIs / UI pages will be affected?\n\n"
                "## Acceptance Criteria\n\n"
                "- [ ] Criterion 1\n"
                "- [ ] Criterion 2\n\n"
                "## Tasks\n\n"
                "- [ ] Design\n"
                "- [ ] Implementation\n"
                "- [ ] Testing\n"
                "- [ ] Documentation\n"
            ),
        },
        "bugfix": {
            "title_prefix": "Bugfix",
            "sections": (
                "## Bug Description\n\n"
                "Describe the incorrect behavior.\n\n"
                "## Steps to Reproduce\n\n"
                "1. Step one\n"
                "2. Step two\n\n"
                "## Expected Behavior\n\n"
                "What should happen instead.\n\n"
                "## Root Cause Analysis\n\n"
                "Preliminary analysis of the root cause.\n\n"
                "## Fix Plan\n\n"
                "- [ ] Identify affected code paths\n"
                "- [ ] Implement fix\n"
                "- [ ] Add regression test\n"
                "- [ ] Verify in staging\n"
            ),
        },
        "refactor": {
            "title_prefix": "Refactor",
            "sections": (
                "## Refactoring Scope\n\n"
                "What code / modules will be restructured?\n\n"
                "## Motivation\n\n"
                "Why is this refactoring necessary? (tech debt, performance, maintainability)\n\n"
                "## Constraints\n\n"
                "- No functional behavior change\n"
                "- All existing tests must pass\n\n"
                "## Plan\n\n"
                "- [ ] Audit current code structure\n"
                "- [ ] Design target structure\n"
                "- [ ] Incremental migration steps\n"
                "- [ ] Validate with existing test suite\n"
            ),
        },
        "migration": {
            "title_prefix": "Migration",
            "sections": (
                "## Migration Target\n\n"
                "What is being migrated (framework, database, API version, etc.)?\n\n"
                "## Current State\n\n"
                "Describe the current setup and version.\n\n"
                "## Target State\n\n"
                "Describe the desired setup and version.\n\n"
                "## Rollback Plan\n\n"
                "How to revert if migration fails.\n\n"
                "## Steps\n\n"
                "- [ ] Backup current state\n"
                "- [ ] Run migration in staging\n"
                "- [ ] Validate data integrity\n"
                "- [ ] Deploy to production\n"
                "- [ ] Monitor for 24h\n"
            ),
        },
    }

    def create_change_from_template(
        self,
        change_id: str,
        title: str,
        template_type: str = "feature",
    ) -> Change:
        """根据类型模板创建变更提案"""
        template = self.SPEC_TEMPLATES.get(template_type, self.SPEC_TEMPLATES["feature"])
        prefix = template["title_prefix"]
        full_title = f"[{prefix}] {title}" if not title.startswith(f"[{prefix}]") else title

        proposal = Proposal(
            title=full_title,
            description=f"Auto-generated {template_type} proposal for: {title}",
        )

        change = Change(
            id=change_id,
            title=full_title,
            status=ChangeStatus.DRAFT,
            proposal=proposal,
        )

        # Save with template content
        change_path = self.get_change_path(change_id)
        change_path.mkdir(parents=True, exist_ok=True)

        proposal_path = change_path / "proposal.md"
        proposal_path.write_text(
            f"# {full_title}\n\n{template['sections']}",
            encoding="utf-8",
        )

        self.save_change(change)
        return change

    # ------------------------------------------------------------------
    # Spec Dependency Analysis
    # ------------------------------------------------------------------

    def analyze_dependencies(self) -> dict[str, object]:
        """
        分析所有变更之间的依赖关系。

        检查 tasks.md 中的 'Depends on:' 声明以及 spec_refs 交叉引用，
        构建依赖图并检测循环依赖。

        Returns:
            包含依赖图和问题列表的字典
        """
        changes = self.list_changes()
        dependency_graph: dict[str, list[str]] = {}
        reverse_deps: dict[str, list[str]] = {}
        issues: list[dict[str, str]] = []

        for change in changes:
            change_deps: set[str] = set()

            # Extract dependencies from tasks
            for task in change.tasks:
                for dep in task.dependencies:
                    # Deps may reference task IDs from other changes
                    dep_stripped = dep.strip()
                    if dep_stripped:
                        change_deps.add(dep_stripped)

            # Extract dependencies from spec deltas (cross-references)
            for delta in change.spec_deltas:
                for req in delta.requirements:
                    for scenario in req.scenarios:
                        given = (scenario.given or "").lower()
                        if "depends on" in given or "requires" in given:
                            # Try to extract referenced change/spec
                            for other in changes:
                                if other.id != change.id and other.id in given:
                                    change_deps.add(other.id)

            dependency_graph[change.id] = sorted(change_deps)

            for dep_id in change_deps:
                if dep_id not in reverse_deps:
                    reverse_deps[dep_id] = []
                reverse_deps[dep_id].append(change.id)

        # Detect circular dependencies
        visited: set[str] = set()
        rec_stack: set[str] = set()

        def _has_cycle(node: str, path: list[str]) -> list[str] | None:
            visited.add(node)
            rec_stack.add(node)
            for neighbor in dependency_graph.get(node, []):
                if neighbor in dependency_graph:  # Only check known changes
                    if neighbor not in visited:
                        result = _has_cycle(neighbor, path + [neighbor])
                        if result:
                            return result
                    elif neighbor in rec_stack:
                        return path + [neighbor]
            rec_stack.discard(node)
            return None

        for change_id in dependency_graph:
            if change_id not in visited:
                cycle = _has_cycle(change_id, [change_id])
                if cycle:
                    issues.append(
                        {
                            "severity": "high",
                            "message": f"循环依赖: {' -> '.join(cycle)}",
                            "fix": "移除或重构循环引用中的某个依赖",
                        }
                    )

        # Check for missing dependencies
        all_change_ids = {c.id for c in changes}
        all_task_ids: set[str] = set()
        for change in changes:
            for task in change.tasks:
                all_task_ids.add(task.id)

        for change_id, deps in dependency_graph.items():
            for dep in deps:
                if dep not in all_change_ids and dep not in all_task_ids:
                    issues.append(
                        {
                            "severity": "medium",
                            "message": f"变更 '{change_id}' 依赖未知的 '{dep}'",
                            "fix": f"确认 '{dep}' 是否存在，或移除该依赖声明",
                        }
                    )

        return {
            "dependency_graph": {k: v for k, v in dependency_graph.items() if v},
            "reverse_dependencies": reverse_deps,
            "issues": issues,
            "total_changes": len(changes),
            "changes_with_deps": len([v for v in dependency_graph.values() if v]),
        }

    # ------------------------------------------------------------------
    # Spec Time Estimation
    # ------------------------------------------------------------------

    COMPLEXITY_HOURS: dict[str, dict[str, float]] = {
        "planning": {"low": 1.0, "medium": 2.0, "high": 4.0},
        "frontend": {"low": 2.0, "medium": 6.0, "high": 16.0},
        "backend": {"low": 2.0, "medium": 8.0, "high": 20.0},
        "integration": {"low": 1.0, "medium": 3.0, "high": 8.0},
        "testing": {"low": 1.0, "medium": 4.0, "high": 10.0},
        "documentation": {"low": 0.5, "medium": 1.5, "high": 3.0},
    }

    def estimate_change_effort(self, change_id: str) -> dict[str, object]:
        """
        基于任务复杂度给出粗略工时估算。

        通过分析任务数量、任务分组（前端/后端/测试等）和描述关键词推断复杂度。

        Args:
            change_id: 变更 ID

        Returns:
            包含工时估算详情的字典
        """
        change = self.load_change(change_id)
        if not change:
            return {"error": f"变更不存在: {change_id}"}

        estimates: list[dict[str, object]] = []
        total_hours = 0.0

        group_map: dict[str, str] = {
            "1": "planning",
            "2": "frontend",
            "3": "backend",
            "4": "integration",
            "5": "testing",
            "6": "documentation",
        }

        for task in change.tasks:
            group_key = task.id.split(".")[0]
            category = group_map.get(group_key, "integration")

            # Estimate complexity from task attributes
            complexity = self._estimate_task_complexity(task)
            hours = self.COMPLEXITY_HOURS.get(category, self.COMPLEXITY_HOURS["integration"])[
                complexity
            ]

            # Adjust for dependencies
            if task.dependencies:
                hours *= 1.2  # 20% overhead for coordination

            estimates.append(
                {
                    "task_id": task.id,
                    "title": task.title,
                    "category": category,
                    "complexity": complexity,
                    "estimated_hours": round(hours, 1),
                    "status": task.status.value,
                }
            )
            total_hours += hours

        # Add buffer (15% for unknowns)
        buffer_hours = total_hours * 0.15
        grand_total = total_hours + buffer_hours

        # Group by category
        by_category: dict[str, float] = {}
        for est in estimates:
            cat = str(est["category"])
            estimated_hours = cast(float, est["estimated_hours"])
            by_category[cat] = by_category.get(cat, 0.0) + estimated_hours

        return {
            "change_id": change_id,
            "title": change.title,
            "task_count": len(change.tasks),
            "estimates": estimates,
            "by_category": {k: round(v, 1) for k, v in by_category.items()},
            "subtotal_hours": round(total_hours, 1),
            "buffer_hours": round(buffer_hours, 1),
            "total_hours": round(grand_total, 1),
            "estimated_days": round(grand_total / 8, 1),
            "confidence": (
                "low" if len(change.tasks) < 3 else "medium" if len(change.tasks) < 10 else "high"
            ),
        }

    def _estimate_task_complexity(self, task: Task) -> str:
        """根据任务描述和引用推断复杂度"""
        desc = (task.description or "").lower() + " " + task.title.lower()
        high_keywords = [
            "migration",
            "架构",
            "重构",
            "database",
            "security",
            "认证",
            "auth",
            "payment",
            "支付",
            "integration",
            "集成",
            "performance",
            "性能",
            "deployment",
            "部署",
            "infra",
            "基础设施",
        ]
        medium_keywords = [
            "api",
            "接口",
            "component",
            "组件",
            "page",
            "页面",
            "form",
            "表单",
            "crud",
            "list",
            "列表",
            "filter",
            "筛选",
            "search",
            "搜索",
        ]

        if any(kw in desc for kw in high_keywords):
            return "high"
        if any(kw in desc for kw in medium_keywords):
            return "medium"
        if task.spec_refs and len(task.spec_refs) > 2:
            return "high"
        return "low"

    # ------------------------------------------------------------------
    # Spec Change Impact Analysis
    # ------------------------------------------------------------------

    def analyze_change_impact(self, change_id: str) -> dict[str, object]:
        """
        分析变更对现有代码和其他变更的影响。

        检查 spec deltas 涉及的规范、任务中引用的文件路径，
        以及与其他活跃变更之间的潜在冲突。

        Args:
            change_id: 变更 ID

        Returns:
            包含影响分析结果的字典
        """
        change = self.load_change(change_id)
        if not change:
            return {"error": f"变更不存在: {change_id}"}

        affected_specs: list[str] = []
        affected_files: list[str] = []
        affected_modules: set[str] = set()
        potential_conflicts: list[dict[str, str]] = []

        # 1. Analyze spec delta impact
        spec_manager = SpecManager(self.project_dir)
        for delta in change.spec_deltas:
            affected_specs.append(delta.spec_name)
            existing_spec = spec_manager.load_spec(delta.spec_name)
            if existing_spec:
                if delta.delta_type == DeltaType.MODIFIED:
                    for req in delta.requirements:
                        for existing_req in existing_spec.requirements:
                            if existing_req.name == req.name:
                                affected_modules.add(f"spec:{delta.spec_name}/{req.name}")
                elif delta.delta_type == DeltaType.REMOVED:
                    for req in delta.requirements:
                        affected_modules.add(f"spec:{delta.spec_name}/{req.name} (REMOVED)")

        # 2. Analyze task references
        for task in change.tasks:
            for ref in task.spec_refs:
                affected_files.append(ref)
                # Infer module from file path
                parts = ref.replace("\\", "/").split("/")
                for part in parts:
                    if part in ("src", "lib", "app", "components", "pages", "routes", "services"):
                        idx = parts.index(part)
                        if idx + 1 < len(parts):
                            affected_modules.add(parts[idx + 1])

        # 3. Check for conflicts with other active changes
        all_changes = self.list_changes()
        for other in all_changes:
            if other.id == change_id:
                continue
            if other.status in (ChangeStatus.ARCHIVED,):
                continue

            # Check spec overlap
            other_specs = {d.spec_name for d in other.spec_deltas}
            overlap = set(affected_specs) & other_specs
            if overlap:
                potential_conflicts.append(
                    {
                        "change_id": other.id,
                        "title": other.title,
                        "conflict_type": "spec_overlap",
                        "details": f"共同修改的规范: {', '.join(overlap)}",
                    }
                )

            # Check file reference overlap
            other_files = set()
            for task in other.tasks:
                other_files.update(task.spec_refs)
            file_overlap = set(affected_files) & other_files
            if file_overlap:
                potential_conflicts.append(
                    {
                        "change_id": other.id,
                        "title": other.title,
                        "conflict_type": "file_overlap",
                        "details": f"共同引用的文件: {', '.join(list(file_overlap)[:5])}",
                    }
                )

        # 4. Risk assessment
        risk_factors: list[str] = []
        risk_level = "low"

        if len(change.spec_deltas) > 3:
            risk_factors.append(f"涉及 {len(change.spec_deltas)} 个规范变更，范围较大")
            risk_level = "medium"

        has_removal = any(d.delta_type == DeltaType.REMOVED for d in change.spec_deltas)
        if has_removal:
            risk_factors.append("包含规范删除操作，可能影响下游依赖")
            risk_level = "high"

        if potential_conflicts:
            risk_factors.append(f"与 {len(potential_conflicts)} 个活跃变更存在潜在冲突")
            risk_level = "high" if len(potential_conflicts) > 2 else "medium"

        if len(change.tasks) > 15:
            risk_factors.append(f"包含 {len(change.tasks)} 个任务，变更粒度较大，建议拆分")

        return {
            "change_id": change_id,
            "title": change.title,
            "risk_level": risk_level,
            "risk_factors": risk_factors,
            "affected_specs": affected_specs,
            "affected_files": affected_files,
            "affected_modules": sorted(affected_modules),
            "potential_conflicts": potential_conflicts,
            "spec_deltas_summary": [
                {
                    "spec": d.spec_name,
                    "type": d.delta_type.value,
                    "requirements_count": len(d.requirements),
                }
                for d in change.spec_deltas
            ],
            "task_count": len(change.tasks),
            "completed_tasks": len([t for t in change.tasks if t.status == TaskStatus.COMPLETED]),
        }
