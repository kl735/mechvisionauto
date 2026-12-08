# coding: utf-8
"""Mech-Vision UI 测试的 pytest 公共夹具。"""

import pytest
from pages.main_window_page import MainWindowPage
from pages.welcome_page import WelcomePage
from pywinauto import Application
from utils.mech_vision_app import MechVisionApp, living_mech_vision_pids, wait_for_main_window


# 本轮是否已经启动/连接过 Mech-Vision；只有启动过之后，进程消失才算崩溃
_mech_vision_started = False


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_makereport(item, call):
    """每条用例的每个阶段（setup / call / teardown）结束后检查 Mech-Vision 是否崩溃。

    软件在用例中途崩溃时，剩余用例都会因“找不到主窗口”逐个等待超时，
    白白耗费十几分钟。这里在发现进程已消失时立即终止整轮运行。
    """
    if _mech_vision_started and not living_mech_vision_pids():
        item.session.shouldstop = (
            f"\nMech-Vision 进程在用例 {item.name!r} 的 {call.when} 阶段已退出："
            "软件可能已崩溃（dump 见安装目录下 dump 文件夹），本轮剩余用例不再运行。"
        )
    return None


@pytest.fixture(scope="session")
def mech_app():
    """测试会话开始时启动或连接，结束时关闭测试启动的程序。"""
    global _mech_vision_started
    app = MechVisionApp().start()
    _mech_vision_started = True
    try:
        yield app
    finally:
        app.close()

@pytest.fixture
def welcome_page(mech_app) -> WelcomePage:
    """提供已进入欢迎页的 Mech-Vision 欢迎页 Page。"""
    if mech_app.app is None:
        raise RuntimeError("Mech-Vision 尚未启动")
    page = WelcomePage.attach(mech_app.app, timeout=30)
    return page


@pytest.fixture(scope="session")
def main_page(mech_app) -> MainWindowPage:
    """提供已进入空白方案的 Mech-Vision 主窗口 Page。"""
    if mech_app.app is None:
        raise RuntimeError("Mech-Vision 尚未启动")

    # 冷启动时 Mech-Vision 可能 3 秒内还没出现任何窗口，等待过短会误判成
    # “欢迎页已出现”而去点新建方案，结果欢迎页还没出来而超时
    try:
        main_handle = wait_for_main_window(timeout=20)
    except TimeoutError:
        welcome = WelcomePage.attach(mech_app.app)
        welcome.create_empty_solution()
        try:
            main_handle = wait_for_main_window(timeout=5)
        except TimeoutError:
            try:
                welcome = WelcomePage.attach(mech_app.app, timeout=3)
                welcome.create_empty_solution_button().invoke()
            except Exception:
                pass
            main_handle = wait_for_main_window(timeout=60)

    mech_app.app = Application(backend="win32").connect(handle=main_handle)
    main_page = MainWindowPage.attach(main_handle, timeout=60)
    # 主窗口偶尔被放到副显示器时，鼠标点击不会生效，统一移回主显示器
    main_page.move_to_primary_display()
    return main_page

