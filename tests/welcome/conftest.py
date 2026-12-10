# coding: utf-8
"""欢迎页测试专用夹具。"""

import pytest

from pages.main_window_page import MainWindowPage
from pages.welcome.welcome_page import SolutionLibraryPanel, WelcomePage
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
def welcome_page(mech_app) -> WelcomePage:
    """提供已进入欢迎页的 Mech-Vision 欢迎页 Page。"""
    if mech_app.app is None:
        raise RuntimeError("Mech-Vision 尚未启动")
    return WelcomePage.attach(mech_app.app, timeout=30)


@pytest.fixture
def library(welcome_page: WelcomePage) -> SolutionLibraryPanel:
    panel = welcome_page.create_from_library()
    try:
        yield panel
    finally:
        if panel.is_open():
            panel.back_to_welcome()


@pytest.fixture(autouse=True)
def skip_without_required_recent_solution(request):
    """requires_recent_solution 标记的用例，最近使用一个方案都没有时跳过。"""
    marker = request.node.get_closest_marker("requires_recent_solution")
    if marker is None:
        return
    welcome_page = request.getfixturevalue("welcome_page")
    if not welcome_page.exists(timeout=10):
        pytest.skip("欢迎页面未显示")
    if not welcome_page.recent.is_solutions_selected():
        pytest.skip("方案列表未选中")
    recent_names = [name for name in welcome_page.recent.name_texts() if name]
    if not recent_names:
        pytest.skip("最近使用中一个方案都没有")