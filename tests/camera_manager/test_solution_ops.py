# coding: utf-8
"""2D 相机管理：方案操作（保存 / 关闭 / 退出 / 自动加载）的自动化用例。

用例来源：自动化用例-01/2D相机管理功能测试用例.xlsx（执行方式=自动化）

除 VIS_016766（本身就是验证临时方案）外，其余用例按约定直接在已有方案
D:\\相机管理自动化 上操作，跑完后请从备份恢复原方案。

“相机已连接”的判定：方案打开或软件重启后相机会自动连接，但消息框不写“已连接”日志，
因此用 工程1（含绑定相机的 step）能否“连续运行”来判断。
"""

from __future__ import annotations

import tempfile
import time
from pathlib import Path

import pytest
from pywinauto import keyboard

from pages.camera_manager_page import CameraManagerPage

from .conftest import (
    CAMERA_SN,
    SOLUTION_DIR,
    BlankCameraSolution,
    camera_connected,
    close_current_solution,
    open_camera_solution,
    restart_mech_vision,
)

RENAME_CASES = ("1相机@!@34", "相机oi*9")


def temp_solution_dirs() -> list[Path]:
    """返回 Mech-Vision 残留的临时方案文件夹。"""
    return sorted(Path(tempfile.gettempdir()).glob("Mech-Vision-*"))


def only_camera(page: CameraManagerPage) -> str:
    names = page.camera_names()
    assert len(names) == 1, f"方案里应只有 1 台相机，实际：{names!r}"
    return names[0]


# ---- 临时方案 ----


def test_VIS_016766(blank_camera_solution: BlankCameraSolution) -> None:
    """临时方案添加相机后关闭并选择“丢弃”：临时方案文件夹全部删除，无残留。"""
    solution = blank_camera_solution
    name = solution.add_camera()
    assert name in solution.camera_page.camera_names()

    temp_dirs = temp_solution_dirs()
    assert temp_dirs, "新建空白方案后应存在临时方案文件夹"

    solution.camera_page.close()
    solution.close_solution()
    assert not temp_solution_dirs(), f"丢弃后仍有临时方案文件夹残留：{temp_solution_dirs()}"


# ---- 删除 / 添加 / 重命名 后保存并关闭 ----
#
# 产品行为（以“重新打开方案后相机列表显示的结果”为准）：
# - 删除相机：属于未保存改动，关闭方案时弹提示框，“保存”才会真正删除，“丢弃”则相机仍在；
# - 添加相机：关闭相机管理时即写入方案，关闭方案不弹提示框，无论是否点
#   “保存方案”重新打开后都生效；
# - 重命名：关闭方案不弹提示框，但不点“保存方案”重新打开后名称恢复为旧值，
#   点“保存方案”后才保留新名称。
# config\camera_config.json 与界面显示可能不一致（重命名后尤为明显），不能作为判据。


def close_solution_and_reopen(
    main_page, save: bool, close_camera_manager: bool = True
) -> list[str]:
    """关闭相机管理 → 关闭方案（save=True 先点“保存方案”，否则提示框选“丢弃”）
    → 重新打开方案，返回相机列表名称。"""
    if close_camera_manager:
        from .conftest import close_opened_camera_manager

        close_opened_camera_manager(main_page)
    main_page.focus()
    if save:
        main_page.title_bar.save_solution()
    close_current_solution(main_page, save_changes=save)
    open_camera_solution(main_page)
    page = main_page.title_bar.open_camera_manager()
    try:
        return page.camera_names()
    finally:
        page.close()


