# coding: utf-8
"""Mech-Vision 消息弹窗 Page Object。"""

from __future__ import annotations

import time

from pywinauto import Application
from pywinauto.timings import TimeoutError as TimingsTimeoutError

from core.locator_config import LocatorConfig
from core.ui_text import UiTextAttribute, ui_label
from utils.window_helper import (
    process_id_from_window,
    visible_process_windows,
    wait_window_hidden,
)


class StyledMessageDialog:
    """封装 mmind::StyledMessageBox 提示框的共用操作。"""

    MESSAGE_BOX_CLASS = "mmind::StyledMessageBox"
    WINDOW_TITLE = "Mech-Vision"
    EXPECTED_TEXT = ""

    def __init__(self, window, timeout: float = 10) -> None:
        self.window = window
        self.timeout = timeout
        self._locators = LocatorConfig()

    def _locator(self, locator_id: str, **values: object):
        return self._locators.resolve(self.window, "message_dialog", locator_id, **values)

    @classmethod
    def wait_for_open(
        cls,
        reference_hwnd: int,
        timeout: float = 10,
    ) -> "StyledMessageDialog":
        """等待同一进程中、文案匹配的 StyledMessageBox。"""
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
                        info.class_name != cls.MESSAGE_BOX_CLASS
                        or info.name != cls.WINDOW_TITLE
                    ):
                        continue
                    dialog = cls(window, timeout)
                    expected = cls.expected_text()
                    if not expected or expected in dialog.message_text():
                        return dialog
                except Exception:
                    continue
            time.sleep(0.1)
        raise TimeoutError(
            f"未出现提示框：{cls.expected_text() or cls.MESSAGE_BOX_CLASS}"
        )

    def message_text(self) -> str:
        """获取提示框中的可见文本。"""
        texts = [
            control.window_text().strip()
            for control in self.window.descendants(control_type="Text")
            if control.is_visible() and control.window_text().strip()
        ]
        return "\n".join(dict.fromkeys(texts))

    def named_buttons(self) -> list[str]:
        """返回提示框中可见按钮的标题。"""
        return [
            button.window_text().strip()
            for button in self.window.descendants(control_type="Button")
            if button.is_visible() and button.window_text().strip()
        ]

    @classmethod
    def expected_text(cls) -> str:
        """返回当前语言下用于识别该提示框的文案。"""
        return cls.EXPECTED_TEXT

    def confirm_button(self):
        """定位“确定”按钮。"""
        button = self._locator("confirm_button")
        button.wait("exists visible enabled", timeout=self.timeout)
        return button

    def confirm(self) -> None:
        """点击“确定”并等待提示框关闭。"""
        hwnd = self.window.handle
        self.confirm_button().invoke()
        wait_window_hidden(hwnd, timeout=self.timeout)


class InvalidSolutionDialog(StyledMessageDialog):
    """封装选择非方案文件夹后弹出的提示框。"""

    EXPECTED_TEXT = UiTextAttribute("welcome.invalid_solution")


class LatestLibraryResourceDialog(StyledMessageDialog):
    """封装“当前已是最新案例库资源”提示框。"""

    EXPECTED_TEXT = UiTextAttribute("welcome.library_up_to_date")


class DuplicateNameDialog(StyledMessageDialog):
    """封装案例库创建时已存在同名方案/工程的提示框。"""

    EXPECTED_TEXT = "此位置已存在同名方案"


class UnsavedSolutionDialog(StyledMessageDialog):
    """封装未保存临时方案时点击“开始制作”弹出的提示框。"""

    @classmethod
    def expected_text(cls) -> str:
        return ui_label("accuracy.unsaved_solution_title")


class InvalidDriftSolutionDialog(StyledMessageDialog):
    """封装方案缺少相机采集步骤时点击“开始制作”弹出的提示框。"""

    @classmethod
    def expected_text(cls) -> str:
        return ui_label("accuracy.invalid_solution_title")


