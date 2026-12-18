# coding: utf-8
"""相机相关确认弹窗 Page Object。"""

from __future__ import annotations

import time

import win32gui  # pyright: ignore[reportMissingModuleSource]
from pywinauto import Application

from core.locator_config import LocatorConfig
from core.ui_text import UiTextAttribute, ui_label
from utils.window_helper import (
    process_id_from_window,
    visible_process_windows,
    wait_window_hidden,
)


def find_process_window(pid: int, class_name: str):
    """按窗口类名在同一进程中查找可见顶层窗口。"""
    for hwnd in visible_process_windows(pid):
        try:
            window = Application(backend="uia").connect(handle=hwnd).window(handle=hwnd)
            if window.element_info.class_name == class_name:
                return window
        except Exception:
            continue
    return None


class QuitConfirmDialog:
    """“添加相机”点取消/关闭/确定时弹出的二次确认框。"""

    CLASS_NAME = "mmind::StyledMessageBox"
    TITLE = UiTextAttribute("camera.quit_title")
    MESSAGE = UiTextAttribute("camera.quit_message")

    def __init__(self, window, timeout: float = 5) -> None:
        self.window = window
        self.timeout = timeout
        self._locators = LocatorConfig()

    def _locator(self, locator_id: str, **values):
        return self._locators.resolve(
            self.window,
            "camera_message",
            locator_id,
            **values,
        )

    @classmethod
    def wait_for_open(cls, reference_hwnd: int, timeout: float = 5) -> "QuitConfirmDialog":
        """等待二次确认框出现。"""
        pid = process_id_from_window(reference_hwnd)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            window = find_process_window(pid, cls.CLASS_NAME)
            if window is not None:
                texts = [
                    d.window_text().strip()
                    for d in window.descendants()
                    if d.window_text().strip()
                ]
                if cls.TITLE in texts:
                    return cls(window, timeout)
            time.sleep(0.1)
        raise TimeoutError("未出现退出确认框")

    @property
    def handle(self) -> int:
        """返回确认框原生句柄。"""
        return self.window.handle

    def texts(self) -> list[str]:
        """返回确认框中的全部文字。"""
        return [
            d.window_text().strip()
            for d in self.window.descendants()
            if d.window_text().strip()
        ]

    def _button(self, title: str):
        buttons = {
            "是(Y)": ("yes_button", "camera.message.yes"),
            "否(N)": ("no_button", "camera.message.no"),
        }
        if title in buttons:
            locator_id, text_key = buttons[title]
            button = self._locator(locator_id, title=ui_label(text_key))
        else:
            button = self.window.child_window(title=title, control_type="Button")
        button.wait("exists visible enabled", timeout=self.timeout)
        return button

    def confirm_yes(self) -> None:
        """点击“是(Y)”：直接关闭添加界面，不添加相机。"""
        handle = self.handle
        self._button("是(Y)").click_input()
        wait_window_hidden(handle, 5)

    def confirm_no(self) -> None:
        """点击“否(N)”：取消本次关闭操作，留在添加界面。"""
        self._button("否(N)").click_input()
        time.sleep(0.5)

