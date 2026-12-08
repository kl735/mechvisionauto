# coding: utf-8
"""页面和弹窗共用的窗口发现、等待及焦点能力。"""

from __future__ import annotations

from collections.abc import Callable

from pywinauto import Application
from pywinauto.application import ProcessNotFoundError

from utils.ui_wait import focus_and_verify, wait_until
from utils.window_helper import (
    is_window_alive,
    process_id_from_window,
    visible_process_windows,
)


class BaseWindow:
    """Page Object 的窄基类，只管理窗口生命周期与同步。"""

    def __init__(self, window, timeout: float = 10) -> None:
        self.window = window
        self.timeout = timeout
        self._handle = window.handle

    @property
    def handle(self) -> int:
        """返回窗口原生句柄。"""
        return self._handle

    def exists(self) -> bool:
        """窗口句柄当前是否仍有效。"""
        return is_window_alive(self._handle)

    def focus(self, timeout: float = 2) -> None:
        """将当前窗口置前，并验证后续键盘输入的目标。"""
        focus_and_verify(self._handle, timeout=timeout)

    @classmethod
    def find_process_window(
        cls,
        reference_hwnd: int,
        *,
        matcher: Callable[[object], bool],
        timeout: float = 10,
        description: str,
    ):
        """等待同一进程中满足 matcher 的新增可见顶层窗口。"""
        process_id = process_id_from_window(reference_hwnd)

        def find_window():
            for hwnd in visible_process_windows(process_id):
                if hwnd == reference_hwnd:
                    continue
                try:
                    app = Application(backend="uia").connect(handle=hwnd)
                    window = app.window(handle=hwnd)
                    if matcher(window):
                        return window
                except (ProcessNotFoundError, RuntimeError):
                    continue
            return None

        return wait_until(
            find_window,
            timeout=timeout,
            description=f"出现窗口：{description}",
        )
