# coding: utf-8
"""2D 相机输出信号配置 Page Object。"""

from __future__ import annotations

import time

from pywinauto import Application, keyboard
from pywinauto.controls.uiawrapper import UIAWrapper
from pywinauto.uia_element_info import UIAElementInfo
import pywinauto.uia_defines as uia_defines

from utils.window_helper import (
    bring_window_to_front,
    is_window_alive,
    is_window_visible,
    process_id_from_window,
    visible_process_windows,
    wait_window_closed,
    wait_window_hidden,
)


class CameraOutputSignalConfigPage:
    """封装“2D相机输出信号配置”模态窗口。"""

    TITLE = "2D相机输出信号配置"
    CLASS_NAME = "mmind::CameraProjectManagerDialog"
    AUTOMATION_ID = "mmind__CameraProjectManagerDialog"
    CONTROL_TYPE = "Window"
    _FRAME_ID = f"{AUTOMATION_ID}.frame"
    CAMERA_LABEL_ID = f"{_FRAME_ID}.label"
    CAMERA_HELP_ICON_ID = f"{_FRAME_ID}.label_chooseCamera"
    CAMERA_HELP_TOOLTIP_TEXT = "不支持配置未连接相机的参数。"
    CAMERA_COMBOBOX_ID = f"{_FRAME_ID}.cameraComboBox"
    CAMERA_COMBOBOX_STATUS_SEPARATOR = " | "
    CAMERA_COMBOBOX_POPUP_CLASS_NAME = "QComboBoxPrivateContainer"
    CAMERA_MANAGER_BUTTON_ID = f"{_FRAME_ID}.cameraManagerButton"
    CAMERA_MANAGER_BUTTON_TITLE = "相机管理"
    TAB_WIDGET_ID = f"{_FRAME_ID}.tabWidget"
    TAB_BAR_ID = f"{TAB_WIDGET_ID}.qt_tabwidget_tabbar"
    TRIGGER_ORDER_TAB_TITLE = "工程触发顺序"
    OUTPUT_CHANNEL_TAB_TITLE = "输出通道配置"
    _TRIGGER_FRAME_ID = (
        f"{TAB_WIDGET_ID}.qt_tabwidget_stackedwidget."
        "ImageTriggerTab.ImageTriggerFrame"
    )
    TRIGGER_PROJECT_LABEL_ID = f"{_TRIGGER_FRAME_ID}.label_3"
    SELECT_PROJECT_BUTTON_ID = f"{_TRIGGER_FRAME_ID}.selectProjectButton"
    SELECT_PROJECT_BUTTON_TITLE = "选择工程"
    TRIGGER_CONTENT_ID = f"{_TRIGGER_FRAME_ID}.ImageTriggerWidget"
    EMPTY_CONTENT_TEXT = "暂无内容，请先选择相机"
    _DO_CONFIG_FRAME_ID = (
        f"{TAB_WIDGET_ID}.qt_tabwidget_stackedwidget."
        "DOConfigTab.DOConfigFrame"
    )
    OUTPUT_CHANNEL_HINT_ID = f"{_DO_CONFIG_FRAME_ID}.label_5"
    OUTPUT_CHANNEL_HINT_TEXT = (
        "此处只显示手动配置的输出通道。如需修改输出通道模式，"
        "可单击上方的“相机管理”按钮，在2D相机管理工具中进行修改。"
    )
    CONFIRM_BUTTON_ID = f"{_FRAME_ID}.pushButton_confirm"
    CONFIRM_BUTTON_TITLE = "确认"
    CANCEL_BUTTON_ID = f"{_FRAME_ID}.pushButton_cancel"
    CANCEL_BUTTON_TITLE = "取消"
    CLOSE_BUTTON_TITLE = "关闭"

    def __init__(self, window, timeout: float = 10) -> None:
        self.window = window
        self.timeout = timeout
        self._handle = window.handle
        self._validate_window()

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
                        info.name == cls.TITLE
                        and info.class_name == cls.CLASS_NAME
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

    def _control(
        self,
        auto_id: str | None,
        control_type: str,
        title: str | None = None,
    ):
        """按 AutomationId / title 定位控件。"""
        return self.window.child_window(
            auto_id=auto_id,
            control_type=control_type,
            title=title,
        )

    def close_button(self):
        """定位标题栏“关闭”按钮（无 AutomationId，按 title）。"""
        button = self._control(None, "Button", self.CLOSE_BUTTON_TITLE)
        button.wait("exists visible enabled", timeout=self.timeout)
        return button.wrapper_object()

    def camera_label(self):
        """定位“选择相机”标签。"""
        label = self._control(self.CAMERA_LABEL_ID, "Text", "选择相机")
        label.wait("exists visible", timeout=self.timeout)
        return label.wrapper_object()

    def camera_help_icon(self):
        """定位“选择相机”右侧帮助图标。"""
        icon = self._control(self.CAMERA_HELP_ICON_ID, "Image")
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
        combo = self._control(self.CAMERA_COMBOBOX_ID, "ComboBox")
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
        button = self._control(
            self.CAMERA_MANAGER_BUTTON_ID,
            "Button",
            self.CAMERA_MANAGER_BUTTON_TITLE,
        )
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
        tab = self._control(self.TAB_BAR_ID, "Tab", self.TRIGGER_ORDER_TAB_TITLE)
        tab.wait("exists visible", timeout=self.timeout)
        return tab.wrapper_object()

    def trigger_order_tab(self):
        """定位“工程触发顺序”页签。"""
        item = self.window.child_window(
            title=self.TRIGGER_ORDER_TAB_TITLE,
            control_type="TabItem",
        )
        item.wait("exists visible enabled", timeout=self.timeout)
        return item.wrapper_object()

    def output_channel_tab(self):
        """定位“输出通道配置”页签。"""
        item = self.window.child_window(
            title=self.OUTPUT_CHANNEL_TAB_TITLE,
            control_type="TabItem",
        )
        item.wait("exists visible enabled", timeout=self.timeout)
        return item.wrapper_object()

    def output_channel_hint_label(self):
        """定位输出通道配置页的说明文本。"""
        label = self._control(
            self.OUTPUT_CHANNEL_HINT_ID,
            "Text",
            self.OUTPUT_CHANNEL_HINT_TEXT,
        )
        label.wait("exists visible", timeout=self.timeout)
        return label.wrapper_object()

    def trigger_project_label(self):
        """定位“选择需触发的工程”标签。"""
        label = self._control(
            self.TRIGGER_PROJECT_LABEL_ID,
            "Text",
            "选择需触发的工程",
        )
        label.wait("exists visible", timeout=self.timeout)
        return label.wrapper_object()

    def select_project_button(self):
        """定位“选择工程”按钮。"""
        button = self._control(
            self.SELECT_PROJECT_BUTTON_ID,
            "Button",
            self.SELECT_PROJECT_BUTTON_TITLE,
        )
        button.wait("exists visible", timeout=self.timeout)
        return button.wrapper_object()

    def trigger_content_panel(self):
        """定位工程触发内容区域。"""
        group = self._control(self.TRIGGER_CONTENT_ID, "Group")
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
        button = self._control(
            self.CONFIRM_BUTTON_ID,
            "Button",
            self.CONFIRM_BUTTON_TITLE,
        )
        button.wait("exists visible", timeout=self.timeout)
        return button.wrapper_object()

    def cancel_button(self):
        """定位“取消”按钮。"""
        button = self._control(
            self.CANCEL_BUTTON_ID,
            "Button",
            self.CANCEL_BUTTON_TITLE,
        )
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

    def close_by_button(self) -> None:
        """点击标题栏“关闭”，等待窗口关闭。"""
        self.close_button().click_input()
        wait_window_closed(self._handle, timeout=self.timeout)

    def close(self) -> None:
        """关闭窗口。"""
        if not self.exists():
            return
        self.window.close()
        wait_window_hidden(self._handle, timeout=self.timeout)


