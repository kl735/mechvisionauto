# coding: utf-8
"""“2D相机管理”窗口 Page Object。"""

from __future__ import annotations

import time

import win32gui  # pyright: ignore[reportMissingModuleSource]
from pywinauto import Application, keyboard
from pywinauto import timings as pywinauto_timings

from utils.window_helper import (
    process_id_from_window,
    visible_process_windows,
    wait_window_hidden,
)

# “更多”按钮弹出菜单的原生类名；UIA 类名仍是 QMenu
POPUP_MENU_CLASSES = ("QMenu", "Qt5152QWindowPopupDropShadowSaveBits")


class CameraManagerPage:
    """封装从“相机助手”菜单打开的“2D相机管理”窗口。"""

    TITLE = "2D相机管理"
    CLASS_NAME = "mmind::CameraManagerDialog"
    AUTOMATION_ID = "mmind__Dialog"
    CONTROL_TYPE = "Window"

    # 窗口内部控件 AutomationId 前缀。
    DIALOG_ID = "mmind__Dialog"
    CONTENT_ID = f"{DIALOG_ID}.dialogFrame.contentWidget"
    MANAGER_ID = f"{CONTENT_ID}.mmind__CameraManagerWidget"
    INFO_ID = f"{MANAGER_ID}.cameraInfoWidget"

    def __init__(self, window, timeout: float = 10) -> None:
        self.window = window
        self.timeout = timeout
        self._validate_window()
        # 缓存原生句柄：窗口关闭后 UIA 包装对象无法再解析，但句柄仍可用于判断是否关闭
        self._handle: int = window.handle
        # 同理缓存进程 ID：窗口销毁后无法再从句柄反查进程
        self._process_id: int = process_id_from_window(window.handle)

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
                    app = Application(backend="uia").connect(handle=hwnd)
                    window = app.window(handle=hwnd)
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

    def _control(
        self,
        auto_id: str,
        control_type: str | None = None,
    ):
        """按 AutomationId 定位并等待窗口内部控件。"""
        criteria = {"auto_id": auto_id}
        if control_type is not None:
            criteria["control_type"] = control_type
        control = self.window.child_window(**criteria)
        control.wait(
            "exists visible",
            timeout=self.timeout,
        )
        return control

    # ---- 标题栏 ----

    def title_label(self):
        """定位标题栏“2D相机管理”文本。"""
        return self._control(
            f"{self.DIALOG_ID}.dialogFrame.titleBarWidget.titlelabel",
            "Text",
        )

    def close_button(self):
        """定位右上角关闭按钮。"""
        return self._control(
            f"{self.DIALOG_ID}.dialogFrame.titleBarWidget.closeBtn",
            "Button",
        )

    # ---- 左侧相机列表区 ----

    def camera_list_label(self):
        """定位“相机列表”文本。"""
        return self._control(
            f"{self.MANAGER_ID}.label",
            "Text",
        )

    def add_camera_button(self):
        """定位“添加”相机按钮。"""
        return self._control(
            f"{self.MANAGER_ID}.addButton",
            "Button",
        )

    def camera_list_widget(self):
        """定位相机列表容器。"""
        return self._control(
            f"{self.MANAGER_ID}.cameraListWidget",
            "Group",
        )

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
        from pages.add_camera_dialog import AddCameraDialog

        self.add_camera_button().click_input()
        return AddCameraDialog.wait_for_open(self.handle)

    def camera_table(self):
        """定位相机管理窗口左侧的相机列表表格（QTableView）。

        列表里一台相机都没有时表格不存在（只显示“暂无相机”占位），返回 None。
        """
        table = self.camera_list_widget().child_window(class_name="QTableView", control_type="Table")
        try:
            table.wait("exists visible", timeout=2)
        except pywinauto_timings.TimeoutError:
            return None
        return table.wrapper_object()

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
        menu.click_item("重命名")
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
        menu.click_item("删除")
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
            return "已连接" in state and "已断开" not in state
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
            if "已断开" in line:
                return line
            if "已连接" in line:
                return line
        return None

    def _click_connect_button(self, name: str) -> None:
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
        return self.wait_connection_log(serial_number, "连接成功", timeout, before)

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
        return self.wait_connection_log(serial_number, "断开成功", timeout, before)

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
        """双击参数树第 index 行（从 0 开始）的组标题以展开/收起该组。"""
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
        return self._control(
            f"{self.MANAGER_ID}.label_2",
            "Text",
        )

    def supported_model_label(self):
        """定位“支持的相机型号”文本。"""
        return self._control(
            f"{self.MANAGER_ID}.supportedModelLabel",
            "Text",
        )

    def serial_number_label(self):
        """定位“序列号”标签。"""
        return self._control(
            f"{self.INFO_ID}.snLabel",
            "Text",
        )

    def serial_number_value(self):
        """定位序列号值文本。"""
        return self._control(
            f"{self.INFO_ID}.snValueLabel",
            "Text",
        )

    def ip_address_label(self):
        """定位“IP地址”标签。"""
        return self._control(
            f"{self.INFO_ID}.ipLabel",
            "Text",
        )

    def ip_address_value(self):
        """定位 IP 地址值文本。"""
        return self._control(
            f"{self.INFO_ID}.ipValueLabel",
            "Text",
        )

    def camera_model_label(self):
        """定位“类型”标签。"""
        return self._control(
            f"{self.INFO_ID}.modelLabel",
            "Text",
        )

    def camera_model_value(self):
        """定位相机类型值文本。"""
        return self._control(
            f"{self.INFO_ID}.modelValueLabel",
            "Text",
        )

    def firmware_version_label(self):
        """定位“固件版本”标签。"""
        return self._control(
            f"{self.INFO_ID}.versionLabel",
            "Text",
        )

    def firmware_version_value(self):
        """定位固件版本值文本。"""
        return self._control(
            f"{self.INFO_ID}.versionValueLabel",
            "Text",
        )

    # ---- 实时图像预览区 ----

    def image_preview_label(self):
        """定位“实时图像预览”文本。"""
        return self._control(
            f"{self.MANAGER_ID}.label_3",
            "Text",
        )

    def image_preview_widget(self):
        """定位实时图像预览容器。"""
        return self._control(
            f"{self.MANAGER_ID}.imageWidget",
            "Group",
        )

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
        return self._control(
            f"{self.MANAGER_ID}.label_4",
            "Text",
        )

    def message_edit(self):
        """定位消息输出框。"""
        return self._control(
            f"{self.MANAGER_ID}.plainTextEdit",
            "Edit",
        )

    # ---- 相机参数区 ----

    def camera_params_label(self):
        """定位“相机参数”文本。"""
        return self._control(
            f"{self.MANAGER_ID}.label_7",
            "Text",
        )

    def parameters_combo_box(self):
        """定位参数模式下拉框（常用参数/全部参数）。"""
        return self._control(
            f"{self.MANAGER_ID}.parametersComboBox",
            "ComboBox",
        )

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
        return self._control(
            f"{self.MANAGER_ID}.propertyWidget",
            "Group",
        )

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
        return self._control(
            f"{self.MANAGER_ID}.acquisitionButton",
            "Button",
        )

    ACQUIRE_TEXT = "连续采集"
    STOP_TEXT = "停止采集"
    ACQUIRING_TIP = "如有相机正在采集图像，不支持在相机列表中进行连接、断开连接等操作"

    def is_acquiring(self) -> bool:
        """相机是否正在连续采集（按钮文字为“停止采集”）。"""
        return self.acquisition_button().window_text().strip() == self.STOP_TEXT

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
        return self.wait_message_log("开始采集图像", timeout, before)

    def stop_acquisition(self, timeout: float = 30) -> str:
        """点击“停止采集”，等按钮恢复为“连续采集”后返回“停止采集图像”日志。

        点击后按钮会先置灰几秒（正在停止），期间不能再次点击。
        """
        before = self._message_lines()
        self.acquisition_button().click_input()
        log = self.wait_message_log("停止采集图像", timeout, before)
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


