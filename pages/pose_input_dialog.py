# coding: utf-8
"""标定板位姿输入弹窗 Page Object。"""

from __future__ import annotations

import time

import win32clipboard  # pyright: ignore[reportMissingModuleSource]
import win32con  # pyright: ignore[reportMissingModuleSource]
from pywinauto import Application
from pywinauto.keyboard import send_keys

from core.locator_config import LocatorConfig
from core.ui_text import ui_label
from utils.window_helper import (
    is_window_visible,
    process_id_from_window,
    visible_process_windows,
    wait_window_hidden,
)
from utils.ui_wait import focus_and_verify, wait_until


def set_clipboard_text(text: str, attempts: int = 10) -> None:
    """写入 Unicode 文本到系统剪贴板，被其它进程占用时重试。"""
    last_error: Exception | None = None
    for attempt in range(attempts):
        try:
            win32clipboard.OpenClipboard()
            try:
                win32clipboard.EmptyClipboard()
                win32clipboard.SetClipboardData(win32con.CF_UNICODETEXT, text)
            finally:
                win32clipboard.CloseClipboard()
            return
        except Exception as error:
            last_error = error
            time.sleep(0.1 + 0.1 * attempt)
    raise RuntimeError(f"写入剪贴板失败：{text!r}") from last_error


def clipboard_text() -> str:
    """读取系统剪贴板中的 Unicode 文本。"""
    win32clipboard.OpenClipboard()
    try:
        return str(win32clipboard.GetClipboardData(win32con.CF_UNICODETEXT))
    finally:
        win32clipboard.CloseClipboard()


