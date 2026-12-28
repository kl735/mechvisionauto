# coding: utf-8
"""Windows 顶层窗口查询与等待工具。"""

from __future__ import annotations

from collections.abc import Callable
import ctypes
import time

import win32con  # pyright: ignore[reportMissingModuleSource]
import win32gui  # pyright: ignore[reportMissingModuleSource]
import win32process  # pyright: ignore[reportMissingModuleSource]
import win32ui  # pyright: ignore[reportMissingModuleSource]
from PIL import Image
from pywinauto import Application
from pywinauto.application import ProcessNotFoundError


# def set_per_monitor_dpi_awareness() -> None:
#     """使用真实屏幕坐标，避免多显示器缩放造成鼠标点击偏移。"""
#     try:
#         ctypes.windll.user32.SetThreadDpiAwarenessContext(
#             ctypes.c_void_p(-4),
#         )
#     except (AttributeError, OSError):
#         ctypes.windll.user32.SetProcessDPIAware()


def get_foreground_window_info() -> dict | None:
    """获取当前 Windows 前台窗口的详细信息。

    Returns:
        dict: 包含 HWND、窗口标题、窗口类名、进程 ID。
        None: 当前没有有效的前台窗口。
    """
    hwnd = win32gui.GetForegroundWindow()

    if not hwnd or not win32gui.IsWindow(hwnd):
        return None

    _, process_id = win32process.GetWindowThreadProcessId(hwnd)

    return {
        "hwnd": hwnd,
        "title": win32gui.GetWindowText(hwnd),
        "class_name": win32gui.GetClassName(hwnd),
        "process_id": process_id,
    }


def is_foreground_window(hwnd: int) -> bool:
    """判断指定窗口是否为当前 Windows 前台窗口。

    Args:
        hwnd: 目标窗口句柄。

    Returns:
        bool: 目标窗口是否处于前台。
    """
    if not is_window_alive(hwnd):
        return False

    return win32gui.GetForegroundWindow() == hwnd


def is_hand_cursor_at(point: tuple[int, int]) -> bool:
    """用于 UIA 未单独暴露的内嵌链接，确认手型光标仍在探测点。"""
    flags, cursor, position = win32gui.GetCursorInfo()
    return (
        bool(flags & win32con.CURSOR_SHOWING)
        and position == point
        and cursor == win32gui.LoadCursor(0, win32con.IDC_HAND)
    )


def activate_window(hwnd: int, timeout: float = 3) -> None:
    """请求激活指定窗口，并等待其真正获得前台焦点。

    Args:
        hwnd: 目标窗口句柄。
        timeout: 等待激活成功的最大时间，单位秒。

    Raises:
        RuntimeError: 窗口不存在、窗口被禁用。
        TimeoutError: 超时后仍未获得前台焦点。
    """
    if not is_window_alive(hwnd):
        raise RuntimeError(
            f"窗口已销毁，无法激活：HWND={hwnd}"
        )

    if not win32gui.IsWindowEnabled(hwnd):
        raise RuntimeError(
            f"窗口已禁用，无法激活：HWND={hwnd}"
        )

    if timeout <= 0:
        raise ValueError("timeout 必须大于 0")

    # 已经处于前台，无须重复激活
    if is_foreground_window(hwnd):
        return

    # 恢复最小化窗口
    if win32gui.IsIconic(hwnd):
        win32gui.ShowWindow(
            hwnd,
            win32con.SW_RESTORE,
        )

    # 请求 Windows 激活目标窗口
    win32gui.SetForegroundWindow(hwnd)

    # 等待实际前台状态变化
    deadline = time.monotonic() + timeout

    while time.monotonic() < deadline:

        if is_foreground_window(hwnd):
            return

        time.sleep(0.1)

    foreground_info = get_foreground_window_info()

    raise TimeoutError(
        f"窗口激活失败，超时 {timeout} 秒："
        f"目标 HWND={hwnd}，"
        f"当前前台窗口={foreground_info}"
    )

def process_id_from_window(hwnd: int) -> int:
    """返回窗口所属进程 ID。"""
    _, process_id = win32process.GetWindowThreadProcessId(hwnd)
    return process_id


def click_window_point(hwnd: int, point) -> None:
    """向目标窗口点击 UIA 屏幕点。Qt 自绘列表的 Select 不会同步底部方案名。"""
    x, y = win32gui.ScreenToClient(hwnd, (point.x, point.y))
    _, _, width, height = win32gui.GetClientRect(hwnd)
    if not (0 <= x < width and 0 <= y < height):
        raise ValueError(f"点击点不在目标窗口内：{hwnd=}，{x=}，{y=}")
    position = (y << 16) | x
    win32gui.SendMessage(hwnd, win32con.WM_LBUTTONDOWN, win32con.MK_LBUTTON, position)
    win32gui.SendMessage(hwnd, win32con.WM_LBUTTONUP, 0, position)


def scroll_window_at(hwnd: int, point, notches: int) -> None:
    """向没有 UIA ScrollPattern 的自绘列表发送滚轮消息，正值向上。"""
    position = ((point.y & 0xFFFF) << 16) | (point.x & 0xFFFF)
    delta = ((notches * 120) & 0xFFFF) << 16
    win32gui.SendMessage(hwnd, win32con.WM_MOUSEWHEEL, delta, position)


