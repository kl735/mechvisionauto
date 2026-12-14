# coding: utf-8
"""2D 相机输出信号配置 Page Object。"""

from __future__ import annotations

import time

from pywinauto import Application
import pywinauto.uia_defines as uia_defines

from pages.camera.dialogs import (
    AddCameraIncompleteSetupDialog,
    DeleteCameraConfirmDialog,
)
from pages.camera.add_camera_page import AddCameraPage
from pages.camera.manager_page import CameraManagerPage
from pages.camera.menus import CameraMoreMenu
from core.locator_config import LocatorConfig
from core.ui_text import UiTextAttribute, ui_label
from utils.window_helper import (
    is_window_alive,
    is_window_visible,
    process_id_from_window,
    visible_process_windows,
    wait_window_closed,
    wait_window_hidden,
)


class CameraOutputSignalConfigPage:
    """封装“2D相机输出信号配置”模态窗口。"""

    TITLE = UiTextAttribute("camera.output.window_title")
    CLASS_NAME = "mmind::CameraProjectManagerDialog"
    AUTOMATION_ID = "mmind__CameraProjectManagerDialog"
    CONTROL_TYPE = "Window"
    _FRAME_ID = f"{AUTOMATION_ID}.frame"
    CAMERA_LABEL_ID = f"{_FRAME_ID}.label"
    CAMERA_LABEL_TITLE = UiTextAttribute("camera.output.select_camera")
    CAMERA_HELP_ICON_ID = f"{_FRAME_ID}.label_chooseCamera"
    CAMERA_HELP_TOOLTIP_TEXT = UiTextAttribute("camera.output.tooltip")
    CAMERA_COMBOBOX_ID = f"{_FRAME_ID}.cameraComboBox"
    CAMERA_COMBOBOX_STATUS_SEPARATOR = " | "
    CONNECTED_STATUS_TEXT = UiTextAttribute("camera.output.connected")
    NOT_CONNECTED_STATUS_TEXT = UiTextAttribute("camera.output.not_connected")
    CAMERA_COMBOBOX_POPUP_CLASS_NAME = "QComboBoxPrivateContainer"
    CAMERA_MANAGER_BUTTON_ID = f"{_FRAME_ID}.cameraManagerButton"
    CAMERA_MANAGER_BUTTON_TITLE = UiTextAttribute("camera.output.camera_management")
    TAB_WIDGET_ID = f"{_FRAME_ID}.tabWidget"
    TAB_BAR_ID = f"{TAB_WIDGET_ID}.qt_tabwidget_tabbar"
    TRIGGER_ORDER_TAB_TITLE = UiTextAttribute("camera.output.trigger_order_tab")
    OUTPUT_CHANNEL_TAB_TITLE = UiTextAttribute("camera.output.output_tab")
    _TRIGGER_FRAME_ID = (
        f"{TAB_WIDGET_ID}.qt_tabwidget_stackedwidget."
        "ImageTriggerTab.ImageTriggerFrame"
    )
    TRIGGER_PROJECT_LABEL_ID = f"{_TRIGGER_FRAME_ID}.label_3"
    TRIGGER_PROJECT_LABEL_TITLE = UiTextAttribute("camera.output.select_projects")
    SELECT_PROJECT_BUTTON_ID = f"{_TRIGGER_FRAME_ID}.selectProjectButton"
    SELECT_PROJECT_BUTTON_TITLE = UiTextAttribute("camera.output.select_project")
    TRIGGER_CONTENT_ID = f"{_TRIGGER_FRAME_ID}.ImageTriggerWidget"
    EMPTY_CONTENT_TEXT = UiTextAttribute("camera.output.empty")
    _DO_CONFIG_FRAME_ID = (
        f"{TAB_WIDGET_ID}.qt_tabwidget_stackedwidget."
        "DOConfigTab.DOConfigFrame"
    )
    OUTPUT_CHANNEL_HINT_ID = f"{_DO_CONFIG_FRAME_ID}.label_5"
    OUTPUT_CHANNEL_HINT_TEXT = UiTextAttribute("camera.output.hint")
    CONFIRM_BUTTON_ID = f"{_FRAME_ID}.pushButton_confirm"
    CONFIRM_BUTTON_TITLE = UiTextAttribute("camera.output.confirm")
    CANCEL_BUTTON_ID = f"{_FRAME_ID}.pushButton_cancel"
    CANCEL_BUTTON_TITLE = UiTextAttribute("camera.output.cancel")
    CLOSE_BUTTON_TITLE = UiTextAttribute("camera.output.close")

    def __init__(self, window, timeout: float = 10) -> None:
        self.window = window
        self.timeout = timeout
        self._handle = window.handle
        self._locators = LocatorConfig()
        self._validate_window()

    def _locator(self, locator_id: str, **values):
        return self._locators.resolve(
            self.window,
            "camera_output_signal",
            locator_id,
            **values,
        )

    @classmethod
    def wait_for_open(
        cls,
        reference_hwnd: int,
        timeout: float = 10,
    ) -> "CameraOutputSignalConfigPage":
        """等待同一进程中的 2D 相机输出信号配置窗口出现。"""
        process_id = process_id_from_window(reference_hwnd)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            for hwnd in visible_process_windows(process_id):
                if hwnd == reference_hwnd:
                    continue
                try:
                    window = Application(backend="uia").connect(handle=hwnd).window(
                        handle=hwnd,
                    )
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
        """校验传入窗口是 2D 相机输出信号配置窗口。"""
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
                "传入窗口不是 2D 相机输出信号配置窗口："
                f"期望 {expected!r}，实际 {actual!r}"
            )

    @property
    def handle(self) -> int:
        """返回窗口原生句柄。"""
        return self._handle

    @property
    def element_info(self):
        """返回窗口 UIA 元素信息。"""
        return self.window.element_info

    def exists(self) -> bool:
        """窗口是否仍存在。"""
        return is_window_alive(self._handle)

    def is_visible(self) -> bool:
        """窗口是否可见。"""
        return is_window_visible(self._handle)

    def is_open(self) -> bool:
        """窗口是否存在且可见。"""
        return self.exists() and self.is_visible()

    def is_modal(self) -> bool:
        """窗口是否为模态窗口。"""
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
        
        """定位标题栏关闭按钮（无 AutomationId；英文界面 UIA Name 仍为「关闭」）。"""
        button = self._locator("close_button")
        button.wait("exists visible enabled", timeout=self.timeout)
        return button.wrapper_object()

    def close_by_button(self) -> None:
        """点击标题栏“关闭”，等待窗口关闭。"""
        self.close_button().click_input()
        wait_window_closed(self._handle, timeout=self.timeout)

    def camera_label(self):
        """定位“选择相机”标签。"""
        label = self._locator("camera_label")
        label.wait("exists visible", timeout=self.timeout)
        return label.wrapper_object()

    def camera_help_icon(self):
        """定位“选择相机”右侧帮助图标。"""
        icon = self._locator("camera_help_icon")
        icon.wait("exists visible", timeout=self.timeout)
        return icon.wrapper_object()

    def hover_camera_help_icon(self, seconds: float = 2):
        """悬停“选择相机”帮助图标，返回其屏幕矩形。"""
        from pywinauto import mouse

        icon = self.camera_help_icon()
        rect = icon.rectangle()
        mouse.move(coords=(rect.left - 40, rect.top))
        time.sleep(0.2)
        mouse.move(
            coords=((rect.left + rect.right) // 2, (rect.top + rect.bottom) // 2)
        )
        time.sleep(seconds)
        return rect

    def camera_combobox(self):
        """定位相机组合框。"""
        combo = self._locator("camera_combobox")
        combo.wait("exists visible enabled", timeout=self.timeout)
        return combo.wrapper_object()

    def camera_count(self) -> int:
        """返回选择相机组合框中的相机数量。"""
        return self.camera_combobox().item_count()

    def camera_combobox_items(self) -> list[str]:
        """返回选择相机下拉中的选项文案。"""
        return [
            text.strip()
            for text in self.camera_combobox().texts()
            if text.strip()
        ]

    def _wait_camera_combobox_popup(self, timeout: float | None = None):
        """等待选择相机下拉弹出层出现。"""
        wait_timeout = self.timeout if timeout is None else timeout
        process_id = process_id_from_window(self._handle)
        deadline = time.monotonic() + wait_timeout
        while time.monotonic() < deadline:
            for hwnd in visible_process_windows(process_id):
                if hwnd == self._handle:
                    continue
                try:
                    window = Application(backend="uia").connect(
                        handle=hwnd,
                    ).window(handle=hwnd)
                    info = window.element_info
                    if (
                        info.class_name == self.CAMERA_COMBOBOX_POPUP_CLASS_NAME
                        and info.control_type == "Window"
                    ):
                        return window
                except Exception:
                    continue
            time.sleep(0.1)
        raise TimeoutError("未出现选择相机下拉弹出层")

    def open_camera_combobox(self):
        """点击选择相机下拉框，返回弹出层窗口。"""
        combo = self.camera_combobox()
        combo.click_input()
        try:
            return self._wait_camera_combobox_popup(timeout=2)
        except TimeoutError:
            combo.click_input()
            return self._wait_camera_combobox_popup()

    def camera_combobox_list_items(self, popup) -> list:
        """按 ControlType=ListItem 定位弹出层下全部相机项。"""
        items = popup.descendants(control_type="ListItem")
        if not items:
            raise LookupError("选择相机下拉弹出层中没有 ListItem")
        return items

    def select_camera(self, item_text: str) -> None:
        """点击选择相机下拉框，再点击指定 ListItem。"""
        popup = self.open_camera_combobox()
        for item in self.camera_combobox_list_items(popup):
            if item.window_text().strip() == item_text:
                item.click_input()
                return
        raise LookupError(f"选择相机下拉中未找到：{item_text!r}")

    def select_camera_at(self, index: int = 0) -> None:
        """点击选择相机下拉框，再按 ListItem 下标选择。"""
        popup = self.open_camera_combobox()
        items = self.camera_combobox_list_items(popup)
        if not 0 <= index < len(items):
            raise IndexError(
                f"选择相机下标越界：{index}，当前共有 {len(items)} 项"
            )
        items[index].click_input()

    def camera_manager_button(self):
        """定位“相机管理”按钮。"""
        button = self._locator("camera_manager_button")
        button.wait("exists visible enabled", timeout=self.timeout)
        return button.wrapper_object()

    def open_camera_manager(self) -> CameraManagerPage:
        """点击“相机管理”，返回弹出的 2D 相机管理窗口。"""
        self.camera_manager_button().click_input()
        return CameraManagerPage.wait_for_open(
            self._handle,
            timeout=self.timeout,
        )

    def tab_bar(self):
        """定位“工程触发顺序 / 输出通道配置”页签栏。"""
        tab = self._locator("tab_bar")
        tab.wait("exists visible", timeout=self.timeout)
        return tab.wrapper_object()

    def trigger_order_tab(self):
        """定位“工程触发顺序”页签。"""
        item = self._locator(
            "trigger_order_tab",
            title=ui_label("camera.output.trigger_order_tab"),
        )
        item.wait("exists visible enabled", timeout=self.timeout)
        return item.wrapper_object()

    def output_channel_tab(self):
        """定位“输出通道配置”页签。"""
        item = self._locator(
            "output_channel_tab",
            title=ui_label("camera.output.output_tab"),
        )
        item.wait("exists visible enabled", timeout=self.timeout)
        return item.wrapper_object()

    def output_channel_hint_label(self):
        """定位输出通道配置页的说明文本。"""
        label = self._locator("output_channel_hint")
        label.wait("exists visible", timeout=self.timeout)
        return label.wrapper_object()

    def trigger_project_label(self):
        """定位“选择需触发的工程”标签。"""
        label = self._locator("trigger_project_label")
        label.wait("exists visible", timeout=self.timeout)
        return label.wrapper_object()

    def select_project_button(self):
        """定位“选择工程”按钮。"""
        button = self._locator("select_project_button")
        button.wait("exists visible", timeout=self.timeout)
        return button.wrapper_object()

    def trigger_content_panel(self):
        """定位工程触发内容区域。"""
        group = self._locator("trigger_content_panel")
        group.wait("exists visible", timeout=self.timeout)
        return group.wrapper_object()

    def empty_content_text(self) -> str:
        """返回内容区空态文案，无空态时返回空串。"""
        try:
            for text in self.trigger_content_panel().descendants(control_type="Text"):
                if text.window_text().strip() == self.EMPTY_CONTENT_TEXT:
                    return self.EMPTY_CONTENT_TEXT
        except Exception:
            pass
        return ""

    def confirm_button(self):
        """定位“确认”按钮。"""
        button = self._locator("confirm_button")
        button.wait("exists visible", timeout=self.timeout)
        return button.wrapper_object()

    def cancel_button(self):
        """定位“取消”按钮。"""
        button = self._locator("cancel_button")
        button.wait("exists visible enabled", timeout=self.timeout)
        return button.wrapper_object()

    def confirm(self) -> None:
        """点击“确认”，等待窗口关闭。"""
        self.confirm_button().click_input()
        wait_window_closed(self._handle, timeout=self.timeout)

    def cancel(self) -> None:
        """点击“取消”，等待窗口关闭。"""
        self.cancel_button().click_input()
        wait_window_closed(self._handle, timeout=self.timeout)

    def close(self) -> None:
        """关闭窗口。"""
        if not self.exists():
            return
        self.window.close()
        wait_window_hidden(self._handle, timeout=self.timeout)
