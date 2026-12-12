"""Security and identity parity tests for bounded Git reads in the DSH bridge."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from fundev.extensions import evidence
from fundev.integrations import dsh_plugin_bridge as bridge


def _git(project: Path, *args: str) -> None:
    subprocess.run(
        ["git", *args],
        cwd=project,
        check=True,
        capture_output=True,
        env={
            **os.environ,
            "GIT_AUTHOR_NAME": "Fixture",
            "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
            "GIT_COMMITTER_NAME": "Fixture",
            "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
        },
    )


def _repository(root: Path) -> Path:
    project = root / "repository"
    project.mkdir(parents=True)
    _git(project, "init", "-q")
    (project / "tracked.txt").write_text("initial\n", encoding="utf-8")
    _git(project, "add", "--", "tracked.txt")
    _git(project, "commit", "-q", "-m", "fixture")
    return project


def _operation(command: list[str]) -> str:
    index = 1
    while index < len(command) and command[index] == "-c":
        index += 2
    return command[index]


def test_complete_git_snapshot_uses_only_fixed_reads_and_cannot_be_broadened(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = _repository(tmp_path)
    (project / "tracked.txt").write_text("changed\n", encoding="utf-8")
    (project / "untracked.txt").write_text("new\n", encoding="utf-8")
    calls: list[list[str]] = []
    original = evidence.subprocess.run

    def record(command, *args, **kwargs):  # noqa: ANN001, ANN202
        calls.append(list(command))
        return original(command, *args, **kwargs)

    monkeypatch.setattr(evidence.subprocess, "run", record)
    candidate = evidence.capture_complete_git_candidate_identity(project)
    assert candidate is not None and candidate.head_sha
    assert calls
    assert {_operation(command) for command in calls} <= {"rev-parse", "diff", "ls-files"}

    other = _repository(tmp_path / "other")
    with evidence.read_only_candidate_snapshot(project, candidate):
        monkeypatch.setattr(
            evidence,
            "_git_bytes",
            lambda *args, **kwargs: (_ for _ in ()).throw(
                AssertionError("request-scoped reuse must not invoke Git again")
            ),
        )
        assert evidence.build_candidate_identity(project) is candidate
        with pytest.raises(ValueError, match="范围"):
            evidence.build_candidate_identity(other)
        with pytest.raises(ValueError, match="范围"):
            evidence.build_candidate_identity(project, base_sha="another-base")
        with pytest.raises(ValueError, match="范围"):
            evidence.build_candidate_identity(project, file_manifest={})
        with pytest.raises(ValueError, match="嵌套"):
            evidence.capture_complete_git_candidate_identity(project)


def test_capture_is_limited_to_read_only_requests_with_runtime_evidence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    output = tmp_path / "output"
    output.mkdir()
    calls: list[Path] = []
    monkeypatch.setattr(
        bridge,
        "capture_complete_git_candidate_identity",
        lambda project: calls.append(project) or object(),
    )
    for op in ("start", "spec", "review", "confirm-preview"):
        assert bridge._capture_read_only_git_candidate(tmp_path, op) is None
    assert bridge._capture_read_only_git_candidate(tmp_path, "inspect") is None
    assert calls == []
    (output / "dsh-fixture-frontend-runtime.json").write_text("{}", encoding="utf-8")
    for op in ("inspect", "instructions"):
        assert bridge._capture_read_only_git_candidate(tmp_path, op) is not None
    assert calls == [tmp_path, tmp_path]


def test_restricted_worker_still_denies_new_git_subprocess(tmp_path: Path) -> None:
    script = """
import json,subprocess,sys
from pathlib import Path
from fundev.integrations.dsh_plugin_bridge import _restrict_worker
root=Path(sys.argv[1]).resolve()
_restrict_worker(root,writable=False)
try:
    subprocess.run(['git','--version'],cwd=root,capture_output=True)
except PermissionError:
    print(json.dumps({'denied':True}))
else:
    raise SystemExit('restricted worker unexpectedly spawned Git')
"""
    completed = subprocess.run(
        [sys.executable, "-I", "-B", "-c", script, str(tmp_path)],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    )
    assert json.loads(completed.stdout) == {"denied": True}


@pytest.mark.parametrize("staged", [False, True], ids=["worktree", "staged"])
def test_snapshot_never_executes_repository_textconv(tmp_path: Path, staged: bool) -> None:
    project = _repository(tmp_path)
    driver = tmp_path / "textconv_driver.py"
    sentinel = tmp_path / "textconv-invoked"
    driver.write_text(
        "from pathlib import Path\n"
        f"Path({str(sentinel)!r}).write_text('executed', encoding='utf-8')\n"
        "print('converted')\n",
        encoding="utf-8",
    )
    (project / "payload.bin").write_bytes(b"\x00\x01initial")
    (project / ".gitattributes").write_text("payload.bin diff=fixture\n", encoding="utf-8")
    _git(project, "add", "--", "payload.bin", ".gitattributes")
    _git(project, "commit", "-q", "-m", "add binary fixture")
    _git(project, "config", "diff.fixture.binary", "true")
    command = f'"{Path(sys.executable).as_posix()}" "{driver.as_posix()}"'
    _git(project, "config", "diff.fixture.textconv", command)

    (project / "payload.bin").write_bytes(b"\x00\x01changed")
    if staged:
        _git(project, "add", "--", "payload.bin")
    control = [
        "git",
        "diff",
        *(["--cached"] if staged else []),
        "--binary",
        "--no-ext-diff",
        "--",
        ".",
    ]
    subprocess.run(control, cwd=project, check=True, capture_output=True)
    assert sentinel.exists(), "the unprotected control must execute textconv"
    sentinel.unlink()

    candidate = evidence.capture_complete_git_candidate_identity(project)

    assert candidate is not None and candidate.head_sha
    assert not sentinel.exists(), "read-only snapshot must never execute repository textconv"


def test_snapshot_never_executes_repository_fsmonitor(tmp_path: Path) -> None:
    project = _repository(tmp_path)
    hook = tmp_path / "fsmonitor_hook.py"
    sentinel = tmp_path / "fsmonitor-invoked"
    hook.write_text(
        "from pathlib import Path\n"
        f"Path({str(sentinel)!r}).write_text('executed', encoding='utf-8')\n",
        encoding="utf-8",
    )
    command = f'"{Path(sys.executable).as_posix()}" "{hook.as_posix()}"'
    _git(project, "config", "core.fsmonitor", command)
    (project / "tracked.txt").write_text("changed\n", encoding="utf-8")

    subprocess.run(["git", "status", "--short"], cwd=project, check=False, capture_output=True)
    assert sentinel.exists(), "the unprotected control must execute the fsmonitor hook"
    sentinel.unlink()

    candidate = evidence.capture_complete_git_candidate_identity(project)

    assert candidate is not None and candidate.head_sha
    assert not sentinel.exists(), "read-only snapshot must never execute repository fsmonitor"
