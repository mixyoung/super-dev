"""Real browser evidence for the disposable release-delivery fixture only.

This exercises the current contract's complete screen/state/viewport matrix. It
is not a visual review or an assertion that a generated business app is complete.
"""

from __future__ import annotations

import hashlib
import json
import tempfile
import threading
import uuid
from datetime import datetime, timezone
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlsplit

from fundev.evidence_contract import EvidenceStatus
from fundev.extensions.evidence import build_candidate_identity
from fundev.reviewers.ui_review_evidence import RUNTIME, UIReviewEvidence
from fundev.user_directories import UserDirectoryContext

FIXTURE_MARKER = "Disposable release delivery fixture; not a real project.\n"
FIXTURES = Path(__file__).resolve().parents[1] / "tests/fixtures/delivery_smoke"
STATES = {
    "default",
    "normal",
    "hover",
    "active",
    "focus-visible",
    "loading",
    "empty",
    "error",
    "disabled",
    "success-feedback",
    "success",
    "permission-limited",
}


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def _time() -> str:
    return datetime.now(timezone.utc).isoformat()


def _ref(project: Path, path: Path) -> dict[str, str]:
    return {
        "path": path.relative_to(project).as_posix(),
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }


def _check_fixture(project: Path) -> None:
    marker = project / ".release-smoke-fixture"
    _require(
        marker.is_file() and marker.read_text(encoding="utf-8") == FIXTURE_MARKER,
        "拒绝修改没有临时冒烟标记的项目",
    )


def describe_fixture(project: Path, prefix: str) -> None:
    """Declare the fixture's implementation scope before its test docs confirmation."""
    _check_fixture(project)
    note = (
        "\n\n## 自动化交付冒烟夹具范围\n\n"
        "此临时项目仅测试交付包装与运行证据接入，不是登录业务或 React 框架的完整验收。"
        "保留生成契约中的全部页面、关键状态及桌面/移动视口，不删减覆盖要求。"
        "前端实现使用确定性的原生 HTML/JavaScript 测试控件；React 工程生成仍由原管线执行。"
        "测试页无功能图标，字体为 Segoe UI / Microsoft YaHei，浅色背景配蓝色操作控件；"
        "状态与尺寸使用独立测试 token，不作视觉质量结论。"
        "浏览器必须真实导航、交互和截图，随后经过原预览确认门；不会生成视觉模型评审。\n"
    )
    (project / "VERSION").write_text("0.1.0", encoding="utf-8")
    (project / "CHANGELOG.md").write_text("## [0.1.0]\n\nInitial smoke fixture.", encoding="utf-8")
    (project / "docs/releases").mkdir(parents=True, exist_ok=True)
    (project / "docs/releases/0.1.0.md").write_text("# Smoke 0.1.0\n", encoding="utf-8")
    for kind in ("prd", "architecture", "uiux"):
        path = project / "output" / f"{prefix}-{kind}.md"
        with path.open("a", encoding="utf-8") as stream:
            stream.write(note)


def install_fixture(project: Path, prefix: str) -> None:
    """Implement only the marked disposable fixture, without changing its matrix."""
    _check_fixture(project)
    evidence = UIReviewEvidence(project, prefix)
    contract = json.loads(evidence.contract.read_text(encoding="utf-8"))
    screens = [
        {"id": item["id"], "label": item.get("label", item["id"])}
        for item in contract["screen_recipes"]
    ]
    frontend = project / "output/frontend"
    _require(frontend.is_dir(), "前端生成尚未完成，不能安装冒烟夹具")
    for name in ("index.html", "styles.css"):
        (frontend / name).write_bytes((FIXTURES / name).read_bytes())
    script = (
        "globalThis.DELIVERY_SMOKE_SCREENS = " + json.dumps(screens, ensure_ascii=False) + ";\n"
    )
    script += (FIXTURES / "app.js").read_text(encoding="utf-8")
    (frontend / "app.js").write_text(script, encoding="utf-8")
    (frontend / "design-tokens.css").write_text(
        ":root { --surface:#f3f5f7; --text:#17212d; --muted:#4d5967; "
        "--border:#b5c0cc; --primary:#1d4d80; --hover:#173d66; --active:#102c49; "
        "--focus:#db9200; }\n",
        encoding="utf-8",
    )


