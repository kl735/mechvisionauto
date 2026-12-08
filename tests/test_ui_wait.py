# coding: utf-8
"""GUI 同步基础设施的无 UI 单元测试。"""

import pytest

from utils import ui_wait


def test_wait_until_returns_observable_result() -> None:
    """等待器应返回条件产生的可用结果，而不是固定睡眠。"""
    attempts = iter((None, None, "ready"))

    result = ui_wait.wait_until(
        lambda: next(attempts),
        timeout=1,
        interval=0,
        description="测试条件",
    )

    assert result == "ready"


def test_focus_and_verify_rejects_wrong_foreground_window(monkeypatch) -> None:
    """置前失败时必须阻止后续全局键盘操作。"""
    monkeypatch.setattr(ui_wait, "bring_window_to_front", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(ui_wait.win32gui, "GetForegroundWindow", lambda: 999)

    with pytest.raises(RuntimeError, match="expected_handle=123"):
        ui_wait.focus_and_verify(123)