class PoseInputDialog:
    """封装“位姿输入”对话框及嵌套校验提示。"""

    CLASS_NAME = "mmind::Dialog"

    @classmethod
    def window_title(cls) -> str:
        """返回当前界面语言下的窗口名称。"""
        return ui_label("accuracy.pose_input_title")

    def __init__(self, window, timeout: float = 10) -> None:
        self.window = window
        self.timeout = timeout
        self._handle = window.handle
        self._locators = LocatorConfig()

    def _criteria(self, locator_id: str) -> dict[str, object]:
        return self._locators.criteria("pose_input", locator_id)[0]

    @staticmethod
    def _matches(control, criteria: dict[str, object]) -> bool:
        info = control.element_info
        if (
            "control_type" in criteria
            and info.control_type != criteria["control_type"]
        ):
            return False
        if (
            "class_name" in criteria
            and info.class_name != criteria["class_name"]
        ):
            return False
        if (
            "auto_id" in criteria
            and info.automation_id != criteria["auto_id"]
        ):
            return False
        if "title" in criteria and control.window_text().strip() != criteria["title"]:
            return False
        return True

    @classmethod
    def wait_for_open(
        cls,
        reference_hwnd: int,
        timeout: float = 10,
    ) -> "PoseInputDialog":
        """等待同一进程中的“位姿输入”窗口出现。"""
        title = cls.window_title()
        process_id = process_id_from_window(reference_hwnd)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            for hwnd in visible_process_windows(process_id):
                if hwnd == reference_hwnd:
                    continue
                try:
                    app = Application(backend="uia").connect(handle=hwnd)
                    window = app.window(handle=hwnd)
                    info = window.element_info
                    if (
                        info.name == title
                        and info.class_name == cls.CLASS_NAME
                    ):
                        return cls(window, timeout)
                except Exception:
                    continue
            time.sleep(0.1)
        raise TimeoutError(f"未出现窗口：{title}")

    def is_open(self) -> bool:
        """位姿输入窗口当前是否可见。"""
        return is_window_visible(self._handle)

    def line_edit(self):
        """定位位姿四元数输入框。"""
        deadline = time.monotonic() + self.timeout
        while time.monotonic() < deadline:
            try:
                criteria = self._criteria("line_edit")
                for control in self.window.descendants():
                    if control.is_visible() and self._matches(control, criteria):
                        return control
            except Exception:
                pass
            time.sleep(0.1)
        raise TimeoutError("位姿输入窗口中未找到输入框")

    def confirm_button(self):
        """定位对话框自身的“确定”按钮。"""
        return self._matching_button("confirm_button")

    def cancel_button(self):
        """定位“取消”按钮。"""
        return self._matching_button("cancel_button")

    def is_confirm_enabled(self) -> bool:
        """确定按钮当前是否可用。"""
        return bool(self.confirm_button().is_enabled())

    def value(self) -> str:
        """读取输入框当前文本。"""
        edit = self.line_edit()
        try:
            return str(edit.get_value())
        except Exception:
            return edit.window_text()

    def set_text(self, text: str) -> None:
        """优先通过 UIA 设置文本，避免修改系统剪贴板。"""
        edit = self.line_edit()
        try:
            edit.set_edit_text(text)
        except (AttributeError, RuntimeError):
            focus_and_verify(self._handle)
            edit.click_input()
            send_keys("^a{BACKSPACE}")
            if text:
                set_clipboard_text(text)
                send_keys("^v")
        wait_until(
            lambda: self.value() == text,
            timeout=self.timeout,
            description=f"位姿输入框值更新为 {text!r}",
        )

    def paste(self) -> None:
        """将剪贴板内容粘贴到输入框。"""
        focus_and_verify(self._handle)
        self.line_edit().click_input()
        send_keys("^a^v")

    def confirm(self) -> str | None:
        """点击确定。校验失败返回提示文案，成功则窗口关闭并返回 None。"""
        self.confirm_button().click_input()
        deadline = time.monotonic() + self.timeout
        while time.monotonic() < deadline:
            if not self.is_open():
                return None
            message = self.nested_message_text()
            if message:
                return message
            time.sleep(0.1)
        raise TimeoutError("点击确定后位姿输入未关闭也未提示")

    def nested_message_text(self) -> str:
        """读取嵌套 StyledMessageBox 的提示文案，没有则返回空串。"""
        try:
            box = self._nested_message_box()
            return self._message_text(box) if box is not None else ""
        except Exception:
            # 点击确定后窗口可能正在销毁，交由 confirm 重新检查窗口状态。
            return ""

    @staticmethod
    def _message_text(box) -> str:
        texts = [
            control.window_text().strip()
            for control in box.descendants(control_type="Text")
            if control.is_visible() and control.window_text().strip()
        ]
        return "\n".join(dict.fromkeys(texts))

    def dismiss_nested_message(self) -> str:
        """关闭当前校验提示，确认位姿窗口恢复可用后再允许下一次输入。"""
        title = ui_label("accuracy.pose_input_confirm_button")
        criteria = self._locators.criteria(
            "pose_input", "nested_confirm_button", title=title
        )
        deadline = time.monotonic() + self.timeout
        visible_titles = []
        while time.monotonic() < deadline:
            box = self._nested_message_box()
            if box is None:
                time.sleep(0.1)
                continue
            visible_titles = []
            for button in box.descendants(control_type="Button"):
                if not button.is_visible():
                    continue
                visible_titles.append(button.window_text().strip())
                if not button.is_enabled() or not any(
                    self._matches(button, item) for item in criteria
                ):
                    continue
                message = self._message_text(box)
                handle = box.handle
                button.click_input()
                wait_until(
                    lambda: (
                        not is_window_visible(handle)
                        and self.is_open()
                        and self.window.is_enabled()
                        and self._nested_message_box() is None
                    ),
                    timeout=self.timeout,
                    description=f"关闭位姿校验提示并恢复输入：handle={handle}, {message!r}",
                )
                return message
            time.sleep(0.1)
        raise TimeoutError(
            f"位姿校验提示未找到可用按钮 {title!r}，可见按钮：{visible_titles!r}"
        )

    def cancel(self) -> None:
        """取消输入并等待窗口关闭。"""
        self.cancel_button().click_input()
        wait_window_hidden(self._handle, timeout=self.timeout)

    def _matching_button(self, locator_id: str):
        candidates = self._locators.criteria("pose_input", locator_id)
        deadline = time.monotonic() + self.timeout
        while time.monotonic() < deadline:
            try:
                for criteria in candidates:
                    for control in self.window.descendants(
                        control_type=criteria["control_type"],
                    ):
                        if control.is_visible() and self._matches(control, criteria):
                            return control
            except Exception:
                pass
            time.sleep(0.1)
        titles = [item.get("title") for item in candidates]
        raise TimeoutError(f"位姿输入窗口中未找到按钮：{titles}")

    def _nested_message_box(self):
        if not self.is_open():
            return None
        criteria = self._criteria("nested_message")
        for control in self.window.descendants():
            if control.is_visible() and self._matches(control, criteria):
                return control
        return None
