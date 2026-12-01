# coding: utf-8
"""全局变量管理器测试夹具。"""

import pytest

from pages.global_variables_page import GlobalVariablesPage
from pages.main_window_page import MainWindowPage
from pages.welcome_page import WelcomePage
from utils.mech_vision_app import MechVisionApp, wait_for_main_window


@pytest.fixture
def mech_app():
    """为每条用例独立启动并清理 Mech-Vision。"""
    app = MechVisionApp()
    try:
        yield app.start()
    finally:
        app.close()


@pytest.fixture
def main_page(mech_app) -> MainWindowPage:
    """新建空白方案并返回主窗口。"""
    if mech_app.app is None:
        raise RuntimeError("Mech-Vision 尚未启动")

    welcome = WelcomePage.attach(mech_app.app, timeout=30)
    welcome.create_empty_solution()
    main_handle = wait_for_main_window(timeout=60)
    return MainWindowPage.attach(main_handle, timeout=60)


@pytest.fixture
def global_variables_page(
    main_page: MainWindowPage,
) -> GlobalVariablesPage:
    """打开全局变量管理器，用例结束后关闭。"""
    page = main_page.title_bar.open_global_variables()
    try:
        yield page
    finally:
        page.close()