class DeleteGlobalVariableDialog(StyledMessageDialog):
    """封装删除全局变量时的确认提示框。"""

    EXPECTED_TEXT = UiTextAttribute("global_variables.delete_prefix")

    def confirm(self) -> None:
        """点击“是”并等待提示框关闭。"""
        hwnd = self.window.handle
        title = ui_label("message_dialog.yes")
        button = self._locator("yes_button", title=title)
        try:
            button.wait("exists visible enabled", timeout=self.timeout)
        except TimingsTimeoutError as exc:
            raise LookupError(
                f"全局变量删除确认框未找到可用按钮 {title!r}，"
                f"当前可见按钮：{self.named_buttons()!r}"
            ) from exc
        button.invoke()
        wait_window_hidden(hwnd, timeout=self.timeout)


class DownloadConfirmDialog:
    """封装案例库下载资源时的确认提示框。"""

    MESSAGE_BOX_CLASSES = {
        "mmind::StyledMessageBox",
        "#32770",
    }
    YES_TITLES = (
        "确定",
        "是(Y)",
        "是(&Y)",
        "是（Y）",
        "是",
        "Yes",
        "Yes(Y)",
        "Confirm",
        "OK",
        "Ok",
    )
    NO_TITLES = (
        "取消",
        "取消(N)",
        "取消(&N)",
        "否",
        "否(N)",
        "否(&N)",
        "否（N）",
        "No",
        "Cancel",
    )
    EXPECTED_TEXT = UiTextAttribute("welcome.download_message")

    def __init__(self, window, timeout: float = 10) -> None:
        self.window = window
        self.timeout = timeout

    @classmethod
    def wait_for_open(
        cls,
        reference_hwnd: int,
        timeout: float = 10,
    ) -> "DownloadConfirmDialog":
        """等待同一进程中的下载确认框出现。"""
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
                    dialog = cls(window, timeout=10)
                    class_name = info.class_name or ""
                    if (
                        class_name in cls.MESSAGE_BOX_CLASSES
                        or "MessageBox" in class_name
                        or dialog.yes_button_control() is not None
                    ):
                        if dialog.yes_button_control() is not None:
                            return dialog
                except Exception:
                    continue
            time.sleep(0.1)
        raise TimeoutError("未出现案例库下载确认框")

    def message_text(self) -> str:
        """读取下载确认框中的可见提示文案。"""
        texts = [
            control.window_text().strip()
            for control in self.window.descendants(control_type="Text")
            if control.is_visible() and control.window_text().strip()
        ]
        return "\n".join(dict.fromkeys(texts))

    def _download_button(self, key: str):
        """已识别下载提示正文时，只匹配当前语言下唯一可见的按钮。"""
        title = ui_label(key)
        matches = [
            button for button in self.window.descendants(control_type="Button")
            if button.is_visible() and button.window_text().strip() == title
        ]
        return matches[0] if len(matches) == 1 else None

    def yes_button_control(self):
        """定位下载确认按钮；创建方案等其他提示保留原有定位方式。"""
        if self.EXPECTED_TEXT in self.message_text():
            return self._download_button("welcome.download_confirm")
        try:
            buttons = self.window.descendants(control_type="Button")
        except Exception:
            return None
        for button in buttons:
            title = button.window_text().strip()
            if (
                title in self.YES_TITLES
                or title.startswith("是")
                or title.lower().startswith("yes")
            ):
                return button
        return None

    def named_buttons(self) -> list[str]:
        """返回确认框中可见按钮的标题。"""
        return [
            button.window_text().strip()
            for button in self.window.descendants(control_type="Button")
            if button.is_visible() and button.window_text().strip()
        ]

    def cancel_button(self):
        """定位“取消”按钮，找不到时返回 None。"""
        if self.EXPECTED_TEXT in self.message_text():
            return self._download_button("welcome.download_cancel")
        try:
            buttons = self.window.descendants(control_type="Button")
        except Exception:
            return None
        for button in buttons:
            title = button.window_text().strip()
            if (
                title in self.NO_TITLES
                or title.startswith("取消")
                or title.startswith("否")
            ):
                return button
        return None

    def confirm(self) -> None:
        """点击“是”并等待确认框关闭。"""
        button = self.yes_button_control()
        if button is None:
            raise LookupError("下载确认框中未找到“是”按钮")
        hwnd = self.window.handle
        self.window.set_focus()
        button.invoke()
        wait_window_hidden(hwnd, timeout=self.timeout)

