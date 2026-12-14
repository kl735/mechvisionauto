# coding: utf-8
"""添加相机窗口及其 Page Object。"""

from __future__ import annotations

import time

import win32gui  # pyright: ignore[reportMissingModuleSource]
from pywinauto import Application, keyboard, mouse
from pywinauto.controls.uiawrapper import UIAWrapper
from pywinauto.uia_element_info import UIAElementInfo
import pywinauto.uia_defines as uia_defines

from pages.camera.dialogs import QuitConfirmDialog, AddCameraIncompleteSetupDialog
from core.locator_config import LocatorConfig
from core.ui_text import UiTextAttribute, ui_label
from utils.window_helper import (
    is_window_alive,
    process_id_from_window,
    visible_process_windows,
    wait_window_closed,
    wait_window_hidden,
)


def find_process_window(pid: int, class_name: str):
    """按窗口类名在同一进程中查找可见顶层窗口，返回 UIA 窗口包装对象。"""
    for hwnd in visible_process_windows(pid):
        try:
            window = Application(backend="uia").connect(handle=hwnd).window(handle=hwnd)
            if window.element_info.class_name == class_name:
                return window
        except Exception:
            continue
    return None

class AddCameraDialog:
    """封装“相机助手 → 2D相机管理 → 添加”打开的“添加相机”窗口。"""

    TITLE = UiTextAttribute("camera.add.window_title")
    CLASS_NAME = "mmind::CameraConnectionAssistant"
    CONTENT_ID = "mmind__Dialog.dialogFrame.contentWidget"
    WIDGET_ID = f"{CONTENT_ID}.mmind__CameraConnectionWidget"
    LIST_CLASS = "mmind::CameraListView"

    def __init__(self, window, timeout: float = 15) -> None:
        self.window = window
        self.timeout = timeout
        self._handle: int = window.handle
        self._locators = LocatorConfig()

    def _locator(self, locator_id: str, **values):
        return self._locators.resolve(
            self.window,
            "add_camera",
            locator_id,
            **values,
        )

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
        tree = self._locator("camera_tree")
        tree.wait("exists visible", timeout=self.timeout)
        return tree.wrapper_object()

    def message_text(self) -> str:
        """返回底部消息框的文字。"""
        box = self._locator("message_box")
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
        buttons = {
            "确定": ("confirm_button", "camera.add.confirm"),
            "取消": ("cancel_button", "camera.add.cancel"),
        }
        if title in buttons:
            locator_id, text_key = buttons[title]
            button = self._locator(locator_id, title=ui_label(text_key))
        else:
            button = self.window.child_window(title=title, control_type="Button")
        button.wait("exists visible enabled", timeout=self.timeout)
        return button

    # ---- 相机列表 ----

    def wait_camera(self, serial_number: str, timeout: float = 15) -> None:
        """等待列表枚举出指定 SN 的相机。"""
        item = self._locator("camera_tree_item", serial_number=serial_number)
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
        sn_item = self._locator("camera_tree_item", serial_number=serial_number).wrapper_object()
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
        sn_item = self._locator("camera_tree_item", serial_number=serial_number).wrapper_object()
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
        self._locator("camera_tree_item", serial_number=serial_number).click_input()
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
        self._locator("close_button").click_input()
        return QuitConfirmDialog.wait_for_open(self.handle)

