# coding: utf-8
"""Mech-Vision 测试场景共用的应用生命周期与主窗口工作流。"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import win32api
import win32event
import win32process
from win32com.shell import shell, shellcon  # pyright: ignore[reportMissingModuleSource]

from pages.main_window_page import MainWindowPage
from pages.welcome.welcome_page import WelcomePage
from core.mech_vision_app import EXE_PATH, MechVisionApp, wait_for_main_window


def start_mech_vision() -> MechVisionApp:
    """启动新的 Mech-Vision 实例，供 pytest fixture 统一调用。"""
    return MechVisionApp().start()


@contextmanager
def open_project_file(project_file: Path) -> Iterator[int]:
    """通过 Windows 文件关联打开工程，只清理本次打开操作创建的进程。"""
    _, executable = win32api.FindExecutable(str(project_file))
    if not EXE_PATH.samefile(executable):
        raise RuntimeError(f"工程文件关联程序为 {executable}，预期为 {EXE_PATH}")

    result = shell.ShellExecuteEx(
        fMask=shellcon.SEE_MASK_NOCLOSEPROCESS,
        lpVerb="open",
        lpFile=str(project_file),
    )
    process = result.get("hProcess")
    if not process:
        raise RuntimeError("打开工程未返回新进程句柄，可能复用了已有的 Mech-Vision 实例")
    try:
        yield win32process.GetProcessId(process)
    finally:
        try:
            if win32event.WaitForSingleObject(process, 0) == win32event.WAIT_TIMEOUT:
                win32api.TerminateProcess(process, 0)
                if win32event.WaitForSingleObject(process, 5000) == win32event.WAIT_TIMEOUT:
                    raise TimeoutError("本次打开工程的 Mech-Vision 进程未退出")
        finally:
            process.Close()


def open_main_page(
    mech_app: MechVisionApp,
    *,
    create_empty_solution: bool = True,
    reuse_existing_main_window: bool = False,
    timeout: float = 60,
) -> MainWindowPage:
    """获取主窗口；按场景策略选择复用现有窗口或新建空白方案。"""
    if mech_app.app is None:
        raise RuntimeError("Mech-Vision 尚未启动")

    if reuse_existing_main_window:
        try:
            main_handle = wait_for_main_window(timeout=3)
        except TimeoutError:
            main_handle = None
        else:
            return MainWindowPage.attach(main_handle, timeout=timeout)

    if not create_empty_solution:
        raise RuntimeError("未找到主窗口且当前场景禁止新建空白方案")

    welcome = WelcomePage.attach(mech_app.app, timeout=timeout)
    welcome.create_empty_solution()
    main_handle = wait_for_main_window(timeout=timeout)
    return MainWindowPage.attach(main_handle, timeout=timeout)
