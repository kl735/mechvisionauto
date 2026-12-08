# coding: utf-8
"""2D 相机管理用例的公共夹具。

原则：前置条件要求“打开已有方案”的用例才加载 D:\\相机管理自动化；
其余用例都在新建的空白方案（临时方案）中执行，需要相机的由脚本自己添加。
"""

from __future__ import annotations

import ctypes
import os
import shutil
import time
from dataclasses import dataclass
from pathlib import Path

import pytest

from pages.camera_manager_page import CameraManagerPage
from pages.main_window_page import MainWindowPage
from pages.solution_save_dialog import UnsavedSolutionDialog
from pages.title_bar import TitleBar
from services import VisionSdkClient
from utils.mech_vision_app import MechVisionApp, wait_for_main_window
from utils.window_helper import process_id_from_window

SOLUTION_DIR = Path(os.environ.get("CAMERA_SOLUTION_DIR", r"D:\相机管理自动化"))
# 已有方案的备份：方案操作类用例会直接修改已有方案，每条用例开始前从该备份恢复
SOLUTION_BACKUP_DIR = Path(
    os.environ.get("CAMERA_SOLUTION_BACKUP_DIR", r"D:\相机管理自动化_备份_20261126_112218")
)
PROJECT_NAME = "工程1"
CAMERA_SN = os.environ.get("CAMERA_SN", "EG77404AAK00002")
# 打开相机管理时相机自动连接，连接过程约 8 秒
CONNECT_TIMEOUT = 30
EMPTY_CAMERA_LIST_TEXT = "暂无相机，请添加"


def wait_solution_closed(main_page: MainWindowPage) -> None:
    """等待工程列表中的方案节点消失。"""
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        try:
            main_page.project_list.solution_name()
        except RuntimeError:
            return
        time.sleep(0.3)
    raise TimeoutError("关闭方案后工程列表仍未清空")


def close_opened_camera_manager(main_page: MainWindowPage) -> None:
    """关闭上一次测试可能遗留的 2D 相机管理窗口。"""
    main_page.focus()
    try:
        page = CameraManagerPage.wait_for_open(main_page.handle, timeout=0.5)
        page.close()
    except TimeoutError:
        pass


def dismiss_stale_dialogs(main_page: MainWindowPage) -> None:
    """关掉上一次用例失败后可能遗留的保存提示框，避免挡住后续用例。"""
    for _ in range(3):
        dialog = UnsavedSolutionDialog.wait_for_open(main_page.handle, timeout=0.5)
        if dialog is None:
            return
        if dialog.is_temporary:
            dialog.discard()
        else:
            dialog.save()


def close_current_solution(
    main_page: MainWindowPage,
    save_changes: bool | None = None,
) -> bool:
    """关闭当前方案并等待工程列表清空。

    关闭时若有未保存的改动会弹提示框：
    - save_changes=True  → 点“保存”（仅对已保存过的方案有意义）
    - save_changes=False → 点“丢弃”，不保存改动
    - save_changes=None  → 临时方案丢弃，已保存的方案保存（用于用例收尾）
    返回关闭过程中是否弹出了提示框（即方案是否有未保存的改动）。
    """
    close_opened_camera_manager(main_page)
    main_page.focus()
    main_page.project_list.close_solution()
    dialog = UnsavedSolutionDialog.wait_for_open(main_page.handle, timeout=3)
    if dialog is not None:
        if save_changes is None:
            save_changes = not dialog.is_temporary
        if save_changes:
            dialog.save()
        else:
            dialog.discard()
    wait_solution_closed(main_page)
    return dialog is not None


def discard_current_solution(main_page: MainWindowPage) -> None:
    """关闭当前方案，保证结束后工程列表为空。

    临时方案有改动时选择“丢弃”，不留下临时文件夹；已保存的方案若有改动
    （如相机被删光）会弹保存提示，选择“保存”。
    """
    dismiss_stale_dialogs(main_page)
    try:
        main_page.project_list.solution_name()
    except RuntimeError:
        return
    close_current_solution(main_page)


def restore_camera_solution() -> None:
    """用备份覆盖已有方案，使其回到已知的初始状态（含 1 台已配置的相机）。

    必须在方案关闭后调用（文件未被占用）。
    """
    assert (SOLUTION_BACKUP_DIR / ".msoln").is_file(), f"方案备份不存在：{SOLUTION_BACKUP_DIR}"
    if SOLUTION_DIR.exists():
        shutil.rmtree(SOLUTION_DIR)
    shutil.copytree(SOLUTION_BACKUP_DIR, SOLUTION_DIR)


