"""Windows UI 用例硬超时：父 pytest 串行监控，子进程负责完整的一条用例。"""

from __future__ import annotations

from contextlib import ExitStack
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from uuid import uuid4

import pytest
import win32api
import win32con
import win32event
import win32job

from core.path_config import load_paths
from test_support.case_data import LIBRARY_RESOURCES, RESOURCES, protect_data


DEFAULT_TIMEOUT = 360
UI_MARKS = {"ui_smoke", "ui_regression", "device_e2e", "image_template", "solution_library_download"}


def pytest_addoption(parser):
    parser.addoption(
        "--ui-timeout", type=int, default=DEFAULT_TIMEOUT, metavar="SECONDS",
        help="单条 UI 用例硬超时（秒，含启动、前置和清理），默认 360，0 禁用隔离。",
    )


def pytest_configure(config):
    config.addinivalue_line("markers", "hard_timeout(seconds): 单独指定该用例的硬超时秒数")
    config.addinivalue_line("markers", "backup_data(*names): 父进程备份并恢复指定测试资源")
    config.addinivalue_line("markers", "requires_data(*names): 只读依赖，资源恢复失败时跳过")
    if config.option.ui_timeout < 0:
        raise pytest.UsageError("--ui-timeout 不能为负数")


def _resources(item, marker):
    names = set()
    for mark in item.iter_markers(marker):
        if not mark.args or mark.kwargs or any(
            not isinstance(name, str) or name not in RESOURCES for name in mark.args
        ):
            raise pytest.UsageError(f"{item.nodeid}: {marker} 仅支持 {sorted(RESOURCES)}")
        names.update(mark.args)
    return names


def _timeout(item):
    marker = item.get_closest_marker("hard_timeout")
    if marker is not None:
        if len(marker.args) != 1 or type(marker.args[0]) is not int or marker.args[0] <= 0:
            raise pytest.UsageError(f"{item.nodeid}: hard_timeout 需要一个正整数秒数")
        return marker.args[0]
    if ("mech_app" in getattr(item, "fixturenames", ())
            or UI_MARKS.intersection(item.keywords) or "backup_data" in item.keywords):
        return item.config.option.ui_timeout
    return None


def pytest_runtestloop(session):
    """只在有隔离用例时接管串行调度；不在父进程重复运行 fixture 和 Allure 监听器。"""
    options = session.config.option
    if (
        not options.ui_timeout or options.collectonly or options.setuponly
        or (session.testsfailed and not options.continue_on_collection_errors)
    ):
        return None
    plan = []
    for item in session.items:
        resources = _resources(item, "backup_data")
        dependencies = resources | _resources(item, "requires_data")
        plan.append((_timeout(item), resources, dependencies))
    if not any(seconds for seconds, _, _ in plan):
        return None

    blocked = {}
    for index, (item, (seconds, resources, dependencies)) in enumerate(zip(session.items, plan)):
        conflicts = dependencies.intersection(blocked)
        if conflicts:
            reason = "依赖数据未恢复：" + "；".join(blocked[key] for key in sorted(conflicts))
            item.add_marker(pytest.mark.skip(reason=reason), append=False)
        if seconds and not conflicts:
            _run_isolated(item, seconds, resources, blocked)
        else:
            nextitem = session.items[index + 1] if index + 1 < len(session.items) else None
            item.ihook.pytest_runtest_protocol(item=item, nextitem=nextitem)
        if session.shouldfail:
            raise session.Failed(session.shouldfail)
        if session.shouldstop:
            raise session.Interrupted(session.shouldstop)
    return True


def _run_isolated(item, seconds, resources, blocked):
    start = time.time()
    item.ihook.pytest_runtest_logstart(nodeid=item.nodeid, location=item.location)
    try:
        with TemporaryDirectory(prefix="mv-case-", ignore_cleanup_errors=True) as directory:
            temp = Path(directory)
            with protect_data(resources, temp, blocked) as result:
                reports = _run_worker(item, seconds, temp, resources)
                result.passed = all(r.passed for r in reports) and any(r.when == "call" for r in reports)
            # 只有父进程完成数据校验后才提交结果，避免恢复失败同时留下通过记录。
            if (temp / "allure").is_dir():
                destination = Path(item.config.option.allure_report_dir)
                for artifact in (temp / "allure").iterdir():
                    shutil.move(str(artifact), destination / artifact.name)
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired, win32api.error) as exc:
        message = f"{item.nodeid}: {exc}"
        stop = time.time()
        # HTML 和 JUnit 在收到 teardown 报告时才结算本条用例。
        reports = [
            pytest.TestReport(
                nodeid=item.nodeid, location=item.location, keywords=dict.fromkeys(item.keywords, 1),
                outcome="failed", longrepr=message, when="call",
                start=start, stop=stop, duration=stop - start,
            ),
            pytest.TestReport(
                nodeid=item.nodeid, location=item.location, keywords={},
                outcome="passed", longrepr=None, when="teardown", start=stop, stop=stop,
            ),
        ]
        if getattr(item.config.option, "allure_report_dir", None):
            _allure_failure(item, message, start)
    for report in reports:
        item.ihook.pytest_runtest_logreport(report=report)
    item.ihook.pytest_runtest_logfinish(nodeid=item.nodeid, location=item.location)


