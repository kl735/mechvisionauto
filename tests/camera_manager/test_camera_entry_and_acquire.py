# coding: utf-8
"""2D 相机管理：入口置灰、相机取流的自动化用例。

用例来源：自动化用例-01/2D相机管理功能测试用例.xlsx（执行方式=自动化）
"""

from __future__ import annotations

import time

import pytest

from pages.camera_manager_page import CameraManagerPage

from pages.main_window_page import MainWindowPage

from .conftest import BlankCameraSolution, ensure_camera_connected


def wait_camera_manager_disabled(
    main_page: MainWindowPage, project: str = "工程", timeout: float = 10
) -> None:
    """等待“2D相机管理”菜单项置灰（工程进入运行后菜单状态略有延迟）。"""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not main_page.title_bar.is_popup_menu_item_enabled(
            "相机助手(C)", "2D相机管理"
        ):
            return
        time.sleep(0.5)
    raise AssertionError(f"{project} 连续运行中“2D相机管理”应在 {timeout:g} 秒内置灰")


def first_camera_name(page: CameraManagerPage) -> str:
    """返回方案里那台相机的名称（方案里只添加了一台相机）。"""
    names = page.camera_names()
    assert len(names) == 1, f"方案里应只有 1 台相机，实际：{names!r}"
    return names[0]


# ---- 入口测试：工程运行时按钮置灰 ----


def test_VIS_016764(camera_solution_main_page: MainWindowPage) -> None:
    """单个工程连续运行中，“2D相机管理”按钮置灰不可按。

    前置条件“工程连续运行中”需要带工程的方案，使用已有方案（含 工程1、工程2）。
    单次“运行”不会让菜单置灰，必须用“连续运行”。
    """
    main_page = camera_solution_main_page
    main_page.project_list.select("工程1")
    main_page.run_project(continuous=True)
    try:
        assert main_page.is_project_running()
        wait_camera_manager_disabled(main_page)
    finally:
        main_page.stop_project()
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        if main_page.title_bar.is_popup_menu_item_enabled("相机助手(C)", "2D相机管理"):
            break
        time.sleep(0.5)
    else:
        raise AssertionError("工程停止后“2D相机管理”应在 10 秒内恢复可用")


@pytest.mark.parametrize("project", ["工程1", "工程2"])
def test_VIS_016765(camera_solution_main_page: MainWindowPage, project: str) -> None:
    """多个工程，任意一个连续运行中，“2D相机管理”按钮都置灰不可按。"""
    main_page = camera_solution_main_page
    main_page.project_list.select(project)
    main_page.run_project(continuous=True)
    try:
        wait_camera_manager_disabled(main_page, project)
    finally:
        main_page.stop_project()


# ---- 相机取流 ----


def test_VIS_016799(camera_solution: BlankCameraSolution) -> None:
    """连接相机后点击连续采集：相机列表置灰不可操作并显示提示。

    使用已有方案：空白方案里新添加的相机不写连接日志，读不到连接状态。
    """
    page = camera_solution.camera_page
    ensure_camera_connected(page, first_camera_name(page))

    assert page.is_camera_list_enabled(), "采集前相机列表应可操作"
    page.start_acquisition()
    assert page.is_acquiring(), "点击后按钮应变为“停止采集”"
    assert page.acquiring_tip() == f"{page.ACQUIRING_TIP}。", (
        f"采集时列表提示异常：{page.acquiring_tip()!r}"
    )
    assert not page.is_camera_list_enabled(), "采集时相机列表应置灰不可操作"


def test_VIS_016801(camera_solution: BlankCameraSolution) -> None:
    """相机已采集时点击停止采集：列表恢复高亮可操作，日志记录停止。

    使用已有方案：空白方案里新添加的相机不写连接日志，读不到连接状态。
    """
    page = camera_solution.camera_page
    ensure_camera_connected(page, first_camera_name(page))
    page.start_acquisition()
    assert not page.is_camera_list_enabled()

    log = page.stop_acquisition()
    assert "停止采集图像" in log, f"停止采集日志异常：{log!r}"
    assert not page.is_acquiring(), "停止后按钮应恢复为“连续采集”"
    assert page.is_camera_list_enabled(), "停止采集后相机列表应恢复可操作"


def test_VIS_016800(camera_solution: BlankCameraSolution) -> None:
    """相机连续采集时关闭相机管理，绑定相机的工程仍能正常运行。

    该用例需要工程里有绑定相机的 step，空白方案没有 step，因此使用已有方案。
    工程1 的 step 绑定了真实相机，单次“运行”不会进入运行状态，所以用“连续运行”。
    图像区是自绘控件，无法校验画面内容，因此这里只验证：关闭相机管理后
    工程能进入运行状态、运行期间没有新增窗口（错误弹窗），并能正常停止。
    """
    page = camera_solution.camera_page
    main_page = camera_solution.main_page
    main_handle = main_page.handle
    name = first_camera_name(page)
    ensure_camera_connected(page, name)

    page.start_acquisition()
    assert page.is_acquiring()

    # 连续采集中关闭：会先自动停止采集，再关掉窗口
    page.close()
    assert not page.is_visible()

    main_page.focus()
    main_page.project_list.select("工程1")
    main_page.run_project(continuous=True)
    assert main_page.is_project_running(), "关闭相机管理后工程应能进入运行状态"
    try:
        time.sleep(2)
        windows = _top_level_windows(main_handle)
        assert not _error_windows(windows), f"运行期间出现错误窗口：{windows}"
    finally:
        main_page.stop_project()
    assert not main_page.is_project_running()


def _top_level_windows(main_handle: int) -> list[tuple[str, str, list[str]]]:
    """返回主窗口所属进程里除主窗口外的可见窗口 (类名, 标题, 窗口内文字)。"""
    from pywinauto import Application

    from utils.window_helper import process_id_from_window, visible_process_windows

    process_id = process_id_from_window(main_handle)
    app = Application(backend="uia").connect(process=process_id)
    windows = []
    for hwnd in visible_process_windows(process_id):
        if hwnd == main_handle:
            continue
        try:
            window = app.window(handle=hwnd)
            info = window.element_info
            texts = [
                control.window_text().strip()
                for control in window.descendants(control_type="Text")
                if control.window_text().strip()
            ]
            windows.append((info.class_name or "", info.name or "", texts))
        except Exception:
            continue
    return windows


def _error_windows(
    windows: list[tuple[str, str, list[str]]],
) -> list[tuple[str, str, list[str]]]:
    """挑出内容含错误关键字的窗口。"""
    keywords = ("错误", "失败", "异常", "error", "Error", "failed")
    return [
        w for w in windows if any(k in text for text in w[2] for k in keywords)
    ]
