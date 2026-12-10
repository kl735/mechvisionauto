# coding: utf-8
"""pytest UI 失败时采集 Mech-Vision 现场信息。"""

from __future__ import annotations

from contextlib import redirect_stdout
from datetime import datetime
from io import StringIO
from pathlib import Path
import re

import win32gui  # pyright: ignore[reportMissingModuleSource]
from pywinauto import Application
from pywinauto.application import ProcessNotFoundError

from utils.window_helper import visible_process_windows


ARTIFACT_ROOT = Path("artifacts") / "pytest-failures"
MAX_WINDOWS = 10
CONTROL_TREE_DEPTH = 4


def _safe_name(value: str) -> str:
    """将 pytest nodeid 转成可作为目录名的短字符串。"""
    return re.sub(r'[<>:"/\\|?*\s]+', "_", value).strip("_")[-120:]


def _failure_directory(nodeid: str) -> Path:
    """为一次失败创建带时间戳的独立目录。"""
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    path = ARTIFACT_ROOT / f"{_safe_name(nodeid)}-{timestamp}"
    path.mkdir(parents=True, exist_ok=False)
    return path


def _process_id(
    mech_app: object | None,
    executable: Path | None,
) -> int | None:
    """优先从 fixture 获取进程 ID，失败时按可执行文件连接。"""
    app = getattr(mech_app, "app", None)
    if app is not None:
        try:
            return int(app.process)
        except (AttributeError, ProcessNotFoundError, TypeError, ValueError):
            pass
    if executable is None:
        return None
    try:
        return int(
            Application(backend="win32").connect(
                path=str(executable),
                timeout=2,
            ).process
        )
    except (FileNotFoundError, ProcessNotFoundError, TimeoutError):
        return None


def _control_tree(window) -> str:
    """返回限制深度的 UIA 控件树；采集错误也写入诊断文件。"""
    output = StringIO()
    try:
        with redirect_stdout(output):
            window.print_control_identifiers(depth=CONTROL_TREE_DEPTH)
    except Exception as exc:
        return f"控件树采集失败：{type(exc).__name__}: {exc}\n"
    return output.getvalue()


def _capture_window(hwnd: int, index: int, destination: Path) -> dict[str, str]:
    """连接一个顶层窗口，保存截图、元数据和控件树。"""
    window = Application(backend="uia").connect(handle=hwnd).window(handle=hwnd)
    info = window.element_info
    prefix = f"{index:02d}-{_safe_name(info.name or info.class_name or str(hwnd))}"
    metadata_path = destination / f"{prefix}.txt"
    screenshot_path = destination / f"{prefix}.png"
    metadata_path.write_text(
        "\n".join(
            (
                f"handle={hwnd}",
                f"name={info.name!r}",
                f"class_name={info.class_name!r}",
                f"automation_id={info.automation_id!r}",
                f"control_type={info.control_type!r}",
                f"native_class_name={win32gui.GetClassName(hwnd)!r}",
                f"native_title={win32gui.GetWindowText(hwnd)!r}",
                "",
                _control_tree(window),
            )
        ),
        encoding="utf-8",
    )
    try:
        window.capture_as_image().save(screenshot_path)
    except Exception as exc:
        screenshot_path = destination / f"{prefix}-screenshot-error.txt"
        screenshot_path.write_text(
            f"截图采集失败：{type(exc).__name__}: {exc}\n",
            encoding="utf-8",
        )
    return {
        "metadata": str(metadata_path),
        "screenshot": str(screenshot_path),
    }


def capture_failure_diagnostics(
    nodeid: str,
    failure_text: str,
    mech_app: object | None = None,
    executable: Path | None = None,
) -> list[str]:
    """保存失败 traceback 及可见 Mech-Vision 窗口的诊断文件并返回路径。"""
    destination = _failure_directory(nodeid)
    paths: list[str] = []
    failure_path = destination / "failure.txt"
    failure_path.write_text(failure_text, encoding="utf-8")
    paths.append(str(failure_path))

    process_id = _process_id(mech_app, executable)
    summary = [
        f"nodeid={nodeid}",
        f"process_id={process_id!r}",
        f"artifact_directory={destination}",
    ]
    if process_id is None:
        summary.append("未找到运行中的 Mech-Vision 进程，未采集窗口截图。")
    else:
        handles = visible_process_windows(process_id)[:MAX_WINDOWS]
        summary.append(f"visible_window_handles={handles!r}")
        captured_count = 0
        capture_errors: list[str] = []
        for index, hwnd in enumerate(handles):
            try:
                artifacts = _capture_window(hwnd, index, destination)
                paths.extend(artifacts.values())
                captured_count += 1
            except Exception as exc:
                error_path = destination / f"{index:02d}-window-capture-error.txt"
                error_path.write_text(
                    f"handle={hwnd}\n采集失败：{type(exc).__name__}: {exc}\n",
                    encoding="utf-8",
                )
                paths.append(str(error_path))
                capture_errors.append(
                    f"handle={hwnd}: {type(exc).__name__}: {exc}"
                )
        summary.append(f"captured_window_count={captured_count}")
        if capture_errors:
            summary.extend(
                (
                    f"window_capture_error_count={len(capture_errors)}",
                    *capture_errors,
                )
            )
        if len(handles) == MAX_WINDOWS:
            summary.append(
                f"窗口数量可能超过上限 {MAX_WINDOWS}，其余窗口未采集。"
            )

    summary_path = destination / "summary.txt"
    summary_path.write_text("\n".join(summary) + "\n", encoding="utf-8")
    paths.append(str(summary_path))
    return paths
