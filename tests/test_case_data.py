"""父进程的数据保护回归。测试只接触 pytest 创建的临时目录。"""

import os
from pathlib import Path
import subprocess
import sys

import pytest

from test_support import case_data


@pytest.mark.parametrize("passed", [True, False])
def test_restore_policy_and_content_verification(tmp_path, monkeypatch, passed):
    group = tmp_path / "library_group.json"
    online = tmp_path / "online"
    camera = tmp_path / "camera"
    resources = {"library_group": group, "online": online, "camera_solution": camera}
    monkeypatch.setattr(case_data, "_targets", lambda *_: resources)
    group.write_bytes(b"original")
    (online / "empty").mkdir(parents=True)
    (online / "card").write_bytes(b"old")
    blocked = {}
    with case_data.protect_data(set(resources), tmp_path, blocked) as result:
        group.write_bytes(b"modified")
        (online / "empty").rmdir()
        (online / "card").write_bytes(b"new")
        camera.mkdir()
        (camera / "created.vis").touch()
        result.passed = passed

    assert group.read_bytes() == b"original"
    assert (online / "card").read_bytes() == (b"new" if passed else b"old")
    assert (online / "empty").exists() is not passed
    assert not camera.exists()
    assert not blocked and not list(tmp_path.glob(".mv-backup-*"))


def test_restore_failure_blocks_only_dependent_tests(tmp_path):
    root = Path(__file__).resolve().parents[1]
    (tmp_path / "library_group.json").write_bytes(b"original")
    (tmp_path / "conftest.py").write_text(
        """
from pathlib import Path
from core.path_config import AppPaths
from test_support.ui_timeout import pytest_addoption, pytest_configure, pytest_runtestloop
from test_support import case_data

# 模拟恢复失败时只允许在临时 pytest 项目中保留快照。
AppPaths.solution_library_dir = Path.cwd()

def fail_restore(self):
    raise PermissionError('simulated restore failure')

case_data._Snapshot.restore = fail_restore
""",
        encoding="utf-8",
    )
    (tmp_path / "test_cases.py").write_text(
        """
from pathlib import Path
import pytest

@pytest.mark.backup_data('library_group')
def test_modify():
    Path('library_group.json').write_bytes(b'changed')

@pytest.mark.requires_data('library_group')
def test_consumer():
    pytest.fail('must not run')

def test_independent():
    Path('continued').touch()
""",
        encoding="utf-8",
    )
    env = dict(os.environ, PYTEST_ADDOPTS="")
    env["PYTHONPATH"] = os.pathsep.join([str(root), env.get("PYTHONPATH", "")])
    result = subprocess.run(
        [sys.executable, "-X", "utf8", "-B", "-m", "pytest", "-q", "-rs", "--alluredir=results"],
        cwd=tmp_path, env=env, capture_output=True, encoding="utf-8", timeout=30,
    )
    output = result.stdout + result.stderr
    assert result.returncode == 1, output
    assert "simulated restore failure" in output, output
    assert "1 failed, 1 passed, 1 skipped" in output, output
    assert (tmp_path / "continued").exists()
    (snapshot,) = tmp_path.glob(".mv-backup-*/original")
    assert snapshot.read_bytes() == b"original"
