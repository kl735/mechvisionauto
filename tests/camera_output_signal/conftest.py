# coding: utf-8
"""2D 相机输出信号配置测试夹具。"""

import pytest
from pywinauto.timings import TimeoutError as TimingsTimeoutError
from pywinauto.timings import wait_until_passes
from typing import NamedTuple

from pages.camera.add_camera_page import AddCameraPage
from pages.camera.output_signal_config_page import (
    CameraOutputSignalConfigPage,
)
from pages.main_window_page import MainWindowPage
from core.ui_text import ui_label
from test_support.application import open_main_page, start_mech_vision
from utils.window_helper import wait_window_closed


class AddedCamera(NamedTuple):
    """已添加并连接的相机及其添加前记录的信息。"""

    main_page: MainWindowPage
    serial_number: str
    ip_address: str
    camera_name: str


def _connect_first_available_camera(
    add_camera_page: AddCameraPage,
) -> tuple[str, str]:
    """搜索并连接一台相机，返回添加前记录的序列号和 IP。"""
    add_camera_page.refresh_button().click_input()
    try:
        cameras = wait_until_passes(20, 0.2, add_camera_page.discovered_cameras)
    except TimingsTimeoutError as exc:
        raise AssertionError("20 秒内未搜索到可连接相机") from exc

    attempted_ips: list[str] = []
    latest_message = add_camera_page.message_text()
    for serial_number, ip_address in cameras:
        attempted_ips.append(ip_address)
        previous_message = latest_message
        add_camera_page.camera_connect_cell(serial_number).click_input()

        def connection_message() -> str:
            message = add_camera_page.message_text()
            if message == previous_message:
                raise RuntimeError("尚未收到连接结果提示")
            return message

        try:
            latest_message = wait_until_passes(
                20,
                0.2,
                connection_message,
            )
        except TimingsTimeoutError:
            continue

        if (
            latest_message.startswith(ui_label("camera.connect_prefix"))
            and latest_message.endswith(ui_label("camera.connect_suffix"))
        ):
            return serial_number, ip_address

    raise AssertionError(
        "遍历相机连接均未成功："
        f"已尝试 IP={attempted_ips!r}，最后提示={latest_message!r}"
    )


def _add_connected_camera(
    main_page: MainWindowPage,
    camera_output_signal_page: CameraOutputSignalConfigPage,
) -> tuple[str, str, str]:
    """添加并连接一台相机后，返回序列号、IP 和列表中的相机名称。"""
    manager_page = camera_output_signal_page.open_camera_manager()
    add_camera_page = manager_page.open_add_camera()
    serial_number, ip_address = _connect_first_available_camera(add_camera_page)
    add_camera_page.confirm_button().click_input()
    wait_window_closed(add_camera_page.handle, timeout=add_camera_page.timeout)
    assert manager_page.is_open(), "点击确定后应返回 2D 相机管理窗口"
    names = manager_page.camera_names()
    assert names, "点击确定后相机未出现在相机管理列表中"
    camera_name = names[0]
    manager_page.close_by_button()
    camera_output_signal_page.close_by_button()
    assert main_page.exists(), "关闭相机管理和配置窗口后应返回主界面"
    return serial_number, ip_address, camera_name


@pytest.fixture
def mech_app():
    """为每条用例独立启动并清理 Mech-Vision。"""
    app = start_mech_vision()
    try:
        yield app
    finally:
        app.close()


# 未添加相机
@pytest.fixture
def main_page(mech_app) -> MainWindowPage:
    """新建空白方案并返回主窗口。"""
    return open_main_page(mech_app)

@pytest.fixture
def camera_output_signal_page(
    main_page: MainWindowPage,
) -> CameraOutputSignalConfigPage:
    """打开 2D 相机输出信号配置窗口，用例结束后关闭。"""
    page = main_page.title_bar.open_camera_output_signal_config()
    try:
        yield page
    finally:
        try:
            page.close()
        except TimeoutError:
            # 前置失败时可能仍有模态子窗口；外层 mech_app 夹具会结束进程。
            pass


@pytest.fixture
def main_page_with_added_camera(
    main_page: MainWindowPage,
    camera_output_signal_page: CameraOutputSignalConfigPage,
) -> MainWindowPage:
    """添加并连接一台相机后，返回主界面。"""
    _add_connected_camera(main_page, camera_output_signal_page)
    yield main_page


@pytest.fixture
def added_camera(
    main_page: MainWindowPage,
    camera_output_signal_page: CameraOutputSignalConfigPage,
) -> AddedCamera:
    """添加相机并保存添加前记录的序列号、IP。"""
    serial_number, ip_address, camera_name = _add_connected_camera(
        main_page,
        camera_output_signal_page,
    )
    yield AddedCamera(main_page, serial_number, ip_address, camera_name)