class CameraManagerPage:
    """封装由“2D相机输出信号配置”打开的“2D相机管理”模态窗口。"""

    TITLE = "2D相机管理"
    CLASS_NAME = "mmind::CameraManagerDialog"
    AUTOMATION_ID = "mmind__Dialog"
    CONTROL_TYPE = "Window"
    _WIDGET_ID = (
        "mmind__Dialog.dialogFrame.contentWidget."
        "mmind__CameraManagerWidget"
    )
    TITLE_BAR_ID = "mmind__Dialog.dialogFrame.titleBarWidget"
    CLOSE_BUTTON_ID = f"{TITLE_BAR_ID}.closeBtn"
    CAMERA_LIST_LABEL_ID = f"{_WIDGET_ID}.label"
    CAMERA_LIST_LABEL_TITLE = "相机列表"
    ADD_BUTTON_ID = f"{_WIDGET_ID}.addButton"
    ADD_BUTTON_TITLE = "添加"
    CAMERA_LIST_ID = f"{_WIDGET_ID}.cameraListWidget"
    CAMERA_TABLE_CLASS_NAME = "QTableView"
    CAMERA_TABLE_CONTROL_TYPE = "Table"
    CAMERA_NAME_COLUMN_INDEX = 1
    CAMERA_MORE_COLUMN_INDEX = 2
    EMPTY_CAMERA_LIST_TEXT = "暂无相机，请添加"
    CAMERA_INFO_ID = f"{_WIDGET_ID}.cameraInfoWidget"
    SUPPORTED_MODEL_LABEL_ID = f"{_WIDGET_ID}.supportedModelLabel"
    SUPPORTED_MODEL_LABEL_TITLE = "支持的相机型号"
    EMPTY_CAMERA_INFO_TEXTS = [
        "序列号",
        "-",
        "IP地址",
        "-",
        "类型",
        "-",
        "固件版本",
        "-",
    ]
    SN_VALUE_ID = f"{CAMERA_INFO_ID}.snValueLabel"
    IP_VALUE_ID = f"{CAMERA_INFO_ID}.ipValueLabel"
    IMAGE_WIDGET_ID = f"{_WIDGET_ID}.imageWidget"
    MESSAGE_LABEL_ID = f"{_WIDGET_ID}.label_4"
    MESSAGE_LABEL_TITLE = "消息框"
    MESSAGE_EDIT_ID = f"{_WIDGET_ID}.plainTextEdit"
    CAMERA_PARAMETER_LABEL_ID = f"{_WIDGET_ID}.label_7"
    CAMERA_PARAMETER_LABEL_TITLE = "相机参数"
    PARAMETERS_COMBOBOX_ID = f"{_WIDGET_ID}.parametersComboBox"
    COMMON_PARAMETERS_TEXT = "常用参数"
    ALL_PARAMETERS_TEXT = "全部参数"
    PROPERTY_PANEL_ID = f"{_WIDGET_ID}.propertyWidget"
    ACQUISITION_BUTTON_ID = f"{_WIDGET_ID}.acquisitionButton"
    ACQUISITION_BUTTON_TITLE = "连续采集"
    NO_IMAGE_TEXT = "暂无图像"
    RESOLUTION_TEXT_PREFIX = "相机分辨率："
    NO_CAMERA_TEXT = "暂未连接相机"

    def __init__(self, window, timeout: float = 10) -> None:
        self.window = window
        self.timeout = timeout
        self._handle = window.handle
        self._validate_window()

    @classmethod
    def wait_for_open(
        cls,
        reference_hwnd: int,
        timeout: float = 10,
    ) -> "CameraManagerPage":
        """等待同一进程中的 2D 相机管理窗口出现。"""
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
                        info.name == cls.TITLE
                        and info.class_name == cls.CLASS_NAME
                        and info.automation_id == cls.AUTOMATION_ID
                        and info.control_type == cls.CONTROL_TYPE
                    ):
                        return cls(window, timeout)
                except Exception:
                    continue
            time.sleep(0.1)
        raise TimeoutError(f"未出现窗口：{cls.TITLE}")

    def _validate_window(self) -> None:
        """校验传入窗口是 2D 相机管理窗口。"""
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
                "传入窗口不是 2D 相机管理窗口："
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

    def _control(
        self,
        auto_id: str | None,
        control_type: str,
        title: str | None = None,
    ):
        """按 AutomationId / title 定位控件。"""
        return self.window.child_window(
            auto_id=auto_id,
            control_type=control_type,
            title=title,
        )

    def close_button(self):
        """定位标题栏右侧关闭按钮。"""
        button = self._control(self.CLOSE_BUTTON_ID, "Button")
        button.wait("exists visible enabled", timeout=self.timeout)
        return button.wrapper_object()

    def camera_list_label(self):
        """定位“相机列表”标签。"""
        label = self._control(
            self.CAMERA_LIST_LABEL_ID,
            "Text",
            self.CAMERA_LIST_LABEL_TITLE,
        )
        label.wait("exists visible", timeout=self.timeout)
        return label.wrapper_object()

    def add_button(self):
        """定位“添加”按钮。"""
        button = self._control(
            self.ADD_BUTTON_ID,
            "Button",
            self.ADD_BUTTON_TITLE,
        )
        button.wait("exists visible enabled", timeout=self.timeout)
        return button.wrapper_object()

    def open_add_camera(self) -> "AddCameraPage":
        """点击“添加”，返回弹出的添加相机窗口。"""
        self.add_button().click_input()
        return AddCameraPage.wait_for_open(
            self._handle,
            timeout=self.timeout,
        )

    def camera_list(self):
        """定位相机列表区域 cameraListWidget。"""
        group = self._control(self.CAMERA_LIST_ID, "Group")
        group.wait("exists visible", timeout=self.timeout)
        return group.wrapper_object()

    def camera_list_texts(self) -> list[str]:
        """返回相机列表区域内的非空文本名称。"""
        texts: list[str] = []
        for item in self.camera_list().descendants(control_type="Text"):
            name = item.window_text().strip()
            if name:
                texts.append(name)
        return texts

    def _camera_table_spec(self):
        """定位 cameraListWidget 下的 QTableView specification。"""
        return self._control(self.CAMERA_LIST_ID, "Group").child_window(
            class_name=self.CAMERA_TABLE_CLASS_NAME,
            control_type=self.CAMERA_TABLE_CONTROL_TYPE,
        )

    def camera_table(self):
        """定位相机列表中的 QTableView。没有相机时表格不存在。"""
        table = self._camera_table_spec()
        if not table.exists(timeout=0.5):
            raise RuntimeError("相机列表中没有 QTableView")
        return table.wrapper_object()

    def _cell_text(self, cell) -> str:
        """读取单元格文本。Name 为空时再取内部 Text。"""
        text = cell.window_text().strip()
        if text:
            return text
        for item in cell.descendants(control_type="Text"):
            name = item.window_text().strip()
            if name:
                return name
        return ""

    def camera_table_cell(self, row_index: int, column_index: int):
        """按 Grid 的行、列定位相机列表单元格。"""
        table = self.camera_table()
        grid = table.iface_grid
        row_count = grid.CurrentRowCount
        column_count = grid.CurrentColumnCount
        if not 0 <= row_index < row_count:
            raise IndexError(
                f"相机列表行索引越界：{row_index}，当前共有 {row_count} 行"
            )
        if not 0 <= column_index < column_count:
            raise IndexError(
                f"相机列表列索引越界：{column_index}，当前共有 {column_count} 列"
            )
        return UIAWrapper(UIAElementInfo(grid.GetItem(row_index, column_index)))

    def camera_names(self) -> list[str]:
        """返回相机列表名称列中的非空相机名。没有表格时返回空列表。"""
        table = self._camera_table_spec()
        if not table.exists(timeout=0.5):
            return []
        names: list[str] = []
        row_count = table.wrapper_object().iface_grid.CurrentRowCount
        for row_index in range(row_count):
            name = self._cell_text(
                self.camera_table_cell(row_index, self.CAMERA_NAME_COLUMN_INDEX)
            )
            if name:
                names.append(name)
        return names

    def camera_row_index(self, camera_name: str) -> int:
        """按名称列定位相机所在行。"""
        table = self.camera_table()
        row_count = table.iface_grid.CurrentRowCount
        matched: list[int] = []
        for row_index in range(row_count):
            name = self._cell_text(
                self.camera_table_cell(row_index, self.CAMERA_NAME_COLUMN_INDEX)
            )
            if name == camera_name:
                matched.append(row_index)
        if len(matched) == 1:
            return matched[0]
        names = self.camera_names()
        if not matched:
            raise LookupError(
                f"相机列表中未找到 {camera_name!r}，实际 {names!r}"
            )
        raise LookupError(
            f"相机列表中有多行 {camera_name!r}：行 {matched!r}，实际 {names!r}"
        )

    def open_more_menu(self, camera_name: str) -> "CameraMoreMenu":
        """点击相机行“更多”单元格，返回弹出菜单。"""
        last_error: Exception | None = None
        for _ in range(3):
            row_index = self.camera_row_index(camera_name)
            bring_window_to_front(self.handle)
            self.camera_table_cell(
                row_index,
                self.CAMERA_MORE_COLUMN_INDEX,
            ).click_input()
            try:
                return CameraMoreMenu.wait_for_open(self.handle, timeout=2)
            except TimeoutError as exc:
                last_error = exc
        raise TimeoutError(
            f"点击相机 {camera_name!r} 的“更多”后未出现菜单"
        ) from last_error

    def confirm_inline_rename(self, new_name: str) -> None:
        """在行内重命名输入框中输入新名称并回车。"""
        keyboard.send_keys("^a{BACKSPACE}")
        keyboard.send_keys(new_name, with_spaces=True)
        keyboard.send_keys("{ENTER}")

    def camera_info(self):
        """定位相机信息区域 cameraInfoWidget。"""
        group = self._control(self.CAMERA_INFO_ID, "Group")
        group.wait("exists visible", timeout=self.timeout)
        return group.wrapper_object()

    def camera_info_texts(self) -> list[str]:
        """返回相机信息区域内的非空文本名称。"""
        texts: list[str] = []
        for item in self.camera_info().descendants(control_type="Text"):
            name = item.window_text().strip()
            if name:
                texts.append(name)
        return texts

    def camera_info_serial_number(self) -> str:
        """返回相机信息中的序列号。"""
        label = self._control(self.SN_VALUE_ID, "Text")
        label.wait("exists visible", timeout=self.timeout)
        return label.wrapper_object().window_text().strip()

    def camera_info_ip_address(self) -> str:
        """返回相机信息中的 IP 地址。"""
        label = self._control(self.IP_VALUE_ID, "Text")
        label.wait("exists visible", timeout=self.timeout)
        return label.wrapper_object().window_text().strip()

    def supported_model_label(self):
        """定位相机信息区域的“支持的相机型号”。"""
        label = self._control(
            self.SUPPORTED_MODEL_LABEL_ID,
            "Text",
            self.SUPPORTED_MODEL_LABEL_TITLE,
        )
        label.wait("exists visible", timeout=self.timeout)
        return label.wrapper_object()

    def image_preview(self):
        """定位实时图像预览区域 imageWidget。"""
        group = self._control(self.IMAGE_WIDGET_ID, "Group")
        group.wait("exists visible", timeout=self.timeout)
        return group.wrapper_object()

    def image_preview_texts(self) -> list[str]:
        """返回实时图像预览区域内的非空文本名称。"""
        texts: list[str] = []
        for item in self.image_preview().descendants(control_type="Text"):
            name = item.window_text().strip()
            if name:
                texts.append(name)
        return texts

    def image_preview_resolution_text(self) -> str:
        """返回预览区分辨率文案，没有时返回空串。"""
        for text in self.image_preview_texts():
            if text.startswith(self.RESOLUTION_TEXT_PREFIX):
                return text
        return ""

    def message_label(self):
        """定位“消息框”标签。"""
        label = self._control(
            self.MESSAGE_LABEL_ID,
            "Text",
            self.MESSAGE_LABEL_TITLE,
        )
        label.wait("exists visible", timeout=self.timeout)
        return label.wrapper_object()

    def message_edit(self):
        """定位消息框文本区域。"""
        edit = self._control(self.MESSAGE_EDIT_ID, "Edit")
        edit.wait("exists visible", timeout=self.timeout)
        return edit.wrapper_object()

    def camera_parameter_label(self):
        """定位“相机参数”标签。"""
        label = self._control(
            self.CAMERA_PARAMETER_LABEL_ID,
            "Text",
            self.CAMERA_PARAMETER_LABEL_TITLE,
        )
        label.wait("exists visible", timeout=self.timeout)
        return label.wrapper_object()

    def parameters_combobox(self):
        """定位相机参数筛选下拉框。"""
        combo = self._control(self.PARAMETERS_COMBOBOX_ID, "ComboBox")
        combo.wait("exists visible enabled", timeout=self.timeout)
        return combo.wrapper_object()

    def property_panel(self):
        """定位相机参数区域 propertyWidget。"""
        group = self._control(self.PROPERTY_PANEL_ID, "Group")
        group.wait("exists visible", timeout=self.timeout)
        return group.wrapper_object()

    def property_panel_texts(self) -> list[str]:
        """返回相机参数区域内的非空文本名称。"""
        texts: list[str] = []
        for item in self.property_panel().descendants(control_type="Text"):
            name = item.window_text().strip()
            if name:
                texts.append(name)
        return texts

    def property_tree_item_count(self) -> int:
        """返回相机参数树中 TreeItem 数量（自绘，Name 为空）。"""
        return len(self.property_panel().descendants(control_type="TreeItem"))

    def acquisition_button(self):
        """定位“连续采集”按钮。"""
        button = self._control(
            self.ACQUISITION_BUTTON_ID,
            "Button",
            self.ACQUISITION_BUTTON_TITLE,
        )
        button.wait("exists visible", timeout=self.timeout)
        return button.wrapper_object()

    def close_by_button(self) -> None:
        """点击标题栏关闭按钮，等待窗口关闭。"""
        self.close_button().click_input()
        wait_window_closed(self._handle, timeout=self.timeout)

    def close(self) -> None:
        """关闭窗口。"""
        if not self.exists():
            return
        self.window.close()
        wait_window_hidden(self._handle, timeout=self.timeout)


