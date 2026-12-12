"""Read the product release version independently of the Fundev runtime."""

from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib

_NUMBER = r"(?:0|[1-9][0-9]*)"
SEMVER = re.compile(rf"{_NUMBER}\.{_NUMBER}\.{_NUMBER}(?:-rc\.{_NUMBER})?")
_PRODUCT = re.compile(r"(?m)^[ \t>*#-]*产品版本[* \t]*[：:][ *`\t]*v?([^ *`\s]+)[ *`\t]*$")


@dataclass(frozen=True)
class ProductRelease:
    version: str
    files: tuple[Path, ...]
    errors: tuple[str, ...]


def _manifest_version(path: Path) -> str:
    content = path.read_text(encoding="utf-8")
    if path.name == "VERSION":
        return content.strip()
    if path.name == "package.json":
        return str(json.loads(content)["version"])
    section = "project" if path.name == "pyproject.toml" else "package"
    return str(tomllib.loads(content)[section]["version"])


def inspect_release(root: Path, name: str) -> ProductRelease:
    """Check only the current work item's documents and root release manifests."""
    files: list[Path] = []
    errors: list[str] = []
    version = ""
    for filename in ("pyproject.toml", "package.json", "Cargo.toml", "VERSION"):
        path = root / filename
        if not path.is_file():
            continue
        try:
            candidate = _manifest_version(path)
        except (OSError, ValueError, TypeError, KeyError):
            errors.append(f"{filename} 缺少可读的包版本")
            continue
        if not SEMVER.fullmatch(candidate):
            errors.append(f"{filename} 版本格式无效")
            continue
        files.append(path)
        if version and candidate != version:
            errors.append(f"{filename} 的 {candidate} 与 {version} 不一致")
        else:
            version = candidate
    if not version:
        errors.append("缺少有效的项目包版本清单")
        return ProductRelease("", tuple(files), tuple(errors))

    def content(path: Path) -> str:
        try:
            return path.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            return ""

    for suffix in ("prd", "architecture"):
        doc = root / "output" / f"{name}-{suffix}.md"
        if _PRODUCT.findall(content(doc)) != [version]:
            errors.append(f"{doc.name} 应声明唯一的产品版本 {version}")

    changes = root / "CHANGELOG.md"
    latest = re.search(r"(?m)^##[ \t]+\[?v?([0-9][^]\s]*)\]?(?=[ \t]|$)", content(changes))
    if not latest or latest[1] != version:
        errors.append(f"CHANGELOG.md 最新版本应为 {version}")
    notes = root / "docs" / "releases" / f"{version}.md"
    title = re.search(r"(?m)^#[ \t]+(.+)$", content(notes))
    if not title or not re.search(rf"(?<![\w.-])v?{re.escape(version)}(?![\w.+-])", title[1]):
        errors.append(f"缺少带版本标题的 docs/releases/{version}.md")
    files.extend(path for path in (changes, notes) if path.is_file())
    return ProductRelease(version, tuple(files), tuple(errors))
