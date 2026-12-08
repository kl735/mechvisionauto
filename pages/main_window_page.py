# coding: utf-8
"""Mech-Vision 主窗口 Page Object。"""

from __future__ import annotations

import ctypes
import time

import win32gui  # pyright: ignore[reportMissingModuleSource]
from pywinauto import Application, keyboard

from pages.project_editor_page import ProjectEditorPage
from pages.project_list_page import ProjectListPage
from pages.step_library_page import StepLibraryPage
from pages.title_bar import TitleBar

SW_RESTORE = 9
SW_MAXIMIZE = 3
SWP_NOZORDER = 0x0004


class MainWindowPage:
    """主窗口容器：统一持有 UIA 根窗口，并组合各功能区域。"""

    def __init__(self, main_window, timeout: float = 60) -> None:
        self.main_window = main_window
        self.timeout = timeout
        # 缓存原生句柄：UIA 连接被服务端断开后（保存/重新加载方案后偶发），
        # 包装对象不可再解析，但句柄仍可用，可据此重新连接
        self._handle: int = main_window.handle
        self.step_library = StepLibraryPage(main_window, timeout)
        self.project_list = ProjectListPage(main_window, timeout)
        self.project_editor = ProjectEditorPage(main_window, timeout)
        self.title_bar = TitleBar(main_window, timeout)

    @classmethod
    def attach(cls, handle: int, timeout: float = 60) -> "MainWindowPage":
        """使用原生窗口句柄连接 UIA 主窗口。"""
        uia_app = Application(backend="uia").connect(handle=handle)
        main_window = uia_app.window(handle=handle)
        main_window.wait("exists visible", timeout=timeout)
        return cls(main_window, timeout)

    def reattach(self, handle: int | None = None, timeout: float = 60) -> None:
        """重新连接主窗口并重建各功能区域。

        handle 省略时沿用缓存的原生句柄：UIA 连接被服务端断开后（保存 / 重新加载方案后
        偶发）需要重连；软件重启后主窗口句柄会变，此时传入新的句柄。
        """
        if handle is not None:
            self._handle = handle
        main_window = Application(backend="uia").connect(handle=self._handle).window(
            handle=self._handle
        )
        main_window.wait("exists visible", timeout=timeout)
        self.main_window = main_window
        self.step_library = StepLibraryPage(main_window, self.timeout)
        self.project_list = ProjectListPage(main_window, self.timeout)
        self.project_editor = ProjectEditorPage(main_window, self.timeout)
        self.title_bar = TitleBar(main_window, self.timeout)

    @property
    def handle(self) -> int:
        """返回主窗口原生句柄。"""
        return self._handle

    def exists(self, timeout: float = 5) -> bool:
        """主窗口是否存在。"""
        return self.main_window.exists(timeout=timeout)

    def focus(self) -> None:
        """将 Mech-Vision 主窗口置于前台。"""
        try:
            self.main_window.set_focus()
            return
        except Exception:
            pass
        # 主窗口的 UIA 连接失效或原生句柄已变（保存 / 重新加载方案后偶发）：
        # 先按原句柄重连，不行再按进程重新查找主窗口
        errors: list[Exception] = []
        for reconnect in (self._reattach_cached, self.reattach_by_process):
            try:
                reconnect()
                self.main_window.set_focus()
                return
            except Exception as exc:  # noqa: BLE001 - 兜底重连，任何失败都换下一种方式
                errors.append(exc)
        raise RuntimeError("无法连接到 Mech-Vision 主窗口") from errors[-1]

    def _reattach_cached(self) -> None:
        """原句柄仍是有效窗口时，按它重新连接；否则视为失败。"""
        if not win32gui.IsWindow(self._handle):
            raise RuntimeError(f"主窗口句柄已失效：{self._handle}")
        self.reattach()

    def reattach_by_process(self, timeout: float = 30) -> None:
        """按进程重新查找主窗口并重新连接。"""
        from utils.mech_vision_app import wait_for_main_window

        self.reattach(wait_for_main_window(timeout=timeout))

    def move_to_primary_display(self, width: int = 2040, height: int = 1300) -> None:
        """把主窗口还原并移到主显示器左上角。

        主窗口偶尔会被放到副显示器，此时 pywinauto 的鼠标点击不会生效；
        步骤参数面板位于主窗口最右侧，宽度也需限制在主显示器内。
        """
        handle = self.handle
        if ctypes.windll.user32.IsZoomed(handle):
            win32gui.ShowWindow(handle, SW_RESTORE)
        win32gui.SetWindowPos(
            handle,
            0,
            0,
            0,
            width,
            height,
            SWP_NOZORDER,
        )
        win32gui.ShowWindow(handle, SW_MAXIMIZE)
        time.sleep(0.5)

    def canvas(self):
        """定位工程编辑区的画布（Step 以图形项绘制，不在 UIA 控件树中）。"""
        canvas = self.main_window.child_window(
            class_name="mmind::ScaleGraphicsView",
            control_type="Group",
        )
        canvas.wait("exists visible", timeout=self.timeout)
        return canvas

    def step_param_names(self) -> list[str]:
        """返回当前“步骤参数”面板中的全部参数名。"""
        dock = self.step_param_dock().wrapper_object()
        return [
            item.window_text().strip()
            for item in dock.descendants(control_type="TreeItem")
            if item.is_visible() and item.window_text().strip()
        ]

    def add_step(
        self,
        step_title: str,
        param_name: str,
        x_ratio: float = 0.5,
        y_ratio: float = 0.25,
        timeout: float = 15,
    ) -> None:
        """从步骤库拖入 Step，并等待其参数出现在“步骤参数”面板。

        拖入后该 Step 处于选中状态，可直接操作步骤参数，无需在画布上定位。
        """
        self.focus()
        step = self.step_library.locate(step_title)
        self.step_library.drag_item_to(
            step,
            self.project_editor.canvas_point(x_ratio, y_ratio),
        )
        self.wait_step_param(param_name, present=True, timeout=timeout)

    def wait_step_param(
        self,
        param_name: str,
        present: bool,
        timeout: float = 15,
    ) -> None:
        """等待“步骤参数”面板中出现（present=True）或消失（present=False）指定参数。"""
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if (param_name in self.step_param_names()) == present:
                return
            time.sleep(0.2)
        state = "出现" if present else "消失"
        raise TimeoutError(
            f"等待步骤参数 {param_name!r} {state}超时，"
            f"当前参数：{self.step_param_names()}"
        )

    def undo_last_change(self, param_name: str, timeout: float = 15) -> None:
        """Ctrl+Z 撤销最近一次编辑（如刚拖入的 Step），并等待其参数消失。"""
        self.focus()
        keyboard.send_keys("^z")
        self.wait_step_param(param_name, present=False, timeout=timeout)

    def menu_item(self, title: str):
        """按标题定位主菜单项。"""
        return self.main_window.child_window(
            title=title,
            control_type="MenuItem",
        )

    def toolbar(self):
        """定位主窗口顶部工具栏。"""
        toolbar = self.main_window.child_window(
            title="Toolbar",
            control_type="ToolBar",
        )
        toolbar.wait("exists", timeout=self.timeout)
        return toolbar

    def toolbar_button(self, title: str):
        """按标题定位顶部工具栏按钮。"""
        return self.toolbar().child_window(
            title=title,
            control_type="Button",
        )

    # 工程运行控制区；运行中会同时出现两个“停止”按钮（只有一个可用），
    # 因此不能按标题唯一定位，要按“文字 + 可用”筛选
    RUN_BUTTON_TEXTS = ("运行", "连续运行", "停止", "暂停", "中止", "仿真运行")

    def run_buttons(self) -> list[tuple[str, bool]]:
        """返回当前可见的运行控制按钮及是否可用，按 (文字, 可用) 列出。"""
        buttons = []
        for button in self.main_window.descendants(control_type="Button"):
            try:
                text = button.window_text().strip()
                if button.is_visible() and text in self.RUN_BUTTON_TEXTS:
                    buttons.append((text, button.is_enabled()))
            except Exception:
                continue
        return buttons

    def _enabled_run_button(self, title: str):
        for button in self.main_window.descendants(control_type="Button"):
            try:
                if (
                    button.is_visible()
                    and button.window_text().strip() == title
                    and button.is_enabled()
                ):
                    return button
            except Exception:
                continue
        return None

    def is_project_running(self) -> bool:
        """当前工程是否处于运行中（以“运行”按钮是否已消失为准）。"""
        return self._enabled_run_button("运行") is None

    def run_project(self, timeout: float = 15, continuous: bool = False) -> None:
        """点击“运行”（continuous=True 时点“连续运行”）并等待工程进入运行状态。

        step 绑定了真实相机（软件触发）的工程，点“运行”不会进入运行状态，只能用“连续运行”。
        """
        title = "连续运行" if continuous else "运行"
        button = self._enabled_run_button(title)
        if button is None:
            raise RuntimeError(f"当前没有可用的“{title}”按钮：{self.run_buttons()}")
        button.click_input()
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.is_project_running():
                return
            time.sleep(0.2)
        raise TimeoutError(f"点击“{title}”后 {timeout} 秒内工程未进入运行状态")

    def camera_connected_by_run(self, project: str = "工程1") -> bool:
        """用绑定了相机的工程能否“连续运行”来判断相机当前是否已连接。

        打开方案或软件重启后相机会自动连接，但消息框里不写“已连接”日志，
        所以不能靠日志判断；相机在线且已连接时工程约 1 秒内进入运行状态。
        """
        self.project_list.select(project)
        try:
            self.run_project(continuous=True, timeout=15)
        except (TimeoutError, RuntimeError):
            return False
        finally:
            try:
                self.stop_project()
            except TimeoutError:
                pass
        return True

    def stop_project(self, timeout: float = 30) -> None:
        """点击可用的“停止”并等待“运行”按钮重新出现（停止需要几秒）。"""
        button = self._enabled_run_button("停止")
        if button is None:
            return
        button.click_input()
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if not self.is_project_running():
                return
            time.sleep(0.2)
        raise TimeoutError(f"点击“停止”后 {timeout} 秒内工程未停止：{self.run_buttons()}")

    def create_from_library_button(self):
        """定位主窗口“从案例库新建”按钮。"""
        button = self.main_window.child_window(
            title="从案例库新建",
            class_name="QToolButton",
            control_type="Button",
        )
        button.wait("exists visible", timeout=self.timeout)
        return button

    def create_empty_solution_in_editor(self) -> None:
        """点击工程编辑区（无方案时显示）的“新建方案”，新建一个空白方案。"""
        button = self.main_window.child_window(
            title="新建方案",
            control_type="Button",
        )
        button.wait("exists visible enabled", timeout=self.timeout)
        button.click_input()

    def step_param_dock(self):
        """定位右下角“步骤参数”停靠窗口。"""
        dock = self.main_window.child_window(
            title="步骤参数",
            control_type="Window",
        )
        dock.wait("exists visible", timeout=self.timeout)
        return dock

    def step_param_value_item(self, param_name: str, timeout: float = 10):
        """在“步骤参数”树中按参数名定位右侧对应的值单元格 TreeItem。"""
        dock = self.step_param_dock()
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            items = dock.wrapper_object().descendants(control_type="TreeItem")
            label_item = next(
                (
                    item
                    for item in items
                    if item.is_visible()
                    and item.window_text().strip() == param_name
                ),
                None,
            )
            if label_item is not None:
                label_rect = label_item.rectangle()
                for item in items:
                    rect = item.rectangle()
                    if (
                        item.is_visible()
                        and abs(rect.top - label_rect.top) <= 5
                        and rect.left >= label_rect.right - 5
                    ):
                        return item
            time.sleep(0.2)
        raise TimeoutError(
            f"“步骤参数”面板中未找到参数 {param_name!r} 的值单元格"
        )

    def open_config_wizard(self, timeout: float = 10) -> None:
        """通过 UIA 定位“步骤参数”中“模型名称”右侧单元格并点击“配置向导”按钮。"""
        value_item = self.step_param_value_item("模型名称", timeout=timeout)
        rect = value_item.rectangle()
        click_offset_x = round(rect.width() * 0.5)
        click_offset_y = round(rect.height() * 0.72)
        value_item.click_input(coords=(click_offset_x, click_offset_y))
