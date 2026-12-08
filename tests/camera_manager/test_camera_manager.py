# coding: utf-8
"""2D 相机管理功能用例（VIS_016761 ~ VIS_016778）中执行方式为自动化的部分。

用例来源：自动化用例-01/2D相机管理功能测试用例.xlsx

入口测试和界面测试的前置条件没有要求打开已有方案，统一在空白方案中执行。
"""

import time

import win32gui  # pyright: ignore[reportMissingModuleSource]

from pages.camera_manager_page import CameraManagerPage
from pages.main_window_page import MainWindowPage
from utils.window_helper import wait_window_hidden

from .conftest import EMPTY_CAMERA_LIST_TEXT


def assert_camera_manager_open(page: CameraManagerPage) -> None:
    """校验 2D 相机管理窗口已正常弹出。"""
    assert page.is_visible()
    info = page.element_info
    assert info.name == CameraManagerPage.TITLE
    assert info.class_name == CameraManagerPage.CLASS_NAME
    assert page.title_label().window_text() == CameraManagerPage.TITLE


def test_VIS_016761(camera_page: CameraManagerPage) -> None:
    """未添加相机时，从“相机助手(C) → 2D相机管理”打开界面。"""
    assert_camera_manager_open(camera_page)
    assert camera_page.empty_camera_list_text() == EMPTY_CAMERA_LIST_TEXT


def test_VIS_016763(
    camera_page: CameraManagerPage,
    main_page: MainWindowPage,
) -> None:
    """方案未保存过（临时方案）时，打开 2D 相机管理界面。

    新建的空白方案未保存到磁盘，即为临时方案。
    """
    assert main_page.project_list.solution_name() == "新建方案"
    assert_camera_manager_open(camera_page)


def test_VIS_016777(camera_page: CameraManagerPage) -> None:
    """点击右上角关闭按钮，界面正常关闭。"""
    handle = camera_page.handle
    assert camera_page.close_button().is_visible()
    camera_page.close_button().click_input()
    wait_window_hidden(handle, 10)
    assert not camera_page.is_visible()


def test_VIS_016778(
    camera_page: CameraManagerPage,
    main_page: MainWindowPage,
) -> None:
    """2D 相机管理为模态界面，打开时无法操作其他界面。"""
    main_handle = main_page.handle
    assert not win32gui.IsWindowEnabled(main_handle), (
        "相机管理打开期间主窗口应被禁用（模态）"
    )

    main_page.title_bar.top_menu_item("文件(F)").click_input()
    time.sleep(1)
    assert main_page.title_bar.popup_menu_count() == 0, (
        "相机管理打开期间不应能展开主窗口菜单"
    )
    assert camera_page.is_visible()