def _exercise(page: Any, state: str) -> tuple[str, str, str, bool]:
    from playwright.sync_api import expect

    action = page.get_by_role("button", name="执行测试动作", exact=True)
    if state in {"default", "normal"}:
        action.click()
        expect(page.get_by_role("status")).to_have_text("动作已完成")
        page.get_by_role("button", name="重置", exact=True).click()
        expect(page.get_by_role("status")).to_have_text("就绪")
        return (
            "点击测试动作后重置",
            "反馈成功并恢复就绪",
            page.get_by_role("status").inner_text(),
            False,
        )
    if state == "hover":
        action.hover()
        matched = action.evaluate("el => el.matches(':hover')")
        _require(matched is True, "未实际进入 hover 状态")
        return "鼠标悬停操作按钮", "按钮进入 :hover", f":hover={matched}", False
    if state == "active":
        action.hover()
        page.mouse.down()
        matched = action.evaluate("el => el.matches(':active')")
        _require(matched is True, "未实际进入 active 状态")
        return "按下鼠标并保持", "按钮进入 :active", f":active={matched}", True
    if state == "focus-visible":
        for _ in range(12):
            page.keyboard.press("Tab")
            if action.evaluate("el => el === document.activeElement"):
                break
        matched = action.evaluate("el => el.matches(':focus-visible')")
        _require(matched is True, "未实际进入键盘 focus-visible 状态")
        return (
            "使用 Tab 导航到操作按钮",
            "按钮进入 :focus-visible",
            f":focus-visible={matched}",
            False,
        )
    page.get_by_label("运行状态", exact=True).select_option(state)
    expect(page.locator("#result")).to_have_attribute("data-state", state)
    if state in {"disabled", "permission-limited"}:
        expect(action).to_be_disabled()
    elif state == "loading":
        expect(page.locator("#result")).to_have_attribute("aria-busy", "true")
    elif state == "empty":
        expect(page.locator("#items li")).to_have_count(0)
    elif state == "error":
        expect(page.get_by_role("alert")).to_be_visible()
    return "使用状态选择控件", f"界面进入 {state}", page.get_by_role("status").inner_text(), False


class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        pass