class CameraMoreMenu:
    """封装相机行“更多”弹出的菜单。"""

    CLASS_NAME = "QMenu"
    ITEM_CONTROL_TYPE = "MenuItem"
    ITEM_RENAME = "重命名"
    ITEM_DELETE = "删除"

    def __init__(self, window, timeout: float = 5) -> None:
        self.window = window
        self.timeout = timeout
        self._handle = window.handle

    @classmethod
    def wait_for_open(
        cls,
        reference_hwnd: int,
        timeout: float = 5,
    ) -> "CameraMoreMenu":
        """等待同一进程中包含“重命名”和“删除”的菜单出现。"""
        process_id = process_id_from_window(reference_hwnd)
        deadline = time.monotonic() + timeout
        seen: list[str] = []
        while time.monotonic() < deadline:
            seen = []
            for hwnd in visible_process_windows(process_id):
                if hwnd == reference_hwnd:
                    continue
                try:
                    window = Application(backend="uia").connect(handle=hwnd).window(
                        handle=hwnd,
                    )
                    info = window.element_info
                    if info.class_name != cls.CLASS_NAME:
                        seen.append(f"{info.class_name}:{info.name}")
                        continue
                    menu = cls(window, timeout)
                    names = menu.item_names()
                    seen.append(repr(names))
                    if cls.ITEM_RENAME in names and cls.ITEM_DELETE in names:
                        return menu
                except Exception:
                    continue
            time.sleep(0.1)
        raise TimeoutError(
            "未出现包含“重命名”和“删除”的菜单，"
            f"当前窗口：{seen!r}"
        )

    @property
    def handle(self) -> int:
        """返回菜单原生句柄。"""
        return self._handle

    def item_names(self) -> list[str]:
        """返回菜单项名称。"""
        return [
            item.window_text().strip()
            for item in self.window.descendants(control_type=self.ITEM_CONTROL_TYPE)
            if item.window_text().strip()
        ]

    def click_item(self, title: str) -> None:
        """点击菜单项并等待菜单关闭。"""
        names = self.item_names()
        if title not in names:
            raise LookupError(f"菜单中未找到 {title!r}，当前 {names!r}")
        item = self.window.child_window(
            title=title,
            control_type=self.ITEM_CONTROL_TYPE,
        )
        item.wait("exists visible", timeout=self.timeout)
        item.click_input()
        wait_window_hidden(self._handle, timeout=self.timeout)