@pytest.mark.parametrize("save", [False, True], ids=["直接关闭-016767", "保存后关闭-016768"])
def test_VIS_016767_016768(
    camera_solution: BlankCameraSolution, save: bool
) -> None:
    """删除相机后直接关闭（016767）/ 保存后关闭（016768）：相机正常被删除。"""
    page = camera_solution.camera_page
    old_name = only_camera(page)
    page.delete_camera(old_name)
    assert page.camera_names() == [], f"删除后相机列表应为空，实际：{page.camera_names()!r}"

    names = close_solution_and_reopen(camera_solution.main_page, save)
    if save:
        assert names == [], f"保存后关闭，重新打开方案相机应已被删除，实际：{names!r}"
    else:
        # 016767 的步骤是“直接关闭方案”，预期仍是“相机正常被删除”；产品现状是删除属于
        # 未保存改动，关闭时选“丢弃”则相机仍在。按确认以产品现状为断言：不保存就不删除。
        assert names == [old_name], (
            f"未保存直接关闭，重新打开方案相机应仍在，实际：{names!r}"
        )


@pytest.mark.parametrize("save", [False, True], ids=["直接关闭-016769", "保存后关闭-016770"])
def test_VIS_016769_016770(
    camera_solution: BlankCameraSolution, save: bool
) -> None:
    """添加相机后不保存关闭（016769）/ 保存后关闭（016770）：相机正常被添加。

    前置条件“未添加相机”：先把已有方案里的相机删掉并保存，再重新添加 SN 为 CAMERA_SN 的相机。
    """
    page = camera_solution.camera_page
    old_name = only_camera(page)
    page.delete_camera(old_name)
    assert close_solution_and_reopen(camera_solution.main_page, save=True) == [], "前置：删除相机并保存后应无相机"

    page = camera_solution.main_page.title_bar.open_camera_manager()
    try:
        dialog = page.open_add_camera()
        dialog.wait_camera(CAMERA_SN)
        dialog.connect_camera(CAMERA_SN)
        dialog.confirm()
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline and not page.camera_names():
            time.sleep(0.2)
        added = page.camera_names()
        assert len(added) == 1, f"添加后应只有 1 台相机，实际：{added!r}"
        new_name = added[0]
    finally:
        page.close()

    main_page = camera_solution.main_page
    names = close_solution_and_reopen(main_page, save, close_camera_manager=False)
    # 添加相机在关闭相机管理时即写入方案，关闭方案不弹提示；无论是否点“保存方案”都生效
    assert names == [new_name], (
        f"关闭方案再重新打开后，添加的相机应仍在，实际：{names!r}"
    )


def test_VIS_016771(camera_solution: BlankCameraSolution) -> None:
    """相机重命名后不保存方案直接关闭方案：相机名称恢复为修改前的。

    产品现状（2.2.2）：重命名后不点“保存方案”，关闭方案时也不弹提示框，
    但重新打开方案后名称恢复为旧值；只有点“保存方案”后才保留新名称。
    """
    page = camera_solution.camera_page
    old_name = only_camera(page)
    new_name = RENAME_CASES[0]
    page.rename_camera(old_name, new_name)
    assert page.camera_names() == [new_name]

    names = close_solution_and_reopen(camera_solution.main_page, save=False)
    assert names == [old_name], (
        f"未保存直接关闭，重新打开方案后相机应恢复原名称 {old_name!r}，实际：{names!r}"
    )


def test_VIS_016772(camera_solution: BlankCameraSolution) -> None:
    """相机重命名后保存方案：相机名称显示修改后的。

    用例名称为“重命名后保存方案”，步骤却写“不点击保存方案关闭方案”，两者矛盾；
    按确认后的做法执行：重命名 → 保存方案 → 关闭软件 → 重新打开验证。

    测试数据“相机oi*9”含 Windows 非法文件名字符“*”：Mech-Vision 2.2.2 会静默拒绝
    该重命名（按回车后保持原名，无任何错误提示）。按确认，这里把现状作为预期，
    断言名称保持不变；静默拒绝、不提示这一点可能是产品缺陷。
    """
    solution = camera_solution
    main_page = solution.main_page
    old_name = only_camera(solution.camera_page)
    new_name = RENAME_CASES[1]
    assert "*" in new_name
    page = solution.camera_page
    rename_camera_and_read(page, old_name, new_name)
    assert page.camera_names() == [old_name], (
        f"含“*”的相机名 {new_name!r} 应被拒绝，名称应保持 {old_name!r}"
    )
    page.close()
    main_page.focus()
    main_page.title_bar.save_solution()

    restart_mech_vision(main_page)
    open_camera_solution(main_page)
    assert main_page.project_list.solution_name() == SOLUTION_DIR.name, (
        "重启软件后应能重新打开方案"
    )
    page = main_page.title_bar.open_camera_manager()
    try:
        assert page.camera_names() == [old_name], "重启后相机应保持原名称"
    finally:
        page.close()


