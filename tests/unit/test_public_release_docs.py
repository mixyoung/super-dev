"""Verify the public release instructions, website catalog, and document links."""

import re
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

import pytest
from markdown_it import MarkdownIt

from fundev import __version__
from fundev.catalogs import host_display_name, public_host_counts
from fundev.host_entry_decisions import public_host_display_order
from fundev.release_channel import REPOSITORY
from fundev.workflow_contract import CANONICAL_NINE_STAGE_IDS, CANONICAL_STAGE_KINDS

ROOT = Path(__file__).resolve().parents[2]
HISTORICAL_RELEASE = "docs/releases/3.0.0.md"
SOURCE_INSTALL_DOC = "docs/INSTALL_OPTIONS.md"
PYPI_INSTALL = f'uv tool install --default-index https://pypi.org/simple "fundev=={__version__}"'
DEFAULT_INSTALL = "uv tool install fundev"
OFFLINE_INSTALL = f'uv tool install --offline --no-index --find-links ./wheelhouse "fundev=={__version__}"'
ENTRY_DOCS = {"README.md", "README_EN.md", "docs/QUICKSTART.md", "docs/WORKFLOW_GUIDE.md"}
PUBLIC_DOCS = (
    "README.md",
    "README_EN.md",
    f"docs/releases/{__version__}.md",
    HISTORICAL_RELEASE,
)
INSTALL_DOCS = (
    "README.md",
    "README_EN.md",
    "docs/QUICKSTART.md",
    SOURCE_INSTALL_DOC,
    "docs/WORKFLOW_GUIDE.md",
    f"docs/releases/{__version__}.md",
)
CURRENT_DOCS = (
    *INSTALL_DOCS,
    "docs/FORK_UPDATES.md",
    "docs/HOST_INSTALL_SURFACES.md",
    "docs/HOST_MATRIX.md",
    "docs/HOST_USAGE_GUIDE.md",
    "docs/INTEGRATION_GUIDE.md",
    "docs/NORMALIZATION_PRINCIPLE.md",
    "docs/PRODUCT_AUDIT.md",
    "docs/PUBLISHING.md",
    "docs/README.md",
    "docs/WORKFLOW_GUIDE_EN.md",
)
INSTALL_RECIPE = re.compile(
    r"""\buv tool install[ \t]+(?=(?:--|["']?(?:fundev\b|git\+|https?://|\./)))[^`\r\n]+"""
)
PENDING_RELEASE = re.compile(
    r"\b3\.0\.\d+[^。\n]{0,20}(?:待发布|pending release)", re.IGNORECASE
)


