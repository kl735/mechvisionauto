# coding: utf-8
"""2D 相机管理功能用例（VIS_016761 ~ VIS_016778）中执行方式为自动化的部分。

用例来源：自动化用例-01/2D相机管理功能测试用例.xlsx

入口测试和界面测试的前置条件没有要求打开已有方案，统一在空白方案中执行。
"""

import pytest
import win32gui  # pyright: ignore[reportMissingModuleSource]

from pages.camera.manager_page import CameraManagerPage
from pages.light_source_manager_page import LightSourceManagerPage
from pages.main_window_page import MainWindowPage
from utils.window_helper import wait_window_hidden

from core.ui_text import ui_label
from .support import (
    create_blank_solution,
    discard_current_solution,
    ensure_no_camera,
)


def assert_camera_manager_open(page: CameraManagerPage) -> None:
    """校验 2D 相机管理窗口已正常弹出。"""
    assert page.is_visible()
    info = page.element_info
    assert info.name == CameraManagerPage.TITLE
    assert info.class_name == CameraManagerPage.CLASS_NAME
    assert page.title_label().window_text() == CameraManagerPage.TITLE


@pytest.mark.ui_smoke
def test_VIS_016761(camera_page: CameraManagerPage) -> None:
    """未添加相机时，从“相机助手(C) → 2D相机管理”打开界面。"""
    assert_camera_manager_open(camera_page)
    assert camera_page.empty_camera_list_text() == camera_page.EMPTY_CAMERA_LIST_TEXT


@pytest.mark.ui_smoke
def test_VIS_016763(
    camera_page: CameraManagerPage,
    main_page: MainWindowPage,
) -> None:
    """方案未保存过（临时方案）时，打开 2D 相机管理界面。

    新建的空白方案未保存到磁盘，即为临时方案。
    """
    assert main_page.project_list.solution_name() == ui_label("main.new_solution")
    assert_camera_manager_open(camera_page)


@pytest.mark.ui_smoke
def test_VIS_016777(camera_page: CameraManagerPage) -> None:
    """点击右上角关闭按钮，界面正常关闭。"""
    handle = camera_page.handle
    assert camera_page.close_button().is_visible()
    camera_page.close_button().click_input()
    wait_window_hidden(handle, 10)
    assert not camera_page.is_visible()


@pytest.mark.ui_regression
def test_VIS_016778(
    camera_page: CameraManagerPage,
    main_page: MainWindowPage,
) -> None:
    """2D 相机管理为模态界面，打开时无法操作其他界面。"""
    main_handle = main_page.handle
    assert not win32gui.IsWindowEnabled(main_handle), (
        "相机管理打开期间主窗口应被禁用（模态）"
    )

    try:
        main_page.title_bar.click_popup_menu_item(
            ui_label("light_source.menu.camera"),
            ui_label("light_source.menu.tool"),
        )
    except TimeoutError:
        pass

    try:
        LightSourceManagerPage.wait_for_open(main_handle, timeout=2)
    except TimeoutError:
        opened = False
    else:
        opened = True

    assert not opened, "相机管理打开期间不应出现光源管理窗口"
    assert camera_page.is_visible()
    assert not win32gui.IsWindowEnabled(main_handle)

