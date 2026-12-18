# coding: utf-8
"""精度误差分析 Page Object 实现。"""

from __future__ import annotations

import time
from pathlib import Path

from pywinauto import Application

from core.locator_config import LocatorConfig
from core.ui_text import ui_label, ui_text
from utils.window_helper import (
    bring_window_to_front,
    is_window_alive,
    is_window_visible,
    process_id_from_window,
    visible_process_windows,
    wait_window_hidden,
)

from .base_panels import (
    CameraAnalysisPanel,
    CameraIntrinsicCheckPanel,
    ToolIntroductionPanel,
)
from .drift_panels import DriftCorrectionPanel
from .extrinsic_panels import ExtrinsicParametersPanel
from .robot_panels import RobotAnalysisPanel


class AccuracyErrorAnalysisPage:
    """封装“精度误差分析工具”打开的“误差分析”窗口。"""

    CLASS_NAME = "mmind::Dialog"
    AUTOMATION_ID = "mmind__Dialog"
    WIZARD_CLASS = "mmind::ErrorAnalysisWizard"

    @classmethod
    def window_title(cls) -> str:
        """返回当前界面语言下的窗口名称。"""
        return ui_label("accuracy.window_title")

    @classmethod
    def _has_wizard(cls, window) -> bool:
        wizard = window.child_window(
            class_name=cls.WIZARD_CLASS,
            control_type="Window",
        )
        return wizard.exists(timeout=0.2)

    @classmethod
    def _is_accuracy_window(cls, window) -> bool:
        info = window.element_info
        return (
            info.class_name == cls.CLASS_NAME
            and info.automation_id == cls.AUTOMATION_ID
            and cls._has_wizard(window)
        )

    def __init__(self, window, timeout: float = 10) -> None:
        self.window = window
        self.timeout = timeout
        self._handle = window.handle
        self._locators = LocatorConfig()
        self._validate_window()
        self.tool_introduction = ToolIntroductionPanel(self)
        self.camera = CameraAnalysisPanel(self)
        self.robot = RobotAnalysisPanel(self)
        self.extrinsic_parameters = ExtrinsicParametersPanel(self)
        self.drift_correction = DriftCorrectionPanel(self)

    def _locator(self, locator_id: str, **values):
        return self._locators.resolve(
            self.window,
            "accuracy_error_analysis",
            locator_id,
            **values,
        )

    @classmethod
    def wait_for_open(
        cls,
        reference_hwnd: int,
        timeout: float = 10,
    ) -> "AccuracyErrorAnalysisPage":
        """等待同一进程中的“误差分析”窗口出现。"""
        process_id = process_id_from_window(reference_hwnd)
        deadline = time.monotonic() + timeout

        while time.monotonic() < deadline:
            for hwnd in visible_process_windows(process_id):
                if hwnd == reference_hwnd:
                    continue
                try:
                    app = Application(backend="uia").connect(handle=hwnd)
                    window = app.window(handle=hwnd)
                    if cls._is_accuracy_window(window):
                        return cls(window, timeout)
                except Exception:
                    continue
            time.sleep(0.1)

        raise TimeoutError(f"未出现窗口：{cls.WIZARD_CLASS}")

    def _validate_window(self) -> None:
        """确认传入窗口确实是“误差分析”窗口。"""
        info = self.window.element_info
        actual = (
            info.name,
            info.class_name,
            info.automation_id,
        )
        if not self._is_accuracy_window(self.window):
            raise ValueError(
                "传入窗口不是误差分析窗口："
                f"期望 class_name={self.CLASS_NAME!r} "
                f"automation_id={self.AUTOMATION_ID!r} "
                f"wizard={self.WIZARD_CLASS!r}，实际 {actual!r}"
            )

    @property
    def handle(self) -> int:
        """返回误差分析窗口原生句柄。"""
        return self._handle

    @property
    def element_info(self):
        """返回误差分析窗口 UIA 元素信息。"""
        return self.window.element_info

    def exists(self, timeout: float = 1) -> bool:
        """误差分析窗口是否存在。关窗后不走 UIA，避免 ElementFromHandle COMError。"""
        return is_window_alive(self._handle)

    def is_visible(self) -> bool:
        """误差分析窗口当前是否可见。关窗后按 Win32 句柄判断。"""
        return is_window_visible(self._handle)

    def title_bar(self):
        """定位误差分析窗口标题栏。"""
        bar = self._locator("title_bar")
        bar.wait("exists visible", timeout=self.timeout)
        return bar

    def title_label(self):
        """定位标题栏上的窗口标题文本。"""
        label = self._locator("title_label", title=self.window_title())
        label.wait("exists visible", timeout=self.timeout)
        return label

    def focus(self) -> None:
        """先 Win32 置顶，再点击标题栏，把误差分析窗口拉到最前。"""
        bring_window_to_front(self._handle)
        self.window.set_focus()
        self.title_label().click_input()

    def save_screenshot(self, path: str | Path) -> Path:
        """保存误差分析窗口截图。"""
        dest = Path(path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        self.window.capture_as_image().save(dest)
        if not dest.is_file() or dest.stat().st_size <= 0:
            raise RuntimeError(f"截图未保存：{dest}")
        return dest

    def print_control_identifiers(self) -> None:
        """打印误差分析窗口完整控件树。"""
        self.window.print_control_identifiers()

    def close_button(self):
        """定位右上角关闭按钮。"""
        button = self._locator("close_button")
        button.wait(
            "exists visible enabled ready",
            timeout=self.timeout,
        )
        return button

    def navigation_item(self, title: str):
        """按名称定位左侧导航项（工具介绍、相机、机器人、外参、视觉系统漂移自校正）。"""
        label = self._locator("navigation_item", title=title)
        label.wait("exists visible", timeout=self.timeout)
        return label.wrapper_object().parent()

    def select_navigation(self, title: str) -> None:
        """点击左侧指定导航项。"""
        expected_classes = {
            ui_label("accuracy.nav.tool_intro"): "mmind::ToolIntroductionPage",
            ui_label("accuracy.nav.camera"): "mmind::CameraPage",
            ui_label("accuracy.nav.robot"): "mmind::RobotPage",
            ui_label("accuracy.nav.extrinsic"): "mmind::ExtriPage",
            ui_label("accuracy.nav.drift"): "mmind::DriftPage",
        }
        expected_class = expected_classes.get(title)
        for attempt in range(2):
            self.focus()
            self.navigation_item(title).click_input()
            if expected_class is None:
                return
            deadline = time.monotonic() + min(2.0, self.timeout)
            while time.monotonic() < deadline:
                try:
                    if self.current_page_class() == expected_class:
                        return
                except Exception:
                    pass
                time.sleep(0.1)
            if attempt == 0:
                continue
        # 让调用方的既有 root() 等待逻辑生成完整的最终错误信息。

    def content_stack(self):
        """定位误差分析向导右侧顶层 QStackedWidget。"""
        wizard = self._locator("wizard")
        wizard.wait("exists visible", timeout=self.timeout)
        for child in wizard.wrapper_object().children():
            if child.element_info.class_name == "QStackedWidget":
                return child
        raise RuntimeError(
            f"{self.WIZARD_CLASS} 下未找到右侧 QStackedWidget"
        )

    def current_content_page(self):
        """返回右侧当前可见的子页面容器。"""
        visible_pages = [
            child
            for child in self.content_stack().children()
            if child.is_visible()
        ]
        if not visible_pages:
            raise RuntimeError("误差分析右侧没有可见内容子页面")
        return visible_pages[0]

    def current_page_class(self) -> str:
        """返回右侧当前可见子页面的 Qt 类名。"""
        return self.current_content_page().element_info.class_name or ""

    def _navigation_panels(self) -> dict[str, object]:
        return {
            ui_label("accuracy.nav.tool_intro"): self.tool_introduction,
            ui_label("accuracy.nav.camera"): self.camera,
            ui_label("accuracy.nav.robot"): self.robot,
            ui_label("accuracy.nav.extrinsic"): self.extrinsic_parameters,
            ui_label("accuracy.nav.drift"): self.drift_correction,
        }

    def is_navigation_open(self, title: str) -> bool:
        """判断左侧导航对应的右侧首页是否为当前页。"""
        panel = self._navigation_panels().get(title)
        if panel is None:
            raise ValueError(f"未知导航项：{title!r}")
        return panel.is_open()

    def is_tool_introduction_open(self) -> bool:
        """判断当前是否在工具介绍页（打开误差分析后的默认页）。"""
        return self.is_navigation_open(ui_label("accuracy.nav.tool_intro"))

    def wait_for_page_class(self, expected_class: str):
        """等待右侧切换为指定类名的子页面。"""
        deadline = time.monotonic() + self.timeout
        while time.monotonic() < deadline:
            try:
                page = self.current_content_page()
                if page.element_info.class_name == expected_class:
                    return page
            except RuntimeError:
                pass
            time.sleep(0.1)
        raise TimeoutError(
            f"误差分析右侧未切换到：{expected_class!r}，"
            f"当前页面：{self.current_page_class()!r}"
        )

    def wait_for_visible_class(self, expected_class: str):
        """在右侧当前页面及其子控件中等待指定 Qt 类名。"""
        deadline = time.monotonic() + self.timeout
        actual_class = "<unavailable>"
        while time.monotonic() < deadline:
            try:
                page = self.current_content_page()
                actual_class = page.element_info.class_name or "<empty>"
                if (
                    actual_class == expected_class
                    and page.is_visible()
                ):
                    return page
                for control in page.descendants():
                    if (
                        control.element_info.class_name == expected_class
                        and control.is_visible()
                    ):
                        return control
            except Exception:
                # Qt 页面切换期间 UIA 子树可能暂时不可读，继续在超时范围内轮询。
                pass
            time.sleep(0.1)
        raise TimeoutError(
            f"误差分析右侧未找到可见控件类：{expected_class!r}；"
            f"当前页面类：{actual_class!r}"
        )

    def content_scroll_area(self):
        """定位当前右侧子页面下的 QScrollArea。"""
        page = self.current_content_page()
        for control in page.descendants(control_type="Group"):
            if (
                control.element_info.class_name == "QScrollArea"
                and control.is_visible()
            ):
                return control
        return page

    def click_tool_introduction(self) -> ToolIntroductionPanel:
        """点击“工具介绍”并返回对应面板。"""
        self.select_navigation(ui_label("accuracy.nav.tool_intro"))
        self.tool_introduction.root()
        return self.tool_introduction

    def click_camera(self) -> CameraAnalysisPanel:
        """点击“相机”并返回对应面板。"""
        self.select_navigation(ui_label("accuracy.nav.camera"))
        self.camera.root()
        return self.camera

    def click_robot(self) -> RobotAnalysisPanel:
        """点击“机器人”并返回对应面板。"""
        self.select_navigation(ui_label("accuracy.nav.robot"))
        self.robot.root()
        return self.robot

    def click_extrinsic_parameters(self) -> ExtrinsicParametersPanel:
        """点击“外参”并返回对应面板。"""
        self.select_navigation(ui_label("accuracy.nav.extrinsic"))
        self.extrinsic_parameters.root()
        return self.extrinsic_parameters

    def click_drift_correction(self) -> DriftCorrectionPanel:
        """点击“视觉系统漂移自校正”并返回对应面板。"""
        self.select_navigation(ui_label("accuracy.nav.drift"))
        self.drift_correction.root()
        return self.drift_correction

    def option_button(self, title: str, found_index: int = 0):
        """按文字和索引定位当前页面中的选项按钮。"""
        option = self.window.child_window(
            title=title,
            control_type="CheckBox",
            found_index=found_index,
        )
        option.wait(
            "exists visible enabled ready",
            timeout=self.timeout,
        )
        return option

    def evaluate_button(self):
        """定位“评估影响因素”或“重新评估影响因素”按钮。"""
        titles = ui_text("accuracy.evaluate_factors")
        if not isinstance(titles, list):
            titles = [titles]
        deadline = time.monotonic() + self.timeout
        while time.monotonic() < deadline:
            for title in titles:
                button = self.window.child_window(
                    title=title,
                    control_type="Button",
                )
                if button.exists(timeout=0.2):
                    return button
            time.sleep(0.1)
        raise TimeoutError(f"未找到评估按钮：{titles!r}")

    def close(self) -> None:
        """关闭误差分析窗口并等待窗口隐藏。"""
        if not self.is_visible():
            return
        hwnd = self.handle
        self.close_button().invoke()
        wait_window_hidden(hwnd, self.timeout)
