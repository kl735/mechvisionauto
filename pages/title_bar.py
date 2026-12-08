# coding: utf-8
"""Mech-Vision 主窗口标题栏 Page Object。"""

import time

from pywinauto import Application, keyboard

from pages.accuracy_error_analysis_page import AccuracyErrorAnalysisPage
from pages.camera_manager_page import CameraManagerPage
from pages.deep_learning_model_package_manager_page import DeepLearningModelPackageManagerPage
from pages.python_package_manager_page import PythonPackageManagerPage


class TitleBar:
    """封装主窗口标题栏。"""

    def __init__(self, window, timeout: float = 60) -> None:
        self.window = window
        self.timeout = timeout

    def root(self):
        """定位 Mech-Vision 原生标题栏。"""
        title_bar = self.window.child_window(
            title="Mech-Vision",
            auto_id="TitleBar",
            control_type="TitleBar",
        )
        title_bar.wait(
            "exists visible",
            timeout=self.timeout,
        )
        return title_bar

    def menu_bar(self):
        """通过 ClassName 和 ControlType 定位 Qt 主菜单栏。 Mech-Vision(蓝色字体)前的控件"""
        menu_bar = self.window.child_window(
            class_name="QMenuBar",
            control_type="MenuBar",
        )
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

    def _click_top_menu_until_popup(
        self,
        top_menu_title: str,
        timeout: float,
    ):
        """点击一级菜单直到下拉菜单真正弹出，返回该菜单项所在的弹出窗口。

        冷启动后或窗口刚失去前台时，点击一级菜单偶发不弹出下拉菜单；
        这里在超时内重新把主窗口置前并重试。
        """
        deadline = time.monotonic() + timeout
        while True:
            # 菜单已打开时再点一级菜单会把它关掉，导致开/关交替而找不到菜单项；
            # 因此每轮先收起可能残留的菜单。Esc 只在确认菜单确实打开时才发送：
            # 若焦点落在进度框上，Esc 可能使正在等待的后台任务提前退出
            self.dismiss_open_popup_menu()
            time.sleep(0.2)
            try:
                self.top_menu_item(top_menu_title).click_input()
            except Exception:
                self.window.set_focus()
                time.sleep(0.5)
                continue
            popups = self._popup_windows()
            if popups:
                return popups
            self.window.set_focus()
            time.sleep(0.3)
            if time.monotonic() >= deadline:
                raise TimeoutError(f"点击 {top_menu_title!r} 后未弹出下拉菜单")

    def click_popup_menu_item(
        self,
        top_menu_title: str,
        item_title: str,
    ) -> None:
        """通过非阻塞点击方式选择会打开阻塞式窗口的菜单项。"""
        from utils.window_helper import visible_process_windows

        deadline = time.monotonic() + min(self.timeout, 10)
        menu_item = None
        while menu_item is None and time.monotonic() < deadline:
            popups = self._click_top_menu_until_popup(top_menu_title, deadline)
            # Qt 下拉菜单是独立的顶层 Popup 窗口，不在主窗口的控件树里
            for popup in popups:
                menu_item = popup.child_window(
                    title=item_title,
                    control_type="MenuItem",
                )
                if menu_item.exists(timeout=0.3) and menu_item.is_visible():
                    break
                menu_item = None
            if menu_item is None:
                time.sleep(0.5)
        if menu_item is None:
            raise TimeoutError(
                f"未找到菜单项：{top_menu_title!r} -> {item_title!r}"
            )
        menu_item.wait("exists visible enabled ready", timeout=5)
        menu_item.click_input()

    def popup_menu_item(
        self,
        top_menu_title: str,
        item_title: str,
        timeout: float | None = None,
    ):
        """展开一级菜单并返回下拉菜单项，但不点击。"""
        deadline = time.monotonic() + (self.timeout if timeout is None else timeout)
        menu_item = None
        while menu_item is None and time.monotonic() < deadline:
            popups = self._click_top_menu_until_popup(top_menu_title, deadline)
            # Qt 下拉菜单是独立的顶层 Popup 窗口，不在主窗口的控件树里
            for popup in popups:
                menu_item = popup.child_window(
                    title=item_title,
                    control_type="MenuItem",
                )
                if menu_item.exists(timeout=0.3) and menu_item.is_visible():
                    break
                menu_item = None
            if menu_item is None:
                time.sleep(0.5)
        if menu_item is None:
            raise TimeoutError(
                f"未找到菜单项：{top_menu_title!r} -> {item_title!r}"
            )
        return menu_item

    def popup_menu_count(self) -> int:
        """返回当前进程可见的下拉菜单窗口数量。"""
        return len(self._popup_windows())

    def is_popup_menu_item_enabled(
        self,
        top_menu_title: str,
        item_title: str,
        attempts: int = 3,
    ) -> bool:
        """展开一级菜单，返回下拉菜单项是否可用，然后收起菜单。

        偶发菜单未真正展开时会读到不可靠的可用状态，因此连续读几次，
        以出现次数最多的结果为准。
        """
        results: list[bool] = []
        for _ in range(attempts):
            try:
                results.append(
                    self.popup_menu_item(top_menu_title, item_title).is_enabled()
                )
            finally:
                self.dismiss_open_popup_menu()
                time.sleep(0.3)
        return sum(results) * 2 > len(results)

    def dismiss_open_popup_menu(self) -> bool:
        """若有打开的下拉菜单则收起并返回 True，否则不发任何按键。

        无条件发送 Esc 时，如果焦点在进度框或模态窗口上，会使后台任务提前退出。
        """
        popups = self._popup_windows()
        if not popups:
            return False
        for popup in popups:
            try:
                popup.set_focus()
            except Exception:
                pass
            try:
                popup.close()
            except Exception:
                pass
        remaining = self._popup_windows()
        if remaining:
            keyboard.send_keys("{ESC}")
            time.sleep(0.2)
        return True

    def _popup_windows(self) -> list:
        """返回当前进程可见的 Qt 弹出菜单窗口。"""
        from utils.window_helper import (
            process_id_from_window,
            visible_process_windows,
        )

        pid = process_id_from_window(self.window.handle)
        app = Application(backend="uia").connect(process=pid)
        popups = []
        for hwnd in visible_process_windows(pid):
            if hwnd == self.window.handle:
                continue
            try:
                info = app.window(handle=hwnd).element_info
                # Qt 下拉菜单的原生类名含 Popup，UIA 类名为 QMenu
                if info.class_name == "QMenu":
                    popups.append(app.window(handle=hwnd))
            except Exception:
                continue
        return popups

    def open_accuracy_error_analysis(
        self,
    ) -> AccuracyErrorAnalysisPage:
        """从工具箱菜单打开并返回误差分析页面对象。"""
        self.menu_select("工具箱(T)->精度误差分析工具")
        return AccuracyErrorAnalysisPage.wait_for_open(
            reference_hwnd=self.window.handle,
            timeout=min(self.timeout, 10),
        )

    def open_python_package_manager(
        self,
    ) -> PythonPackageManagerPage:
        """从工具箱菜单打开并返回 Python 包管理工具页面对象。"""
        self.click_popup_menu_item(
            "工具箱(T)",
            "Python包管理工具",
        )
        return PythonPackageManagerPage.wait_for_open(
            reference_hwnd=self.window.handle,
            timeout=min(self.timeout, 10),
        )

    def open_deep_learning_model_package_manager(
        self,
    ) -> DeepLearningModelPackageManagerPage:
        """从深度学习菜单打开并返回模型包管理页面对象。"""
        self.click_popup_menu_item(
            "深度学习(D)",
            "深度学习模型包管理工具",
        )
        return DeepLearningModelPackageManagerPage.wait_for_open(
            reference_hwnd=self.window.handle,
            timeout=min(self.timeout, 10),
        )

    def save_solution(self) -> None:
        """菜单“文件 → 保存方案”。

        已保存过的方案直接保存、不弹任何窗口；临时方案会弹出“方案另存为…”。
        """
        self.click_popup_menu_item("文件(F)", "保存方案")

    def exit_app(self) -> None:
        """菜单“文件 → 退出”，正常关闭软件（不弹确认框）。"""
        self.click_popup_menu_item("文件(F)", "退出")

    def open_camera_manager(
        self,
    ) -> CameraManagerPage:
        """从相机助手菜单打开并返回 2D 相机管理页面对象。"""
        self.click_popup_menu_item(
            "相机助手(C)",
            "2D相机管理",
        )
        page = CameraManagerPage.wait_for_open(
            reference_hwnd=self.window.handle,
            timeout=min(self.timeout, 10),
        )
        # 打开时相机会自动连接并弹进度框，其间界面虽已可见但底层仍被禁用，
        # 等进度框结束再返回，避免后续操作读到不可靠状态
        page.wait_background_tasks_done()
        return page