def capture_window_region(hwnd: int, rect) -> Image.Image:
    """按 UIA 屏幕矩形裁剪目标窗口的渲染图，避免桌面其他窗口遮挡。"""
    left, top, right, bottom = win32gui.GetWindowRect(hwnd)
    if not (left <= rect.left < rect.right <= right and top <= rect.top < rect.bottom <= bottom):
        raise ValueError(f"截图区域不完整：{rect}，窗口={(left, top, right, bottom)}")
    size = right - left, bottom - top
    dc = win32gui.GetWindowDC(hwnd)
    source = win32ui.CreateDCFromHandle(dc)
    target = source.CreateCompatibleDC()
    bitmap = win32ui.CreateBitmap()
    try:
        bitmap.CreateCompatibleBitmap(source, *size)
        previous = target.SelectObject(bitmap)
        try:
            # PW_RENDERFULLCONTENT：直接让目标窗口绘制，不从桌面复制像素。
            if not ctypes.windll.user32.PrintWindow(hwnd, target.GetSafeHdc(), 2):
                raise RuntimeError(f"PrintWindow 截图失败：{hwnd=}")
            image = Image.frombuffer("RGB", size, bitmap.GetBitmapBits(True), "raw", "BGRX", 0, 1)
            return image.crop((rect.left - left, rect.top - top, rect.right - left, rect.bottom - top))
        finally:
            target.SelectObject(previous)
    finally:
        win32gui.DeleteObject(bitmap.GetHandle())
        target.DeleteDC()
        source.DeleteDC()
        win32gui.ReleaseDC(hwnd, dc)


def visible_process_windows(process_id: int) -> list[int]:
    """返回指定进程中的可见顶层窗口句柄。"""
    handles: list[int] = []

    def collect(hwnd: int, _: object) -> bool:
        _, window_process_id = win32process.GetWindowThreadProcessId(hwnd)
        if (
            window_process_id == process_id
            and win32gui.IsWindowVisible(hwnd)
        ):
            handles.append(hwnd)
        return True

    win32gui.EnumWindows(collect, None)
    return handles


def wait_for_process_window(
    reference_hwnd: int,
    *,
    matcher: Callable[[object], bool],
    timeout: float = 10,
    description: str,
):
    """等待参考窗口所属进程中满足条件的另一个可见顶层 UIA 窗口。"""
    process_id = process_id_from_window(reference_hwnd)
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        for hwnd in visible_process_windows(process_id):
            if hwnd == reference_hwnd:
                continue
            try:
                window = Application(backend="uia").connect(
                    handle=hwnd
                ).window(handle=hwnd)
                if matcher(window):
                    return window
            except (ProcessNotFoundError, RuntimeError):
                continue
        time.sleep(0.1)
    raise TimeoutError(f"未出现窗口：{description}")


def is_window_alive(hwnd: int) -> bool:
    """原生窗口句柄是否仍有效。"""
    return bool(hwnd) and bool(win32gui.IsWindow(hwnd))


def is_window_visible(hwnd: int) -> bool:
    """原生窗口是否仍存在且可见。"""
    return is_window_alive(hwnd) and bool(win32gui.IsWindowVisible(hwnd))


def bring_window_to_front(hwnd: int, timeout: float = 2) -> None:
    """把指定窗口拉到屏幕最前，避免被主窗口挡住后点击落空。"""
    if not is_window_alive(hwnd):
        raise RuntimeError(f"窗口已销毁，无法置前：handle={hwnd}")
    if win32gui.IsIconic(hwnd):
        win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
    flags = (
        win32con.SWP_NOMOVE
        | win32con.SWP_NOSIZE
        | win32con.SWP_SHOWWINDOW
    )
    win32gui.SetWindowPos(hwnd, win32con.HWND_TOPMOST, 0, 0, 0, 0, flags)
    win32gui.SetWindowPos(hwnd, win32con.HWND_NOTOPMOST, 0, 0, 0, 0, flags)
    try:
        win32gui.SetForegroundWindow(hwnd)
    except Exception:
        pass
    win32gui.BringWindowToTop(hwnd)
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if win32gui.GetForegroundWindow() == hwnd:
            return
        try:
            win32gui.SetForegroundWindow(hwnd)
        except Exception:
            pass
        time.sleep(0.1)


def wait_window_closed(hwnd: int, timeout: float = 10) -> None:
    """等待原生窗口句柄销毁。"""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not win32gui.IsWindow(hwnd):
            return
        time.sleep(0.1)
    raise TimeoutError(f"窗口未在 {timeout} 秒内关闭：handle={hwnd}")


def wait_window_hidden(hwnd: int, timeout: float = 10) -> bool:
    """等待原生窗口隐藏或销毁。"""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if (
            not win32gui.IsWindow(hwnd)
            or not win32gui.IsWindowVisible(hwnd)
        ):
            return True
        time.sleep(0.1)
    raise TimeoutError(f"窗口未在 {timeout} 秒内隐藏：handle={hwnd}")   