def _run_worker(item, seconds, temp, resources):
    # 每条用例独占一个 Job，子进程必须在导入测试和启动 Mech-Vision 之前加入。
    # 不按进程名清理，用户已打开的同名实例不属于这个 Job。
    name = f"Local\\MechVisionAuto-{uuid4().hex}"
    args = [
        sys.executable, "-X", "utf8", "-B", "-u", "-m", "test_support.ui_timeout",
        name, str(temp), item.nodeid, "--ui-timeout=0", "-o", "addopts=",
        "-p", "no:cacheprovider", "-p", "no:terminal", f"--basetemp={temp / 'pytest'}",
        f"--capture={item.config.option.capture}",
    ]
    count = getattr(item.config.option, "count", 1)
    if count > 1:
        args.append(f"--count={count}")
    allure_dir = getattr(item.config.option, "allure_report_dir", None)
    if allure_dir:
        args.append(f"--alluredir={temp / 'allure'}")
    env = os.environ.copy()
    env.pop("PYTEST_ADDOPTS", None)  # 子进程不得重复清空父进程的报告目录。
    if resources & LIBRARY_RESOURCES:
        # 锁定父进程备份时的启动路径；子进程独立读取版本并校验目录一致性。
        paths = load_paths()
        env["MECH_VISION_EXE"] = str(paths.mech_vision_exe)
        env["SOLUTION_LIBRARY_DIR"] = str(paths.solution_library_dir)
    job = win32job.CreateJobObject(None, name)
    try:
        info = win32job.QueryInformationJobObject(job, win32job.JobObjectExtendedLimitInformation)
        info["BasicLimitInformation"]["LimitFlags"] |= win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        win32job.SetInformationJobObject(job, win32job.JobObjectExtendedLimitInformation, info)
        with (temp / "output.txt").open("wb") as output:
            worker = subprocess.Popen(
                args, cwd=item.config.rootpath, env=env, stdin=subprocess.DEVNULL,
                stdout=output, stderr=subprocess.STDOUT,
            )
            try:
                code = worker.wait(timeout=seconds)
            except subprocess.TimeoutExpired:
                _terminate_job(job)
                raise RuntimeError(f"UI 用例硬超时（{seconds} 秒），已终止本次用例进程组") from None
            finally:
                if worker.poll() is None:
                    worker.kill()  # 包括还没来得及加入 Job 的启动阶段。
                    worker.wait(timeout=5)
    finally:
        job.Close()

    text = (temp / "output.txt").read_text(encoding="utf-8", errors="replace")
    if text:
        print(text, end="", flush=True)
    result = temp / "reports.json"
    if code not in (0, 1) or not result.exists():
        raise RuntimeError(f"用例子进程异常退出，退出码={code}\n{text[-2000:]}")
    data = json.loads(result.read_text(encoding="utf-8"))
    if not data or any(row["nodeid"] != item.nodeid for row in data):
        raise RuntimeError("子进程没有返回目标用例的报告")
    for row in data:
        # JSON 将跳过信息 (文件, 行号, 原因) 变成列表，pytest 输出跳过原因时要求元组。
        if row["outcome"] == "skipped" and isinstance(row.get("longrepr"), list):
            row["longrepr"] = tuple(row["longrepr"])
    return [item.ihook.pytest_report_from_serializable(config=item.config, data=row) for row in data]


def _terminate_job(job):
    """终止是异步的，先持有本 Job 的进程句柄，再用同一份清理预算等待退出。"""
    with ExitStack() as stack:
        handles = {}
        for pid in win32job.QueryInformationJobObject(job, win32job.JobObjectBasicProcessIdList):
            try:
                handle = win32api.OpenProcess(win32con.SYNCHRONIZE, False, pid)
            except win32api.error:
                # 进程可能刚退出；下面仍会终止整个 Job 并检查活动进程数。
                continue
            stack.callback(handle.Close)
            handles[pid] = handle
        win32job.TerminateJobObject(job, 1)
        deadline = time.monotonic() + 5
        for pid, handle in handles.items():
            remaining_ms = max(0, int((deadline - time.monotonic()) * 1000))
            if win32event.WaitForSingleObject(handle, remaining_ms) == win32event.WAIT_TIMEOUT:
                raise RuntimeError(f"UI 用例硬超时，等待进程 {pid} 退出超过 5 秒")
        info = win32job.QueryInformationJobObject(job, win32job.JobObjectBasicAccountingInformation)
        if info["ActiveProcesses"]:
            raise RuntimeError("UI 用例硬超时，终止后仍有进程未退出")


def _allure_failure(item, message, start):
    """子进程未能生成结果时，仍在父进程的 Allure 报告里保留失败记录。"""
    from allure_commons import plugin_manager
    from allure_commons.model2 import Status, StatusDetails, TestResult

    plugin_manager.hook.report_result(result=TestResult(
        uuid=str(uuid4()), name=item.name, fullName=item.nodeid, status=Status.FAILED,
        statusDetails=StatusDetails(message=message), start=int(start * 1000), stop=int(time.time() * 1000),
    ))


class _Recorder:
    """使用 pytest 自带的跨进程报告格式，保留原始失败堆栈和跳过原因。"""

    def __init__(self):
        self.reports = []

    def pytest_collection_finish(self, session):
        if len(session.items) != 1:
            raise pytest.UsageError(f"隔离进程应只收集一条用例，实际为 {len(session.items)} 条")
        self.config = session.config

    def pytest_runtest_logreport(self, report):
        self.reports.append(self.config.hook.pytest_report_to_serializable(
            config=self.config, report=report,
        ))


if __name__ == "__main__":
    job_name, directory, *pytest_args = sys.argv[1:]
    worker_job = win32job.OpenJobObject(win32job.JOB_OBJECT_ASSIGN_PROCESS, False, job_name)
    try:
        win32job.AssignProcessToJobObject(worker_job, win32api.GetCurrentProcess())
    finally:
        worker_job.Close()
    recorder = _Recorder()
    exit_code = pytest.main(pytest_args, plugins=[recorder])
    (Path(directory) / "reports.json").write_text(json.dumps(recorder.reports), encoding="utf-8")
    sys.exit(exit_code)