class CameraRowMenu:
    """封装相机行“更多”按钮弹出的菜单（重命名 / 删除）。"""

    ITEM_RENAME = "重命名"
    ITEM_DELETE = "删除"

    def __init__(self, window, timeout: float = 5) -> None:
        self.window = window
        self.timeout = timeout

    @classmethod
    def _find_popup(cls, reference_hwnd: int):
        process_id = process_id_from_window(reference_hwnd)
        app = Application(backend="uia").connect(process=process_id)
        for hwnd in visible_process_windows(process_id):
            if hwnd == reference_hwnd:
                continue
            try:
                if win32gui.GetClassName(hwnd) not in POPUP_MENU_CLASSES:
                    continue
                window = app.window(handle=hwnd)
                items = window.descendants(control_type="MenuItem")
                names = [item.window_text().strip() for item in items]
                if cls.ITEM_RENAME in names and cls.ITEM_DELETE in names:
                    return window
            except Exception:
                continue
        return None

    @classmethod
    def open_by_click(
        cls,
        reference_hwnd: int,
        coords: tuple[int, int],
        timeout: float = 5,
    ) -> "CameraRowMenu":
        """点击屏幕坐标处的“更多”按钮并等待菜单出现。

        偶发点击后菜单不弹出，因此失败时重新置前窗口再点，最多尝试 3 次。
        """
        from pywinauto import mouse

        deadline = time.monotonic() + timeout
        last_error: Exception | None = None
        while time.monotonic() < deadline:
            try:
                win32gui.SetForegroundWindow(reference_hwnd)
            except Exception as exc:
                last_error = exc
            time.sleep(0.2)
            mouse.click(coords=coords)
            time.sleep(1.0)
            window = cls._find_popup(reference_hwnd)
            if window is not None:
                return cls(window, timeout)
            time.sleep(0.3)
        raise TimeoutError(
            f"点击 {coords!r} 后未出现相机行“更多”菜单"
        ) from last_error

    @property
    def handle(self) -> int:
        """返回菜单原生句柄。"""
        return self.window.handle

    def item_names(self) -> list[str]:
        """返回菜单项名称。"""
        return [
            item.window_text().strip()
            for item in self.window.descendants(control_type="MenuItem")
        ]

    def item(self, title: str):
        """按标题定位菜单项。"""
        return self.window.child_window(
            title=title,
            control_type="MenuItem",
        )

    def click_item(self, title: str) -> None:
        """点击菜单项并等待菜单关闭。"""
        hwnd = self.handle
        self.item(title).click_input()
        wait_window_hidden(hwnd, self.timeout)


