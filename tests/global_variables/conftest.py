# coding: utf-8
"""全局变量管理器测试夹具。"""

import pytest

from pages.global_variables_page import GlobalVariablesPage
from pages.main_window_page import MainWindowPage
from test_support.application import open_main_page, start_mech_vision


@pytest.fixture
def mech_app():
    """为每条用例独立启动并清理 Mech-Vision。"""
    app = start_mech_vision()
    try:
        yield app
    finally:
        app.close()


@pytest.fixture
def main_page(mech_app) -> MainWindowPage:
    """新建空白方案并返回主窗口。"""
    return open_main_page(mech_app)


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