def rename_camera_and_read(page: CameraManagerPage, old_name: str, new_name: str) -> None:
    """执行“更多 → 重命名”输入新名称并回车（不做成功断言），由调用方读取结果。"""
    menu = page.open_more_menu(old_name)
    menu.click_item("重命名")
    keyboard.send_keys("^a{BACKSPACE}")
    keyboard.send_keys(new_name, with_spaces=True)
    keyboard.send_keys("{ENTER}")
    time.sleep(1.5)


# ---- 关闭 / 打开方案、关闭软件、自动加载 ----


def test_VIS_016773(camera_solution: BlankCameraSolution) -> None:
    """保存方案后关闭方案：方案正常关闭，相机被释放。

    方案关闭后没有界面可观察相机状态，因此以“重新打开方案后相机能自动连接”
    作为相机已被释放的依据（相机未释放时重新连接会失败）。
    """
    main_page = camera_solution.main_page
    camera_solution.camera_page.close()
    main_page.focus()
    assert camera_connected(main_page), "关闭方案前相机应是已连接状态"
    main_page.title_bar.save_solution()

    close_current_solution(main_page, save_changes=True)
    assert not main_page.project_list.tree_items(named_only=True), (
        "关闭方案后工程列表应为空"
    )

    open_camera_solution(main_page)
    assert camera_connected(main_page), "重新打开方案后相机应能重新连接"


def test_VIS_016774(camera_solution: BlankCameraSolution) -> None:
    """保存方案后关闭方案再重新打开：方案正常打开，相机自动连接。"""
    main_page = camera_solution.main_page
    camera_solution.camera_page.close()
    main_page.focus()
    main_page.title_bar.save_solution()

    close_current_solution(main_page, save_changes=True)
    assert not main_page.project_list.tree_items(named_only=True), "关闭方案后工程列表应为空"

    open_camera_solution(main_page)
    assert main_page.project_list.solution_name() == SOLUTION_DIR.name
    assert camera_connected(main_page), "重新打开方案后相机应自动连接"


def test_VIS_016775(camera_solution: BlankCameraSolution) -> None:
    """保存方案后直接关闭软件：方案正常关闭，相机被释放。

    相机被释放的依据：重启软件、重新打开方案后相机能重新连接。
    """
    main_page = camera_solution.main_page
    camera_solution.camera_page.close()
    main_page.focus()
    main_page.title_bar.save_solution()

    restart_mech_vision(main_page)
    open_camera_solution(main_page)
    assert camera_connected(main_page), "关闭软件后重新打开方案，相机应能重新连接"


def test_VIS_016776(camera_solution: BlankCameraSolution) -> None:
    """方案设置为自动加载后重启软件：自动加载方案，所有相机自动连接。"""
    main_page = camera_solution.main_page
    camera_solution.camera_page.close()
    main_page.focus()
    main_page.title_bar.save_solution()
    main_page.project_list.set_autoload(True)
    try:
        restart_mech_vision(main_page)
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            try:
                name = main_page.project_list.solution_name()
                break
            except RuntimeError:
                time.sleep(0.5)
        else:
            raise AssertionError("重启软件后未自动加载方案")
        assert name == SOLUTION_DIR.name, "重启后自动加载的应是当前方案"
        assert camera_connected(main_page), "自动加载方案后相机应自动连接"
    finally:
        main_page.project_list.set_autoload(False)
