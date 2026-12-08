# coding: utf-8
"""GUI 自动化的可观测等待与焦点校验。"""

from __future__ import annotations

from collections.abc import Callable
import time
from typing import TypeVar

import win32gui  # pyright: ignore[reportMissingModuleSource]

from utils.window_helper import bring_window_to_front


T = TypeVar("T")


def wait_until(
    condition: Callable[[], T | None | bool],
    *,
    timeout: float,
    interval: float = 0.1,
    description: str,
) -> T:
    """等待条件返回真值，并在超时时给出可读的业务上下文。"""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        result = condition()
        if result:
            return result
        time.sleep(interval)
    raise TimeoutError(f"{timeout} 秒内未满足条件：{description}")


def focus_and_verify(hwnd: int, *, timeout: float = 2) -> None:
    """置前窗口并确认它确实获得前台焦点。"""
    bring_window_to_front(hwnd, timeout=timeout)
    foreground = win32gui.GetForegroundWindow()
    if foreground != hwnd:
        raise RuntimeError(
            "窗口未获得前台焦点："
            f"expected_handle={hwnd}, actual_handle={foreground}"
        )
