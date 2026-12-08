# coding: utf-8
"""MechVisionApp 生命周期的无 UI 单元测试。"""

from pathlib import Path

from utils import mech_vision_app


class _FakeApplication:
    existing_process = 101
    started_process = 202
    running_processes = {101, 202}
    killed_processes: list[int] = []

    def __init__(self, backend: str) -> None:
        self.process: int | None = None

    @classmethod
    def reset(cls) -> None:
        cls.running_processes = {cls.existing_process, cls.started_process}
        cls.killed_processes = []

    def connect(self, *, path: str | None = None, process: int | None = None, timeout: int):
        selected_process = (
            self.existing_process if path is not None else process
        )
        if selected_process not in self.running_processes:
            raise mech_vision_app.ProcessNotFoundError()
        self.process = selected_process
        return self

    def start(self, command: str, *, timeout: int, wait_for_idle: bool):
        self.process = self.started_process
        self.running_processes.add(self.started_process)
        return self

    def is_process_running(self) -> bool:
        return self.process in self.running_processes

    def kill(self) -> None:
        assert self.process is not None
        self.killed_processes.append(self.process)
        self.running_processes.discard(self.process)


def _configure(monkeypatch, tmp_path: Path) -> None:
    executable = tmp_path / "mmind_vision.exe"
    executable.write_text("", encoding="utf-8")
    _FakeApplication.reset()
    monkeypatch.setattr(mech_vision_app, "EXE_PATH", executable)
    monkeypatch.setattr(mech_vision_app, "Application", _FakeApplication)


def test_close_keeps_existing_application_running(monkeypatch, tmp_path: Path) -> None:
    """连接到人工已启动的实例时，fixture 清理不得终止该实例。"""
    _configure(monkeypatch, tmp_path)

    app = mech_vision_app.MechVisionApp().start()
    app.close()

    assert _FakeApplication.killed_processes == []
    assert _FakeApplication.existing_process in _FakeApplication.running_processes


def test_close_stops_only_fixture_started_process(monkeypatch, tmp_path: Path) -> None:
    """fixture 自己启动实例时，只终止该实例的 PID。"""
    _configure(monkeypatch, tmp_path)
    _FakeApplication.running_processes = set()

    app = mech_vision_app.MechVisionApp().start()
    app.close()

    assert _FakeApplication.killed_processes == [_FakeApplication.started_process]
