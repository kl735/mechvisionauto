"""用独立的临时 pytest 项目验证硬超时，不操作真实桌面或用户实例。"""

import json
import os
from pathlib import Path
import subprocess
import sys


def test_hard_timeout_kills_only_case_tree_and_continues(tmp_path):
    root = Path(__file__).resolve().parents[1]
    library = tmp_path / "Mech-Mind/Mech-Vision-2.2.4/resource/solution_library"
    (library / "online").mkdir(parents=True)
    (library / "online" / "card").write_bytes(b"before")
    (library / "library_group.json").write_bytes(b'{"group":[]}')
    camera = tmp_path / "camera"
    camera.mkdir()
    (camera / ".msoln").write_bytes(b"original")
    (tmp_path / "conftest.py").write_text(
        """
from pathlib import Path
from core import path_config
from test_support.ui_timeout import pytest_addoption, pytest_configure, pytest_runtestloop

path_config._public_documents = Path.cwd
path_config._file_version = lambda exe: (2, 2, 4)
""",
        encoding="utf-8",
    )
    (tmp_path / "test_cases.py").write_text(
        """
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading
import pytest
import win32api
import win32con
import win32event
from core.path_config import load_paths

library = Path.cwd() / 'Mech-Mind/Mech-Vision-2.2.4/resource/solution_library'

@pytest.mark.hard_timeout(4)
@pytest.mark.backup_data('library_group', 'online', 'camera_solution', 'temp_solution')
def test_blocked(tmp_path):
    assert Path(os.environ['SOLUTION_LIBRARY_DIR']) == library == load_paths().solution_library_dir
    assert Path(os.environ['MECH_VISION_EXE']) == load_paths().mech_vision_exe
    child = subprocess.Popen([sys.executable, '-c', 'import threading; threading.Event().wait()'])
    Path('owned.pid').write_text(str(child.pid))
    (library / 'library_group.json').write_bytes(b'broken')
    shutil.rmtree(library / 'online')
    Path('camera/.msoln').write_bytes(b'changed')
    (tmp_path / 'example.vis').touch()
    Path('project-path').write_text(str(tmp_path), encoding='utf-8')
    threading.Event().wait()

@pytest.fixture
def mech_app():
    return None

@pytest.mark.parametrize('label', ['中文'])
@pytest.mark.requires_data('library_group', 'online', 'camera_solution')
def test_next(label, mech_app):
    def alive(pid):
        try:
            h = win32api.OpenProcess(win32con.SYNCHRONIZE, False, pid)
        except win32api.error as exc:
            if exc.winerror == 87:
                return False
            raise
        try:
            return win32event.WaitForSingleObject(h, 0) == win32event.WAIT_TIMEOUT
        finally:
            h.Close()
    assert not alive(int(Path('owned.pid').read_text()))
    assert alive(int(os.environ['OUTSIDE_PID']))
    assert (library / 'library_group.json').read_bytes() == b'{"group":[]}'
    assert (library / 'online/card').read_bytes() == b'before'
    assert Path('camera/.msoln').read_bytes() == b'original'
    assert not Path(Path('project-path').read_text(encoding='utf-8')).exists()
    Path('continued').touch()
""",
        encoding="utf-8",
    )
    env = dict(os.environ, OUTSIDE_PID=str(os.getpid()), PYTEST_ADDOPTS="")
    env.pop("SOLUTION_LIBRARY_DIR", None)
    # 模拟 EXE 和公共目录同样隔离，避免探测到本机已初始化的安装目录案例库。
    env["MECH_VISION_EXE"] = str(tmp_path / "mmind_vision.exe")
    env["CAMERA_SOLUTION_DIR"] = str(camera)
    env["PYTHONPATH"] = os.pathsep.join([str(root), env.get("PYTHONPATH", "")])
    result = subprocess.run(
        [
            sys.executable, "-X", "utf8", "-B", "-m", "pytest", "-q", "--ui-timeout=30",
            "--alluredir=results", "--clean-alluredir", "--junitxml=report.xml", "--html=report.html",
        ],
        env=env, cwd=tmp_path, capture_output=True, encoding="utf-8", timeout=55,
    )
    output = result.stdout + result.stderr
    assert result.returncode == 1, output
    assert "硬超时（4 秒）" in output and "1 failed, 1 passed" in output, output
    assert (tmp_path / "continued").exists()
    reports = [
        json.loads(path.read_text(encoding="utf-8"))
        for path in (tmp_path / "results").glob("*-result.json")
    ]
    assert sorted(report["status"] for report in reports) == ["failed", "passed"]
    assert "硬超时" in (tmp_path / "report.xml").read_text(encoding="utf-8")
    assert "test_blocked" in (tmp_path / "report.html").read_text(encoding="utf-8")


def test_isolated_skips_show_reasons_and_continue(tmp_path):
    """详细输出和跳过汇总都应能读取子进程的跳过原因。"""
    root = Path(__file__).resolve().parents[1]
    (tmp_path / "conftest.py").write_text(
        'pytest_plugins = ["test_support.ui_timeout"]\n', encoding="utf-8",
    )
    (tmp_path / "test_cases.py").write_text(
        """
import pytest

pytestmark = pytest.mark.hard_timeout(30)

@pytest.mark.skip(reason="功能暂不支持")
def test_marked_skip():
    pytest.fail("带跳过标记的用例不应执行")

def test_runtime_skip():
    pytest.skip("缺少测试数据")

def test_after_skips():
    from pathlib import Path
    Path("continued").touch()
""",
        encoding="utf-8",
    )
    env = dict(os.environ, PYTEST_ADDOPTS="")
    env["PYTHONPATH"] = os.pathsep.join([str(root), env.get("PYTHONPATH", "")])
    result = subprocess.run(
        [sys.executable, "-X", "utf8", "-B", "-m", "pytest", "-v", "-rs", "--color=no"],
        env=env, cwd=tmp_path, capture_output=True, encoding="utf-8", timeout=45,
    )
    output = result.stdout + result.stderr
    assert result.returncode == 0, output
    assert "功能暂不支持" in output and "缺少测试数据" in output, output
    assert "1 passed, 2 skipped" in output, output
    assert (tmp_path / "continued").exists()
