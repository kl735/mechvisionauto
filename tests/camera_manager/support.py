# coding: utf-8
"""2D 相机管理测试的方案、相机与进程辅助操作。"""

from __future__ import annotations

import ctypes
import shutil
import time
from dataclasses import dataclass

from pages.camera.manager_page import CameraManagerPage
from pages.main_window_page import MainWindowPage
from pages.solution_save_dialog import UnsavedSolutionDialog
from pages.title_bar import TitleBar
from services import VisionSdkClient
from core.mech_vision_app import MechVisionApp, wait_for_main_window
from utils.window_helper import process_id_from_window

from .data import (
    CAMERA_SN,
    CONNECT_TIMEOUT,
    EMPTY_CAMERA_LIST_TEXT,
    PROJECT_NAME,
    SOLUTION_BACKUP_DIR,
    SOLUTION_DIR,
)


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
    """关闭上一次用例失败后可能遗留的保存提示框。"""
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
    """关闭当前方案并等待工程列表清空。"""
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
    """关闭当前方案，保证结束后工程列表为空。"""
    dismiss_stale_dialogs(main_page)
    try:
        main_page.project_list.solution_name()
    except RuntimeError:
        return
    close_current_solution(main_page)


def restore_camera_solution() -> None:
    """用备份覆盖已有方案，使其回到含一台已配置相机的初始状态。"""
    assert (SOLUTION_BACKUP_DIR / ".msoln").is_file(), (
        f"方案备份不存在：{SOLUTION_BACKUP_DIR}"
    )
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
    """打开相机管理方案并选中工程，等待服务和相机连接稳定。"""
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
        except Exception as exc:  # noqa: BLE001 - SDK 仅提供通用异常类型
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

    main_page.project_list.select(PROJECT_NAME)
    time.sleep(5)


def create_blank_solution(main_page: MainWindowPage) -> None:
    """确保当前是一个新建的空白方案（临时方案）。"""
    try:
        main_page.project_list.solution_name()
        return
    except RuntimeError:
        pass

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
    """确保相机列表为空。"""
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
    """确保相机存在且已连接。"""
    if name not in page.camera_names():
        raise RuntimeError(
            f"方案中没有相机 {name!r}，当前：{page.camera_names()!r}"
        )
    if page.is_connected(serial_number):
        return
    page.connect_camera(name, serial_number, timeout=CONNECT_TIMEOUT)


def is_process_alive(process_id: int) -> bool:
    """进程是否仍在运行。"""
    handle = ctypes.windll.kernel32.OpenProcess(0x1000, False, process_id)
    if not handle:
        return False
    try:
        code = ctypes.c_ulong()
        ctypes.windll.kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
        return code.value == 259
    finally:
        ctypes.windll.kernel32.CloseHandle(handle)


def restart_mech_vision(main_page: MainWindowPage) -> None:
    """退出并重启 Mech-Vision，再原地重新绑定主窗口。"""
    from pages.welcome.welcome_page import WelcomePage
    from core.mech_vision_app import living_mech_vision_pids

    process_id = process_id_from_window(main_page.handle)
    main_page.title_bar.exit_app()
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
        WelcomePage.attach(app).create_empty_solution()
        new_handle = wait_for_main_window(timeout=60)
    main_page.reattach(new_handle)
    main_page.focus()


def camera_connected(main_page: MainWindowPage) -> bool:
    """用工程能否连续运行判断相机是否已连接。"""
    return main_page.camera_connected_by_run(PROJECT_NAME)


@dataclass
class BlankCameraSolution:
    """空白方案（临时方案）及已打开的相机管理窗口。"""

    main_page: MainWindowPage
    camera_page: CameraManagerPage

    @property
    def title_bar(self) -> TitleBar:
        """返回所属主窗口的标题栏对象。"""
        return self.main_page.title_bar

    def add_camera(self) -> str:
        """添加并连接默认相机，返回实际相机名称。"""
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
        """关闭所属临时方案。"""
        close_opened_camera_manager(self.main_page)
        discard_current_solution(self.main_page)