class AddCameraPage(AddCameraDialog):
    """统一的“添加相机” Page，兼容新旧相机管理调用接口。"""

    CLASS_NAME = "mmind::CameraConnectionAssistant"
    AUTOMATION_ID = "mmind__Dialog"
    CONTROL_TYPE = "Window"
    _FRAME_ID = "mmind__Dialog.dialogFrame"
    TITLE_BAR_ID = f"{_FRAME_ID}.titleBarWidget"
    CLOSE_BUTTON_ID = f"{TITLE_BAR_ID}.closeBtn"
    _CONTENT_ID = f"{_FRAME_ID}.contentWidget"
    _WIDGET_ID = f"{_CONTENT_ID}.mmind__CameraConnectionWidget"
    CONNECT_METHOD_GROUP_ID = f"{_WIDGET_ID}.connectMethodGroup"
    CONNECT_METHOD_LABEL_ID = f"{CONNECT_METHOD_GROUP_ID}.label"
    CONNECT_METHOD_LABEL_TITLE = UiTextAttribute("camera.add.search_method")
    CONNECT_RADIO_GROUP_ID = f"{CONNECT_METHOD_GROUP_ID}.connectRadioGroup"
    AUTO_SEARCH_RADIO_ID = f"{CONNECT_RADIO_GROUP_ID}.connectByDiscoveredList"
    AUTO_SEARCH_RADIO_TITLE = UiTextAttribute("camera.add.auto_search")
    IP_SEARCH_RADIO_ID = f"{CONNECT_RADIO_GROUP_ID}.connectByManuallyIp"
    IP_SEARCH_RADIO_TITLE = UiTextAttribute("camera.add.ip_search")
    STACKED_WIDGET_ID = f"{_WIDGET_ID}.stackedWidget"
    CAMERA_LIST_WIDGET_ID = f"{STACKED_WIDGET_ID}.cameraListWidget"
    SEARCH_HEADER_ID = f"{CAMERA_LIST_WIDGET_ID}.headerGroup"
    SEARCH_RESULT_LABEL_ID = f"{SEARCH_HEADER_ID}.detectedCamLabel"
    SEARCH_RESULT_LABEL_TITLE = UiTextAttribute("camera.add.search_results")
    REFRESH_BUTTON_ID = f"{SEARCH_HEADER_ID}.refreshBtn"
    REFRESH_BUTTON_TITLE = "..."
    CAMERA_LIST_TREE_ID = f"{CAMERA_LIST_WIDGET_ID}.CameraListTree"
    SERIAL_COLUMN_INDEX = 0
    IP_COLUMN_INDEX = 1
    CAMERA_CONNECT_COLUMN_INDEX = 3
    MESSAGE_GROUP_ID = f"{_WIDGET_ID}.msgBoxGroup"
    MESSAGE_LABEL_ID = f"{MESSAGE_GROUP_ID}.label_2"
    MESSAGE_LABEL_TITLE = UiTextAttribute("camera.add.message_label")
    MESSAGE_TEXT_ID = f"{MESSAGE_GROUP_ID}.msgBox"
    BUTTON_BOX_ID = f"{_CONTENT_ID}.buttonBox"
    CONFIRM_BUTTON_TITLE = UiTextAttribute("camera.add.confirm")
    CANCEL_BUTTON_TITLE = UiTextAttribute("camera.add.cancel")

    @classmethod
    def wait_for_open(
        cls,
        reference_hwnd: int,
        timeout: float = 10,
    ) -> "AddCameraPage":
        """等待同一进程中的添加相机窗口出现。"""
        process_id = process_id_from_window(reference_hwnd)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            for hwnd in visible_process_windows(process_id):
                if hwnd == reference_hwnd:
                    continue
                try:
                    window = Application(backend="uia").connect(
                        handle=hwnd,
                    ).window(handle=hwnd)
                    info = window.element_info
                    if (
                        info.class_name == cls.CLASS_NAME
                        and info.automation_id == cls.AUTOMATION_ID
                        and info.control_type == cls.CONTROL_TYPE
                    ):
                        return cls(window, timeout)
                except Exception:
                    continue
            time.sleep(0.1)
        raise TimeoutError(f"未出现窗口：{cls.TITLE}")

    def _validate_window(self) -> None:
        """校验传入窗口是添加相机窗口。"""
        info = self.window.element_info
        actual = (
            info.name,
            info.class_name,
            info.automation_id,
            info.control_type,
        )
        expected = (
            self.TITLE,
            self.CLASS_NAME,
            self.AUTOMATION_ID,
            self.CONTROL_TYPE,
        )
        if actual != expected:
            raise ValueError(
                "传入窗口不是添加相机窗口："
                f"期望 {expected!r}，实际 {actual!r}"
            )

    def __init__(self, window, timeout: float = 10) -> None:
        super().__init__(window, timeout)
        self._validate_window()

    @property
    def element_info(self):
        """返回窗口 UIA 元素信息。"""
        return self.window.element_info

    def exists(self) -> bool:
        """窗口是否仍存在。"""
        return is_window_alive(self._handle)

    def is_open(self) -> bool:
        """窗口是否存在且可见。"""
        return self.exists() and self.is_visible()

    def is_modal(self) -> bool:
        """判断窗口是否为模态窗口。"""
        try:
            pattern = uia_defines.get_elem_interface(
                self.window.element_info.element,
                "Window",
            )
            return bool(pattern.CurrentIsModal)
        except Exception:
            return False

    def print_control_identifiers(self) -> None:
        """打印窗口控件树。"""
        self.window.print_control_identifiers()

    def close_button(self):
        """定位标题栏关闭按钮。"""
        button = self._locator("close_button")
        button.wait("exists visible enabled", timeout=self.timeout)
        return button.wrapper_object()

    def connect_method_label(self):
        """定位“相机搜索方式”标签。"""
        label = self._locator("connect_method_label")
        label.wait("exists visible", timeout=self.timeout)
        return label.wrapper_object()

    def auto_search_radio(self):
        """定位“自动搜索”单选项。"""
        radio = self._locator("auto_search_radio")
        radio.wait("exists visible enabled", timeout=self.timeout)
        return radio.wrapper_object()

    def ip_search_radio(self):
        """定位“通过IP地址搜索”单选项。"""
        radio = self._locator("ip_search_radio")
        radio.wait("exists visible enabled", timeout=self.timeout)
        return radio.wrapper_object()

    def search_result_label(self):
        """定位“搜索结果”标签。"""
        label = self._locator("search_result_label")
        label.wait("exists visible", timeout=self.timeout)
        return label.wrapper_object()

    def refresh_button(self):
        """定位搜索结果区域的刷新按钮。"""
        button = self._locator("refresh_button")
        button.wait("exists visible enabled", timeout=self.timeout)
        return button.wrapper_object()

    def camera_list_tree(self):
        """定位自动搜索结果树。"""
        tree = self._locator("camera_list_tree")
        tree.wait("exists visible", timeout=self.timeout)
        return tree.wrapper_object()

    def camera_list_row(self, row_index: int) -> tuple[UIAWrapper, ...]:
        """按索引定位搜索结果树的一行单元格。"""
        tree = self.camera_list_tree()
        grid = tree.iface_grid
        if not 0 <= row_index < grid.CurrentRowCount:
            raise IndexError(
                f"相机列表行索引越界：{row_index}，当前共有 {grid.CurrentRowCount} 行"
            )
        return tuple(
            UIAWrapper(UIAElementInfo(grid.GetItem(row_index, column_index)))
            for column_index in range(grid.CurrentColumnCount)
        )

    def camera_list_cell(self, row_index: int, column_index: int) -> UIAWrapper:
        """按行、列索引定位搜索结果树的单元格。"""
        row = self.camera_list_row(row_index)
        if not 0 <= column_index < len(row):
            raise IndexError(
                f"相机列表列索引越界：{column_index}，当前共有 {len(row)} 列"
            )
        return row[column_index]

    def discovered_cameras(self) -> list[tuple[str, str]]:
        """按列表顺序返回已搜索到的相机序列号和 IP。"""
        tree = self.camera_list_tree()
        cameras: list[tuple[str, str]] = []
        for row_index in range(tree.iface_grid.CurrentRowCount):
            serial_number = self.camera_list_cell(
                row_index,
                self.SERIAL_COLUMN_INDEX,
            ).window_text().strip()
            ip_address = self.camera_list_cell(
                row_index,
                self.IP_COLUMN_INDEX,
            ).window_text().strip()
            if serial_number and ip_address:
                cameras.append((serial_number, ip_address))
        if not cameras:
            raise RuntimeError("尚未搜索到可连接相机")
        return cameras

    def camera_connect_cell(self, camera_number: str) -> UIAWrapper:
        """按相机编号定位右侧“连接”操作单元格。"""
        tree = self.camera_list_tree()
        for row_index in range(tree.iface_grid.CurrentRowCount):
            if (
                self.camera_list_cell(
                    row_index,
                    self.SERIAL_COLUMN_INDEX,
                ).window_text().strip()
                == camera_number
            ):
                return self.camera_list_cell(
                    row_index,
                    self.CAMERA_CONNECT_COLUMN_INDEX,
                )
        raise LookupError(f"搜索结果中未找到相机编号：{camera_number!r}")

    def message_label(self):
        """定位“提示”标签。"""
        label = self._locator("message_label")
        label.wait("exists visible", timeout=self.timeout)
        return label.wrapper_object()

    def message_text(self) -> str:
        """返回提示区域文本。"""
        text = self._locator("message_text")
        text.wait("exists visible", timeout=self.timeout)
        return text.wrapper_object().window_text().strip()

    def confirm_button(self):
        """定位“确定”按钮。"""
        button = self._locator(
            "confirm_button",
            title=ui_label("camera.add.confirm"),
        )
        button.wait("exists visible", timeout=self.timeout)
        return button.wrapper_object()

    def cancel_button(self):
        """定位“取消”按钮。"""
        button = self._locator(
            "cancel_button",
            title=ui_label("camera.add.cancel"),
        )
        button.wait("exists visible enabled", timeout=self.timeout)
        return button.wrapper_object()

    def incomplete_setup_dialog(self):
        """定位添加相机窗口内的“设置未完成”确认框。"""
        dialog = self._locator("incomplete_setup_dialog")
        dialog.wait("exists visible", timeout=self.timeout)
        return AddCameraIncompleteSetupDialog(dialog, self.timeout)

    def close_by_button(self) -> None:
        """点击标题栏关闭，确认“设置未完成”后等待窗口关闭。"""
        self.close_button().click_input()
        self.incomplete_setup_dialog().confirm()
        wait_window_closed(self._handle, timeout=self.timeout)
