# coding: utf-8
"""Mech-Vision UI 测试的 pytest 公共夹具。"""

from pathlib import Path
import json

import pytest
from pages.main_window_page import MainWindowPage
from pages.welcome_page import WelcomePage
from pywinauto import Application
from utils.failure_diagnostics import capture_failure_diagnostics
from utils.mech_vision_app import MechVisionApp, wait_for_main_window


def _attach_failure_artifacts(paths: list[str]) -> list[str]:
    """有 Allure 插件时，把失败诊断文件附加到报告并返回附加失败原因。"""
    errors: list[str] = []
    try:
        import allure
    except ImportError:
        return ["未安装 allure，未附加失败诊断文件。"]

    for raw_path in paths:
        path = Path(raw_path)
        attachment_type = (
            allure.attachment_type.PNG
            if path.suffix.lower() == ".png"
            else allure.attachment_type.TEXT
        )
        try:
            allure.attach.file(
                str(path),
                name=f"失败诊断/{path.name}",
                attachment_type=attachment_type,
            )
        except Exception:
            errors.append(f"未能附加 {path.name}")
    return errors


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """首次失败时收集异常、可见窗口截图和限制深度的 UIA 控件树。"""
    outcome = yield
    report = outcome.get_result()
    fixture_app = getattr(item, "funcargs", {}).get("mech_app")
    if fixture_app is not None:
        item._failure_diagnostics_mech_app = fixture_app
    if (
        report.when not in {"setup", "call", "teardown"}
        or not report.failed
        or getattr(item, "_failure_diagnostics_captured", False)
    ):
        return

    item._failure_diagnostics_captured = True
    try:
        paths = capture_failure_diagnostics(
            nodeid=item.nodeid,
            failure_text=str(report.longrepr),
            mech_app=getattr(
                item,
                "_failure_diagnostics_mech_app",
                fixture_app,
            ),
        )
        item.user_properties.extend(
            (
                ("failure_diagnostics_phase", report.when),
                ("failure_diagnostics", json.dumps(paths, ensure_ascii=False)),
            )
        )
        attachment_errors = _attach_failure_artifacts(paths)
        if attachment_errors:
            item.user_properties.append(
                (
                    "failure_diagnostics_attachment_errors",
                    "; ".join(attachment_errors),
                )
            )
    except Exception as exc:
        item.user_properties.append(
            ("failure_diagnostics_error", f"{type(exc).__name__}: {exc}")
        )


@pytest.fixture(scope="session")
def mech_app():
    """测试会话开始时启动或连接，结束时关闭测试启动的程序。"""
    app = MechVisionApp()
    try:
        yield app.start()
    finally:
        app.close()

@pytest.fixture
def welcome_page(mech_app) -> WelcomePage:
    """提供已进入欢迎页的 Mech-Vision 欢迎页 Page。"""
    if mech_app.app is None:
        raise RuntimeError("Mech-Vision 尚未启动")
    page = WelcomePage.attach(mech_app.app, timeout=30)
    return page


@pytest.fixture(scope="session")
def main_page(mech_app) -> MainWindowPage:
    """提供已进入空白方案的 Mech-Vision 主窗口 Page。"""
    if mech_app.app is None:
        raise RuntimeError("Mech-Vision 尚未启动")

    try:
        main_handle = wait_for_main_window(timeout=3)
    except TimeoutError:
        welcome = WelcomePage.attach(mech_app.app)
        welcome.create_empty_solution()
        try:
            main_handle = wait_for_main_window(timeout=5)
        except TimeoutError:
            try:
                welcome = WelcomePage.attach(mech_app.app, timeout=3)
                welcome.create_empty_solution_button().invoke()
            except Exception:
                pass
            main_handle = wait_for_main_window(timeout=60)

    mech_app.app = Application(backend="win32").connect(handle=main_handle)
    return MainWindowPage.attach(main_handle, timeout=60)