def verify_in_browser(project: Path, prefix: str) -> dict[str, Any]:
    """Execute Chromium and publish only its actual, complete observations."""
    _check_fixture(project)
    try:
        from playwright.sync_api import expect, sync_playwright
    except ImportError as exc:
        raise RuntimeError(
            "交付冒烟需要项目开发依赖 Playwright 及 Chromium；未执行浏览器验证"
        ) from exc
    evidence = UIReviewEvidence(project, prefix)
    matrix = sorted(evidence._matrix())
    _require(bool(matrix) and len(matrix) <= 80, "冒烟契约为空或超过限定执行范围")
    _require(
        all(state in STATES for _, _, state in matrix),
        "冒烟夹具不支持契约中的某个状态，不能假定通过",
    )
    targets = evidence._runtime_targets()
    binding = evidence.capture_binding()
    source_inputs: dict[str, str] = {}
    current = build_candidate_identity(project, file_manifest=source_inputs)
    _require(current.candidate_digest == binding["candidate_digest"], "浏览器启动前输入已变化")
    store = project / "output/ui-review"
    store.mkdir(parents=True, exist_ok=True)
    frontend = project / "output/frontend"
    assets = {
        "/" + name: frontend / name
        for name in ("index.html", "app.js", "styles.css", "design-tokens.css")
    }
    assets["/"] = assets["/index.html"]
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(_QuietHandler, directory=str(frontend)))
    server.daemon_threads = True
    worker = threading.Thread(
        target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True
    )
    worker.start()
    origin = f"http://127.0.0.1:{server.server_port}"
    run_id = "release-smoke-" + uuid.uuid4().hex
    record: dict[str, Any] = {
        "format": "fundev-browser-run/v1",
        "binding": binding,
        "source_inputs": source_inputs,
        "run_id": run_id,
        "observed_at": _time(),
        "pages": [],
    }
    try:
        # Browser/IME caches are runtime data, not project source. Keep their
        # user directories outside the fixture rather than weakening identity checks.
        with (
            tempfile.TemporaryDirectory(
                prefix="sd-release-browser-home-", dir=project.parent
            ) as browser_home,
            sync_playwright() as playwright,
        ):
            browser_environment: dict[str, str | float | bool] = {
                key: value
                for key, value in UserDirectoryContext.from_home(Path(browser_home))
                .environment()
                .items()
            }
            for key in list(browser_environment):
                if any(
                    part in key.upper() for part in ("API_KEY", "AUTH_TOKEN", "ACCESS_TOKEN")
                ) or key in {"GH_TOKEN", "GITHUB_TOKEN"}:
                    browser_environment.pop(key)
            browser = playwright.chromium.launch(headless=True, env=browser_environment)
            record["producer"] = {
                "kind": "browser",
                "host": "release-smoke",
                "id": "playwright-chromium-" + browser.version,
            }
            try:
                for screen, device, state in matrix:
                    target = targets[device]
                    page = browser.new_page(
                        viewport={"width": target["width"], "height": target["height"]},
                        device_scale_factor=1,
                    )
                    page.set_default_timeout(10000)
                    responses: list[Any] = []
                    errors: list[str] = []
                    page.on("response", lambda response: responses.append(response))
                    page.on("pageerror", lambda error: errors.append(str(error)))
                    page.route(
                        "**/*",
                        lambda route: (
                            route.continue_()
                            if route.request.url.startswith(origin + "/")
                            else route.abort()
                        ),
                    )
                    try:
                        url = origin + "/?screen=" + quote(screen, safe="")
                        response = page.goto(url, wait_until="networkidle")
                        _require(
                            response is not None and response.status == 200, "测试页导航未成功"
                        )
                        title = page.locator("h1")
                        expect(title).to_be_visible()
                        actual_screen = page.evaluate(
                            "new URLSearchParams(location.search).get('screen')"
                        )
                        _require(actual_screen == screen, "导航页面与契约不一致")
                        action, expected, observed, held = _exercise(page, state)
                        _require(not errors, "浏览器执行出错：" + "; ".join(errors))
                        observed_viewport = page.evaluate(
                            "({width:innerWidth,height:innerHeight,scale:devicePixelRatio})"
                        )
                        _require(
                            observed_viewport
                            == {"width": target["width"], "height": target["height"], "scale": 1},
                            "真实视口与契约不一致",
                        )
                        loaded: dict[str, dict[str, str]] = {}
                        for loaded_response in responses:
                            path = assets.get(urlsplit(loaded_response.url).path)
                            if path is not None and loaded_response.status == 200:
                                _require(
                                    loaded_response.body() == path.read_bytes(),
                                    "实际加载内容与当前源码不一致",
                                )
                                loaded[path.name] = _ref(project, path)
                        _require(
                            set(loaded)
                            == {"index.html", "app.js", "styles.css", "design-tokens.css"},
                            "未完整加载当前前端资源",
                        )
                        capture_id = uuid.uuid4().hex
                        screenshot = store / (capture_id + ".png")
                        page.screenshot(path=str(screenshot), full_page=False)
                        if held:
                            page.mouse.up()
                        record["pages"].append(
                            {
                                "id": capture_id,
                                "screen": screen,
                                "state": state,
                                "url": url,
                                "viewport": {
                                    "device": device,
                                    "width": target["width"],
                                    "height": target["height"],
                                },
                                "capture": {"full_page": False, "device_scale_factor": 1},
                                "observed_at": _time(),
                                "event_id": run_id + ":" + capture_id,
                                "file": _ref(project, screenshot),
                                "loaded_files": list(loaded.values()),
                                "steps": [
                                    {
                                        "kind": "navigation",
                                        "action": f"导航到 {screen}",
                                        "expected": "当前页面标题可见",
                                        "observed": title.inner_text(),
                                        "status": "PASS",
                                    },
                                    {
                                        "kind": "interaction",
                                        "action": action,
                                        "expected": expected,
                                        "observed": observed,
                                        "status": "PASS",
                                    },
                                ],
                            }
                        )
                    finally:
                        page.close()
            finally:
                browser.close()
    except Exception as exc:
        record["execution_error"] = str(exc)
        (store / "browser-incomplete.json").write_text(
            json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        raise RuntimeError(f"真实浏览器冒烟未完成，不能确认预览：{exc}") from exc
    finally:
        server.shutdown()
        server.server_close()
        worker.join(timeout=5)
        _require(not worker.is_alive(), "测试服务未正常退出")
    raw = store / "browser-run.json"
    raw.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    result = evidence.record_host_result(RUNTIME, raw.relative_to(project).as_posix())
    _require(result.status == EvidenceStatus.PASS, "实际浏览器证据未通过原有校验：" + result.detail)
    return {
        "run_id": run_id,
        "pages": len(record["pages"]),
        "record": raw.relative_to(project).as_posix(),
        "status": result.status.value,
    }
