# coding: utf-8
"""Mech-Vision 主窗口标题栏 Page Object。"""

from collections.abc import Callable
from typing import TypeVar

from pages.accuracy.accuracy_error_analysis_page import (
    AccuracyErrorAnalysisPage,
)
from pages.camera.manager_page import CameraManagerPage
from pages.camera.output_signal_config_page import CameraOutputSignalConfigPage
from pages.deeplearning.deep_learning_model_package_manager_page import DeepLearningModelPackageManagerPage
from pages.global_variables_page import GlobalVariablesPage
from pages.light_source_manager_page import LightSourceManagerPage
from pages.python_package_manager_page import PythonPackageManagerPage
from core.locator_config import LocatorConfig
from core.ui_text import ui_label

TWindow = TypeVar("TWindow")


class TitleBar:
    """封装主窗口标题栏。"""

    def __init__(self, window, timeout: float = 60) -> None:
        self.window = window
        self.timeout = timeout
        self._locators = LocatorConfig()

    def _locator(self, locator_id: str, **values):
        return self._locators.resolve(
            self.window,
            "title_bar",
            locator_id,
            **values,
        )

    def root(self):
        """定位 Mech-Vision 原生标题栏。"""
        title_bar = self._locator("root")
        title_bar.wait(
            "exists visible",
            timeout=self.timeout,
        )
        return title_bar

    def menu_bar(self):
        """通过 ClassName 和 ControlType 定位 Qt 主菜单栏。 Mech-Vision(蓝色字体)前的控件"""
        menu_bar = self._locator("menu_bar")
        menu_bar.wait(
            "exists visible",
            timeout=self.timeout,
        )
        return menu_bar.wrapper_object()

    def top_menu_items(self) -> list:
        """返回 Qt 主菜单栏中的全部一级菜单项。"""
        return self.menu_bar().children(control_type="MenuItem")

    def top_menu_names(self) -> list[str]:
        """返回全部一级菜单项名称。"""
        return [
            item.window_text().strip()
            for item in self.top_menu_items()
            if item.window_text().strip()
        ]

    def top_menu_item(self, title: str):
        """按名称返回指定的一级菜单项。"""
        for item in self.top_menu_items():
            if item.window_text().strip() == title:
                return item
        raise RuntimeError(
            f"未找到一级菜单：{title!r}，"
            f"当前一级菜单：{self.top_menu_names()}"
        )

    def menu_select(self, path: str, exact: bool = True) -> None:
        """通过路径选择任意层级的 Qt 菜单项。"""
        menu_host = self.menu_bar().parent()
        menu_host.menu_select(path, exact=exact)

    def popup_menu_item(self, top_menu_title: str, item_title: str):
        """打开一级菜单并返回子菜单项，不点击该项。"""
        self.window.set_focus()
        self.top_menu_item(top_menu_title).click_input()
        item = self._locator("popup_menu_item", title=item_title)
        item.wait("exists visible", timeout=min(self.timeout, 10))
        return item.wrapper_object()

    def click_popup_menu_item(
        self,
        top_menu_title: str,
        item_title: str,
    ) -> None:
        """通过非阻塞点击方式选择会打开阻塞式（模态）窗口的菜单项。"""
        self.window.set_focus()
        self.top_menu_item(top_menu_title).click_input()
        menu_item = self._locator("popup_menu_item", title=item_title)
        try:
            menu_item.wait(
                "exists visible enabled ready",
                timeout=min(self.timeout, 10),
            )
        except Exception as error:
            names = []
            try:
                names = [
                    item.window_text().strip()
                    for item in self.window.descendants(control_type="MenuItem")
                    if item.window_text().strip()
                ]
            except Exception:
                pass
            raise TimeoutError(
                f"未找到菜单项：{item_title!r}，当前 MenuItem：{names}"
            ) from error
        menu_item.wrapper_object().click_input()

    def _open_tool(
        self,
        open_menu_item: Callable[[], None],
        page_type: type[TWindow],
    ) -> TWindow:
        """打开菜单项并等待其对应页面，统一工具页的等待策略。"""
        open_menu_item()
        return page_type.wait_for_open(
            reference_hwnd=self.window.handle,
            timeout=min(self.timeout, 10),
        )

    def open_accuracy_error_analysis(
        self,
    ) -> AccuracyErrorAnalysisPage:
        """从工具箱菜单打开并返回误差分析页面对象。"""
        return self._open_tool(
            lambda: self.menu_select(
                f"{ui_label('accuracy.menu.toolbox')}->"
                f"{ui_label('accuracy.menu.tool')}"
            ),
            AccuracyErrorAnalysisPage,
        )

    def open_python_package_manager(
        self,
    ) -> PythonPackageManagerPage:
        """从工具箱菜单打开并返回 Python 包管理工具页面对象。"""
        return self._open_tool(
            lambda: self.click_popup_menu_item(
                ui_label("accuracy.menu.toolbox"),
                ui_label("accuracy.menu.python_package"),
            ),
            PythonPackageManagerPage,
        )

    def open_deep_learning_model_package_manager(
        self,
    ) -> DeepLearningModelPackageManagerPage:
        """从深度学习菜单打开并返回模型包管理页面对象。"""
        return self._open_tool(
            lambda: self.click_popup_menu_item(
                ui_label("deep_learning.menu"),
                ui_label("deep_learning.tool"),
            ),
            DeepLearningModelPackageManagerPage,
        )

    def open_global_variables(self) -> GlobalVariablesPage:
        """从设置菜单打开并返回全局变量管理器。"""
        return self._open_tool(
            lambda: self.click_popup_menu_item(
                ui_label("accuracy.menu.toolbox"),
                ui_label("global_variables.menu"),
            ),
            GlobalVariablesPage,
        )

    def open_light_source_manager(self) -> LightSourceManagerPage:
        """从相机助手菜单打开并返回光源管理窗口。"""
        return self._open_tool(
            lambda: self.click_popup_menu_item(
                ui_label("light_source.menu.camera"),
                ui_label("light_source.menu.tool"),
            ),
            LightSourceManagerPage,
        )

    def open_camera_output_signal_config(self) -> CameraOutputSignalConfigPage:
        """从相机助手菜单打开并返回 2D 相机输出信号配置窗口。"""
        return self._open_tool(
            lambda: self.click_popup_menu_item(
                ui_label("light_source.menu.camera"),
                ui_label("camera.menu.output"),
            ),
            CameraOutputSignalConfigPage,
        )
    def open_camera_manager(self) -> CameraManagerPage:
        """从相机助手菜单打开并返回 2D 相机管理页面对象。"""
        return self._open_tool(
            lambda: self.click_popup_menu_item(
                ui_label("light_source.menu.camera"),
                ui_label("camera.menu.manager"),
            ),
            CameraManagerPage,
        )