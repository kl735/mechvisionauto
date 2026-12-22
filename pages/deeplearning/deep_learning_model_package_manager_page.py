# coding: utf-8
"""“深度学习模型包管理”窗口 Page Object。"""

from __future__ import annotations

import time
from pathlib import Path

from pywinauto import Application, mouse

from core.locator_config import LocatorConfig
from core.ui_text import UiTextAttribute
from core.path_config import load_paths
from core.settings_config import load_links
from utils.ui_wait import focus_and_verify
from utils.window_helper import (
    is_foreground_window,
    is_hand_cursor_at,
    process_id_from_window,
    visible_process_windows,
    wait_window_hidden,
)

TOOLTIP_CLASS = "QTipLabel"


class ModelPackageFileDialog:
    """封装导入模型包时打开的 Windows 文件选择窗口。"""

    TITLE = UiTextAttribute("deep_learning.file_dialog")
    CLASS_NAME = "#32770"

    def __init__(self, window, timeout: float = 10) -> None:
        self.window = window
        self.timeout = timeout
        self._locators = LocatorConfig()

    def _locator(self, locator_id: str):
        return self._locators.resolve(
            self.window,
            "model_package_file_dialog",
            locator_id,
        )

    @classmethod
    def wait_for_open(
        cls,
        reference_hwnd: int,
        timeout: float = 10,
    ) -> "ModelPackageFileDialog":
        """等待与模型包管理窗口同进程的文件选择窗口出现。"""
        process_id = process_id_from_window(reference_hwnd)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            for hwnd in visible_process_windows(process_id):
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
        raise TimeoutError("未出现模型包文件选择窗口")

    def file_name_edit(self):
        """定位“文件名”输入框。"""
        edit = self._locator("file_name_edit")
        edit.wait("exists visible enabled", timeout=self.timeout)
        return edit

    def open_button(self):
        """定位“打开”按钮。"""
        deadline = time.monotonic() + self.timeout
        while time.monotonic() < deadline:
            candidates = [
                control
                for control in self.window.descendants()
                if control.element_info.automation_id == "1"
                and control.is_visible()
                and control.is_enabled()
            ]
            split_buttons = [
                control
                for control in candidates
                if control.element_info.control_type == "SplitButton"
            ]
            if split_buttons:
                return split_buttons[0]
            if candidates:
                return candidates[-1]
            time.sleep(0.1)
        raise TimeoutError("文件选择窗口中未找到“打开”按钮")

    def cancel_button(self):
        """定位“取消”按钮。"""
        button = self._locator("cancel_button")
        button.wait("exists visible enabled", timeout=self.timeout)
        return button

    def select_file(self, file_path: str | Path) -> None:
        """输入模型包完整路径并点击“打开”。"""
        path = Path(file_path)
        if not path.is_file():
            raise FileNotFoundError(f"模型包不存在：{path}")
        self.file_name_edit().set_edit_text(str(path))
        self.open_button().click_input()

    def cancel(self) -> None:
        """取消文件选择。"""
        self.cancel_button().invoke()


class ModelPackageMessageBox:
    """封装模型包导入或删除过程中出现的提示框。"""

    CLASS_NAME = "mmind::StyledMessageBox"

    def __init__(self, window, timeout: float = 10) -> None:
        self.window = window
        self.timeout = timeout
        self._locators = LocatorConfig()

    def _locator(self, locator_id: str, **values):
        return self._locators.resolve(
            self.window,
            "model_package_message",
            locator_id,
            **values,
        )

    @classmethod
    def wait_for_open(
        cls,
        reference_hwnd: int,
        timeout: float = 10,
    ) -> "ModelPackageMessageBox":
        """等待同一进程中的模型包提示框出现。"""
        process_id = process_id_from_window(reference_hwnd)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            for hwnd in visible_process_windows(process_id):
                if hwnd == reference_hwnd:
                    continue
                try:
                    app = Application(backend="uia").connect(handle=hwnd)
                    window = app.window(handle=hwnd)
                    if window.element_info.class_name == cls.CLASS_NAME:
                        return cls(window, timeout)
                except Exception:
                    continue
            time.sleep(0.1)
        raise TimeoutError("未出现模型包提示框")

    @property
    def handle(self) -> int:
        """返回提示框原生句柄。"""
        return self.window.handle

    def text_contents(self) -> list[str]:
        """返回提示框中的全部非空文本。"""
        return [
            control.window_text().strip()
            for control in self.window.descendants(control_type="Text")
            if control.is_visible() and control.window_text().strip()
        ]

    def button(self, title: str):
        """按名称定位提示框按钮。"""
        button = self._locator("button", title=title)
        button.wait("exists visible enabled", timeout=self.timeout)
        return button

    def confirm(self) -> None:
        """点击“确定”并等待提示框关闭。"""
        hwnd = self.handle
        self.button("确定").invoke()
        wait_window_hidden(hwnd, self.timeout)

    def cancel(self) -> None:
        """点击“取消”并等待提示框关闭。"""
        hwnd = self.handle
        self.button("取消").invoke()
        wait_window_hidden(hwnd, self.timeout)


