# coding: utf-8
"""精度误差分析测试专用夹具。"""

import pytest

from pages.accuracy_error_analysis_page import AccuracyErrorAnalysisPage
from pages.main_window_page import MainWindowPage
from pages.welcome_page import WelcomePage
from utils.mech_vision_app import MechVisionApp, wait_for_main_window


@pytest.fixture
def mech_app():
    """为每条精度误差分析用例独立启动并清理 Mech-Vision。"""
    app = MechVisionApp()
    try:
        yield app.start()
    finally:
        app.close()


@pytest.fixture
def main_page(mech_app) -> MainWindowPage:
    """提供本次用例的主窗口；必要时先新建空白方案。"""
    if mech_app.app is None:
        raise RuntimeError("Mech-Vision 尚未启动")

    try:
        main_handle = wait_for_main_window(timeout=3)
    except TimeoutError:
        welcome = WelcomePage.attach(mech_app.app)
        welcome.create_empty_solution()
        main_handle = wait_for_main_window(timeout=60)

    return MainWindowPage.attach(main_handle, timeout=60)


@pytest.fixture
def analysis_page(main_page: MainWindowPage) -> AccuracyErrorAnalysisPage:
    """打开误差分析窗口，用例结束后关闭。"""
    try:
        opened = AccuracyErrorAnalysisPage.wait_for_open(
            main_page.handle,
            timeout=0.5,
        )
        opened.close()
    except TimeoutError:
        pass

    page = main_page.title_bar.open_accuracy_error_analysis()
    try:
        yield page
    finally:
        if page.is_visible():
            page.close()
