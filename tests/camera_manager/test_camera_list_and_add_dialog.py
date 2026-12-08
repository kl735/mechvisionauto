# coding: utf-8
"""2D 相机管理：已添加相机列表、相机添加界面的自动化用例。

用例来源：自动化用例-01/2D相机管理功能测试用例.xlsx（执行方式=自动化）

前置条件没有要求打开已有方案，统一在空白方案中执行；
需要相机的用例由脚本自己添加 SN 为 CAMERA_SN 的相机。
"""

from __future__ import annotations

import pytest

from pages.camera_manager_page import CameraManagerPage

from .conftest import CAMERA_SN, BlankCameraSolution, ensure_camera_connected

CONNECTED_LOG_SUFFIX = "连接成功。"
DISCONNECTED_LOG_SUFFIX = "断开成功。"


def current_camera_name(page: CameraManagerPage) -> str:
    """返回方案里那台相机的名称（方案里只添加了一台相机）。"""
    names = page.camera_names()
    assert len(names) == 1, f"方案里应只有 1 台相机，实际：{names!r}"
    return names[0]


# ---- 入口测试 ----


def test_VIS_016762(blank_camera_solution: BlankCameraSolution) -> None:
    """已添加相机时，从“相机助手(C) → 2D相机管理”打开界面。"""
    solution = blank_camera_solution
    solution.add_camera()
    solution.camera_page.close()
    page = solution.main_page.title_bar.open_camera_manager()
    try:
        assert page.is_visible()
        assert page.camera_names(), "已添加相机时列表不应为空"
    finally:
        page.close()


# ---- 相机添加界面 ----


def test_VIS_016782(blank_camera_solution: BlankCameraSolution) -> None:
    """选中某个型号的相机，正确显示该相机的 SN 和 IP。"""
    page = blank_camera_solution.camera_page
    dialog = page.open_add_camera()
    try:
        dialog.wait_camera(CAMERA_SN)
        dialog.select_camera(CAMERA_SN)
        ip = dialog.camera_ip(CAMERA_SN)
        assert ip, "选中相机后未显示 IP 地址"
        assert dialog.window.child_window(
            title=CAMERA_SN, control_type="TreeItem"
        ).exists(timeout=1), "列表中未显示相机 SN"
    finally:
        if dialog.is_visible():
            dialog.click_close_button().confirm_yes()


def test_VIS_016783(blank_camera_solution: BlankCameraSolution) -> None:
    """点击相机连接，状态变为已连接且消息框有正确提示。

    前置条件：相机 ip 可达且未被连接。空白方案中没有相机，不会占用相机。
    """
    page = blank_camera_solution.camera_page
    dialog = page.open_add_camera()
    try:
        dialog.wait_camera(CAMERA_SN)
        message = dialog.connect_camera(CAMERA_SN)
        assert "连接" in message and "成功" in message, f"连接消息异常：{message!r}"
    finally:
        if dialog.is_visible():
            dialog.click_close_button().confirm_yes()


def test_VIS_016794(blank_camera_solution: BlankCameraSolution) -> None:
    """点击添加界面的确定按钮，被连接相机显示在相机管理列表中。"""
    page = blank_camera_solution.camera_page
    dialog = page.open_add_camera()
    try:
        dialog.wait_camera(CAMERA_SN)
        dialog.connect_camera(CAMERA_SN)
    except Exception:
        if dialog.is_visible():
            dialog.click_close_button().confirm_yes()
        raise
    # 确定按钮不弹二次确认，直接把相机加入列表并关闭窗口
    dialog.confirm()
    assert not dialog.is_visible()
    assert page.camera_names(), "点“确定”后相机未显示在相机管理列表中"


@pytest.mark.parametrize(
    "trigger",
    ["close", "cancel"],
    ids=["VIS_016795_关闭按钮", "VIS_016797_取消按钮"],
)
def test_add_dialog_quit_confirm_yes(
    camera_solution: BlankCameraSolution,
    trigger: str,
) -> None:
    """已连接相机时关闭/取消添加界面，二次弹窗点“是”：直接关闭，不添加相机。

    使用已有方案：空白方案里新添加的相机不写连接日志，读不到连接状态。
    """
    page = camera_solution.camera_page
    names_before = page.camera_names()
    dialog = page.open_add_camera()
    dialog.wait_camera(CAMERA_SN)
    dialog.connect_camera(CAMERA_SN)
    confirm = dialog.click_close_button() if trigger == "close" else dialog.cancel()
    assert confirm.TITLE in confirm.texts(), f"未弹出二次确认弹窗：{confirm.texts()!r}"
    confirm.confirm_yes()
    assert not dialog.is_visible(), "点“是”后添加界面应关闭"
    assert page.camera_names() == names_before, "点“是”后不应添加相机"


@pytest.mark.parametrize(
    "trigger",
    ["close", "cancel"],
    ids=["VIS_016796_关闭按钮", "VIS_016798_取消按钮"],
)
def test_add_dialog_quit_confirm_no(
    camera_solution: BlankCameraSolution,
    trigger: str,
) -> None:
    """已连接相机时关闭/取消添加界面，二次弹窗点“否”：取消本次关闭，界面保留。

    使用已有方案：空白方案里新添加的相机不写连接日志，读不到连接状态。
    """
    page = camera_solution.camera_page
    dialog = page.open_add_camera()
    try:
        dialog.wait_camera(CAMERA_SN)
        dialog.connect_camera(CAMERA_SN)
        confirm = dialog.click_close_button() if trigger == "close" else dialog.cancel()
        assert confirm.TITLE in confirm.texts(), f"未弹出二次确认弹窗：{confirm.texts()!r}"
        confirm.confirm_no()
        assert dialog.is_visible(), "点“否”后添加界面不应关闭"
    finally:
        if dialog.is_visible():
            dialog.click_close_button().confirm_yes()


# ---- 已添加相机列表：连接 / 断开 ----


def test_VIS_016810(camera_solution: BlankCameraSolution) -> None:
    """相机已连接时点击断开：正常断开，日志显示断连，图像区不显示图像。

    使用已有方案：空白方案里新添加的相机不写连接日志，读不到连接状态。
    """
    page = camera_solution.camera_page
    name = current_camera_name(page)
    ensure_camera_connected(page, name)

    log = page.disconnect_camera(name, CAMERA_SN)
    assert log.endswith(DISCONNECTED_LOG_SUFFIX), f"断开日志异常：{log!r}"
    assert not page.is_connected(CAMERA_SN), "断开后相机不应再处于连接状态"
    assert page.empty_image_text() == "暂无图像", "断开后图像显示区不应显示图像"


def test_VIS_016811(camera_solution: BlankCameraSolution) -> None:
    """相机未连接时点击连接：正常连接，日志中有正确的提示信息。

    使用已有方案：空白方案里新添加的相机不写连接日志，读不到连接状态。
    """
    page = camera_solution.camera_page
    name = current_camera_name(page)
    if page.is_connected(CAMERA_SN):
        page.disconnect_camera(name, CAMERA_SN)

    log = page.connect_camera(name, CAMERA_SN)
    assert log.endswith(CONNECTED_LOG_SUFFIX), f"连接日志异常：{log!r}"
    assert page.is_connected(CAMERA_SN), "连接后相机应处于连接状态"
