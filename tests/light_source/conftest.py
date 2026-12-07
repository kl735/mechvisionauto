# coding: utf-8
"""光源管理测试夹具。"""

import pytest

from pages.light_source_manager_page import LightSourceManagerPage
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

