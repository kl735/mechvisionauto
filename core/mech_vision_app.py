# coding: utf-8
"""Mech-Vision 的启动和关闭。"""

import time

from pywinauto import Application
from pywinauto.application import ProcessNotFoundError

from core.path_config import load_paths


EXE_PATH = load_paths().mech_vision_exe
_active_process_id: int | None = None


def wait_for_main_window(
    timeout: float = 60,
    process_id: int | None = None,
) -> int:
    """等待指定 Mech-Vision 进程的可见 UIA 主窗口并返回原生句柄。"""
    target_process_id = process_id or _active_process_id
    if target_process_id is None:
        raise RuntimeError("尚未记录 Mech-Vision 启动进程 PID")

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            app = Application(backend="win32").connect(
                process=target_process_id,
                timeout=2,
            )
            windows = app.windows(
                title="Mech-Vision",
                class_name="Qt5152QWindowIcon",
                top_level_only=True,
            )
            for window in windows:
                if not window.is_visible():
                    continue
                try:
                    uia_window = Application(
                        backend="uia",
                    ).connect(
                        handle=window.handle,
                    ).window(handle=window.handle)
                    if (
                        uia_window.element_info.automation_id
                        == "mainWindow"
                    ):
                        return window.handle
                except Exception:
                    continue
        except ProcessNotFoundError:
            pass
        time.sleep(0.2)
    raise TimeoutError(f"{timeout} 秒内未找到 Mech-Vision 主窗口")


class MechVisionApp:
    """管理 Mech-Vision 的启动和关闭。"""

    def __init__(self) -> None:
        self.app: Application | None = None
        self._started_process_id: int | None = None

    def start(self) -> "MechVisionApp":
        """启动 Mech-Vision。"""
        global _active_process_id

        if not EXE_PATH.is_file():
            raise FileNotFoundError(f"未找到 Mech-Vision：{EXE_PATH}")

        self.app = Application(backend="win32").start(
            f'"{EXE_PATH}"',
            timeout=5,
            wait_for_idle=False,
        )
        self._started_process_id = int(self.app.process)
        _active_process_id = self._started_process_id

        return self

    def close(self) -> None:
        """仅关闭由当前测试夹具启动的 Mech-Vision 进程。"""
        global _active_process_id

        process_id = self._started_process_id
        if process_id is not None:
            try:
                app = Application(backend="win32").connect(
                    process=process_id,
                    timeout=2,
                )
                if app.is_process_running():
                    app.kill()
            except ProcessNotFoundError:
                pass
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                try:
                    app = Application(backend="win32").connect(
                        process=process_id,
                        timeout=0.2,
                    )
                    if not app.is_process_running():
                        break
                except ProcessNotFoundError:
                    break
                time.sleep(0.1)

        self.app = None
        self._started_process_id = None
        _active_process_id = None