class DeleteCameraConfirmDialog:
    """封装“确定要删除相机…”的确认框（mmind::StyledMessageBox）。"""

    CLASS_NAME = "mmind::StyledMessageBox"
    TITLE = "Mech-Vision"
    CONTROL_TYPE = "Window"
    EXPECTED_PREFIX = UiTextAttribute("camera.delete_prefix")
    BUTTON_CLASS_NAME = "QPushButton"
    CONFIRM_TITLE = UiTextAttribute("camera.message.yes")
    CANCEL_TITLE = UiTextAttribute("camera.message.no")

    def __init__(self, window, timeout: float = 5) -> None:
        self.window = window
        self.timeout = timeout
        self._handle = window.handle
        self._locators = LocatorConfig()

    def _locator(self, locator_id: str, **values):
        return self._locators.resolve(
            self.window,
            "camera_message",
            locator_id,
            **values,
        )

    @classmethod
    def wait_for_open(
        cls,
        reference_hwnd: int,
        camera_name: str | None = None,
        timeout: float = 5,
    ) -> "DeleteCameraConfirmDialog":
        """等待删除确认框出现；给出 camera_name 时同时校验提示文字。"""
        process_id = process_id_from_window(reference_hwnd)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            for hwnd in visible_process_windows(process_id):
                if hwnd == reference_hwnd:
                    continue
                try:
                    window = Application(backend="uia").connect(handle=hwnd).window(handle=hwnd)
                    if window.element_info.class_name != cls.CLASS_NAME:
                        continue
                    dialog = cls(window, timeout)
                    text = dialog.message_text()
                    if cls.EXPECTED_PREFIX not in text:
                        continue
                    if camera_name is None or camera_name in text:
                        return dialog
                except Exception:
                    continue
            time.sleep(0.1)
        raise TimeoutError(
            f"未出现删除相机 {camera_name!r} 的确认框"
        )

    @property
    def handle(self) -> int:
        """返回确认框原生句柄。"""
        return self._handle

    def is_visible(self) -> bool:
        """确认框是否仍可见。"""
        return bool(
            win32gui.IsWindow(self._handle)
            and win32gui.IsWindowVisible(self._handle)
        )

    def is_open(self) -> bool:
        """判断确认框是否仍然可见。"""
        return self.is_visible()

    def message_text(self) -> str:
        """返回确认框中的提示文字（按行合并）。"""
        texts = [
            control.window_text().strip()
            for control in self.window.descendants(control_type="Text")
            if control.is_visible() and control.window_text().strip()
        ]
        return "\n".join(dict.fromkeys(texts))

    def _button(self, title: str):
        buttons = {
            "是(Y)": ("yes_button", "camera.message.yes"),
            "否(N)": ("no_button", "camera.message.no"),
        }
        if title in buttons:
            locator_id, text_key = buttons[title]
            button = self._locator(locator_id, title=ui_label(text_key))
        else:
            button = self.window.child_window(
                title=title,
                control_type="Button",
            )
        button.wait("exists visible", timeout=self.timeout)
        return button

    def _named_button(self, title: str):
        """旧版接口：按标题定位确认框按钮。"""
        buttons = {
            "是(Y)": ("yes_button_qpush", "camera.message.yes"),
            "否(N)": ("no_button_qpush", "camera.message.no"),
        }
        if title in buttons:
            locator_id, text_key = buttons[title]
            button = self._locator(locator_id, title=ui_label(text_key))
        else:
            button = self.window.child_window(
                title=title,
                class_name=self.BUTTON_CLASS_NAME,
                control_type="Button",
            )
        button.wait("exists visible enabled", timeout=self.timeout)
        return button.wrapper_object()

    def confirm_yes(self) -> None:
        """点击“是(Y)”并等待确认框关闭。"""
        hwnd = self.handle
        self._button("是(Y)").click_input()
        wait_window_hidden(hwnd, self.timeout)

    def confirm(self) -> None:
        """旧版接口：点击“是(Y)”并等待确认框关闭。"""
        self.confirm_yes()

    def confirm_no(self) -> None:
        """点击“否(N)”并等待确认框关闭。"""
        hwnd = self.handle
        self._button("否(N)").click_input()
        wait_window_hidden(hwnd, self.timeout)

    def cancel(self) -> None:
        """旧版接口：点击“否(N)”并等待确认框关闭。"""
        self.confirm_no()

class AddCameraIncompleteSetupDialog:
    """封装添加相机窗口内的“设置未完成”确认框。"""

    TITLE = "Mech-Vision"
    CLASS_NAME = "mmind::StyledMessageBox"
    CONTROL_TYPE = "Window"
    EXPECTED_TITLE = UiTextAttribute("camera.quit_title")
    EXPECTED_MESSAGE = UiTextAttribute("camera.quit_message")
    BUTTON_CLASS_NAME = "QPushButton"
    CONFIRM_TITLE = UiTextAttribute("camera.message.yes")
    CANCEL_TITLE = UiTextAttribute("camera.message.no")

    def __init__(self, window, timeout: float = 10) -> None:
        self.window = window
        self.timeout = timeout
        self._handle = window.handle
        self._locators = LocatorConfig()

    def _locator(self, locator_id: str, **values):
        return self._locators.resolve(
            self.window,
            "camera_message",
            locator_id,
            **values,
        )

    @property
    def handle(self) -> int:
        """返回确认框原生句柄。"""
        return self._handle

    def exists(self) -> bool:
        """确认框是否仍存在。"""
        return self.window.exists(timeout=0.2)

    def is_visible(self) -> bool:
        """确认框是否可见。"""
        return self.exists() and bool(self.window.is_visible())

    def is_open(self) -> bool:
        """确认框是否存在且可见。"""
        return self.exists() and self.is_visible()

    def message_text(self) -> str:
        """读取确认框中的可见文本。"""
        texts = [
            item.window_text().strip()
            for item in self.window.descendants(control_type="Text")
            if item.is_visible() and item.window_text().strip()
        ]
        return "\n".join(dict.fromkeys(texts))

    def _named_button(self, title: str):
        """按标题定位确认框按钮。"""
        buttons = {
            "是(Y)": ("yes_button_qpush", "camera.message.yes"),
            "否(N)": ("no_button_qpush", "camera.message.no"),
        }
        if title in buttons:
            locator_id, text_key = buttons[title]
            button = self._locator(locator_id, title=ui_label(text_key))
        else:
            button = self.window.child_window(
                title=title,
                class_name=self.BUTTON_CLASS_NAME,
                control_type="Button",
            )
        button.wait("exists visible enabled", timeout=self.timeout)
        return button.wrapper_object()

    def confirm_button(self):
        """定位确认按钮。"""
        return self._named_button("是(Y)")

    def cancel_button(self):
        """定位取消按钮。"""
        return self._named_button("否(N)")

    def confirm(self) -> None:
        """点击“是(Y)”，等待确认框关闭。"""
        self.confirm_button().click_input()
        wait_window_hidden(self._handle, timeout=self.timeout)

    def cancel(self) -> None:
        """点击“否(N)”，等待确认框关闭。"""
        self.cancel_button().click_input()
        wait_window_hidden(self._handle, timeout=self.timeout)