class DeleteCameraConfirmDialog:
    """封装“确定要删除相机…”确认框。"""

    TITLE = "Mech-Vision"
    CLASS_NAME = "mmind::StyledMessageBox"
    CONTROL_TYPE = "Window"
    EXPECTED_PREFIX = "确定要删除相机"
    BUTTON_CLASS_NAME = "QPushButton"
    CONFIRM_TITLE = "是(Y)"
    CANCEL_TITLE = "否(N)"

    def __init__(self, window, timeout: float = 10) -> None:
        self.window = window
        self.timeout = timeout
        self._handle = window.handle

    @classmethod
    def wait_for_open(
        cls,
        reference_hwnd: int,
        camera_name: str,
        timeout: float = 10,
    ) -> "DeleteCameraConfirmDialog":
        """等待删除该相机的确认框出现。"""
        process_id = process_id_from_window(reference_hwnd)
        deadline = time.monotonic() + timeout
        seen: list[str] = []
        while time.monotonic() < deadline:
            seen = []
            for hwnd in visible_process_windows(process_id):
                if hwnd == reference_hwnd:
                    continue
                try:
                    window = Application(backend="uia").connect(handle=hwnd).window(
                        handle=hwnd,
                    )
                    info = window.element_info
                    if info.class_name != cls.CLASS_NAME:
                        seen.append(f"{info.class_name}:{info.name}")
                        continue
                    dialog = cls(window, timeout)
                    text = dialog.message_text()
                    seen.append(text)
                    if cls.EXPECTED_PREFIX in text and camera_name in text:
                        return dialog
                except Exception:
                    continue
            time.sleep(0.1)
        raise TimeoutError(
            f"未出现删除相机 {camera_name!r} 的确认框，当前窗口：{seen!r}"
        )

    @property
    def handle(self) -> int:
        """返回确认框原生句柄。"""
        return self._handle

    def is_open(self) -> bool:
        """确认框是否仍可见。"""
        return is_window_visible(self._handle)

    def _named_button(self, title: str):
        """按标题定位确认框按钮。"""
        button = self.window.child_window(
            title=title,
            class_name=self.BUTTON_CLASS_NAME,
            control_type="Button",
        )
        if not button.exists(timeout=0.5):
            titles = [
                item.window_text().strip()
                for item in self.window.descendants(control_type="Button")
                if item.window_text().strip()
            ]
            raise LookupError(f"未找到按钮 {title!r}，当前 {titles!r}")
        button.wait("exists visible enabled", timeout=self.timeout)
        return button.wrapper_object()

