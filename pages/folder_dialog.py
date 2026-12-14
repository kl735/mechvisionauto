# coding: utf-8
"""Windows 文件夹选择框 Page Object。"""

from __future__ import annotations

import time

from pywinauto import Application
from pywinauto.mouse import keyboard

from core.locator_config import LocatorConfig
from core.ui_text import UiTextAttribute
from utils.window_helper import (
    is_window_visible,
    process_id_from_window,
    visible_process_windows,
    wait_window_hidden,
)


class FolderDialog:
    """封装通用的 Windows 文件夹选择框。"""

    CLASS_NAME = "#32770"

    def __init__(self, window, timeout: float = 10) -> None:
        self.window = window
        self.timeout = timeout
        self._handle = window.handle
        self._locators = LocatorConfig()

    def _locator(self, locator_id: str, root=None):
        return self._locators.resolve(
            self.window if root is None else root,
            "folder_dialog",
            locator_id,
        )

    @classmethod
    def wait_for_open(
        cls,
        reference_hwnd: int,
        title: str,
        timeout: float = 10,
    ) -> "FolderDialog":
        """等待同一进程中标题匹配的文件夹选择框。"""
        process_id = process_id_from_window(reference_hwnd)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            for hwnd in visible_process_windows(process_id):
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
        raise TimeoutError(f"未出现“{title}”文件夹选择窗口")

    def is_open(self) -> bool:
        """文件夹选择框当前是否可见。关闭后用 Win32 判断，避免 UIA 访问已销毁句柄。"""
        return is_window_visible(self._handle)

    def current_path(self) -> str:
        """读取地址栏编辑框中的完整路径。"""
        self.window.set_focus()
        keyboard.send_keys("%d")
        edit = self._locator("address_edit")
        edit.wait("exists visible", timeout=self.timeout)
        return edit.wrapper_object().iface_value.CurrentValue.strip()

    def cancel_button(self):
        """定位“取消”按钮。"""
        button = self._locator("cancel_button")
        button.wait("exists visible enabled", timeout=self.timeout)
        return button

    def cancel(self) -> None:
        """取消选择并等待文件夹选择框关闭。"""
        hwnd = self.window.handle
        self.cancel_button().invoke()
        wait_window_hidden(hwnd, timeout=self.timeout)

    def folder_label(self):
        """定位说明当前选择类型的“文件夹:”文本。"""
        label = self._locator("folder_label")
        label.wait("exists visible", timeout=self.timeout)
        return label

    def select_folder_button(self):
        """定位“选择文件夹”按钮。"""
        button = self._locator("select_folder_button")
        button.wait("exists visible enabled", timeout=self.timeout)
        return button

    def folder_edit(self):
        """定位底部文件夹路径输入框。"""
        edit = self._locator("folder_edit")
        edit.wait("exists visible enabled", timeout=self.timeout)
        return edit

    def open_folder(self, folder) -> None:
        """输入目标文件夹并点击“选择文件夹”。"""
        edit = self.folder_edit().wrapper_object()
        edit.set_edit_text(str(folder))
        hwnd = self.window.handle
        self.select_folder_button().invoke()
        wait_window_hidden(hwnd, timeout=self.timeout)

    def file_name_edit(self):
        """定位文件选择框中的文件名输入框。"""
        combo = self._locator("file_name_combo")
        if combo.exists(timeout=1):
            edit = self._locator("nested_edit", root=combo)
            if edit.exists(timeout=1):
                return edit
        return self.folder_edit()

    def open_file(self, path) -> None:
        """输入 .vis 等文件完整路径并确认打开。"""
        edit = self.file_name_edit().wrapper_object()
        edit.set_edit_text(str(path))
        hwnd = self.window.handle
        self.select_folder_button().invoke()
        wait_window_hidden(hwnd, timeout=self.timeout)


class InvalidFolderNameDialog:
    """输入文件路径后，Windows 文件夹选择框弹出的“文件夹名无效”提示。"""

    CLASS_NAME = "#32770"
    EXPECTED_TEXT = UiTextAttribute("welcome.invalid_folder")

    def __init__(self, window, timeout: float = 10) -> None:
        self.window = window
        self.timeout = timeout
        self._handle = window.handle
        self._locators = LocatorConfig()

    def _locator(self, locator_id: str):
        return self._locators.resolve(self.window, "folder_dialog", locator_id)

    @classmethod
    def wait_for_open(
        cls,
        parent_hwnd: int,
        timeout: float = 10,
    ) -> "InvalidFolderNameDialog":
        """等待文件夹选择框弹出的“文件夹名无效”提示。"""
        process_id = process_id_from_window(parent_hwnd)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            for hwnd in visible_process_windows(process_id):
                if hwnd == parent_hwnd:
                    continue
                try:
                    app = Application(backend="uia").connect(handle=hwnd)
                    window = app.window(handle=hwnd)
                    info = window.element_info
                    if info.class_name != cls.CLASS_NAME:
                        continue
                    dialog = cls(window, timeout)
                    if cls.EXPECTED_TEXT in dialog.message_text():
                        return dialog
                except Exception:
                    continue
            time.sleep(0.1)
        raise TimeoutError("未出现“文件夹名无效”提示")

    def message_text(self) -> str:
        """读取提示框中的可见文本。"""
        texts = [
            control.window_text().strip()
            for control in self.window.descendants(control_type="Text")
            if control.is_visible() and control.window_text().strip()
        ]
        return "\n".join(dict.fromkeys(texts))

    def confirm(self) -> None:
        """点击“确定”并等待提示关闭。"""
        button = self._locator("invalid_folder_confirm")
        button.wait("exists visible enabled", timeout=self.timeout)
        hwnd = self._handle
        button.click_input()
        wait_window_hidden(hwnd, timeout=self.timeout)