def is_camera_solution_open(main_page: MainWindowPage) -> bool:
    """当前打开的方案是否就是相机管理用例的方案。"""
    try:
        return main_page.project_list.solution_name() == SOLUTION_DIR.name
    except RuntimeError:
        return False


def open_camera_solution(main_page: MainWindowPage) -> None:
    """打开相机管理用例的已有方案并选中工程1，等待 5 秒让方案加载稳定后再返回。

    Mech-Vision 刚启动时其服务尚未注册，SDK 会报
    “Service "Mech-Vision" not registered.”，因此这里带重试。
    """
    assert (SOLUTION_DIR / ".msoln").is_file(), f"方案不存在：{SOLUTION_DIR}"
    if is_camera_solution_open(main_page):
        return

    last_error: Exception | None = None
    for _ in range(30):
        try:
            with VisionSdkClient() as sdk:
                sdk.open_solution(SOLUTION_DIR)
            last_error = None
            break
        except Exception as exc:  # noqa: BLE001 - SDK 抛出的是通用 VisionError
            last_error = exc
            time.sleep(2)
    if last_error is not None:
        raise RuntimeError(f"打开方案失败：{SOLUTION_DIR}") from last_error

    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        if main_page.project_list.item(PROJECT_NAME).exists(timeout=0.2):
            break
        time.sleep(0.3)
    else:
        raise TimeoutError(f"工程列表中未出现方案：{SOLUTION_DIR.name}")

    main_page.move_to_primary_display()
    main_page.project_list.select(PROJECT_NAME)
    # 方案加载后相机自动连接、菜单状态刷新需要几秒；紧接着连续运行会读到不可靠的菜单状态
    time.sleep(5)


def create_blank_solution(main_page: MainWindowPage) -> None:
    """确保当前是一个新建的空白方案（临时方案）。"""
    try:
        main_page.project_list.solution_name()
        return
    except RuntimeError:
        pass
    main_page.move_to_primary_display()
    # 窗口不在前台时点击偶发不生效，因此超时内每 5 秒重点一次“新建方案”
    deadline = time.monotonic() + 30
    next_click = 0.0
    while time.monotonic() < deadline:
        if time.monotonic() >= next_click:
            main_page.focus()
            main_page.create_empty_solution_in_editor()
            next_click = time.monotonic() + 5
        try:
            main_page.project_list.solution_name()
            return
        except RuntimeError:
            time.sleep(0.3)
    raise TimeoutError("新建空白方案后工程列表中仍未出现方案")


def ensure_no_camera(page: CameraManagerPage) -> None:
    """确保相机列表为空。

    Mech-Vision 异常退出后会恢复上次的临时方案，空白方案里可能已有相机。
    """
    if page.empty_camera_list_text() == EMPTY_CAMERA_LIST_TEXT:
        return
    for name in page.camera_names():
        page.delete_camera(name)
    assert page.empty_camera_list_text() == EMPTY_CAMERA_LIST_TEXT


def ensure_camera_connected(
    page: CameraManagerPage,
    name: str,
    serial_number: str = CAMERA_SN,
) -> None:
    """确保相机存在且已连接；未连接则点击连接按钮并等待日志。"""
    if name not in page.camera_names():
        raise RuntimeError(f"方案中没有相机 {name!r}，当前：{page.camera_names()!r}")
    if page.is_connected(serial_number):
        return
    page.connect_camera(name, serial_number, timeout=CONNECT_TIMEOUT)


def is_process_alive(process_id: int) -> bool:
    """进程是否仍在运行（已退出但句柄尚未回收的 PID 不算存活）。"""
    handle = ctypes.windll.kernel32.OpenProcess(0x1000, False, process_id)
    if not handle:
        return False
    try:
        code = ctypes.c_ulong()
        ctypes.windll.kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
        return code.value == 259  # STILL_ACTIVE
    finally:
        ctypes.windll.kernel32.CloseHandle(handle)


