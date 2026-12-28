# coding: utf-8
"""全局变量管理器 Page Object。"""

from __future__ import annotations

import time

from pywinauto import Application, mouse
from pywinauto.keyboard import send_keys

from pages.message_dialog import DeleteGlobalVariableDialog
from pages.pose_input_dialog import set_clipboard_text
from utils import ocr_service
from core.locator_config import LocatorConfig
from core.ui_text import UiTextAttribute, ui_label
from utils.window_helper import (
    is_window_alive,
    process_id_from_window,
    visible_process_windows,
    wait_window_hidden,
)


class SelectStepAndParameterDialog:
    """封装点击绑定参数后弹出的“选择步骤和参数”窗口。"""

    TITLE = UiTextAttribute("global_variables.select_step_and_parameters")
    CLASS_NAME = "QDialog"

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
    ) -> "SelectStepAndParameterDialog":
        """等待同一进程中出现 Name/ClassName 匹配的绑定对话框。"""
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
                    ):
                        return cls(window, timeout)
                except Exception:
                    continue
            time.sleep(0.1)
        raise TimeoutError(f"未出现窗口：{cls.TITLE}")

    def _validate_window(self) -> None:
        """校验传入窗口是选择步骤和参数对话框。"""
        info = self.window.element_info
        actual = (info.name, info.class_name)
        expected = (self.TITLE, self.CLASS_NAME)
        if actual != expected:
            raise ValueError(
                "传入窗口不是选择步骤和参数："
                f"期望 {expected!r}，实际 {actual!r}"
            )

    @property
    def handle(self) -> int:
        """返回窗口句柄。"""
        return self._handle

    def exists(self) -> bool:
        """窗口是否仍存在。"""
        return is_window_alive(self._handle)

    def close(self) -> None:
        """关闭窗口。"""
        if not self.exists():
            return
        self.window.close()
        wait_window_hidden(self._handle, timeout=self.timeout)


class DataTypeDropdown:
    """封装数据类型下拉弹窗 QComboBoxPrivateContainer。"""

    TITLE = "Mech-Vision"
    CLASS_NAME = "QComboBoxPrivateContainer"
    LIST_CONTROL_TYPE = "List"
    ITEM_CONTROL_TYPE = "ListItem"

    def __init__(self, window, timeout: float = 10) -> None:
        self.window = window
        self.timeout = timeout
        self._handle = window.handle
        self._locators = LocatorConfig()
        self._validate_window()

    def _locator(self, locator_id: str, **values):
        return self._locators.resolve(
            self.window,
            "global_variables",
            locator_id,
            **values,
        )

    @classmethod
    def wait_for_open(
        cls,
        reference_hwnd: int,
        timeout: float = 10,
    ) -> "DataTypeDropdown":
        """等待同一进程中出现数据类型下拉弹窗。"""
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
                    if info.class_name != cls.CLASS_NAME:
                        continue
                    dropdown = cls(window, timeout)
                    if len(dropdown.item_names()) >= 2:
                        return dropdown
                except Exception:
                    continue
            time.sleep(0.1)
        raise TimeoutError(f"未出现窗口：{cls.CLASS_NAME}")

    def _validate_window(self) -> None:
        """校验传入窗口是数据类型下拉弹窗。"""
        actual = self.window.element_info.class_name
        if actual != self.CLASS_NAME:
            raise ValueError(
                "传入窗口不是数据类型下拉："
                f"期望 ClassName {self.CLASS_NAME!r}，实际 {actual!r}"
            )

    @property
    def handle(self) -> int:
        """返回窗口句柄。"""
        return self._handle

    def exists(self) -> bool:
        """窗口是否仍存在。"""
        return is_window_alive(self._handle)

    def print_control_identifiers(self) -> None:
        """打印数据类型下拉弹窗控件树。"""
        self.window.print_control_identifiers()

    def list_box(self):
        """定位下拉中的 List / QListView。"""
        return self._locator("dropdown_list")

    def items(self) -> list:
        """返回下拉中的 ListItem。"""
        try:
            return self.window.wrapper_object().descendants(
                control_type=self.ITEM_CONTROL_TYPE,
            )
        except Exception:
            return []

    def item_names(self) -> list[str]:
        """返回下拉选项名称。"""
        names: list[str] = []
        for item in self.items():
            text = (item.window_text() or "").strip()
            if not text:
                try:
                    text = (item.element_info.name or "").strip()
                except Exception:
                    text = ""
            if text:
                names.append(text)
        return names

    def item(self, title: str):
        """按 title 定位 ListItem。"""
        spec = self._locator("dropdown_item", title=title)
        if spec.exists(timeout=0.3):
            return spec
        raise TimeoutError(
            f"下拉中未找到选项：{title!r}，当前选项：{self.item_names()}"
        )

    def select(self, title: str) -> None:
        """点击指定选项并等待下拉关闭。"""
        hwnd = self.handle
        item = self.item(title)
        try:
            item.click_input()
        except Exception:
            try:
                item.wrapper_object().invoke()
            except Exception:
                rect = item.rectangle()
                mouse.click(
                    coords=(rect.mid_point().x, rect.mid_point().y)
                )
        wait_window_hidden(hwnd, self.timeout)


