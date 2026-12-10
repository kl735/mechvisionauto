# coding: utf-8
"""Mech-Vision 测试场景共用的应用生命周期与主窗口工作流。"""

from __future__ import annotations

from pages.main_window_page import MainWindowPage
from pages.welcome.welcome_page import WelcomePage
from core.mech_vision_app import MechVisionApp, wait_for_main_window


def start_mech_vision() -> MechVisionApp:
    """启动新的 Mech-Vision 实例，供 pytest fixture 统一调用。"""
    return MechVisionApp().start()


def open_main_page(
    mech_app: MechVisionApp,
    *,
    create_empty_solution: bool = True,
    reuse_existing_main_window: bool = False,
    timeout: float = 60,
) -> MainWindowPage:
    """获取主窗口；按场景策略选择复用现有窗口或新建空白方案。"""
    if mech_app.app is None:
        raise RuntimeError("Mech-Vision 尚未启动")

    if reuse_existing_main_window:
        try:
            main_handle = wait_for_main_window(timeout=3)
        except TimeoutError:
            main_handle = None
        else:
            return MainWindowPage.attach(main_handle, timeout=timeout)

    if not create_empty_solution:
        raise RuntimeError("未找到主窗口且当前场景禁止新建空白方案")

    welcome = WelcomePage.attach(mech_app.app, timeout=timeout)
    welcome.create_empty_solution()
    main_handle = wait_for_main_window(timeout=timeout)
    return MainWindowPage.attach(main_handle, timeout=timeout)