class AddCameraPage:
    """封装由 2D 相机管理打开的“添加相机”模态窗口。"""

    TITLE = "添加相机"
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
    CONNECT_METHOD_LABEL_TITLE = "相机搜索方式"
    CONNECT_RADIO_GROUP_ID = f"{CONNECT_METHOD_GROUP_ID}.connectRadioGroup"
    AUTO_SEARCH_RADIO_ID = f"{CONNECT_RADIO_GROUP_ID}.connectByDiscoveredList"
    AUTO_SEARCH_RADIO_TITLE = "自动搜索"
    IP_SEARCH_RADIO_ID = f"{CONNECT_RADIO_GROUP_ID}.connectByManuallyIp"
    IP_SEARCH_RADIO_TITLE = "通过IP地址搜索"
    STACKED_WIDGET_ID = f"{_WIDGET_ID}.stackedWidget"
    CAMERA_LIST_WIDGET_ID = f"{STACKED_WIDGET_ID}.cameraListWidget"
    SEARCH_HEADER_ID = f"{CAMERA_LIST_WIDGET_ID}.headerGroup"
    SEARCH_RESULT_LABEL_ID = f"{SEARCH_HEADER_ID}.detectedCamLabel"
    SEARCH_RESULT_LABEL_TITLE = "搜索结果"
    REFRESH_BUTTON_ID = f"{SEARCH_HEADER_ID}.refreshBtn"
    REFRESH_BUTTON_TITLE = "..."
    CAMERA_LIST_TREE_ID = f"{CAMERA_LIST_WIDGET_ID}.CameraListTree"
    SERIAL_COLUMN_INDEX = 0
    IP_COLUMN_INDEX = 1
    CAMERA_CONNECT_COLUMN_INDEX = 3
    MESSAGE_GROUP_ID = f"{_WIDGET_ID}.msgBoxGroup"
    MESSAGE_LABEL_ID = f"{MESSAGE_GROUP_ID}.label_2"
    MESSAGE_LABEL_TITLE = "提示"
    MESSAGE_TEXT_ID = f"{MESSAGE_GROUP_ID}.msgBox"
    BUTTON_BOX_ID = f"{_CONTENT_ID}.buttonBox"
    CONFIRM_BUTTON_TITLE = "确定"
    CANCEL_BUTTON_TITLE = "取消"

    def __init__(self, window, timeout: float = 10) -> None:
        self.window = window
        self.timeout = timeout
        self._handle = window.handle
        self._validate_window()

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
                    window = Application(backend="uia").connect(handle=hwnd).window(
                        handle=hwnd,
                    )
                    info = window.element_info
                    if (
                        info.name == cls.TITLE
                        and info.class_name == cls.CLASS_NAME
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

    def _control(
        self,
        auto_id: str | None,
        control_type: str,
        title: str | None = None,
    ):
        """按 AutomationId / title 定位控件。"""
        return self.window.child_window(
            auto_id=auto_id,
            control_type=control_type,
            title=title,
        )

    def close_button(self):
        """定位标题栏关闭按钮。"""
        button = self._control(self.CLOSE_BUTTON_ID, "Button")
        button.wait("exists visible enabled", timeout=self.timeout)
        return button.wrapper_object()

    def connect_method_label(self):
        """定位“相机搜索方式”标签。"""
        label = self._control(
            self.CONNECT_METHOD_LABEL_ID,
            "Text",
            self.CONNECT_METHOD_LABEL_TITLE,
        )
        label.wait("exists visible", timeout=self.timeout)
        return label.wrapper_object()

    def auto_search_radio(self):
        """定位“自动搜索”单选项。"""
        radio = self._control(
            self.AUTO_SEARCH_RADIO_ID,
            "RadioButton",
            self.AUTO_SEARCH_RADIO_TITLE,
        )
        radio.wait("exists visible enabled", timeout=self.timeout)
        return radio.wrapper_object()

    def ip_search_radio(self):
        """定位“通过IP地址搜索”单选项。"""
        radio = self._control(
            self.IP_SEARCH_RADIO_ID,
            "RadioButton",
            self.IP_SEARCH_RADIO_TITLE,
        )
        radio.wait("exists visible enabled", timeout=self.timeout)
        return radio.wrapper_object()

    def search_result_label(self):
        """定位“搜索结果”标签。"""
        label = self._control(
            self.SEARCH_RESULT_LABEL_ID,
            "Text",
            self.SEARCH_RESULT_LABEL_TITLE,
        )
        label.wait("exists visible", timeout=self.timeout)
        return label.wrapper_object()

    def refresh_button(self):
        """定位搜索结果区域的刷新按钮。"""
        button = self._control(
            self.REFRESH_BUTTON_ID,
            "Button",
            self.REFRESH_BUTTON_TITLE,
        )
        button.wait("exists visible enabled", timeout=self.timeout)
        return button.wrapper_object()

    def camera_list_tree(self):
        """定位自动搜索结果树。"""
        tree = self._control(self.CAMERA_LIST_TREE_ID, "Tree")
        tree.wait("exists visible", timeout=self.timeout)
        return tree.wrapper_object()

    def camera_list_row(self, row_index: int) -> tuple[UIAWrapper, ...]:
        """按索引定位搜索结果树的一行单元格。"""
        tree = self.camera_list_tree()
        grid = tree.iface_grid
        row_count = grid.CurrentRowCount
        if not 0 <= row_index < row_count:
            raise IndexError(
                f"相机列表行索引越界：{row_index}，当前共有 {row_count} 行"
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
            number_cell = self.camera_list_cell(
                row_index,
                self.SERIAL_COLUMN_INDEX,
            )
            if number_cell.window_text().strip() == camera_number:
                return self.camera_list_cell(
                    row_index,
                    self.CAMERA_CONNECT_COLUMN_INDEX,
                )
        raise LookupError(f"搜索结果中未找到相机编号：{camera_number!r}")

    def message_label(self):
        """定位“提示”标签。"""
        label = self._control(
            self.MESSAGE_LABEL_ID,
            "Text",
            self.MESSAGE_LABEL_TITLE,
        )
        label.wait("exists visible", timeout=self.timeout)
        return label.wrapper_object()

    def message_text(self) -> str:
        """返回提示区域文本。"""
        text = self._control(self.MESSAGE_TEXT_ID, "Text")
        text.wait("exists visible", timeout=self.timeout)
        return text.wrapper_object().window_text().strip()

    def confirm_button(self):
        """定位“确定”按钮。"""
        button = self._control(None, "Button", self.CONFIRM_BUTTON_TITLE)
        button.wait("exists visible", timeout=self.timeout)
        return button.wrapper_object()

    def cancel_button(self):
        """定位“取消”按钮。"""
        button = self._control(None, "Button", self.CANCEL_BUTTON_TITLE)
        button.wait("exists visible enabled", timeout=self.timeout)
        return button.wrapper_object()

    def incomplete_setup_dialog(self):
        """定位添加相机窗口内的“设置未完成”确认框。"""
        dialog = self.window.child_window(
            title=AddCameraIncompleteSetupDialog.TITLE,
            class_name=AddCameraIncompleteSetupDialog.CLASS_NAME,
            control_type=AddCameraIncompleteSetupDialog.CONTROL_TYPE,
        )
        dialog.wait("exists visible", timeout=self.timeout)
        return AddCameraIncompleteSetupDialog(dialog, self.timeout)

    def close_by_button(self) -> None:
        """点击标题栏关闭，确认“设置未完成”后等待窗口关闭。"""
        self.close_button().click_input()
        self.incomplete_setup_dialog().confirm()
        wait_window_closed(self._handle, timeout=self.timeout)


class AddCameraIncompleteSetupDialog:
    """封装添加相机窗口内的“设置未完成”确认框。"""

    TITLE = "Mech-Vision"
    CLASS_NAME = "mmind::StyledMessageBox"
    CONTROL_TYPE = "Window"
    EXPECTED_TITLE = "设置未完成"
    EXPECTED_MESSAGE = "退出后，所有操作将不会被保存，是否确认退出？"
    BUTTON_CLASS_NAME = "QPushButton"
    CONFIRM_TITLE = "是(Y)"
    CANCEL_TITLE = "否(N)"

    def __init__(self, window, timeout: float = 10) -> None:
        self.window = window
        self.timeout = timeout
        self._handle = window.handle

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
        button = self.window.child_window(
            title=title,
            class_name=self.BUTTON_CLASS_NAME,
            control_type="Button",
        )
        button.wait("exists visible enabled", timeout=self.timeout)
        return button.wrapper_object()

    def confirm_button(self):
        """定位“是(Y)”按钮。"""
        return self._named_button(self.CONFIRM_TITLE)

    def cancel_button(self):
        """定位“否(N)”按钮。"""
        return self._named_button(self.CANCEL_TITLE)

    def confirm(self) -> None:
        """点击“是(Y)”，等待确认框关闭。"""
        self.confirm_button().click_input()
        wait_window_hidden(self._handle, timeout=self.timeout)

