# coding: utf-8
"""临时方案（未保存过）关闭时弹出的提示框，以及“方案另存为…”对话框。"""

from __future__ import annotations

import time

import win32gui  # pyright: ignore[reportMissingModuleSource]
from pywinauto import Application, keyboard
from pywinauto import timings as pywinauto_timings
from pywinauto.keyboard import send_keys

from core.locator_config import LocatorConfig
from core.ui_text import UiTextAttribute, ui_label
from utils.window_helper import (
    process_id_from_window,
    visible_process_windows,
    wait_window_hidden,
)


class UnsavedSolutionDialog:
    """关闭有改动的方案时弹出的提示框。

    两种提示文字：
    - 临时方案：“方案存储在临时目录。是否保存对方案所作的更改，然后关闭？”
    - 已保存方案：“未保存对工程所作的更改。是否保存对方案所作的更改？”
      （方案里的相机被删光等导致工程不再有可用相机时，关闭方案会出现）
    """

    CLASS_NAME = "mmind::StyledMessageBox"
    MESSAGE = UiTextAttribute("solution.unsaved.temporary")
    SAVED_MESSAGE = UiTextAttribute("solution.unsaved.saved")

    @classmethod
    def messages(cls) -> tuple[str, ...]:
        """返回用于识别提示框的正文片段。"""
        return (cls.MESSAGE, cls.SAVED_MESSAGE)

    def __init__(self, window, timeout: float = 5) -> None:
        self.window = window
        self.timeout = timeout
        # 缓存原生句柄：窗口关闭后 UIA 包装对象无法再解析
        self._handle: int = window.handle
        self._locators = LocatorConfig()

    @classmethod
    def wait_for_open(
        cls, reference_hwnd: int, timeout: float = 5
    ) -> "UnsavedSolutionDialog | None":
        """等待提示框出现并返回；超时没有出现（方案无改动）返回 None。"""
        process_id = process_id_from_window(reference_hwnd)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            for hwnd in visible_process_windows(process_id):
                if hwnd == reference_hwnd:
                    continue
                try:
                    window = Application(backend="uia").connect(handle=hwnd).window(handle=hwnd)
                    if window.exists(timeout=0.2) and window.element_info.class_name == cls.CLASS_NAME:
                        texts = "\n".join(_texts(window))
                        if any(message in texts for message in cls.messages()):
                            return cls(window, timeout)
                except Exception:
                    continue
            time.sleep(0.1)
        return None

    @property
    def is_temporary(self) -> bool:
        """当前方案是否为临时方案（未保存到磁盘）。"""
        return self.MESSAGE in "\n".join(_texts(self.window))

    @property
    def handle(self) -> int:
        return self._handle

    def _button(self, title: str):
        button = self._locators.resolve(
            self.window,
            "unsaved_solution_dialog",
            "button",
            title=title,
        )
        button.wait("exists visible enabled", timeout=self.timeout)
        return button

    def _click_button_until_closed(self, title: str, timeout: float) -> None:
        """点击按钮并等待提示框关闭。

        软件刚启动或提示框不在前台时，点击偶发不生效，因此在超时内重试。
        """
        handle = self.handle
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if not win32gui.IsWindow(handle) or not win32gui.IsWindowVisible(handle):
                return
            try:
                self._button(title).click_input()
            except pywinauto_timings.TimeoutError:
                pass
            try:
                wait_window_hidden(handle, 2)
                return
            except TimeoutError:
                time.sleep(0.3)
        raise TimeoutError(f"点击“{title}”后 {timeout} 秒内提示框未关闭：handle={handle}")

    def discard(self) -> None:
        """点击“丢弃”：不保存，关闭方案并删除临时文件夹。"""
        self._click_button_until_closed(ui_label("solution.unsaved.discard"), 10)

    def save(self) -> None:
        """点击“保存”：已保存过的方案直接保存并关闭（不弹另存为）。"""
        self._click_button_until_closed(ui_label("solution.unsaved.save"), 10)

    def cancel(self) -> None:
        """点击“取消”：不关闭方案，留在当前方案。"""
        self._click_button_until_closed(ui_label("solution.unsaved.cancel"), 10)

    def save_as(self, folder: str) -> None:
        """点击“保存”并把方案另存到指定文件夹（文件夹必须事先存在）。

        临时方案的“保存”是“另存并关闭”：完成后方案被关闭。
        """
        handle = self.handle
        self._button(ui_label("solution.unsaved.save")).click_input()
        wait_window_hidden(handle, self.timeout)
        SaveSolutionAsDialog.wait_for_open(self.handle, timeout=10).select_folder(folder)


class SaveSolutionAsDialog:
    """系统“方案另存为…”对话框：选择一个已存在的文件夹保存方案。"""

    TITLE = "方案另存为…"

    def __init__(self, window, timeout: float = 5) -> None:
        self.window = window
        self.timeout = timeout
        self._locators = LocatorConfig()

    @classmethod
    def wait_for_open(cls, reference_hwnd: int, timeout: float = 10) -> "SaveSolutionAsDialog":
        """等待同一进程中的“方案另存为…”对话框出现。"""
        process_id = process_id_from_window(reference_hwnd)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            app = Application(backend="win32").connect(process=process_id)
            for window in app.windows(class_name="#32770", top_level_only=True):
                try:
                    if window.is_visible() and window.window_text() == cls.TITLE:
                        return cls(
                            app.window(handle=window.handle), timeout
                        )
                except Exception:
                    continue
            time.sleep(0.2)
        raise TimeoutError(f"未出现对话框：{cls.TITLE}")

    @property
    def handle(self) -> int:
        return self.window.handle

    def select_folder(self, folder: str) -> None:
        """在“文件夹：”框输入路径并点击“选择文件夹”，等待对话框关闭。"""
        button = self._locators.resolve(
            self.window,
            "save_solution_as",
            "select_folder_button",
            title=ui_label("welcome.select_folder"),
        )
        button.wait("exists visible", timeout=self.timeout)
        # “文件夹：”输入框是按钮上方最宽的 Edit（控件 ID 在不同版本中不固定）
        edit = max(
            (c for c in self.window.descendants(class_name="Edit") if c.is_visible()),
            key=lambda c: c.rectangle().width(),
        )
        edit.click_input()
        send_keys("^a{BACKSPACE}")
        send_keys(str(folder), with_spaces=True)
        time.sleep(0.5)
        handle = self.handle
        button.click_input()
        wait_window_hidden(handle, 15)


def _texts(window) -> list[str]:
    return [
        control.window_text().strip()
        for control in window.wrapper_object().descendants()
        if control.window_text().strip()
    ]
