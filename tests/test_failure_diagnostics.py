# coding: utf-8
"""失败诊断采集的无 UI 单元测试。"""

from pathlib import Path

from utils import failure_diagnostics


def _configure_artifact_root(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(
        failure_diagnostics,
        "ARTIFACT_ROOT",
        tmp_path / "pytest-failures",
    )


def test_capture_failure_diagnostics_records_missing_process(
    monkeypatch,
    tmp_path: Path,
) -> None:
    """未运行 Mech-Vision 时仍保存 traceback 与明确的降级原因。"""
    _configure_artifact_root(monkeypatch, tmp_path)
    monkeypatch.setattr(failure_diagnostics, "_process_id", lambda _: None)

    paths = failure_diagnostics.capture_failure_diagnostics(
        nodeid="tests/test_example.py::test_failure",
        failure_text="AssertionError: expected value",
    )

    artifacts = {Path(path).name: Path(path) for path in paths}
    assert artifacts["failure.txt"].read_text(encoding="utf-8") == (
        "AssertionError: expected value"
    )
    summary = artifacts["summary.txt"].read_text(encoding="utf-8")
    assert "process_id=None" in summary
    assert "未找到运行中的 Mech-Vision 进程" in summary


def test_capture_failure_diagnostics_records_window_capture_error(
    monkeypatch,
    tmp_path: Path,
) -> None:
    """单个窗口采集失败不影响失败文本和其他诊断产物落盘。"""
    _configure_artifact_root(monkeypatch, tmp_path)
    monkeypatch.setattr(failure_diagnostics, "_process_id", lambda _: 1001)
    monkeypatch.setattr(
        failure_diagnostics,
        "visible_process_windows",
        lambda _: [101, 102],
    )

    def capture_window(hwnd: int, index: int, destination: Path) -> dict[str, str]:
        if hwnd == 101:
            raise RuntimeError("UIA connect failed")
        metadata = destination / f"{index:02d}-metadata.txt"
        screenshot = destination / f"{index:02d}-screenshot.png"
        metadata.write_text("metadata", encoding="utf-8")
        screenshot.write_bytes(b"PNG")
        return {"metadata": str(metadata), "screenshot": str(screenshot)}

    monkeypatch.setattr(failure_diagnostics, "_capture_window", capture_window)

    paths = failure_diagnostics.capture_failure_diagnostics(
        nodeid="tests/test_example.py::test_failure",
        failure_text="AssertionError: expected value",
    )

    artifacts = {Path(path).name: Path(path) for path in paths}
    assert "00-window-capture-error.txt" in artifacts
    assert "UIA connect failed" in artifacts[
        "00-window-capture-error.txt"
    ].read_text(encoding="utf-8")
    assert "01-metadata.txt" in artifacts
    assert "01-screenshot.png" in artifacts
    summary = artifacts["summary.txt"].read_text(encoding="utf-8")
    assert "captured_window_count=1" in summary
    assert "window_capture_error_count=1" in summary
