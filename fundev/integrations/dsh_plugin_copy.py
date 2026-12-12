"""Install the packaged DSH bundle without writing to a DSH profile."""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

import yaml

from .. import __version__
from ..user_directories import UserDirectoryContext, ensure_plain_path


def source_dir() -> Path:
    return Path(__file__).parent.resolve() / "dsh_plugin"


def _paths() -> tuple[Path, Path]:
    root = UserDirectoryContext.current().home / ".fundev"
    return root / "dsh-plugin" / __version__, root / "dsh.json"


def _contents(directory: Path) -> dict[Path, bytes]:
    ensure_plain_path(directory)
    result = {}
    for path in directory.rglob("*"):
        ensure_plain_path(path)
        if path.is_file():
            result[path.relative_to(directory)] = path.read_bytes()
    return result


def install_copy() -> Path:
    target, _ = _paths()
    ensure_plain_path(target)
    source = source_dir()
    files = _contents(source)
    manifest = json.loads(files[Path("package.json")])
    if manifest["version"] != __version__ or manifest["name"] != "fundev-dsh":
        raise ValueError("插件清单与当前 Fundev 不一致")
    if target.exists():
        if _contents(target) != files:
            raise ValueError(f"本地插件内容有变化，已保留，请核对 {target}")
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as temp:
        staging = Path(temp) / "bundle"
        shutil.copytree(source, staging)
        staging.rename(target)
    return target


def read_config() -> dict[str, Any]:
    _, path = _paths()
    ensure_plain_path(path)
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"配置应为 JSON 对象 {path}")
    return data


def write_config(python_executable: str | Path | None = None) -> Path:
    _, path = _paths()
    python = Path(python_executable or sys.executable)
    if not python.is_absolute() or not python.is_file():
        raise ValueError("请指定真实存在的 Python 绝对路径")
    settings = read_config()
    if settings.get("pythonExecutable") == str(python):
        return path
    settings["pythonExecutable"] = str(python)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temp = Path(stream.name)
        try:
            stream.write((json.dumps(settings, indent=2, ensure_ascii=False) + "\n").encode())
        except OSError:
            stream.close()
            temp.unlink(missing_ok=True)
            raise
    try:
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)
    return path


def _registered(value: Any) -> bool:
    if isinstance(value, list):
        return any(_registered(row) for row in value)
    if isinstance(value, dict):
        if value.get("id") == "fundev-dsh" or value.get("name") == "fundev-dsh":
            return True
        return any(_registered(child) for child in value.values())
    return False


def _profiles() -> tuple[list[str], list[str]]:
    home = UserDirectoryContext.current().dsh_home
    assert home is not None
    profiles = home / "profiles"
    matches: list[str] = []
    errors: list[str] = []
    if not profiles.is_dir():
        return matches, errors
    for profile in profiles.iterdir():
        if not profile.is_dir():
            continue
        for filename in ("cordis.yml", "cordis.patch.yml", "package.json"):
            file = profile / filename
            if not file.is_file():
                continue
            try:
                content = file.read_text(encoding="utf-8")
                if "fundev-dsh" not in content:
                    continue
                if filename == "package.json":
                    package = json.loads(content)
                    found = isinstance(package, dict) and any(
                        "fundev-dsh" in (package.get(group) or {})
                        for group in ("dependencies", "devDependencies")
                    )
                else:
                    found = _registered(yaml.safe_load(content))
                if found:
                    matches.append(profile.name)
                    break
            except (OSError, ValueError, TypeError, RecursionError, yaml.YAMLError):
                errors.append(f"无法核对 {file}")
    return sorted(matches), errors


def diagnose(project_dir: Path | None = None) -> dict[str, Any]:
    target, path = _paths()
    version = ""
    copy_ok = config_ok = False
    errors: list[str] = []
    try:
        ensure_plain_path(target / "package.json")
        if target.is_dir():
            manifest = json.loads((target / "package.json").read_text(encoding="utf-8"))
            if isinstance(manifest, dict):
                version = str(manifest.get("version", ""))
            copy_ok = version == __version__ and _contents(target) == _contents(source_dir())
    except (OSError, ValueError) as exc:
        errors.append(str(exc))
    try:
        executable = read_config().get("pythonExecutable")
        if isinstance(executable, str):
            python = Path(executable)
            config_ok = python.is_absolute() and python.is_file()
            if config_ok and project_dir is not None:
                project = project_dir.resolve()
                if python.is_relative_to(project) or python.resolve().is_relative_to(project):
                    config_ok = False
                    errors.append("请将解释器配置为项目目录之外的 Fundev Python")
    except (OSError, ValueError) as exc:
        errors.append(str(exc))
    try:
        profiles, issues = _profiles()
        errors.extend(issues)
    except OSError as exc:
        profiles = []
        errors.append(str(exc))
    return {
        "path": str(target),
        "version": version,
        "expected_version": __version__,
        "copy_ok": copy_ok,
        "config_path": str(path),
        "config_ok": config_ok,
        "registered": bool(profiles),
        "profiles": profiles,
        "errors": errors,
    }


def remove() -> list[Path]:
    target, config = _paths()
    profiles, issues = _profiles()
    if profiles:
        raise ValueError("请先在 DSH 移除 fundev-dsh 并重启，配置档 " + ", ".join(profiles))
    if issues:
        raise ValueError("。".join(issues))
    ensure_plain_path(target)
    ensure_plain_path(config)
    removed = []
    if target.exists():
        if _contents(target) != _contents(source_dir()):
            raise ValueError(f"插件副本已被修改，保留 {target}")
        shutil.rmtree(target)
        removed.append(target)
    if config.exists():
        config.unlink()
        removed.append(config)
    return removed
