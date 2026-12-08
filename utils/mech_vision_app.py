# coding: utf-8
"""Mech-Vision 的启动和关闭。"""

from pathlib import Path
import ctypes
from ctypes import wintypes
import time

import win32gui  # pyright: ignore[reportMissingModuleSource]
import win32process  # pyright: ignore[reportMissingModuleSource]
from pywinauto import Application


EXE_PATH = Path(
    r"D:\Mech-Mind\Mech-Vision & Mech-Viz-2.2.2-dev-12-02\Mech-Vision\mmind_vision.exe"
)
MAIN_WINDOW_TITLE = "Mech-Vision"
MAIN_WINDOW_CLASS = "Qt5152QWindowIcon"


def living_mech_vision_pids() -> list[int]:
    """返回正在运行的 Mech-Vision 进程 ID。

    已退出但句柄尚未回收的进程也会出现在进程列表里（线程数为 0），对它们调用
    OpenProcess 会报“参数错误”，因此按“至少有一个线程”过滤。
    """
    class ProcessEntry32(ctypes.Structure):
        _fields_ = [
            ("dwSize", wintypes.DWORD),
            ("cntUsage", wintypes.DWORD),
            ("th32ProcessID", wintypes.DWORD),
            ("th32DefaultHeapID", ctypes.c_size_t),
            ("th32ModuleID", wintypes.DWORD),
            ("cntThreads", wintypes.DWORD),
            ("th32ParentProcessID", wintypes.DWORD),
            ("pcPriClassBase", ctypes.c_long),
            ("dwFlags", wintypes.DWORD),
            ("szExeFile", wintypes.WCHAR * 260),
        ]

    kernel32 = ctypes.windll.kernel32
    # 句柄是 64 位：不显式声明 restype 会被截断成 32 位，导致有效的句柄被误判为无效
    kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    kernel32.Process32FirstW.argtypes = [
        wintypes.HANDLE, ctypes.POINTER(ProcessEntry32)
    ]
    kernel32.Process32NextW.argtypes = [
        wintypes.HANDLE, ctypes.POINTER(ProcessEntry32)
    ]
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    snapshot = kernel32.CreateToolhelp32Snapshot(0x2, 0)  # TH32CS_SNAPPROCESS
    if snapshot == wintypes.HANDLE(-1).value:
        return []
    try:
        entry = ProcessEntry32()
        entry.dwSize = ctypes.sizeof(ProcessEntry32)
        pids = []
        more = kernel32.Process32FirstW(snapshot, ctypes.byref(entry))
        while more:
            if (
                entry.szExeFile.lower() == EXE_PATH.name.lower()
                and entry.cntThreads > 0
            ):
                pids.append(entry.th32ProcessID)
            more = kernel32.Process32NextW(snapshot, ctypes.byref(entry))
        return pids
    finally:
        kernel32.CloseHandle(snapshot)


def top_level_windows(process_id: int) -> list[int]:
    """返回进程当前的顶层窗口句柄。"""
    handles: list[int] = []

    def collect(hwnd: int, _: object) -> bool:
        _, window_process_id = win32process.GetWindowThreadProcessId(hwnd)
        if window_process_id == process_id:
            handles.append(hwnd)
        return True

    win32gui.EnumWindows(collect, None)
    return handles


def main_window_handle(process_id: int) -> int | None:
    """在进程的顶层窗口中找出 Mech-Vision 主窗口（automationId=mainWindow）。"""
    for hwnd in top_level_windows(process_id):
        if (
            not win32gui.IsWindowVisible(hwnd)
            or win32gui.GetWindowText(hwnd) != MAIN_WINDOW_TITLE
            or win32gui.GetClassName(hwnd) != MAIN_WINDOW_CLASS
        ):
            continue
        try:
            uia_window = Application(backend="uia").connect(
                handle=hwnd, timeout=1
            ).window(handle=hwnd)
            if uia_window.element_info.automation_id == "mainWindow":
                return hwnd
        except Exception:
            continue
    return None


def wait_for_main_window(timeout: float = 60, process_id: int | None = None) -> int:
    """等待可见的 Mech-Vision UIA 主窗口并返回原生句柄。

    process_id 省略时在所有运行中的 Mech-Vision 进程里查找。
    """
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        for pid in [process_id] if process_id else living_mech_vision_pids():
            handle = main_window_handle(pid)
            if handle is not None:
                return handle
        time.sleep(0.3)
    raise TimeoutError(f"{timeout} 秒内未找到 Mech-Vision 主窗口")


class MechVisionApp:
    """管理 Mech-Vision 的启动和关闭。"""

    def __init__(self) -> None:
        self.app: Application | None = None
        self.process_id: int | None = None

    def start(self, max_attempts: int = 5) -> "MechVisionApp":
        """连接正在运行的 Mech-Vision；没有则启动一个。"""
        if not EXE_PATH.is_file():
            raise FileNotFoundError(f"未找到 Mech-Vision：{EXE_PATH}")

        last_error: Exception | None = None
        for _ in range(max_attempts):
            # 按进程 ID 连接，而不是按可执行文件路径：按路径会同时匹配到已退出但句柄
            # 尚未回收的同名进程，对它们 OpenProcess 会报“参数错误”
            pids = living_mech_vision_pids()
            if pids:
                self.process_id = pids[0]
            else:
                self.process_id = Application(backend="win32").start(
                    f'"{EXE_PATH}"',
                    timeout=5,
                    wait_for_idle=False,
                ).process
            try:
                self.app = Application(backend="win32").connect(process=self.process_id)
                return self
            except Exception as exc:  # noqa: BLE001 - 连接失败统一重试，见下方说明
                # 刚退出的旧进程可能仍在进程列表里（线程尚未归零），被当成“已在运行”
                # 而跳过启动；等它彻底消失后 connect 必然失败，此时重新判断并启动
                last_error = exc
                self.app = None
                # 等这个进程彻底退出（从存活列表消失）再重新判断，避免反复连到同一个垂死进程
                deadline = time.monotonic() + 15
                while time.monotonic() < deadline:
                    if self.process_id not in living_mech_vision_pids():
                        break
                    time.sleep(0.3)
        raise RuntimeError("无法启动或连接 Mech-Vision") from last_error

    def close(self) -> None:
        """关闭 Mech-Vision，并等待进程从存活列表消失。"""
        if (
            self.app is not None
            and self.process_id in living_mech_vision_pids()
        ):
            process_id = self.process_id
            self.app.kill()
            # kill 后进程收尾需要时间；不等它彻底退出，下次 start() 会把它当成“已在运行”
            deadline = time.monotonic() + 15
            while time.monotonic() < deadline:
                if process_id not in living_mech_vision_pids():
                    break
                time.sleep(0.3)

        self.app = None
        self.process_id = None
