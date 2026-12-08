# coding: utf-8
"""欢迎页测试专用夹具。"""

import pytest

from pages.main_window_page import MainWindowPage
from pages.welcome_page import SolutionLibraryPanel, WelcomePage
from test_support.application import open_main_page, start_mech_vision


@pytest.fixture
def mech_app():
    """为每条欢迎页用例独立启动并清理 Mech-Vision。"""
    app = start_mech_vision()
    try:
        yield app
    finally:
        app.close()


@pytest.fixture
def main_page(mech_app) -> MainWindowPage:
    """提供本次用例的主窗口；程序已在主窗口时直接连接。"""
    return open_main_page(
        mech_app,
        reuse_existing_main_window=True,
    )

@pytest.fixture
def library(welcome_page: WelcomePage) -> SolutionLibraryPanel:
    panel = welcome_page.create_from_library()
    try:
        yield panel
    finally:
        if panel.is_open():
            panel.back_to_welcome()