class GlobalVariablesPage:
    """封装“全局变量管理器”窗口。"""

    TITLE = UiTextAttribute("global_variables.window_title")
    CLASS_NAME = "mmind::GlobalVariablesViewDialog"
    AUTOMATION_ID = "mmind__Dialog"
    HEADERS = UiTextAttribute("global_variables.headers", many=True)
    COL_NUMBER = 0
    COL_NAME = 1
    COL_REMARK = 2
    COL_MODE = 3
    COL_TYPE = 4
    COL_INITIAL = 5
    COL_BIND = 7
    COL_COMM = 8
    DEFAULT_MODE = UiTextAttribute("global_variables.default_mode")
    DEFAULT_TYPE = UiTextAttribute("global_variables.default_type")
    MAX_VARIABLES = 100
    MAX_NAME_LENGTH = 128
    COMM_OFF = "false"
    INITIAL_NA = UiTextAttribute("global_variables.initial_na")
    TYPE_NAMES = {
        "String": "String",
        "Number": "Number",
        "String []": "String []",
        "Number []": "Number []",
        "2": "Number",
        "13": "String",
    }
    DRAG_MOVE_STEPS = 15
    DRAG_MOVE_INTERVAL = 0.01
    DRAG_HOLD_DELAY = 0.2

    def __init__(self, window, timeout: float = 10) -> None:
        self.window = window
        self.timeout = timeout
        self._handle = window.handle
        self._locators = LocatorConfig()
        self._validate_window()

    def _locator(self, locator_id: str, **values):
        return self._locators.resolve(
            self.window,
            "global_variables",
            locator_id,
            **values,
        )

    @classmethod
    def wait_for_open(
        cls,
        reference_hwnd: int,
        timeout: float = 10,
    ) -> "GlobalVariablesPage":
        """等待同一进程中的全局变量管理器出现。"""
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
                        info.class_name == cls.CLASS_NAME
                        and info.automation_id == cls.AUTOMATION_ID
                    ):
                        return cls(window, timeout)
                except Exception:
                    continue
            time.sleep(0.1)
        raise TimeoutError(f"未出现窗口：{cls.TITLE}")

    def _validate_window(self) -> None:
        """校验传入窗口是全局变量管理器。"""
        info = self.window.element_info
        actual = (
            info.name,
            info.class_name,
            info.automation_id,
        )
        expected = (
            self.TITLE,
            self.CLASS_NAME,
            self.AUTOMATION_ID,
        )
        if actual != expected:
            raise ValueError(
                "传入窗口不是全局变量管理器："
                f"期望 {expected!r}，实际 {actual!r}"
            )

    @property
    def handle(self) -> int:
        """返回窗口句柄。"""
        return self._handle

    def exists(self) -> bool:
        """窗口是否仍存在。"""
        return is_window_alive(self._handle)

    def title_label(self):
        """定位标题文本。"""
        label = self._locator(
            "title_label",
            title=ui_label("global_variables.window_title"),
        )
        label.wait("exists visible", timeout=self.timeout)
        return label.wrapper_object()

    def reset_number_button(self):
        """定位“重置变量编号”按钮。"""
        button = self._locator(
            "reset_number_button",
            title=ui_label("global_variables.reset"),
        )
        button.wait("exists visible enabled", timeout=self.timeout)
        return button.wrapper_object()

    def add_variable_button(self):
        """定位“添加变量”按钮。满 100 个后 IsEnabled 为 False，不能等 enabled。"""
        button = self._locator(
            "add_variable_button",
            title=ui_label("global_variables.add"),
        )
        button.wait("exists visible", timeout=self.timeout)
        return button.wrapper_object()

    def table(self):
        """定位全局变量表格。"""
        table = self._locator("table")
        table.wait("exists visible", timeout=self.timeout)
        return table.wrapper_object()

    def header_names(self) -> list[str]:
        """返回表头名称。"""
        return [
            header.window_text().strip()
            for header in self.table().descendants(control_type="Header")
            if header.is_visible() and header.window_text().strip()
        ]

    def data_items(self) -> list:
        """返回当前控件树里的变量单元格（可视行可能少于总行数）。"""
        return self.table().descendants(control_type="DataItem")

    def _grid_row_count(self) -> int | None:
        """读取表格 Grid 行数；不可用时返回 None。"""
        table = self.table()
        for attr in ("iface_grid", "iface_table"):
            try:
                count = int(getattr(table, attr).CurrentRowCount)
            except Exception:
                continue
            if count >= 0:
                return count
        return None

    def variable_count(self) -> int:
        """返回变量行数，优先用 Grid 行数，避免只数到可视 DataItem。"""
        grid_count = self._grid_row_count()
        if grid_count is not None:
            return grid_count
        return len(self.data_items()) // len(self.HEADERS)

    def _scroll_table(self, direction: str) -> None:
        """按方向滚动变量表。"""
        table = self.table()
        try:
            table.scroll(direction, "small")
            return
        except Exception:
            pass
        try:
            table.wheel_mouse_input(
                wheel_dist=-3 if direction == "down" else 3,
            )
        except Exception:
            pass

    def _scroll_table_to_edge(self, direction: str) -> None:
        """滚到表格顶端或底端。"""
        for _ in range(40):
            self._scroll_table(direction)

    def all_variable_names(self) -> list[str]:
        """滚动表格，按出现顺序收集全部变量名称。"""
        self._scroll_table_to_edge("up")
        ordered: list[str] = []
        seen: set[str] = set()
        last_snapshot: tuple[str, ...] | None = None
        stagnant = 0
        while stagnant < 8:
            snapshot = tuple(self.variable_names())
            for name in snapshot:
                if name and name not in seen:
                    seen.add(name)
                    ordered.append(name)
            grid_count = self._grid_row_count()
            if grid_count is not None and len(ordered) >= grid_count:
                break
            if snapshot == last_snapshot:
                stagnant += 1
            else:
                stagnant = 0
                last_snapshot = snapshot
            self._scroll_table("down")
            time.sleep(0.05)
        return ordered

    def rows(self) -> list[list[str]]:
        """返回每行单元格文本，顺序与表头一致。"""
        cells = self.data_items()
        width = len(self.HEADERS)
        if len(cells) % width:
            raise RuntimeError(
                f"全局变量单元格数量不是 {width} 的整数倍：{len(cells)}"
            )
        return [
            [
                (cells[start + column].element_info.name or "").strip()
                for column in range(width)
            ]
            for start in range(0, len(cells), width)
        ]

    def type_name(self, cell: str) -> str:
        """将数据类型单元格的 UIA 名称映射为界面显示文案。"""
        if cell in {"跟随数据流", "0"}:
            return ui_label("global_variables.default_type")
        return self.TYPE_NAMES.get(cell, cell)

    def variable_names(self) -> list[str]:
        """返回当前变量名称，顺序与表格行一致。"""
        return [row[self.COL_NAME] for row in self.rows()]

    def row_cells(self, row_index: int):
        """返回指定行的单元格控件。"""
        cells = self.data_items()
        width = len(self.HEADERS)
        count = len(cells) // width
        if row_index < 0 or row_index >= count:
            raise IndexError(
                f"变量行索引越界：{row_index}，当前行数 {count}"
            )
        start = row_index * width
        return cells[start:start + width]

    def _grid_position(self, item) -> tuple[int, int] | None:
        """读取 DataItem 的行列号。"""
        try:
            grid = item.iface_grid_item
            return int(grid.CurrentRow), int(grid.CurrentColumn)
        except Exception:
            return None

    def cell_at(self, row_index: int, column: int):
        """按 GridItem 行列定位单元格。"""
        for item in self.data_items():
            if self._grid_position(item) == (row_index, column):
                return item
        return self.row_cells(row_index)[column]

    def number_cell(self, row_index: int):
        """定位指定行的编号单元格，也是拖动手柄。"""
        return self.cell_at(row_index, self.COL_NUMBER)

    def name_cell(self, row_index: int):
        """定位指定行的变量名称单元格。"""
        return self.cell_at(row_index, self.COL_NAME)

    def _name_cell_point(self, row_index: int) -> tuple[int, int]:
        """名称单元格中心。ClickablePoint 常为空，用 BoundingRectangle。"""
        rect = self.name_cell(row_index).rectangle()
        return (rect.mid_point().x, rect.mid_point().y)

    def _visible_edits(self) -> list:
        """表格或窗口里当前可见的 Edit。操作后重新取，不缓存。"""
        edits = []
        for root in (self.table(), self.window):
            try:
                found = root.descendants(control_type="Edit")
            except Exception:
                continue
            for edit in found:
                try:
                    if edit.is_visible():
                        edits.append(edit)
                except Exception:
                    continue
        return edits

    def _wait_name_edit(self, timeout: float | None = None):
        """等待名称单元格进入编辑。"""
        deadline = time.monotonic() + (
            self.timeout if timeout is None else timeout
        )
        while time.monotonic() < deadline:
            edits = self._visible_edits()
            if edits:
                return edits[0]
            time.sleep(0.1)
        return None

    def rename_variable(self, row_index: int, new_name: str) -> None:
        """双击名称单元格进入编辑，输入新名称后回车确认。"""
        self.window.set_focus()
        point = self._name_cell_point(row_index)
        mouse.double_click(coords=point)
        edit = self._wait_name_edit(timeout=0.4)
        if edit is not None:
            try:
                edit.set_focus()
            except Exception:
                pass
        send_keys("^a{BACKSPACE}")
        send_keys(new_name, with_spaces=True)
        send_keys("{ENTER}")
        deadline = time.monotonic() + self.timeout
        while time.monotonic() < deadline:
            names = self.variable_names()
            if 0 <= row_index < len(names) and names[row_index] == new_name:
                return
            time.sleep(0.1)
        raise TimeoutError(
            f"变量名称未改为 {new_name!r}，"
            f"当前名称：{self.variable_names()}"
        )

    def remark_cell(self, row_index: int):
        """定位指定行的备注单元格。"""
        return self.cell_at(row_index, self.COL_REMARK)

    def remarks(self) -> list[str]:
        """返回当前备注，顺序与表格行一致。"""
        return [row[self.COL_REMARK] for row in self.rows()]

    def set_cell_text(self, row_index: int, column: int, text: str) -> None:
        """双击单元格后粘贴文本并回车，避免 send_keys 把特殊字符当快捷键。"""
        self.window.set_focus()
        rect = self.cell_at(row_index, column).rectangle()
        mouse.double_click(coords=(rect.mid_point().x, rect.mid_point().y))
        edit = self._wait_name_edit(timeout=0.4)
        if edit is not None:
            try:
                edit.set_focus()
            except Exception:
                pass
        set_clipboard_text(text)
        send_keys("^a^v")
        send_keys("{ENTER}")
        deadline = time.monotonic() + self.timeout
        while time.monotonic() < deadline:
            current_rows = self.rows()
            if (
                0 <= row_index < len(current_rows)
                and current_rows[row_index][column] == text
            ):
                return
            time.sleep(0.1)
        actual = (
            self.rows()[row_index][column]
            if 0 <= row_index < len(self.rows())
            else None
        )
        raise TimeoutError(
            f"单元格 ({row_index}, {column}) 未改为 {text!r}，实际 {actual!r}"
        )

    def set_remark(self, row_index: int, text: str) -> None:
        """设置指定行的备注。"""
        self.set_cell_text(row_index, self.COL_REMARK, text)

    def comm_cell(self, row_index: int):
        """定位指定行的通信单元格，删除按钮在其右侧。"""
        return self.cell_at(row_index, self.COL_COMM)

    def bind_cell(self, row_index: int):
        """定位指定行的绑定参数单元格（GridItem Column 7）。"""
        return self.cell_at(row_index, self.COL_BIND)

    def _click_cell(self, row_index: int, column: int) -> None:
        """按单元格 BoundingRectangle 中心点击。"""
        self.window.set_focus()
        rect = self.cell_at(row_index, column).rectangle()
        mouse.click(coords=(rect.mid_point().x, rect.mid_point().y))

    def _invoke_uia(self, wrapper) -> bool:
        """优先 Invoke / expand / click_input，失败再返回 False。"""
        for action in (
            lambda: wrapper.expand(),
            lambda: wrapper.iface_expand_collapse.Expand(),
            lambda: wrapper.invoke(),
            lambda: wrapper.iface_invoke.Invoke(),
            lambda: wrapper.click_input(),
        ):
            try:
                action()
                return True
            except Exception:
                continue
        return False

    def _type_combos(self, row_index: int) -> list:
        """数据类型单元格内及表格中的 ComboBox。"""
        combos = []
        roots = []
        try:
            roots.append(self.cell_at(row_index, self.COL_TYPE))
        except Exception:
            pass
        try:
            roots.append(self.table())
        except Exception:
            pass
        try:
            roots.append(self.window)
        except Exception:
            pass
        for root in roots:
            try:
                found = root.descendants(control_type="ComboBox")
            except Exception:
                continue
            for combo in found:
                try:
                    if combo.is_visible():
                        combos.append(combo)
                except Exception:
                    continue
        return combos

    def _type_dropdown_arrow_point(self, row_index: int) -> tuple[int, int]:
        """数据类型格内部最右侧箭头。仅 UIA 打不开下拉时使用。

        定位风险：依赖自绘下拉箭头保持在单元格右侧；DPI 或控件布局变更后需复核。
        """
        rect = self.cell_at(row_index, self.COL_TYPE).rectangle()
        return (
            rect.right - max(10, min(24, rect.width() // 6)),
            rect.mid_point().y,
        )

    def open_data_type_dropdown(self, row_index: int) -> DataTypeDropdown:
        """打开数据类型下拉并返回弹窗对象。"""
        self.window.set_focus()
        cell = self.cell_at(row_index, self.COL_TYPE)
        self._invoke_uia(cell)
        for combo in self._type_combos(row_index):
            if self._invoke_uia(combo):
                break
            try:
                for button in combo.descendants(control_type="Button"):
                    if self._invoke_uia(button):
                        break
                else:
                    continue
                break
            except Exception:
                continue
        try:
            return DataTypeDropdown.wait_for_open(self.handle, timeout=1)
        except TimeoutError:
            mouse.click(coords=self._type_dropdown_arrow_point(row_index))
            return DataTypeDropdown.wait_for_open(
                self.handle,
                timeout=self.timeout,
            )

    def _wait_type_selected(self, row_index: int, type_name: str) -> bool:
        """等待数据类型单元格变为指定项。"""
        deadline = time.monotonic() + self.timeout
        while time.monotonic() < deadline:
            current = self.type_name(self.rows()[row_index][self.COL_TYPE])
            if current == type_name:
                return True
            time.sleep(0.1)
        return False

    def select_data_type(self, row_index: int, type_name: str) -> None:
        """打开数据类型下拉，按 ListItem title 选择指定项。"""
        dropdown = self.open_data_type_dropdown(row_index)
        dropdown.select(type_name)
        if self._wait_type_selected(row_index, type_name):
            return
        raw = self.rows()[row_index][self.COL_TYPE]
        raise TimeoutError(
            f"已点击 {type_name!r}，数据类型未切换，"
            f"当前 {raw!r}（{self.type_name(raw)!r}）"
        )

    def initial_value(self, row_index: int) -> str:
        """返回指定行初始值单元格文本。"""
        return self.rows()[row_index][self.COL_INITIAL]

    def initial_value_by_ocr(self, row_index: int) -> str:
        """定位指定行初始值单元格，并通过 OCR 返回显示文本。

        定位风险：OCR 结果受字体、缩放、主题和渲染影响。
        """
        cell = self.cell_at(row_index, self.COL_INITIAL)
        recognized = ocr_service.recognize(
            cell.capture_as_image(),
            upscale_factor=2.0,
        )
        return "".join(recognized.split())

    def can_edit_initial_value(self, row_index: int) -> bool:
        """双击初始值，判断是否能改掉当前显示。"""
        before = self.initial_value(row_index)
        self.window.set_focus()
        rect = self.cell_at(row_index, self.COL_INITIAL).rectangle()
        mouse.double_click(coords=(rect.mid_point().x, rect.mid_point().y))
        edit = self._wait_name_edit(timeout=0.4)
        if edit is None or not edit.is_enabled():
            self._click_cell(row_index, self.COL_NUMBER)
            return False
        try:
            edit.set_focus()
        except Exception:
            pass
        send_keys("^a{BACKSPACE}1{ENTER}")
        deadline = time.monotonic() + 1
        while time.monotonic() < deadline:
            if self.initial_value(row_index) != before:
                return True
            time.sleep(0.1)
        self._click_cell(row_index, self.COL_NUMBER)
        return self.initial_value(row_index) != before

    def _wait_cell_edit(self, row_index: int, column: int, timeout: float = 0.4):
        """等待与指定单元格重叠的 Edit，避免点到其它列的编辑框。"""
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            cell_rect = self.cell_at(row_index, column).rectangle()
            for edit in self._visible_edits():
                try:
                    if not edit.is_visible():
                        continue
                    point = edit.rectangle().mid_point()
                except Exception:
                    continue
                if (
                    cell_rect.left <= point.x <= cell_rect.right
                    and cell_rect.top <= point.y <= cell_rect.bottom
                ):
                    return edit
            time.sleep(0.1)
        return None

    def set_initial_value(self, row_index: int, text: str) -> None:
        """双击初始值格子后直接键入文本，不依赖剪贴板。"""
        self.window.set_focus()
        rect = self.cell_at(row_index, self.COL_INITIAL).rectangle()
        mouse.double_click(coords=(rect.mid_point().x, rect.mid_point().y))
        edit = self._wait_cell_edit(row_index, self.COL_INITIAL, timeout=0.4)
        if edit is not None:
            try:
                edit.set_focus()
            except Exception:
                pass
        send_keys("^a{BACKSPACE}")
        send_keys(text, with_spaces=True)
        send_keys("{ENTER}")
        deadline = time.monotonic() + self.timeout
        while time.monotonic() < deadline:
            if self.initial_value(row_index) == text:
                return
            time.sleep(0.1)
        raise TimeoutError(
            f"初始值未改为 {text!r}，实际 {self.initial_value(row_index)!r}"
        )

    def click_bind_parameter(self, row_index: int) -> None:
        """点击指定行的绑定参数单元格。"""
        self._click_cell(row_index, self.COL_BIND)

    def can_bind_parameter(self, row_index: int) -> bool:
        """点击绑定参数，判断是否出现“选择步骤和参数”窗口。"""
        self.click_bind_parameter(row_index)
        try:
            dialog = SelectStepAndParameterDialog.wait_for_open(
                self.handle,
                timeout=1.5,
            )
        except TimeoutError:
            return False
        dialog.close()
        return True

    def _delete_icon_point(self, row_index: int) -> tuple[int, int]:
        """在通信列 DataItem 内定位右侧删除按钮。

        定位风险：UIA 未暴露删除子控件时，兜底点通信格右侧热区。
        """
        cell = self.comm_cell(row_index)
        for child in cell.descendants():
            info = child.element_info
            name = (info.name or "").strip()
            control_type = info.control_type or ""
            if (
                "删除" in name
                or control_type in ("Button", "Image")
            ):
                rect = child.rectangle()
                return (rect.mid_point().x, rect.mid_point().y)
        rect = cell.rectangle()
        return (
            rect.right - max(18, rect.width() // 6),
            rect.mid_point().y,
        )

    def _drag_handle_point(self, cell) -> tuple[int, int]:
        """返回编号单元格左侧六点拖动手柄的屏幕坐标。

        定位风险：依赖六点拖动手柄保持在编号格左侧的相对位置。
        """
        rect = cell.rectangle()
        return (rect.left + max(10, rect.width() // 6), rect.mid_point().y)

    def drag_row(self, from_index: int, to_index: int) -> None:
        """按住编号单元格左键，拖到目标行后再松开。"""
        self.window.set_focus()
        before_names = self.variable_names()
        source_cell = self.number_cell(from_index)
        target_cell = self.number_cell(to_index)
        source = self._drag_handle_point(source_cell)
        target_rect = target_cell.rectangle()
        dest = (source[0], target_rect.mid_point().y)

        mouse.move(coords=source)
        mouse.press(button="left", coords=source)
        try:
            time.sleep(self.DRAG_HOLD_DELAY)
            for step in range(1, self.DRAG_MOVE_STEPS + 1):
                ratio = step / self.DRAG_MOVE_STEPS
                point = (
                    round(source[0] + (dest[0] - source[0]) * ratio),
                    round(source[1] + (dest[1] - source[1]) * ratio),
                )
                mouse.move(coords=point)
                time.sleep(self.DRAG_MOVE_INTERVAL)
            time.sleep(self.DRAG_HOLD_DELAY)
        finally:
            mouse.release(button="left", coords=dest)

        deadline = time.monotonic() + self.timeout
        while time.monotonic() < deadline:
            after_names = self.variable_names()
            if after_names != before_names:
                return
            time.sleep(0.1)
        raise TimeoutError(
            "拖动变量后行顺序未变化，"
            f"当前顺序：{self.variable_names()}"
        )

    def variable_numbers(self) -> list[str]:
        """返回当前变量编号，顺序与表格行一致。"""
        return [row[self.COL_NUMBER] for row in self.rows()]

    def delete_variable(self, row_index: int) -> None:
        """点击行尾删除图标并确认删除指定变量。"""
        names = self.variable_names()
        deleted_name = names[row_index]
        before = self.variable_count()
        self.window.set_focus()
        mouse.click(coords=self._delete_icon_point(row_index))
        DeleteGlobalVariableDialog.wait_for_open(
            self.handle,
            timeout=self.timeout,
        ).confirm()
        deadline = time.monotonic() + self.timeout
        while time.monotonic() < deadline:
            if (
                self.variable_count() == before - 1
                and deleted_name not in self.variable_names()
            ):
                return
            time.sleep(0.1)
        raise TimeoutError(
            f"删除变量 {deleted_name!r} 后行数未减少，"
            f"当前变量：{self.variable_names()}"
        )

    def reset_numbers(self) -> None:
        """点击“重置变量编号”，等待编号按行连续排列。"""
        expected = [
            str(index) for index in range(1, self.variable_count() + 1)
        ]
        self.reset_number_button().click_input()
        deadline = time.monotonic() + self.timeout
        while time.monotonic() < deadline:
            if self.variable_numbers() == expected:
                return
            time.sleep(0.1)
        raise TimeoutError(
            "重置变量编号后未连续排列，"
            f"当前编号：{self.variable_numbers()}"
        )

    def _max_visible_number(self) -> int:
        """当前可视行里最大的变量编号。"""
        numbers = []
        for text in self.variable_numbers():
            try:
                numbers.append(int(text))
            except ValueError:
                continue
        return max(numbers) if numbers else 0

    def add_variable(self) -> list[str]:
        """点击添加变量，等待新行出现并返回该行单元格。"""
        before = self.variable_count()
        before_max = self._max_visible_number()
        button = self.add_variable_button()
        if not button.is_enabled():
            raise TimeoutError("添加变量按钮已置灰，无法继续添加")
        self.window.set_focus()
        button.click_input()
        deadline = time.monotonic() + self.timeout
        while time.monotonic() < deadline:
            current_rows = self.rows()
            if (
                self.variable_count() >= before + 1
                or self._max_visible_number() > before_max
            ) and current_rows:
                return current_rows[-1]
            self._scroll_table("down")
            time.sleep(0.1)
        raise TimeoutError(
            "点击添加变量后未增加一行，"
            f"当前变量数：{self.variable_count()}"
        )

    def wait_add_variable_disabled(self) -> None:
        """等待添加变量按钮 IsEnabled 变为 False。"""
        deadline = time.monotonic() + self.timeout
        while time.monotonic() < deadline:
            if self.add_variable_button().element_info.enabled is False:
                return
            time.sleep(0.1)
        raise TimeoutError(
            "满员后添加变量按钮 IsEnabled 未变为 False"
        )

    def close(self) -> None:
        """关闭窗口。"""
        if not self.exists():
            return
        self.window.close()
        wait_window_hidden(self._handle, timeout=self.timeout)
