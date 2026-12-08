# coding: utf-8
"""复现 Mech-Vision 在“2D相机管理”方案上连续操作时的崩溃。

按日志中三次崩溃的共同节奏循环执行：
  加载方案 → 打开 2D相机管理 → （可选：删除相机）→ 关闭相机管理 → 关闭方案 → 立刻重新加载
每轮约 8~10 秒，直到软件崩溃或达到最大轮数。

用法（必须用装了 mmind_vision 的 Python 3.12）：
    python scripts\reproduce_camera_crash.py                 # 默认 20 轮，不删相机
    python scripts\reproduce_camera_crash.py --rounds 40 --delete-camera
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))

from utils.mech_vision_app import (  # noqa: E402
    MechVisionApp,
    living_mech_vision_pids,
    wait_for_main_window,
)
from pages.main_window_page import MainWindowPage  # noqa: E402
from pages.welcome_page import WelcomePage  # noqa: E402

from camera_manager.conftest import (  # noqa: E402
    SOLUTION_DIR,
    close_current_solution,
    close_opened_camera_manager,
    discard_current_solution,
    is_process_alive,
    open_camera_solution,
    restore_camera_solution,
)


def log(message: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {message}", flush=True)


def newest_dump() -> Path | None:
    from utils.mech_vision_app import EXE_PATH

    dump_dir = EXE_PATH.parent / "dump"
    if not dump_dir.is_dir():
        return None
    dumps = sorted(dump_dir.glob("*.dmp"), key=lambda p: p.stat().st_mtime)
    return dumps[-1] if dumps else None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--rounds", type=int, default=20, help="最多循环多少轮")
    parser.add_argument("--delete-camera", action="store_true", help="每轮在相机管理里先删除相机（对应崩溃 1、3）")
    parser.add_argument("--idle-in-manager", type=float, default=2.0, help="相机管理窗口打开后停留秒数")
    parser.add_argument("--reopen-delay", type=float, default=0.0, help="关闭方案后等多少秒再重新加载（默认立刻，模拟脚本节奏）")
    args = parser.parse_args()

    dump_before = newest_dump()

    app = MechVisionApp().start()
    pid = app.process_id
    log(f"Mech-Vision PID={pid}")
    try:
        handle = wait_for_main_window(timeout=10)
    except TimeoutError:
        WelcomePage.attach(app.app).create_empty_solution()
        handle = wait_for_main_window(timeout=60)
    page = MainWindowPage.attach(handle, timeout=60)
    page.move_to_primary_display()
    page.focus()

    assert (SOLUTION_DIR / ".msoln").is_file(), f"方案不存在：{SOLUTION_DIR}"

    class CrashDetected(Exception):
        """Mech-Vision 进程在某一步执行期间退出。"""

        def __init__(self, step: str) -> None:
            super().__init__(step)
            self.step = step

    current_round = 0

    def step(name: str, action, attempts: int = 3):
        """执行一步带界面操作的步骤。

        右键菜单、模态窗口等偶发点不开，失败时重试；若 Mech-Vision 进程已退出
        （崩溃），不再重试，直接抛出 CrashDetected 由外层记录是第几轮、哪一步。
        """
        last: Exception | None = None
        for attempt in range(attempts):
            if not is_process_alive(pid):
                raise CrashDetected(name)
            try:
                return action()
            except CrashDetected:
                raise
            except Exception as exc:  # noqa: BLE001 - 任何界面异常都先看是不是崩溃，再决定是否重试
                last = exc
                if not is_process_alive(pid):
                    raise CrashDetected(name) from exc
                log(f"  {name} 失败（第 {attempt + 1} 次）：{type(exc).__name__}: {str(exc)[:80]}")
                time.sleep(1)
                page.focus()
        raise RuntimeError(f"{name} 连续 {attempts} 次失败") from last

    crashed_round = None
    crash_step = None
    try:
        for round_no in range(1, args.rounds + 1):
            current_round = round_no
            # --- 收尾上一轮 / 清场，与用例夹具一致 ---
            step("清场-关闭相机管理", lambda: close_opened_camera_manager(page))
            step("清场-关闭方案", lambda: discard_current_solution(page))
            if args.delete_camera:
                restore_camera_solution()

            # --- 加载方案 ---
            t0 = time.monotonic()
            step("加载方案", lambda: open_camera_solution(page))
            page.focus()

            # --- 打开相机管理 ---
            cam = step("打开相机管理", lambda: page.title_bar.open_camera_manager())
            names = cam.camera_names()
            if args.delete_camera:
                for name in names:
                    step(f"删除相机 {name}", lambda n=name: cam.delete_camera(n))
            time.sleep(args.idle_in_manager)

            # --- 关闭相机管理、关闭方案 ---
            step("关闭相机管理", cam.close)
            step("关闭相机管理(确认已关)", lambda: close_opened_camera_manager(page))
            page.focus()
            step("关闭方案", lambda: close_current_solution(page))
            elapsed = time.monotonic() - t0

            if not is_process_alive(pid):
                crashed_round, crash_step = round_no, "关闭方案后"
                break
            log(f"第 {round_no:2d} 轮完成，耗时 {elapsed:.1f}s，相机：{names or '无'}")
            if args.reopen_delay:
                time.sleep(args.reopen_delay)
    except CrashDetected as detected:
        crashed_round, crash_step = detected.round_no, detected.step
        crashed_round = current_round

    alive = pid in living_mech_vision_pids()
    dump_after = newest_dump()
    print()
    if crashed_round is not None or not alive:
        log(f"结果：复现成功，Mech-Vision 在第 {crashed_round} 轮的“{crash_step}”崩溃。")
        if dump_after != dump_before and dump_after is not None:
            log(f"新 dump：{dump_after}")
        return 1
    log(f"结果：连续 {args.rounds} 轮未崩溃。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
