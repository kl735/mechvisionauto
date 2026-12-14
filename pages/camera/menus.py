# coding: utf-8
"""相机列表菜单 Page Object。"""

from __future__ import annotations

import time

import win32gui  # pyright: ignore[reportMissingModuleSource]
from pywinauto import Application

from core.locator_config import LocatorConfig
from core.ui_text import UiTextAttribute
from utils.window_helper import (
    process_id_from_window,
    visible_process_windows,
    wait_window_hidden,
)

# “更多”按钮弹出菜单的原生类名；UIA 类名仍是 QMenu
POPUP_MENU_CLASSES = ("QMenu", "Qt5152QWindowPopupDropShadowSaveBits")


class CameraRowMenu:
    """封装相机行“更多”按钮弹出的菜单（重命名 / 删除）。"""

    ITEM_RENAME = UiTextAttribute("camera.menu.rename")
    ITEM_DELETE = UiTextAttribute("camera.menu.delete")
    CLASS_NAME = "QMenu"
    ITEM_CONTROL_TYPE = "MenuItem"

    def __init__(self, window, timeout: float = 5) -> None:
        self.window = window
        self.timeout = timeout
        self._locators = LocatorConfig()

    def _locator(self, locator_id: str, **values):
        return self._locators.resolve(
            self.window,
            "camera_row_menu",
            locator_id,
            **values,
        )

    @classmethod
    def _find_popup(cls, reference_hwnd: int):
        process_id = process_id_from_window(reference_hwnd)
        for hwnd in visible_process_windows(process_id):
            if hwnd == reference_hwnd:
                continue
            try:
                if win32gui.GetClassName(hwnd) not in POPUP_MENU_CLASSES:
                    continue
                window = Application(backend="uia").connect(handle=hwnd).window(handle=hwnd)
                items = window.descendants(control_type="MenuItem")
                names = [item.window_text().strip() for item in items]
                if cls.ITEM_RENAME in names and cls.ITEM_DELETE in names:
                    return window
            except Exception:
                continue
        return None

    @classmethod
    def open_by_click(
        cls,
        reference_hwnd: int,
        coords: tuple[int, int],
        timeout: float = 5,
    ) -> "CameraRowMenu":
        """点击屏幕坐标处的“更多”按钮并等待菜单出现。

        偶发点击后菜单不弹出，因此失败时重新置前窗口再点，最多尝试 3 次。
        """
        from pywinauto import mouse

        deadline = time.monotonic() + timeout
        last_error: Exception | None = None
        while time.monotonic() < deadline:
            try:
                win32gui.SetForegroundWindow(reference_hwnd)
            except Exception as exc:
                last_error = exc
            time.sleep(0.2)
            mouse.click(coords=coords)
            time.sleep(1.0)
            window = cls._find_popup(reference_hwnd)
            if window is not None:
                return cls(window, timeout)
            time.sleep(0.3)
        raise TimeoutError(
            f"点击 {coords!r} 后未出现相机行“更多”菜单"
        ) from last_error

    @classmethod
    def wait_for_open(
        cls,
        reference_hwnd: int,
        timeout: float = 5,
    ) -> "CameraRowMenu":
        """等待同一进程中包含“重命名”和“删除”的菜单出现。"""
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            window = cls._find_popup(reference_hwnd)
            if window is not None:
                return cls(window, timeout)
            time.sleep(0.1)
        raise TimeoutError("未出现包含“重命名”和“删除”的菜单")

    @property
    def handle(self) -> int:
        """返回菜单原生句柄。"""
        return self.window.handle

    def item_names(self) -> list[str]:
        """返回菜单项名称。"""
        return [
            item.window_text().strip()
            for item in self.window.descendants(control_type="MenuItem")
        ]

    def item(self, title: str):
        """按标题定位菜单项。"""
        return self._locator("menu_item", title=title)

    def click_item(self, title: str) -> None:
        """点击菜单项并等待菜单关闭。"""
        hwnd = self.handle
        self.item(title).click_input()
        wait_window_hidden(hwnd, self.timeout)

CameraMoreMenu = CameraRowMenu