@pytest.mark.ui_regression
def test_camera_manager_ui_displays_correctly(
    main_page: MainWindowPage,
) -> None:
    """打开 2D 相机管理窗口，验证各区域控件显示正常。"""
    # 没有打开方案时“相机助手 → 2D相机管理”是禁用的，因此这里先保证有一个空白方案。
    discard_current_solution(main_page)
    create_blank_solution(main_page)
    main_page.focus()

    try:
        opened_page = CameraManagerPage.wait_for_open(
            main_page.handle,
            timeout=0.5,
        )
        opened_page.close()
    except TimeoutError:
        pass

    camera_page = main_page.title_bar.open_camera_manager()
    try:
        # Mech-Vision 异常退出后可能恢复带相机的临时方案，用例要求无相机
        ensure_no_camera(camera_page)
        info = camera_page.element_info
        assert info.name == CameraManagerPage.TITLE
        assert info.class_name == CameraManagerPage.CLASS_NAME
        assert info.automation_id == CameraManagerPage.AUTOMATION_ID

        assert camera_page.title_label().window_text() == CameraManagerPage.TITLE, (
            "标题栏文本不正确"
        )
        assert camera_page.close_button().is_visible(), "关闭按钮不可见"

        assert (
            camera_page.camera_list_label().window_text()
            == camera_page.CAMERA_LIST_LABEL_TITLE
        ), (
            "“相机列表”标签不正确"
        )
        assert camera_page.add_camera_button().is_visible(), "“添加”按钮不可见"
        assert camera_page.add_camera_button().is_enabled(), "“添加”按钮不可用"
        assert (
            camera_page.empty_camera_list_text()
            == camera_page.EMPTY_CAMERA_LIST_TEXT
        ), (
            "无相机时列表提示文本不正确"
        )

        assert (
            camera_page.camera_info_label().window_text()
            == camera_page.CAMERA_INFO_LABEL_TITLE
        ), (
            "“相机信息”标签不正确"
        )
        assert (
            camera_page.supported_model_label().window_text()
            == camera_page.SUPPORTED_MODEL_LABEL_TITLE
        ), (
            "“支持的相机型号”标签不正确"
        )
        assert (
            camera_page.serial_number_label().window_text()
            == camera_page.SERIAL_NUMBER_LABEL_TITLE
        ), (
            "“序列号”标签不正确"
        )
        assert camera_page.serial_number_value().window_text() == "-", (
            "未连接相机时序列号应显示“-”"
        )
        assert (
            camera_page.ip_address_label().window_text()
            == camera_page.IP_ADDRESS_LABEL_TITLE
        ), (
            "“IP地址”标签不正确"
        )
        assert camera_page.ip_address_value().window_text() == "-", (
            "未连接相机时 IP 应显示“-”"
        )
        assert (
            camera_page.camera_model_label().window_text()
            == camera_page.TYPE_LABEL_TITLE
        ), (
            "“类型”标签不正确"
        )
        assert camera_page.camera_model_value().window_text() == "-", (
            "未连接相机时类型应显示“-”"
        )
        assert (
            camera_page.firmware_version_label().window_text()
            == camera_page.FIRMWARE_LABEL_TITLE
        ), (
            "“固件版本”标签不正确"
        )
        assert camera_page.firmware_version_value().window_text() == "-", (
            "未连接相机时固件版本应显示“-”"
        )

        assert (
            camera_page.image_preview_label().window_text()
            == camera_page.PREVIEW_LABEL_TITLE
        ), (
            "“实时图像预览”标签不正确"
        )
        assert camera_page.empty_image_text() == camera_page.NO_IMAGE_TEXT, (
            "无图像时预览区提示文本不正确"
        )

        assert (
            camera_page.message_label().window_text()
            == camera_page.MESSAGE_LABEL_TITLE
        ), (
            "“消息框”标签不正确"
        )
        assert camera_page.message_edit().is_visible(), "消息输出框不可见"

        assert (
            camera_page.camera_params_label().window_text()
            == camera_page.CAMERA_PARAMETER_LABEL_TITLE
        ), (
            "“相机参数”标签不正确"
        )
        assert camera_page.parameters_combo_box().is_visible(), "参数模式下拉框不可见"
        assert camera_page.parameters_options() == [
            camera_page.COMMON_PARAMETERS_TEXT,
            camera_page.ALL_PARAMETERS_TEXT,
        ], (
            "参数模式下拉框选项不正确"
        )
        assert camera_page.empty_property_text() == camera_page.NO_CAMERA_TEXT, (
            "未连接相机时参数区提示文本不正确"
        )
        assert camera_page.acquisition_button().is_visible(), "“连续采集”按钮不可见"
    finally:
        if camera_page.is_visible():
            camera_page.close()