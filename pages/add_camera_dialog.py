# coding: utf-8
"""“添加相机”窗口及其二次确认弹窗的 Page Object。"""

from __future__ import annotations

import time

import win32gui  # pyright: ignore[reportMissingModuleSource]
from pywinauto import Application, mouse

from utils.window_helper import (
    process_id_from_window,
    visible_process_windows,
    wait_window_hidden,
)


def find_process_window(pid: int, class_name: str):
    """按窗口类名在同一进程中查找可见顶层窗口，返回 UIA 窗口包装对象。"""
    app = Application(backend="uia").connect(process=pid)
    for hwnd in visible_process_windows(pid):
        try:
            window = app.window(handle=hwnd)
            if window.element_info.class_name == class_name:
                return window
        except Exception:
            continue
    return None


class QuitConfirmDialog:
    """“添加相机”点取消/关闭/确定时弹出的二次确认框。"""

    CLASS_NAME = "mmind::StyledMessageBox"
    TITLE = "设置未完成"
    MESSAGE = "退出后，所有操作将不会被保存，是否确认退出？"

    def __init__(self, window, timeout: float = 5) -> None:
        self.window = window
        self.timeout = timeout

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


class AddCameraDialog:
    """封装“相机助手 → 2D相机管理 → 添加”打开的“添加相机”窗口。"""

    TITLE = "添加相机"
    CLASS_NAME = "mmind::CameraConnectionAssistant"
    CONTENT_ID = "mmind__Dialog.dialogFrame.contentWidget"
    WIDGET_ID = f"{CONTENT_ID}.mmind__CameraConnectionWidget"
    LIST_CLASS = "mmind::CameraListView"

    def __init__(self, window, timeout: float = 15) -> None:
        self.window = window
        self.timeout = timeout
        self._handle: int = window.handle

    @classmethod
    def wait_for_open(cls, reference_hwnd: int, timeout: float = 15) -> "AddCameraDialog":
        """等待“添加相机”窗口出现。"""
        pid = process_id_from_window(reference_hwnd)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            window = find_process_window(pid, cls.CLASS_NAME)
            if window is not None:
                return cls(window, timeout)
            time.sleep(0.1)
        raise TimeoutError(f"未出现窗口：{cls.TITLE}")

    @property
    def handle(self) -> int:
        """返回窗口原生句柄（窗口关闭后仍可访问）。"""
        return self._handle

    def is_visible(self) -> bool:
        """窗口是否仍然存在且可见（用 Win32 判断，窗口关闭后不抛错）。"""
        return bool(
            win32gui.IsWindow(self._handle) and win32gui.IsWindowVisible(self._handle)
        )

    # ---- 基础控件 ----

    def _tree(self):
        tree = self.window.child_window(class_name=self.LIST_CLASS, control_type="Tree")
        tree.wait("exists visible", timeout=self.timeout)
        return tree.wrapper_object()

    def message_text(self) -> str:
        """返回底部消息框的文字。"""
        box = self.window.child_window(auto_id=f"{self.WIDGET_ID}.msgBoxGroup.msgBox")
        return box.wrapper_object().window_text().strip()

    def wait_message(self, timeout: float = 20) -> str:
        """等待消息框出现非空文字并返回。"""
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            text = self.message_text()
            if text:
                return text
            time.sleep(0.2)
        raise TimeoutError("消息框在指定时间内没有输出")

    def _button(self, title: str):
        button = self.window.child_window(title=title, control_type="Button")
        button.wait("exists visible enabled", timeout=self.timeout)
        return button

    # ---- 相机列表 ----

    def wait_camera(self, serial_number: str, timeout: float = 15) -> None:
        """等待列表枚举出指定 SN 的相机。"""
        item = self.window.child_window(title=serial_number, control_type="TreeItem")
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if item.exists(timeout=0.3):
                return
            time.sleep(0.2)
        raise TimeoutError(f"列表中未枚举到相机：{serial_number}")

    def _scroll_to_camera(self, serial_number: str) -> None:
        """把列表滚动到指定 SN 的相机行完全可见。

        目标相机在列表底部时，其“操作”列会被列表下边缘裁掉，
        导致连接按钮不可见、不可点击。
        """
        tree = self._tree()
        tree_rect = tree.rectangle()
        center = ((tree_rect.left + tree_rect.right) // 2, (tree_rect.top + tree_rect.bottom) // 2)
        sn_item = self.window.child_window(title=serial_number, control_type="TreeItem").wrapper_object()
        if sn_item.rectangle().bottom <= tree_rect.bottom:
            return
        mouse.move(coords=center)
        for _ in range(10):
            mouse.scroll(coords=center, wheel_dist=-3)
            time.sleep(0.2)
            if sn_item.rectangle().bottom <= tree_rect.bottom:
                break
        time.sleep(0.5)

    def _row_cells(self, serial_number: str) -> list:
        """返回指定 SN 所在行的全部可见单元格，按从左到右排序。"""
        sn_item = self.window.child_window(title=serial_number, control_type="TreeItem").wrapper_object()
        top = sn_item.rectangle().top
        cells = [
            item
            for item in self._tree().descendants(control_type="TreeItem")
            if item.is_visible() and abs(item.rectangle().top - top) <= 2
        ]
        return sorted(cells, key=lambda c: c.rectangle().left)

    def select_camera(self, serial_number: str) -> None:
        """选中指定 SN 的相机行。"""
        self._scroll_to_camera(serial_number)
        self.window.child_window(title=serial_number, control_type="TreeItem").click_input()
        time.sleep(0.5)

    def camera_ip(self, serial_number: str) -> str:
        """返回指定 SN 所在行显示的 IP 地址。"""
        self._scroll_to_camera(serial_number)
        cells = self._row_cells(serial_number)
        return cells[1].window_text().strip() if len(cells) >= 2 else ""

    def connect_camera(self, serial_number: str, timeout: float = 20) -> str:
        """点击指定 SN 行“操作”列的连接按钮，等待消息框输出并返回消息。"""
        self._scroll_to_camera(serial_number)
        op_rect = self._row_cells(serial_number)[-1].rectangle()
        mouse.click(
            button="left",
            coords=((op_rect.left + op_rect.right) // 2, (op_rect.top + op_rect.bottom) // 2),
        )
        return self.wait_message(timeout)

    # ---- 底部按钮 ----

    def confirm(self) -> None:
        """点击“确定”：把已连接的相机添加到相机管理列表并关闭窗口。"""
        handle = self.handle
        self._button("确定").click_input()
        wait_window_hidden(handle, 10)

    def cancel(self) -> QuitConfirmDialog:
        """点击“取消”，返回弹出的二次确认框。"""
        self._button("取消").click_input()
        return QuitConfirmDialog.wait_for_open(self.handle)

    def click_close_button(self) -> QuitConfirmDialog:
        """点击右上角关闭按钮，返回弹出的二次确认框。"""
        self.window.child_window(
            auto_id="mmind__Dialog.dialogFrame.titleBarWidget.closeBtn", control_type="Button"
        ).click_input()
        return QuitConfirmDialog.wait_for_open(self.handle)
