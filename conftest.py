# coding: utf-8
"""Mech-Vision UI 测试的全局失败诊断。"""

from pathlib import Path
import json

import pytest
from core.mech_vision_app import EXE_PATH
from utils.failure_diagnostics import capture_failure_diagnostics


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
            executable=EXE_PATH,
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


