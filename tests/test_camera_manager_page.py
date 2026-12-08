# coding: utf-8
"""验证“2D相机管理”窗口打开及界面显示正常（不连接真实相机）。"""

from pathlib import Path

import sys

# 复用 tests/camera_manager/conftest.py 里的方案准备步骤（它不是夹具，无法自动注入）
sys.path.insert(0, str(Path(__file__).resolve().parent))

from camera_manager.conftest import (  # noqa: E402
    create_blank_solution,
    discard_current_solution,
    ensure_no_camera,
)
from pages.camera_manager_page import CameraManagerPage
from pages.main_window_page import MainWindowPage


def test_camera_manager_ui_displays_correctly(
    main_page: MainWindowPage,
) -> None:
    """打开 2D 相机管理窗口，验证各区域控件显示正常。"""
    # 没有打开方案时“相机助手 → 2D相机管理”是禁用的；main_page 是会话级夹具，
    # 之前的用例可能已把方案关掉，因此这里先保证有一个空白方案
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
        assert (
            info.automation_id
            == CameraManagerPage.AUTOMATION_ID
        )

        # 标题栏
        assert camera_page.title_label().window_text() == (
            CameraManagerPage.TITLE
        ), "标题栏文本不正确"
        assert camera_page.close_button().is_visible(), "关闭按钮不可见"

        # 左侧相机列表区
        assert camera_page.camera_list_label().window_text() == (
            "相机列表"
        ), "“相机列表”标签不正确"
        assert camera_page.add_camera_button().is_visible(), (
            "“添加”按钮不可见"
        )
        assert camera_page.add_camera_button().is_enabled(), (
            "“添加”按钮不可用"
        )
        assert camera_page.empty_camera_list_text() == "暂无相机，请添加", (
            "无相机时列表提示文本不正确"
        )

        # 右侧相机信息区
        assert camera_page.camera_info_label().window_text() == "相机信息", (
            "“相机信息”标签不正确"
        )
        assert camera_page.supported_model_label().window_text() == (
            "支持的相机型号"
        ), "“支持的相机型号”标签不正确"
        assert camera_page.serial_number_label().window_text() == "序列号", (
            "“序列号”标签不正确"
        )
        assert camera_page.serial_number_value().window_text() == "-", (
            "未连接相机时序列号应显示“-”"
        )
        assert camera_page.ip_address_label().window_text() == "IP地址", (
            "“IP地址”标签不正确"
        )
        assert camera_page.ip_address_value().window_text() == "-", (
            "未连接相机时 IP 应显示“-”"
        )
        assert camera_page.camera_model_label().window_text() == "类型", (
            "“类型”标签不正确"
        )
        assert camera_page.camera_model_value().window_text() == "-", (
            "未连接相机时类型应显示“-”"
        )
        assert camera_page.firmware_version_label().window_text() == (
            "固件版本"
        ), "“固件版本”标签不正确"
        assert camera_page.firmware_version_value().window_text() == "-", (
            "未连接相机时固件版本应显示“-”"
        )

        # 实时图像预览区
        assert camera_page.image_preview_label().window_text() == (
            "实时图像预览"
        ), "“实时图像预览”标签不正确"
        assert camera_page.empty_image_text() == "暂无图像", (
            "无图像时预览区提示文本不正确"
        )

        # 消息框区
        assert camera_page.message_label().window_text() == "消息框", (
            "“消息框”标签不正确"
        )
        assert camera_page.message_edit().is_visible(), "消息输出框不可见"

        # 相机参数区
        assert camera_page.camera_params_label().window_text() == "相机参数", (
            "“相机参数”标签不正确"
        )
        assert camera_page.parameters_combo_box().is_visible(), (
            "参数模式下拉框不可见"
        )
        assert camera_page.parameters_options() == ["常用参数", "全部参数"], (
            "参数模式下拉框选项不正确"
        )
        assert camera_page.empty_property_text() == "暂未连接相机", (
            "未连接相机时参数区提示文本不正确"
        )
        assert camera_page.acquisition_button().is_visible(), (
            "“连续采集”按钮不可见"
        )
    finally:
        if camera_page.is_visible():
            camera_page.close()