class DeepLearningModelPackageManagerPage:
    """封装“深度学习模型包管理”窗口及其核心控件。"""

    TITLE = "Mech-Vision"
    CLASS_NAME = "mmind::DLModelPackManagementDialog"
    AUTOMATION_ID = "mmind__DLModelPackManagementDialog"
    CONTROL_TYPE = "Window"

    def __init__(self, window, timeout: float = 10) -> None:
        self.window = window
        self.timeout = timeout
        self._locators = LocatorConfig()
        self._validate_window()

    def _locator(self, locator_id: str):
        """按 YAML 定位并等待窗口内部控件。"""
        control = self._locators.resolve(
            self.window,
            "deep_learning_model_package",
            locator_id,
        )
        control.wait("exists visible", timeout=self.timeout)
        return control

    @classmethod
    def wait_for_open(
        cls,
        reference_hwnd: int,
        timeout: float = 10,
    ) -> "DeepLearningModelPackageManagerPage":
        """等待同一进程中的深度学习模型包管理窗口出现。"""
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
        raise TimeoutError("未出现窗口：深度学习模型包管理")

    def _validate_window(self) -> None:
        """确认传入窗口是深度学习模型包管理窗口。"""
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
                "传入窗口不是深度学习模型包管理窗口："
                f"期望 {expected!r}，实际 {actual!r}"
            )

    @property
    def handle(self) -> int:
        """返回窗口原生句柄。"""
        return self.window.handle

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
        """判断窗口是否可见。"""
        return self.exists() and self.window.is_visible()

    def title_label(self):
        """定位“深度学习模型包管理”标题。"""
        return self._locator("title_label")

    def close_button(self):
        """定位右上角关闭按钮。"""
        return self._locator("close_button")

    def download_tip_label(self):
        """定位通用模型包下载提示文本。"""
        return self._locator("download_tip")

    def open_cache_folder_button(self):
        """定位“打开缓存文件夹”按钮。"""
        return self._locator("open_cache_folder")

    def import_model_package_button(self):
        """定位“导入模型包”按钮。"""
        return self._locator("import_model")

    def model_package_table(self):
        """定位模型包信息表格。"""
        return self._locator("model_table")

    def table_header_names(self) -> list[str]:
        """返回表格第一行的全部表头名称。"""
        table = self.model_package_table().wrapper_object()
        return [
            header.window_text().strip()
            for header in table.descendants(control_type="Header")
            if header.is_visible() and header.window_text().strip()
        ]

    def table_rows(self) -> list[list[str]]:
        """按表格列数将所有模型包单元格整理为二维列表。"""
        column_count = len(self.table_header_names())
        if column_count == 0:   
            return []
        table = self.model_package_table().wrapper_object()
        values = [
            item.window_text().strip()
            for item in table.descendants(control_type="DataItem")
            if item.is_visible()
        ]
        return [
            values[index:index + column_count]
            for index in range(0, len(values), column_count)
            if len(values[index:index + column_count]) == column_count
        ]

    def model_names(self) -> list[str]:
        """返回表格中全部缓存模型包名称。"""
        return [row[0] for row in self.table_rows()]

    def has_model(self, model_name: str) -> bool:
        """判断表格中是否存在指定模型包。"""
        return model_name in self.model_names()

    def wait_for_model(
        self,
        model_name: str,
        present: bool = True,
        timeout: float | None = None,
    ) -> None:
        """等待指定模型包出现或消失。"""
        deadline = time.monotonic() + (
            self.timeout if timeout is None else timeout
        )
        while time.monotonic() < deadline:
            if self.has_model(model_name) is present:
                return
            time.sleep(0.2)
        state = "出现" if present else "消失"
        raise TimeoutError(f"模型包未在限定时间内{state}：{model_name}")

    def open_import_file_dialog(self) -> ModelPackageFileDialog:
        """点击“导入模型包”并返回文件选择窗口。"""
        self.import_model_package_button().click_input()
        return ModelPackageFileDialog.wait_for_open(
            self.handle,
            self.timeout,
        )

    def import_model_package(
        self,
        file_path: str | Path,
    ) -> None:
        """选择并提交一个模型包文件。"""
        self.open_import_file_dialog().select_file(file_path)

    def _model_row_items(self, model_name: str) -> list:
        """返回指定模型包所在行的全部 DataItem 控件。"""
        table = self.model_package_table().wrapper_object()
        items = [
            item
            for item in table.descendants(control_type="DataItem")
            if item.is_visible()
        ]
        column_count = len(self.table_header_names())
        if column_count == 0:
            raise RuntimeError("模型包表格没有列")
        for index in range(0, len(items), column_count):
            row = items[index:index + column_count]
            if row and row[0].window_text().strip() == model_name:
                return row
        raise RuntimeError(f"模型包表格中不存在：{model_name}")

    def open_delete_model_dialog(
        self,
        model_name: str,
    ) -> ModelPackageMessageBox:
        """点击指定模型行最右侧删除按钮并返回确认提示框。

        定位风险：删除按钮未暴露为独立控件，依赖操作格右侧 25px 热区。
        """
        operation_cell = self._model_row_items(model_name)[-1]
        rect = operation_cell.rectangle()
        operation_cell.click_input(
            coords=(max(1, rect.width() - 25), rect.height() // 2),
        )
        return ModelPackageMessageBox.wait_for_open(
            self.handle,
            self.timeout,
        )

    def memory_usage_label(self):
        """定位显存占用率文本。"""
        labels = [
            control
            for control in self.window.descendants(control_type="Text")
            if control.is_visible()
            and control.element_info.class_name
            == "mmind::MemoryUsageLabel"
        ]
        if not labels:
            raise RuntimeError("未找到显存占用率文本")
        return labels[0]

    def hover_tooltip(self, control, x_ratio: float = 0.5, timeout: float = 4) -> str:
        """把鼠标悬停到控件上并返回出现的 tooltip 文本。

        Qt tooltip 是独立的 QTipLabel 顶层窗口；鼠标需先移到别处再移到目标上才会触发。
        """
        from pywinauto import mouse
        from utils.window_helper import visible_process_windows

        process_id = process_id_from_window(self.handle)
        rect = control.rectangle()
        x = rect.left + round(rect.width() * x_ratio)
        y = rect.top + round(rect.height() // 2)
        mouse.move(coords=(x - 80, y + 80))
        time.sleep(0.8)
        mouse.move(coords=(x, y))
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            for hwnd in visible_process_windows(process_id):
                if hwnd == self.handle:
                    continue
                try:
                    info = Application(backend="uia").connect(
                        handle=hwnd
                    ).window(handle=hwnd).element_info
                    if info.class_name == TOOLTIP_CLASS and info.name.strip():
                        return info.name
                except Exception:
                    continue
            time.sleep(0.2)
        raise TimeoutError(f"悬停后未出现 tooltip：{control.window_text()!r}")

    # 问号没有独立 UIA 控件，位置随标题长度变化。日语“実行モード”实测在 78%。
    HEADER_HELP_RATIOS = (0.78, 0.86, 0.94, 0.98)

    def header_tip(self, header_name: str, x_ratio: float = 0.7) -> str:
        """悬停表头问号读取帮助说明，排除表头文字自身的提示。"""
        table = self.model_package_table().wrapper_object()
        header = next(
            (
                item
                for item in table.descendants(control_type="Header")
                if item.is_visible() and item.window_text().strip() == header_name
            ),
            None,
        )
        if header is None:
            raise RuntimeError(f"表格中不存在表头：{header_name}")
        ratios = (x_ratio, *self.HEADER_HELP_RATIOS)
        texts: list[str] = []
        for ratio in ratios:
            try:
                text = self.hover_tooltip(header, ratio, timeout=1.2).strip()
            except TimeoutError:
                continue
            if text and text != header_name:
                return text
            texts.append(text)
        raise TimeoutError(
            f"未获取到表头 {header_name!r} 的问号帮助说明，"
            f"悬停比例：{ratios}，实际提示：{texts!r}"
        )

    DOWNLOAD_CENTER_URL = load_links().download_center

    def _download_link_center(self) -> tuple[int, int]:
        """Qt 仅暴露单行 QLabel，按手型光标找出其中唯一的链接热区。"""
        label = self.download_tip_label()
        label.wait("exists visible enabled", timeout=self.timeout)
        rect = label.rectangle()
        y = rect.top + rect.height() // 2
        # 步长随控件缩放；实测 40px 高的提示中，中文链接宽约 60px。
        step = max(1, rect.height() // 2)
        hits = []
        for x in range(rect.left + step // 2, rect.right, step):
            mouse.move(coords=(x, y))
            if is_hand_cursor_at((x, y)):
                hits.append(x)

        if not hits or hits[-1] - hits[0] != step * (len(hits) - 1):
            raise RuntimeError(
                f"下载提示中未找到唯一连续链接：范围={rect}，手型位置={hits}，"
                f"文案={label.window_text()!r}"
            )
        point = ((hits[0] + hits[-1]) // 2, y)
        mouse.move(coords=point)
        if not is_foreground_window(self.handle) or not is_hand_cursor_at(point):
            raise RuntimeError(f"下载中心点击前窗口失焦或链接热区已变化：{point}")
        return point

    def click_download_center(self, timeout: float = 20) -> str:
        """点击内嵌链接一次，读取跳转到前台的浏览器地址，交由用例校验。"""
        from utils.browser_helper import browser_url, visible_browser_windows

        focus_and_verify(self.handle)
        point = self._download_link_center()
        mouse.click(button="left", coords=point)
        deadline = time.monotonic() + timeout
        last_url = ""
        while time.monotonic() < deadline:
            for hwnd in visible_browser_windows():
                if not is_foreground_window(hwnd):
                    continue
                # 同时覆盖国际站和 .com.cn；不把后台已有的下载页当成本次结果。
                last_url = browser_url(hwnd, host="downloads.mech-mind.com")
                if "tab=" in last_url:
                    return last_url
            time.sleep(0.3)
        raise TimeoutError(
            f"已点击下载中心 {point}，{timeout} 秒内未读到前台下载页地址："
            f"预期={self.DOWNLOAD_CENTER_URL}，实际={last_url!r}"
        )

    EXPECTED_CACHE_FOLDER = str(load_paths().dl_model_cache)

    def open_cache_folder(self, timeout: float = 10) -> str:
        """点击“打开缓存文件夹”，返回资源管理器打开的路径，并关闭新开的窗口。

        若该文件夹已在某个资源管理器窗口中打开，Windows 会直接激活该窗口
        而不是新开一个，因此以“目标文件夹窗口被激活”为判断依据。
        """
        import win32com.client  # pyright: ignore[reportMissingModuleSource]
        import win32gui  # pyright: ignore[reportMissingModuleSource]

        shell = win32com.client.Dispatch("Shell.Application")

        def explorer_windows() -> dict[int, str]:
            windows: dict[int, str] = {}
            for window in shell.Windows():
                try:
                    if str(window.FullName).lower().endswith("explorer.exe"):
                        windows[int(window.hwnd)] = str(
                            window.Document.Folder.Self.Path
                        )
                except Exception:
                    continue
            return windows

        before = explorer_windows()
        self.open_cache_folder_button().click_input()
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            current = explorer_windows()
            # 优先取新打开的窗口；否则取被激活（前台）的已有窗口
            opened = {
                hwnd: path for hwnd, path in current.items()
                if hwnd not in before
            }
            if opened:
                hwnd, path = next(iter(opened.items()))
                new_window = True
            else:
                foreground = win32gui.GetForegroundWindow()
                if foreground not in current:
                    time.sleep(0.3)
                    continue
                hwnd, path = foreground, current[foreground]
                new_window = False
            if new_window:
                # 只关闭本次新打开的窗口，不影响用户已打开的资源管理器
                for window in shell.Windows():
                    try:
                        if int(window.hwnd) == hwnd:
                            window.Quit()
                            break
                    except Exception:
                        continue
            return path
        raise TimeoutError("未打开缓存文件夹窗口")

    def remove_model_if_exists(self, model_name: str, timeout: float = 30) -> bool:
        """删除指定缓存模型包；不存在时不做任何操作。返回是否执行了删除。"""
        if not self.has_model(model_name):
            return False
        self.open_delete_model_dialog(model_name).confirm()
        self.wait_for_model(model_name, present=False, timeout=timeout)
        return True

    def print_control_identifiers(self) -> None:
        """打印窗口完整控件树。"""
        self.window.print_control_identifiers()

    def close(self) -> None:
        """通过右上角关闭按钮关闭窗口。"""
        if not self.is_visible():
            return
        hwnd = self.handle
        self.close_button().invoke()
        wait_window_hidden(hwnd, self.timeout)
