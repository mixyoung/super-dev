"""Independent checks for Fundev releases and delivered project versions."""

import json
import re
import sys
import zipfile
from pathlib import Path

import pytest
import yaml

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib

from fundev import __version__
from fundev.creators.document_generator import DocumentGenerator
from fundev.creators.prompt_templates import PromptTemplateManager
from fundev.deployers.delivery import DeliveryPackager
from fundev.project_version import SEMVER, inspect_release
from fundev.reviewers.quality_gate import QualityGateChecker
from fundev.reviewers.quality_gate_models import CheckStatus
from fundev.skills.skill_template import FUNDEV_VERSION, SkillTemplate

ROOT = Path(__file__).resolve().parents[2]


def test_fundev_version_surfaces():
    version = tomllib.loads((ROOT / "pyproject.toml").read_text("utf-8"))["project"]["version"]
    assert SEMVER.fullmatch(version)
    assert __version__ == FUNDEV_VERSION == version
    assert yaml.safe_load((ROOT / "fundev.yaml").read_text("utf-8"))["version"] == version
    plugin = ROOT / "fundev/integrations/dsh_plugin/package.json"
    assert json.loads(plugin.read_text("utf-8"))["version"] == version
    website = (ROOT / "fundev-website/lib/constants.ts").read_text("utf-8")
    assert f"export const RELEASE_TAG = 'v{version}';" in website
    assert "export const RELEASE_VERSION = RELEASE_TAG.slice(1);" in website
    changes = (ROOT / "CHANGELOG.md").read_text("utf-8")
    assert re.search(r"^## \[([0-9][^]]*)\]", changes, re.M)[1] == version
    notes = ROOT / f"docs/releases/{version}.md"
    assert notes.read_text(encoding="utf-8").splitlines()[0] == f"# Fundev {version}"


@pytest.mark.parametrize("value", ["0.0.1", "3.0.1", "10.1.0-rc.2"])
def test_version_numbers(value):
    assert SEMVER.fullmatch(value)


@pytest.mark.parametrize("value", ["1.0", "v1.0.0", "01.2.3", "1.02.0", "1.1.3-rc.01", "1.0.0-rc"])
def test_reject_invalid_version_numbers(value):
    assert not SEMVER.fullmatch(value)


@pytest.mark.parametrize("host", ["codex", "claude-code", "deepseek-harness"])
@pytest.mark.parametrize("name", ["fundev", "fundev-jam"])
def test_skill_requires_product_version_contract(host, name):
    skill = SkillTemplate.for_builtin(name, host).render(host)
    for term in (
        "项目版本规范",
        "版本策略",
        "初始版本",
        "发布节奏",
        "版本变更",
        "CHANGELOG",
        "发布说明",
    ):
        assert term in skill


def test_prompt_templates_require_product_version():
    manager = PromptTemplateManager(str(ROOT / "fundev/templates"))
    for name, terms in (("prd", ["版本策略"]), ("architecture", ["初始版本", "发布节奏"])):
        template = manager.get_template(f"{name}-generator")
        prompt = template.render(dict.fromkeys(template.variables, "example"))
        for term in [*terms, "产品版本", "包清单"]:
            assert term in prompt


@pytest.fixture
def product(tmp_path):
    (tmp_path / "output").mkdir()
    (tmp_path / "docs/releases").mkdir(parents=True)
    (tmp_path / "package.json").write_text('{"version":"1.3.2"}', encoding="utf-8")
    generator = DocumentGenerator("demo", "Example", product_version="1.3.2")
    for kind in ("prd", "architecture"):
        (tmp_path / f"output/demo-{kind}.md").write_text(
            getattr(generator, f"generate_{kind}")(), encoding="utf-8"
        )
    (tmp_path / "CHANGELOG.md").write_text("## [1.3.2]\n\n## [1.3.1]\n", encoding="utf-8")
    (tmp_path / "docs/releases/1.3.2.md").write_text("# Demo 1.3.2\n", encoding="utf-8")
    return tmp_path


def test_release_gate_and_delivery_use_products_version(product):
    checker = QualityGateChecker(product, "demo", {})
    assert checker._check_product_version().status == CheckStatus.PASSED
    assert checker.CHECKS_CONFIG["documentation"]["required"]
    result = DeliveryPackager(product, "demo").package()
    with zipfile.ZipFile(result["archive_file"]) as archive:
        assert {"package.json", "docs/releases/1.3.2.md", "CHANGELOG.md"} <= set(archive.namelist())
    manifest = json.loads(Path(result["manifest_file"]).read_text("utf-8"))
    assert manifest["version"] == "1.3.2"


@pytest.mark.parametrize(
    "file",
    [
        "package.json",
        "CHANGELOG.md",
        "docs/releases/1.3.2.md",
        "output/demo-prd.md",
        "output/demo-architecture.md",
    ],
)
def test_version_gate_rejects_drift_and_missing_files(product, file):
    path = product / file
    path.write_text(path.read_text("utf-8").replace("1.3.2", "1.3.20"), encoding="utf-8")
    checker = QualityGateChecker(product, "demo", {})
    assert checker._check_product_version().status == CheckStatus.FAILED
    path.unlink()
    assert checker._check_product_version().status == CheckStatus.FAILED


def test_multiple_root_manifests_must_agree(product):
    python = product / "pyproject.toml"
    python.write_text('[project]\nversion = "1.3.2"', encoding="utf-8")
    assert not inspect_release(product, "demo").errors
    python.write_text('[project]\nversion = "1.3.3"', encoding="utf-8")
    assert inspect_release(product, "demo").errors