class DeleteCameraConfirmDialog:
    """封装“确定要删除相机…”的确认框（mmind::StyledMessageBox）。"""

    CLASS_NAME = "mmind::StyledMessageBox"
    EXPECTED_PREFIX = "确定要删除相机"

    def __init__(self, window, timeout: float = 5) -> None:
        self.window = window
        self.timeout = timeout
        self._handle = window.handle

    @classmethod
    def wait_for_open(
        cls,
        reference_hwnd: int,
        camera_name: str | None = None,
        timeout: float = 5,
    ) -> "DeleteCameraConfirmDialog":
        """等待删除确认框出现；给出 camera_name 时同时校验提示文字。"""
        process_id = process_id_from_window(reference_hwnd)
        app = Application(backend="uia").connect(process=process_id)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            for hwnd in visible_process_windows(process_id):
                if hwnd == reference_hwnd:
                    continue
                try:
                    window = app.window(handle=hwnd)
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

    def message_text(self) -> str:
        """返回确认框中的提示文字（按行合并）。"""
        texts = [
            control.window_text().strip()
            for control in self.window.descendants(control_type="Text")
            if control.is_visible() and control.window_text().strip()
        ]
        return "\n".join(dict.fromkeys(texts))

    def _button(self, title: str):
        button = self.window.child_window(
            title=title,
            control_type="Button",
        )
        button.wait("exists visible", timeout=self.timeout)
        return button

    def confirm_yes(self) -> None:
        """点击“是(Y)”并等待确认框关闭。"""
        hwnd = self.handle
        self._button("是(Y)").click_input()
        wait_window_hidden(hwnd, self.timeout)

    def confirm_no(self) -> None:
        """点击“否(N)”并等待确认框关闭。"""
        hwnd = self.handle
        self._button("否(N)").click_input()
        wait_window_hidden(hwnd, self.timeout)
