# coding: utf-8
"""“2D相机管理”窗口 Page Object。"""

from __future__ import annotations

import time

import win32gui  # pyright: ignore[reportMissingModuleSource]
from pywinauto import Application, keyboard, mouse
from pywinauto import timings as pywinauto_timings
from pywinauto.controls.uiawrapper import UIAWrapper
from pywinauto.uia_element_info import UIAElementInfo
import pywinauto.uia_defines as uia_defines

from pages.camera.add_camera_page import AddCameraDialog, AddCameraPage
from pages.camera.dialogs import AddCameraIncompleteSetupDialog, DeleteCameraConfirmDialog
from pages.camera.menus import CameraRowMenu
from core.locator_config import LocatorConfig
from core.ui_text import UiTextAttribute, ui_label
from utils.window_helper import (
    process_id_from_window,
    visible_process_windows,
    wait_window_closed,
    wait_window_hidden,
    wait_for_process_window,
)


class CameraManagerPage:
    """封装从“相机助手”菜单打开的“2D相机管理”窗口。"""

    TITLE = UiTextAttribute("camera.manager.window_title")
    CLASS_NAME = "mmind::CameraManagerDialog"
    AUTOMATION_ID = "mmind__Dialog"
    CONTROL_TYPE = "Window"

    # 窗口内部控件 AutomationId 前缀。
    DIALOG_ID = "mmind__Dialog"
    CONTENT_ID = f"{DIALOG_ID}.dialogFrame.contentWidget"
    MANAGER_ID = f"{CONTENT_ID}.mmind__CameraManagerWidget"
    INFO_ID = f"{MANAGER_ID}.cameraInfoWidget"
    # 旧版相机管理 Page 的常量别名，保持外部定位代码可用。
    _WIDGET_ID = MANAGER_ID
    TITLE_BAR_ID = f"{DIALOG_ID}.dialogFrame.titleBarWidget"
    CLOSE_BUTTON_ID = f"{TITLE_BAR_ID}.closeBtn"
    CAMERA_LIST_LABEL_ID = f"{MANAGER_ID}.label"
    CAMERA_LIST_LABEL_TITLE = UiTextAttribute("camera.manager.list_label")
    ADD_BUTTON_ID = f"{MANAGER_ID}.addButton"
    ADD_BUTTON_TITLE = UiTextAttribute("camera.manager.add")
    CAMERA_LIST_ID = f"{MANAGER_ID}.cameraListWidget"
    CAMERA_TABLE_CLASS_NAME = "QTableView"
    CAMERA_TABLE_CONTROL_TYPE = "Table"
    CAMERA_NAME_COLUMN_INDEX = 1
    CAMERA_MORE_COLUMN_INDEX = 2
    CAMERA_INFO_ID = INFO_ID
    SUPPORTED_MODEL_LABEL_ID = f"{MANAGER_ID}.supportedModelLabel"
    SUPPORTED_MODEL_LABEL_TITLE = UiTextAttribute("camera.manager.supported_models")
    SN_VALUE_ID = f"{INFO_ID}.snValueLabel"
    IP_VALUE_ID = f"{INFO_ID}.ipValueLabel"
    IMAGE_WIDGET_ID = f"{MANAGER_ID}.imageWidget"
    MESSAGE_LABEL_ID = f"{MANAGER_ID}.label_4"
    MESSAGE_LABEL_TITLE = UiTextAttribute("camera.manager.message_label")
    MESSAGE_EDIT_ID = f"{MANAGER_ID}.plainTextEdit"
    CAMERA_PARAMETER_LABEL_ID = f"{MANAGER_ID}.label_7"
    PARAMETERS_COMBOBOX_ID = f"{MANAGER_ID}.parametersComboBox"
    PROPERTY_PANEL_ID = f"{MANAGER_ID}.propertyWidget"
    ACQUISITION_BUTTON_ID = f"{MANAGER_ID}.acquisitionButton"
    ACQUISITION_BUTTON_TITLE = UiTextAttribute("camera.manager.acquire")

    def __init__(self, window, timeout: float = 10) -> None:
        self.window = window
        self.timeout = timeout
        self._validate_window()
        # 缓存原生句柄：窗口关闭后 UIA 包装对象无法再解析，但句柄仍可用于判断是否关闭
        self._handle: int = window.handle
        # 同理缓存进程 ID：窗口销毁后无法再从句柄反查进程
        self._process_id: int = process_id_from_window(window.handle)
        self._locators = LocatorConfig()

    def _locator(self, locator_id: str):
        return self._locators.resolve(self.window, "camera_manager", locator_id)

    @classmethod
    def wait_for_open(
        cls,
        reference_hwnd: int,
        timeout: float = 10,
    ) -> "CameraManagerPage":
        """等待同一进程中的 2D 相机管理窗口出现。"""
        window = wait_for_process_window(
            reference_hwnd,
            matcher=lambda candidate: (
                candidate.element_info.class_name == cls.CLASS_NAME
                and candidate.element_info.automation_id == cls.AUTOMATION_ID
                and candidate.element_info.control_type == cls.CONTROL_TYPE
            ),
            timeout=timeout,
            description=cls.TITLE,
        )
        return cls(window, timeout)

    def _validate_window(self) -> None:
        """确认传入窗口是 2D 相机管理窗口。"""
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
        """返回窗口原生句柄（窗口关闭后仍可访问）。"""
        return self._handle

    @property
    def element_info(self):
        """返回窗口 UIA 元素信息。"""
        return self.window.element_info

    def exists(self, timeout: float = 1) -> bool:
        """判断窗口是否存在。"""
        try:
            return self.window.exists(timeout=timeout)
        except Exception:
            return False

    def is_visible(self) -> bool:
        """判断窗口是否可见。

        窗口关闭后 UIA 包装对象无法再解析，因此直接用 Win32 判断缓存的句柄。
        """
        return bool(
            win32gui.IsWindow(self._handle)
            and win32gui.IsWindowVisible(self._handle)
        )

    def _control(self, locator_id: str):
        """按 YAML 定位器等待窗口内部控件。"""
        control = self._locator(locator_id)
        control.wait(
            "exists visible",
            timeout=self.timeout,
        )
        return control

    # ---- 标题栏 ----

    def title_label(self):
        """定位标题栏“2D相机管理”文本。"""
        return self._control("title_label")

    def close_button(self):
        """定位右上角关闭按钮。"""
        return self._control("close_button")

    # ---- 左侧相机列表区 ----

    def camera_list_label(self):
        """定位“相机列表”文本。"""
        return self._control("camera_list_label")

    def add_camera_button(self):
        """定位“添加”相机按钮。"""
        return self._control("add_camera_button")

    def camera_list_widget(self):
        """定位相机列表容器。"""
        return self._control("camera_list_widget")

    def empty_camera_list_text(self) -> str:
        """返回相机列表为空时的提示文本。"""
        container = self.camera_list_widget()
        texts = [
            control.window_text().strip()
            for control in container.descendants(control_type="Text")
            if control.is_visible() and control.window_text().strip()
        ]
        return texts[0] if texts else ""

    def open_add_camera(self) -> "AddCameraDialog":
        """点击“添加”，打开“添加相机”窗口并返回其 Page。"""
        self.add_camera_button().click_input()
        return AddCameraPage.wait_for_open(self.handle, timeout=self.timeout)

    def camera_table(self):
        """定位相机管理窗口左侧的相机列表表格（QTableView）。

        列表里一台相机都没有时表格不存在（只显示“暂无相机”占位），返回 None。
        """
        table = self._locator("camera_table")
        try:
            table.wait("exists visible", timeout=2)
        except pywinauto_timings.TimeoutError:
            return None
        return table.wrapper_object()

    def _camera_table_spec(self):
        """定位相机列表中的 QTableView specification。"""
        return self._locator("camera_table")

    @staticmethod
    def _cell_text(cell) -> str:
        """读取表格单元格文本；空文本时回退到内部 Text。"""
        text = cell.window_text().strip()
        if text:
            return text
        for item in cell.descendants(control_type="Text"):
            text = item.window_text().strip()
            if text:
                return text
        return ""

    def camera_table_cell(self, row_index: int, column_index: int):
        """按 UIA Grid 的行列索引定位相机列表单元格。"""
        table = self.camera_table()
        grid = table.iface_grid
        if not 0 <= row_index < grid.CurrentRowCount:
            raise IndexError(
                f"相机列表行索引越界：{row_index}，当前共有 {grid.CurrentRowCount} 行"
            )
        if not 0 <= column_index < grid.CurrentColumnCount:
            raise IndexError(
                f"相机列表列索引越界：{column_index}，当前共有 "
                f"{grid.CurrentColumnCount} 列"
            )
        return UIAWrapper(UIAElementInfo(grid.GetItem(row_index, column_index)))

    def camera_names(self) -> list[str]:
        """返回相机列表中已添加相机的名称（没有相机时返回空列表）。

        每行 4 个单元格：状态点、相机名称、连接/断开按钮、删除按钮，名称在第二列。
        """
        table = self.camera_table()
        if table is None:
            return []
        items = [
            item
            for item in self.camera_table().descendants(control_type="DataItem")
            if item.is_visible()
        ]
        return [
            item.window_text().strip()
            for item in items
            if item.window_text().strip()
        ]

    def add_button(self):
        """旧版接口：定位“添加”按钮。"""
        return self.add_camera_button()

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

    def has_camera(self, name: str) -> bool:
        """相机列表中是否已有指定名称的相机。"""
        return name in self.camera_names()

    def camera_row_cells(self, name: str) -> list:
        """返回指定相机那一行从左到右的 4 个单元格。

        依次为：状态点、名称、更多、连接/断开。
        """
        cells = [
            cell
            for cell in self.camera_table().descendants(control_type="DataItem")
            if cell.is_visible()
        ]
        name_cell = next(
            (
                cell
                for cell in cells
                if cell.window_text().strip() == name
            ),
            None,
        )
        if name_cell is None:
            raise RuntimeError(f"相机列表中未找到相机：{name!r}")
        top = name_cell.rectangle().top
        return sorted(
            (cell for cell in cells if cell.rectangle().top == top),
            key=lambda cell: cell.rectangle().left,
        )

    def _row_cell_center(self, name: str, index: int) -> tuple[int, int]:
        """返回相机行第 index 个单元格中心的屏幕坐标。"""
        rect = self.camera_row_cells(name)[index].rectangle()
        return ((rect.left + rect.right) // 2, (rect.top + rect.bottom) // 2)

    def open_more_menu(self, name: str) -> CameraRowMenu:
        """点击相机行的“更多”按钮，返回弹出菜单。"""
        center = self._row_cell_center(name, 2)
        return CameraRowMenu.open_by_click(self.handle, center)

    def rename_camera(self, old_name: str, new_name: str) -> None:
        """通过“更多 → 重命名”把相机改为新名称（行内输入框，回车确认）。"""
        menu = self.open_more_menu(old_name)
        menu.click_item(menu.ITEM_RENAME)
        # 重命名的输入框不是表格的子控件，只能通过键盘焦点输入
        keyboard.send_keys("^a{BACKSPACE}")
        keyboard.send_keys(new_name, with_spaces=True)
        keyboard.send_keys("{ENTER}")
        deadline = time.monotonic() + self.timeout
        while time.monotonic() < deadline:
            names = self.camera_names()
            if new_name in names and old_name not in names:
                return
            time.sleep(0.2)
        raise RuntimeError(
            f"重命名相机失败：期望 {new_name!r}，实际 {self.camera_names()!r}"
        )

    def delete_camera(self, name: str) -> None:
        """删除相机。

        新添加（尚未保存到方案）的相机会弹出“确定要删除相机…”确认框，点“是”；
        已保存在方案里的相机不弹确认框，直接删除。
        """
        menu = self.open_more_menu(name)
        menu.click_item(menu.ITEM_DELETE)
        try:
            dialog = DeleteCameraConfirmDialog.wait_for_open(self.handle, name, timeout=2)
        except TimeoutError:
            dialog = None
        if dialog is not None:
            dialog.confirm_yes()
        deadline = time.monotonic() + self.timeout
        while time.monotonic() < deadline:
            if name not in self.camera_names():
                return
            time.sleep(0.2)
        raise RuntimeError(f"删除相机失败，仍存在：{name!r}")

    # 相机行状态点的颜色判据：已连接为青绿色（G 明显高于 R），已断开为灰色
    CONNECTED_DOT_MIN_GREEN_RED_DIFF = 12

    def is_connected(self, serial_number: str) -> bool:
        """判断相机当前是否已连接。

        优先依据消息框最后一条连接状态日志；但打开相机管理时的自动连接不写任何日志，
        此时消息框为空，回退到读取相机行状态点的颜色。
        """
        state = self.last_connection_log(serial_number)
        if state is not None:
            return (
                ui_label("camera.log.connected") in state
                and ui_label("camera.log.disconnected") not in state
            )
        names = self.camera_names()
        if len(names) != 1:
            # 多台相机时无法由 SN 对应到行，宁可报错也不能猜（猜错会把“断开”点成“连接”）
            raise RuntimeError(
                f"消息框中没有相机 {serial_number!r} 的连接日志，且列表中有 {len(names)} 台相机，"
                f"无法判断其连接状态：{names!r}"
            )
        return self.is_connected_by_dot(names[0])

    def is_connected_by_dot(self, name: str) -> bool:
        """根据相机行第一列状态点的颜色判断是否已连接。

        状态点是自绘的，UIA 不暴露文字或颜色，只能截取该单元格中心的像素。
        定位风险：依赖状态点配色和中心位置，主题或样式变更后需复核。
        """
        from collections import Counter

        from PIL import ImageGrab

        rect = self.camera_row_cells(name)[0].rectangle()
        center_x = (rect.left + rect.right) // 2
        center_y = (rect.top + rect.bottom) // 2
        image = ImageGrab.grab(
            bbox=(center_x - 4, center_y - 4, center_x + 4, center_y + 4)
        ).convert("RGB")
        red, green, _ = Counter(image.getdata()).most_common(1)[0][0]
        return green - red >= self.CONNECTED_DOT_MIN_GREEN_RED_DIFF

    def last_connection_log(self, serial_number: str) -> str | None:
        """返回消息框中该相机最近一条连接状态日志，没有则返回 None。

        每次连接/断开会写一行状态（“相机<SN>已连接。”或“相机<SN>已断开。”），
        手动点击连接/断开时后面还会跟一行结果（“<SN>相机连接成功。”），
        但打开相机管理时的自动连接只有状态行、没有结果行，因此以状态行为准。
        """
        lines = [
            line.strip()
            for line in self.message_edit().window_text().splitlines()
            if line.strip()
        ]
        for line in reversed(lines):
            if serial_number not in line:
                continue
            if ui_label("camera.log.disconnected") in line:
                return line
            if ui_label("camera.log.connected") in line:
                return line
        return None

    def _click_connect_button(self, name: str) -> None:
        """点击指定相机行的操作列中心。

        定位风险：连接/断开按钮为自绘热区，依赖其保持在操作列内。
        """
        from pywinauto import mouse

        mouse.click(coords=self._row_cell_center(name, 3))

    def _wait_progress_dialog_closed(self, timeout: float) -> None:
        """等待连接进度框（mmind::ProgressBar 的 QDialog）关闭。"""
        self.wait_background_tasks_done(timeout)

    def _find_progress_dialog(self, process_id: int | None = None):
        process_id = process_id or self._process_id
        app = Application(backend="uia").connect(process=process_id)
        for hwnd in visible_process_windows(process_id):
            if hwnd == self.handle:
                continue
            try:
                window = app.window(handle=hwnd)
                if window.element_info.class_name != "QDialog":
                    continue
                for child in window.descendants(class_name="mmind::ProgressBar"):
                    return window
            except Exception:
                continue
        return None

    def connect_camera(
        self,
        name: str,
        serial_number: str,
        timeout: float = 30,
    ) -> str:
        """点击相机行的连接按钮，等待“连接成功”日志后返回该行日志。

        name 用于定位相机行；serial_number 用于在消息框中匹配该相机的日志。
        连接过程会先弹出约 8 秒的进度框，进度框关闭后日志才出现。

        同一位置的按钮在“连接/断开”间切换，已连接时再点会变成断开，因此已连接时不点击，
        直接返回一条已有的连接日志（调用方若需要“连接成功”结果行，应先断开再连接）。
        """
        if self.is_connected(serial_number):
            return self.last_connection_log(serial_number) or ""
        before = self._result_logs(serial_number)
        self._click_connect_button(name)
        return self.wait_connection_log(
            serial_number,
            ui_label("camera.log.connect_success"),
            timeout,
            before,
        )

    def disconnect_camera(
        self,
        name: str,
        serial_number: str,
        timeout: float = 15,
    ) -> str:
        """点击相机行的断开按钮，等待“断开成功”日志后返回该行日志。

        未连接时再点会变成连接，因此未连接时不点击，直接返回已有的断开日志。
        """
        if not self.is_connected(serial_number):
            return self.last_connection_log(serial_number) or ""
        before = self._result_logs(serial_number)
        self._click_connect_button(name)
        return self.wait_connection_log(
            serial_number,
            ui_label("camera.log.disconnect_success"),
            timeout,
            before,
        )

    def wait_connection_log(
        self,
        serial_number: str,
        keyword: str,
        timeout: float = 30,
        before: list[str] | None = None,
    ) -> str:
        """等待消息框新增一条该相机含 keyword 的结果日志并返回该行。

        before 是点击之前已有的日志（由调用方先拍快照再点击），
        只认 before 之后新出现的日志。断开日志在点击后不到 1 秒就会写入，
        所以不能等点完再记快照。
        """
        before = self._result_logs(serial_number) if before is None else before
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            for line in self._result_logs(serial_number):
                if keyword in line and line not in before:
                    return line
            time.sleep(0.2)
        raise TimeoutError(
            f"等待相机 {serial_number!r} 的 {keyword!r} 日志超时，消息框末尾："
            f"{self.message_edit().window_text().strip()[-200:]!r}"
        )

    def _result_logs(self, serial_number: str) -> list[str]:
        """返回消息框中该相机带时间戳的结果日志行（用于识别新增日志）。"""
        return [
            line.strip()
            for line in self.message_edit().window_text().splitlines()
            if line.strip() and serial_number in line and "[I]" in line
        ]

    def set_parameters_mode(self, mode: str) -> None:
        """切换参数区的参数模式下拉框（常用参数/全部参数）。"""
        self.parameters_combo_box().wrapper_object().select(mode)
        time.sleep(0.5)

    def parameter_rows(self) -> list:
        """返回参数树中从上到下排列的行（每行在 UIA 中出现两次，已去重）。"""
        tree = self.property_widget().descendants(control_type="Tree")
        if not tree:
            return []
        rows: dict[tuple[int, int, int, int], object] = {}
        for item in tree[0].descendants(control_type="TreeItem"):
            try:
                if not item.is_visible():
                    continue
                rect = item.rectangle()
                rows.setdefault((rect.left, rect.top, rect.right, rect.bottom), item)
            except Exception:
                continue
        return [
            rows[key] for key in sorted(rows, key=lambda k: (k[1], k[3]))
        ]

    def expand_parameter_group(self, index: int) -> None:
        """双击参数树第 index 行（从 0 开始）的组标题以展开/收起该组。

        定位风险：参数树自绘且不暴露名称，index 依赖当前软件版本的行顺序。
        """
        from pywinauto import mouse

        rows = self.parameter_rows()
        if index >= len(rows):
            raise RuntimeError(f"参数区只有 {len(rows)} 行，无法展开第 {index} 行")
        rect = rows[index].rectangle()
        mouse.double_click(
            coords=((rect.left + rect.right) // 2, (rect.top + rect.bottom) // 2)
        )
        time.sleep(0.5)

    def set_exposure_time(self, value: str) -> None:
        """在“全部参数”下尝试把“曝光”组的“曝光时间”改为指定值。

        参数区是自绘控件（mmind::PropertyTreeWidget），UIA 只暴露行矩形、
        不暴露文字，因此无法读取或校验参数名和当前值。这里只按位置操作：
        切到“全部参数”后行顺序为 图像采集、触发设置、曝光、增益、白平衡、
        Camera、采集控制、其他参数、Transform，“曝光”是第 3 行（从 0 开始）。
        调用方不应据此断言参数值——这个方法只保证把值输进去，不保证读得出来。
        定位风险：曝光组及其子项依赖固定行序和右侧编辑热区。
        """
        self.set_parameters_mode("全部参数")
        self.expand_parameter_group(2)
        rows = self.parameter_rows()
        group_rect = rows[2].rectangle()
        # 展开后，紧接在“曝光”组标题下方的那一行即“曝光时间”
        below = [
            row.rectangle()
            for row in rows
            if row.rectangle().top >= group_rect.bottom - 2
        ]
        if not below:
            raise RuntimeError("展开“曝光”组后未出现子项")
        row_rect = below[0]
        from pywinauto import mouse

        edit_x = row_rect.right - (row_rect.right - row_rect.left) // 6
        edit_y = (row_rect.top + row_rect.bottom) // 2
        mouse.double_click(coords=(edit_x, edit_y))
        keyboard.send_keys("^a{BACKSPACE}")
        keyboard.send_keys(value)
        keyboard.send_keys("{ENTER}")

    # ---- 右侧相机信息区 ----

    def camera_info_label(self):
        """定位“相机信息”文本。"""
        return self._control("camera_info_label")

    def supported_model_label(self):
        """定位“支持的相机型号”文本。"""
        return self._control("supported_model_label")

    def serial_number_label(self):
        """定位“序列号”标签。"""
        return self._control("serial_number_label")

    def serial_number_value(self):
        """定位序列号值文本。"""
        return self._control("serial_number_value")

    def ip_address_label(self):
        """定位“IP地址”标签。"""
        return self._control("ip_address_label")

    def ip_address_value(self):
        """定位 IP 地址值文本。"""
        return self._control("ip_address_value")

    def camera_model_label(self):
        """定位“类型”标签。"""
        return self._control("camera_model_label")

    def camera_model_value(self):
        """定位相机类型值文本。"""
        return self._control("camera_model_value")

    def firmware_version_label(self):
        """定位“固件版本”标签。"""
        return self._control("firmware_version_label")

    def firmware_version_value(self):
        """定位固件版本值文本。"""
        return self._control("firmware_version_value")

    # ---- 实时图像预览区 ----

    def image_preview_label(self):
        """定位“实时图像预览”文本。"""
        return self._control("image_preview_label")

    def image_preview_widget(self):
        """定位实时图像预览容器。"""
        return self._control("image_preview_widget")

    def empty_image_text(self) -> str:
        """返回预览区无图像时的提示文本。"""
        container = self.image_preview_widget()
        texts = [
            control.window_text().strip()
            for control in container.descendants(control_type="Text")
            if control.is_visible() and control.window_text().strip()
        ]
        return texts[0] if texts else ""

    # ---- 消息框区 ----

    def message_label(self):
        """定位“消息框”文本。"""
        return self._control("message_label")

    def message_edit(self):
        """定位消息输出框。"""
        return self._control("message_edit")

    # ---- 相机参数区 ----

    def camera_params_label(self):
        """定位“相机参数”文本。"""
        return self._control("camera_params_label")

    def parameters_combo_box(self):
        """定位参数模式下拉框（常用参数/全部参数）。"""
        return self._control("parameters_combo_box")

    def parameters_options(self) -> list[str]:
        """返回参数模式下拉框的全部选项文本。"""
        combo = self.parameters_combo_box().wrapper_object()
        return [
            text.strip()
            for text in combo.texts()
            if text.strip()
        ]

    def property_widget(self):
        """定位相机参数属性表格容器。"""
        return self._control("property_widget")

    def empty_property_text(self) -> str:
        """返回未连接相机时参数区的提示文本。"""
        container = self.property_widget()
        texts = [
            control.window_text().strip()
            for control in container.descendants(control_type="Text")
            if control.is_visible() and control.window_text().strip()
        ]
        return texts[0] if texts else ""

    def acquisition_button(self):
        """定位“连续采集/停止采集”按钮（采集状态下文字会变成“停止采集”）。"""
        return self._control("acquisition_button")

    ACQUIRE_TEXT = UiTextAttribute("camera.manager.acquire")
    STOP_TEXT = UiTextAttribute("camera.manager.stop")
    ACQUIRING_TIP = UiTextAttribute("camera.manager.acquiring_tip")

    def is_acquiring(self) -> bool:
        """相机是否正在连续采集（按钮文字不再是“连续采集”）。"""
        return self.acquisition_button().window_text().strip() != self.ACQUIRE_TEXT

    def acquiring_tip(self) -> str:
        """返回相机列表区域显示的提示文字（采集时为“不支持连接、断开连接”）。"""
        container = self.camera_list_widget()
        texts = [
            control.window_text().strip()
            for control in container.descendants(control_type="Text")
            if control.is_visible() and control.window_text().strip()
        ]
        return texts[0] if texts else ""

    def is_camera_list_enabled(self) -> bool:
        """相机列表是否可操作（采集时会整体置灰）。"""
        return self.camera_list_widget().is_enabled()

    def start_acquisition(self, timeout: float = 15) -> str:
        """点击“连续采集”，等待日志出现“开始采集图像”后返回该行日志。"""
        before = self._message_lines()
        self.acquisition_button().click_input()
        return self.wait_message_log(
            ui_label("camera.log.start_capture"),
            timeout,
            before,
        )

    def stop_acquisition(self, timeout: float = 30) -> str:
        """点击“停止采集”，等按钮恢复为“连续采集”后返回“停止采集图像”日志。

        点击后按钮会先置灰几秒（正在停止），期间不能再次点击。
        """
        before = self._message_lines()
        self.acquisition_button().click_input()
        log = self.wait_message_log(
            ui_label("camera.log.stop_capture"),
            timeout,
            before,
        )
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            button = self.acquisition_button()
            if (
                button.window_text().strip() == self.ACQUIRE_TEXT
                and button.is_enabled()
            ):
                return log
            time.sleep(0.2)
        raise TimeoutError("停止采集后按钮未恢复为“连续采集”")

    def _message_lines(self) -> list[str]:
        """返回消息框全部非空日志行。"""
        return [
            line.strip()
            for line in self.message_edit().window_text().splitlines()
            if line.strip()
        ]

    def wait_message_log(
        self,
        keyword: str,
        timeout: float = 15,
        before: list[str] | None = None,
    ) -> str:
        """等待消息框新增一条含 keyword 的日志并返回该行。

        before 是操作之前已有的日志行；只认 before 之后新出现的日志。
        """
        before = self._message_lines() if before is None else before
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            for line in self._message_lines():
                if keyword in line and line not in before:
                    return line
            time.sleep(0.2)
        raise TimeoutError(
            f"等待日志 {keyword!r} 超时，消息框末尾："
            f"{self.message_edit().window_text().strip()[-200:]!r}"
        )

    def close(self) -> None:
        """关闭窗口并等待其隐藏。

        连续采集时点关闭只会先停止采集、窗口保持打开，因此采集中要先停止采集。
        """
        if not self.is_visible():
            return
        if self.is_acquiring():
            self.stop_acquisition()
        hwnd = self.handle
        self.close_button().invoke()
        wait_window_hidden(hwnd, self.timeout)
        # 窗口隐藏后后台仍在做相机断开、资源回收，等进度框出现并结束再返回
        self.wait_background_tasks_done(self.timeout)

    def wait_background_tasks_done(self, timeout: float = 60) -> None:
        """等待相机相关的进度框（mmind::ProgressBar 的 QDialog）关闭。

        打开相机管理时的自动连接、关闭时的相机断开都会弹进度框，
        期间界面虽可见但底层按钮仍可能被禁用，依赖转圈的操作不能只看窗口。
        进度框可能在调用后才出现，因此先等一小段时间确认它没有弹出再返回。
        """
        process_id = self._process_id
        deadline = time.monotonic() + timeout
        settled_since: float | None = None
        while time.monotonic() < deadline:
            if self._find_progress_dialog(process_id) is not None:
                settled_since = None
            elif settled_since is None:
                settled_since = time.monotonic()
            elif time.monotonic() - settled_since >= 1.0:
                return
            time.sleep(0.2)
        raise TimeoutError("相机的进度框未关闭")

    # ---- 2D 相机输出信号配置页兼容接口 ----

    EMPTY_CAMERA_LIST_TEXT = UiTextAttribute("camera.manager.empty_list")
    EMPTY_CAMERA_INFO_TEXTS = UiTextAttribute("camera.manager.empty_info", many=True)
    COMMON_PARAMETERS_TEXT = UiTextAttribute("camera.manager.common_parameters")
    ALL_PARAMETERS_TEXT = UiTextAttribute("camera.manager.all_parameters")
    CAMERA_PARAMETER_LABEL_TITLE = UiTextAttribute("camera.manager.parameter_label")
    CAMERA_INFO_LABEL_TITLE = UiTextAttribute("camera.manager.info_label")
    SERIAL_NUMBER_LABEL_TITLE = UiTextAttribute("camera.manager.serial_number")
    IP_ADDRESS_LABEL_TITLE = UiTextAttribute("camera.manager.ip_address")
    TYPE_LABEL_TITLE = UiTextAttribute("camera.manager.type")
    FIRMWARE_LABEL_TITLE = UiTextAttribute("camera.manager.firmware")
    PREVIEW_LABEL_TITLE = UiTextAttribute("camera.manager.preview_label")
    NO_CAMERA_TEXT = UiTextAttribute("camera.manager.no_camera")
    NO_IMAGE_TEXT = UiTextAttribute("camera.manager.no_image")
    RESOLUTION_TEXT_PREFIX = UiTextAttribute("camera.resolution_prefix")

    def is_open(self) -> bool:
        """判断窗口是否存在且可见。"""
        return self.exists() and self.is_visible()

    def camera_list(self):
        """兼容输出信号配置 Page 的相机列表区域接口。"""
        return self.camera_list_widget()

    def camera_list_texts(self) -> list[str]:
        """返回相机列表区域内的非空文本。"""
        texts = [
            control.window_text().strip()
            for control in self.camera_list_widget().descendants(
                control_type="Text"
            )
            if control.is_visible() and control.window_text().strip()
        ]
        return texts or [self.EMPTY_CAMERA_LIST_TEXT]

    def camera_row_index(self, camera_name: str) -> int:
        """按相机名称返回列表行号。"""
        names = self.camera_names()
        try:
            return names.index(camera_name)
        except ValueError as exc:
            raise LookupError(
                f"相机列表中未找到 {camera_name!r}，实际 {names!r}"
            ) from exc

    def confirm_inline_rename(self, new_name: str) -> None:
        """兼容输出信号配置 Page 的行内重命名接口。"""
        keyboard.send_keys("^a{BACKSPACE}")
        keyboard.send_keys(new_name, with_spaces=True)
        keyboard.send_keys("{ENTER}")

    def camera_info(self):
        """定位相机信息区域。"""
        return self._control("camera_info_panel")

    def camera_info_texts(self) -> list[str]:
        """返回相机信息区域内的非空文本。"""
        texts = [
            control.window_text().strip()
            for control in self.camera_info().descendants(
                control_type="Text"
            )
            if control.is_visible() and control.window_text().strip()
        ]
        return texts or self.EMPTY_CAMERA_INFO_TEXTS.copy()

    def camera_info_serial_number(self) -> str:
        """返回相机信息中的序列号。"""
        return self.serial_number_value().window_text().strip()

    def camera_info_ip_address(self) -> str:
        """返回相机信息中的 IP 地址。"""
        return self.ip_address_value().window_text().strip()

    def image_preview(self):
        """定位实时图像预览区域。"""
        return self.image_preview_widget()

    def image_preview_texts(self) -> list[str]:
        """返回实时图像预览区域内的非空文本。"""
        texts = [
            control.window_text().strip()
            for control in self.image_preview_widget().descendants(
                control_type="Text"
            )
            if control.is_visible() and control.window_text().strip()
        ]
        return texts or [self.NO_IMAGE_TEXT]

    def image_preview_resolution_text(self) -> str:
        """返回预览区域的分辨率文案。"""
        return next(
            (
                text
                for text in self.image_preview_texts()
                if text.startswith(self.RESOLUTION_TEXT_PREFIX)
            ),
            "",
        )

    def camera_parameter_label(self):
        """定位“相机参数”标签。"""
        return self.camera_params_label()

    def parameters_combobox(self):
        """定位相机参数筛选下拉框。"""
        return self.parameters_combo_box().wrapper_object()

    def property_panel(self):
        """定位相机参数区域。"""
        return self.property_widget()

    def property_panel_texts(self) -> list[str]:
        """返回相机参数区域内的非空文本。

        已连接相机的参数项是自绘的，UIA 读不到文字。此时不能把空态文案
        当作参数区内容；只有参数树里也没有项时，才是未连接相机。
        """
        texts = [
            control.window_text().strip()
            for control in self.property_widget().descendants(
                control_type="Text"
            )
            if control.is_visible() and control.window_text().strip()
        ]
        if texts:
            return texts
        if self.property_tree_item_count() > 0:
            return []
        return [self.NO_CAMERA_TEXT]

    def property_tree_item_count(self) -> int:
        """返回相机参数树中的 TreeItem 数量。"""
        return len(
            self.property_widget().descendants(control_type="TreeItem")
        )

    def close_by_button(self) -> None:
        """点击标题栏关闭按钮并等待窗口销毁。"""
        hwnd = self.handle
        self.close_button().click_input()
        wait_window_closed(hwnd, timeout=self.timeout)
