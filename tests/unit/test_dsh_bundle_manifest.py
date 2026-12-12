import json
from fnmatch import fnmatchcase
from pathlib import Path

import yaml

from fundev import __version__

ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "fundev/integrations/dsh_plugin"


def test_bundle_manifest_and_patch():
    package = json.loads((PLUGIN / "package.json").read_text(encoding="utf-8"))
    assert package["name"] == "fundev-dsh"
    assert package["version"] == __version__
    assert package["license"] == "MIT" and "private" not in package
    assert package["engines"]["dsh"] == ">=0.2.2 <0.3.0"
    assert package["repository"]["directory"] == PLUGIN.relative_to(ROOT).as_posix()
    assert package["exports"] == {
        ".": "./index.js",
        "./icon": "./icon.png",
        "./locale/*.json": "./locale/*.json",
    }
    assert package["dsh"]["bundle"]["patch"] == "./cordis.patch.yml"
    patch = yaml.safe_load((PLUGIN / "cordis.patch.yml").read_text(encoding="utf-8"))
    assert patch == [{"insert": [{"id": "fundev-dsh", "name": "fundev-dsh", "config": {}}]}]
    for filename in (
        "README.md",
        "docs/DETAIL.md",
        "cordis.patch.yml",
        "index.js",
        "icon.png",
        "locale/en.json",
        "locale/zh.json",
    ):
        assert (PLUGIN / filename).is_file()
        assert any(fnmatchcase(filename, rule) for rule in package["files"])
    assert (PLUGIN / "icon.png").read_bytes() == (
        ROOT / "fundev-website/public/apple-touch-icon.png"
    ).read_bytes()