class _RenderedDoc(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.text: list[str] = []
        self.links: list[str] = []

    def handle_data(self, data: str) -> None:
        self.text.append(data)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        field = "href" if tag == "a" else ("src" if tag == "img" else "")
        self.links.extend(value for key, value in attrs if key == field and value)


@pytest.mark.parametrize("document", PUBLIC_DOCS)
def test_public_version_documents_render_and_link_to_current_repository(document: str) -> None:
    path = ROOT / document
    doc = _RenderedDoc()
    doc.feed(MarkdownIt("commonmark", {"html": True}).render(path.read_text(encoding="utf-8")))
    visible = " ".join(doc.text)
    for term in ("待发布", "更名", "迁移", "pending release", "draft release notes"):
        assert term not in visible.lower()
    version = "3.0.0" if document == HISTORICAL_RELEASE else __version__
    if document == HISTORICAL_RELEASE:
        assert f"git+https://github.com/{REPOSITORY}.git@v{version}" in visible
    else:
        assert (DEFAULT_INSTALL if document in ENTRY_DOCS else PYPI_INSTALL) in visible
    release_url = f"https://github.com/{REPOSITORY}/releases"
    assert release_url in doc.links or f"{release_url}/tag/v{version}" in doc.links

    owner = REPOSITORY.partition("/")[0]
    tree_prefix = f"/{REPOSITORY}/blob/main/"
    for link in doc.links:
        url = urlsplit(link)
        if not url.scheme and not url.netloc and url.path:
            assert (path.parent / unquote(url.path)).exists(), f"{document}: {link}"
        if url.hostname == "github.com" and url.path.startswith(f"/{owner}/"):
            assert "/".join(url.path.strip("/").split("/")[:2]) == REPOSITORY
        if url.hostname == "github.com" and url.path.startswith(tree_prefix):
            assert (ROOT / unquote(url.path.removeprefix(tree_prefix))).exists(), link


def test_current_public_surfaces_follow_release_and_host_catalog() -> None:
    github_url = f"https://github.com/{REPOSITORY}"
    tag = f"v{__version__}"
    source_install = f'uv tool install --force --from "git+{github_url}.git@{tag}" fundev'
    reinstall_from_pypi = PYPI_INSTALL.replace("uv tool install ", "uv tool install --force ", 1)

    for filename in CURRENT_DOCS:
        text = (ROOT / filename).read_text(encoding="utf-8")
        assert not PENDING_RELEASE.search(text), filename
        recipes = [match.group().strip() for match in INSTALL_RECIPE.finditer(text)]
        allowed = {DEFAULT_INSTALL} if filename in ENTRY_DOCS else {PYPI_INSTALL}
        if filename == SOURCE_INSTALL_DOC:
            allowed.update((DEFAULT_INSTALL, reinstall_from_pypi, source_install, OFFLINE_INSTALL))
            assert recipes.count(OFFLINE_INSTALL) == 1, filename
            assert recipes.count(reinstall_from_pypi) == 1, filename
            assert recipes.count(source_install) == 1, filename
            assert recipes[0] == DEFAULT_INSTALL, filename
        assert set(recipes) <= allowed, (filename, recipes)
        if filename in ENTRY_DOCS:
            assert recipes == [DEFAULT_INSTALL], filename
        elif filename in INSTALL_DOCS:
            assert PYPI_INSTALL in recipes, filename

    installer = (ROOT / "install.sh").read_text(encoding="utf-8")
    assert f'FUNDEV_VERSION="{__version__}"' in installer.splitlines()
    sh_template = PYPI_INSTALL.replace(__version__, "${FUNDEV_VERSION}").replace('"', r'\"')
    assert f'INSTALL_COMMAND="{sh_template}"' in installer.splitlines()
    assert not PENDING_RELEASE.search(installer)

    website = ROOT / "fundev-website"
    constants = website / "lib/constants.ts"
    source = constants.read_text(encoding="utf-8")
    assert f"export const RELEASE_TAG = '{tag}';" in source
    assert "export const RELEASE_VERSION = RELEASE_TAG.slice(1);" in source
    template = DEFAULT_INSTALL
    recipes = []
    for directory in ("app", "components", "lib"):
        for path in (website / directory).rglob("*.ts*"):
            if path.suffix not in {".ts", ".tsx"}:
                continue
            recipes.extend(
                (path, match.group().strip())
                for match in INSTALL_RECIPE.finditer(path.read_text(encoding="utf-8"))
            )
    assert recipes == [(constants, template)], recipes
    sections = website / "components/sections"
    assert (sections / "HeroSection.tsx").read_text("utf-8").count("command={INSTALL_COMMAND}") == 1
    assert "INSTALL_COMMAND" not in (sections / "CodeDemoSection.tsx").read_text("utf-8")
    assert "text: INSTALL_COMMAND" not in source

    rows = re.findall(r"\{\s*name:\s*'([^']+)',\s*category:\s*'(cli|ide|assistant)'", source)
    assert rows and rows[0][0] == "DeepSeek Harness"
    order = public_host_display_order()
    assert [name for name, _ in rows] == [
        host_display_name(target).removesuffix("（桌面版）") for target in order
    ]
    counts = public_host_counts()
    assert Counter(category for _, category in rows) == counts
    assert len(rows) == sum(counts.values())
    compatibility = (website / "components/sections/HostCompatSection.tsx").read_text(
        encoding="utf-8"
    )
    assert re.search(r"\bHOST_COUNT\s*=\s*HOSTS\.length\b", source)
    assert "${HOST_COUNT}" in compatibility
    docs = (website / "components/pages/DocsPageContent.tsx").read_text(encoding="utf-8")
    for matrix in (compatibility, docs):
        assert "HOST_INTEGRATION_LABELS[host.integration][locale]" in matrix
        assert "hostFirstPrompt(host, locale)" in matrix

    for filename, intro_header, first_host, totals, matrix in (
        (
            "README.md",
            "简介与版本",
            r"Fundev 在\s+DeepSeek Harness[、，,]",
            r"(\d+)\s*个\s*(?:CLI、IDE 和桌面宿主|宿主)",
            r"(\d+) 个 CLI、(\d+) 个 IDE 和 (\d+) 个桌面助手",
        ),
        (
            "README_EN.md",
            "Introduction and Version",
            r"Fundev\b[^.\n]*?\b(?:to(?: hosts such as)?|in|inside)\s+DeepSeek Harness,",
            r"(\d+)\s+(?:CLI, IDE, and desktop hosts|in total)",
            r"(\d+) CLI hosts, (\d+) IDE hosts, and (\d+) desktop assistants",
        ),
    ):
        text = (ROOT / filename).read_text(encoding="utf-8")
        intro = text.split(f"## {intro_header}\n", 1)[1].lstrip().split("\n", 1)[0]
        assert re.match(first_host, intro), filename
        totals_in_doc = [int(number) for number in re.findall(totals, text)]
        assert len(totals_in_doc) >= 2 and set(totals_in_doc) == {len(rows)}, filename
        groups = re.findall(matrix, text)
        assert groups and {tuple(map(int, count)) for count in groups} == {
            (counts["cli"], counts["ide"], counts["assistant"])
        }, filename


def test_website_workflow_copy_follows_the_canonical_workflow() -> None:
    website = ROOT / "fundev-website"
    source = (website / "lib/workflow-copy.ts").read_text(encoding="utf-8")
    stage_list = source.split("export const WORKFLOW_STAGE_IDS = [", 1)[1].split("]", 1)[0]
    assert tuple(re.findall(r"'([a-z_]+)'", stage_list)) == CANONICAL_NINE_STAGE_IDS

    gate_expression = source.split("requiresApproval:", 1)[1].split(",", 1)[0]
    assert set(re.findall(r"id\s*===\s*'([a-z_]+)'", gate_expression)) == {
        stage for stage, kind in CANONICAL_STAGE_KINDS.items() if kind == "gate"
    }
    assert re.findall(r"^\s*docs_confirm: '([^']+)'", source, re.MULTILINE) == [
        "核心文档确认",
        "Core document approval",
    ]
    assert re.findall(r"^\s*spec: '([^']+)'", source, re.MULTILINE) == [
        "规范生成",
        "Specification creation",
    ]

    for surface in (
        "components/pages/DocsPageContent.tsx",
        "components/sections/PipelineSection.tsx",
        "components/sections/WorkflowPreview.tsx",
    ):
        assert "getWorkflowStages(locale)" in (website / surface).read_text(encoding="utf-8")