def restart_mech_vision(main_page: MainWindowPage) -> None:
    """退出并重新启动 Mech-Vision，main_page 原地重新绑定到新的主窗口。

    软件重启后如设置了自动加载会直接进入方案，否则停在欢迎页，此时新建一个空白方案。
    """
    from pages.welcome_page import WelcomePage

    process_id = process_id_from_window(main_page.handle)
    main_page.title_bar.exit_app()
    # 必须等到进程从 living_mech_vision_pids() 里消失，而不只是退出码不再是 STILL_ACTIVE：
    # MechVisionApp.start() 用前者判断是否需要新启动进程，正在收尾的旧进程若还在列表里，
    # 会被当成“已在运行”而不启动新实例，随后 connect 连到垂死的旧进程超时
    from utils.mech_vision_app import living_mech_vision_pids

    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        if process_id not in living_mech_vision_pids():
            break
        time.sleep(0.2)
    else:
        raise TimeoutError("点击“退出”后 30 秒内 Mech-Vision 进程仍未结束")

    app = MechVisionApp().start().app
    try:
        new_handle = wait_for_main_window(timeout=20)
    except TimeoutError:
        # 停在欢迎页：没有自动加载方案
        WelcomePage.attach(app).create_empty_solution()
        new_handle = wait_for_main_window(timeout=60)
    main_page.reattach(new_handle)
    main_page.move_to_primary_display()
    main_page.focus()


def camera_connected(main_page: MainWindowPage) -> bool:
    """相机当前是否已连接（用工程1 能否“连续运行”判断，不依赖日志）。"""
    return main_page.camera_connected_by_run(PROJECT_NAME)


@dataclass
class BlankCameraSolution:
    """空白方案（临时方案）及已打开的相机管理窗口。"""

    main_page: MainWindowPage
    camera_page: CameraManagerPage

    @property
    def title_bar(self) -> TitleBar:
        return self.main_page.title_bar

    def add_camera(self) -> str:
        """在空白方案中添加 SN 为 CAMERA_SN 的相机，返回它的名称（添加相机时会沿用上次的名称，不能写死）。"""
        dialog = self.camera_page.open_add_camera()
        dialog.wait_camera(CAMERA_SN)
        dialog.connect_camera(CAMERA_SN)
        dialog.confirm()
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            names = self.camera_page.camera_names()
            if names:
                return names[0]
            time.sleep(0.2)
        raise TimeoutError("点击“确定”后相机未出现在相机管理列表中")

    def close_solution(self) -> None:
        """关闭方案。临时方案有改动时弹出的提示框选择“丢弃”。"""
        close_opened_camera_manager(self.main_page)
        discard_current_solution(self.main_page)


@pytest.fixture
def blank_camera_solution(main_page: MainWindowPage) -> BlankCameraSolution:
    """提供空白方案（无相机）及已打开的相机管理窗口，结束后丢弃方案。

    供前置条件没有“打开已有方案”的用例使用；需要相机的用例调用 add_camera()。
    """
    close_opened_camera_manager(main_page)
    discard_current_solution(main_page)
    create_blank_solution(main_page)
    main_page.focus()
    page = main_page.title_bar.open_camera_manager()
    try:
        ensure_no_camera(page)
        yield BlankCameraSolution(main_page, page)
    finally:
        close_opened_camera_manager(main_page)
        discard_current_solution(main_page)


@pytest.fixture
def camera_solution(main_page: MainWindowPage) -> BlankCameraSolution:
    """提供已加载已有方案、相机已连接的相机管理窗口，结束后关闭方案。

    仅供前置条件为“打开已有方案”的用例使用。用例会直接修改已有方案
    （删除相机、重命名等），因此每条用例开始前都从备份把方案恢复到初始状态。
    """
    close_opened_camera_manager(main_page)
    discard_current_solution(main_page)
    restore_camera_solution()
    open_camera_solution(main_page)
    main_page.focus()
    page = main_page.title_bar.open_camera_manager()
    try:
        yield BlankCameraSolution(main_page, page)
    finally:
        close_opened_camera_manager(main_page)
        discard_current_solution(main_page)


@pytest.fixture
def camera_solution_main_page(main_page: MainWindowPage) -> MainWindowPage:
    """提供已加载已有方案的主窗口，结束后关闭方案。

    供只需要工程运行、不需要相机管理窗口的用例使用；
    相机管理是模态窗口，打开时无法操作主窗口。
    """
    close_opened_camera_manager(main_page)
    discard_current_solution(main_page)
    open_camera_solution(main_page)
    main_page.focus()
    try:
        yield main_page
    finally:
        main_page.stop_project()
        discard_current_solution(main_page)


@pytest.fixture
def camera_page(main_page: MainWindowPage) -> CameraManagerPage:
    """通过“相机助手(C) → 2D相机管理”打开相机管理窗口，结束后关闭。

    在新建的空白方案下打开。
    """
    close_opened_camera_manager(main_page)
    discard_current_solution(main_page)
    create_blank_solution(main_page)
    main_page.focus()
    page = main_page.title_bar.open_camera_manager()
    yield page
    close_opened_camera_manager(main_page)
    discard_current_solution(main_page)
