"""由 pytest 父进程持有单条用例的数据快照，不依赖子进程的 finally。"""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
import hashlib
from pathlib import Path
import shutil
import stat
import sys
from tempfile import mkdtemp

from core.path_config import load_paths


LIBRARY_RESOURCES = {"library_group", "online"}
RESOURCES = LIBRARY_RESOURCES | {"camera_solution", "temp_solution"}


def _targets(temp: Path, resources: set[str]) -> dict[str, Path]:
    paths = load_paths()
    targets = {
        "camera_solution": paths.camera.solution_dir,
        # 只清理本次子进程独占的 --basetemp，不扫描系统临时目录。
        "temp_solution": temp / "pytest",
    }
    if resources & LIBRARY_RESOURCES:
        library = paths.solution_library_dir
        targets["library_group"] = library / "library_group.json"
        targets["online"] = library / "online"
    return targets


def _signature(path: Path) -> dict[str, str] | None:
    """区分不存在、空目录和空文件，逐文件校验内容，不跟随链接。"""
    entries = {}

    def visit(entry: Path) -> None:
        if entry.is_symlink() or entry.is_junction():
            raise ValueError(f"不能备份或替换链接：{entry}")
        key = entry.relative_to(path).as_posix()
        if entry.is_dir():
            entries[key] = "dir"
            for child in entry.iterdir():
                visit(child)
        elif entry.is_file():
            with entry.open("rb") as stream:
                entries[key] = hashlib.file_digest(stream, "sha256").hexdigest()
        else:
            raise ValueError(f"资源不是普通文件或目录：{entry}")

    if not path.exists() and not path.is_symlink() and not path.is_junction():
        return None
    visit(path)
    return entries


def _remove_readonly(func, path, exc):
    if not isinstance(exc, PermissionError):
        raise exc
    Path(path).chmod(stat.S_IWRITE)
    func(path)


@dataclass
class _Snapshot:
    target: Path
    folder: Path
    expected: dict[str, str] | None

    @classmethod
    def capture(cls, target: Path) -> _Snapshot:
        if not target.name or target.resolve() == Path(target.anchor):
            raise ValueError(f"不能将磁盘根目录作为测试资源：{target}")
        expected = _signature(target)
        # 同盘暂存，恢复时可直接重命名，不先删除原目录或跨盘复制。
        folder = Path(mkdtemp(prefix=".mv-backup-", dir=target.parent))
        try:
            saved = folder / "original"
            if expected is not None:
                if target.is_dir():
                    shutil.copytree(target, saved)
                else:
                    shutil.copy2(target, saved)
                if _signature(saved) != expected:
                    raise RuntimeError(f"备份校验失败：{target}")
            return cls(target, folder, expected)
        except BaseException:
            shutil.rmtree(folder, onexc=_remove_readonly)
            raise

    def restore(self) -> None:
        # 新建目录只需移走并确认不存在，不遍历 pytest 创建的 *current 链接。
        if self.expected is not None and _signature(self.target) == self.expected:
            return
        saved = self.folder / "original"
        if _signature(saved) != self.expected:
            raise RuntimeError(f"快照内容已变化：{saved}")
        changed = self.folder / "changed"
        if self.target.exists() or self.target.is_symlink() or self.target.is_junction():
            self.target.rename(changed)
        try:
            if self.expected is not None:
                saved.rename(self.target)
            if _signature(self.target) != self.expected:
                raise RuntimeError(f"恢复后校验失败：{self.target}")
        except BaseException:
            if changed.exists() and not self.target.exists():
                changed.rename(self.target)
            raise


@dataclass
class CaseResult:
    passed: bool = False


@contextmanager
def protect_data(resources: set[str], temp: Path, blocked: dict[str, str]):
    """准备失败不启动用例；恢复失败保留快照，并阻止本轮依赖该资源的用例。"""
    result = CaseResult()
    snapshots = {}
    targets = _targets(temp, resources) if resources else {}
    try:
        for name in sorted(resources):
            snapshots[name] = _Snapshot.capture(targets[name])
        yield result
    finally:
        failure = sys.exception()
        errors = []
        for name, snapshot in reversed(snapshots.items()):
            try:
                # 下载用例成功时需要保留新缓存，失败、跳过、崩溃或超时则回滚。
                if name != "online" or not result.passed:
                    snapshot.restore()
                shutil.rmtree(snapshot.folder, onexc=_remove_readonly)
            except (OSError, RuntimeError, ValueError) as exc:
                reason = f"{name} 恢复或清理失败：{exc}；快照目录：{snapshot.folder}"
                blocked[name] = reason
                errors.append(reason)
        if errors:
            if failure is not None:
                errors.insert(0, str(failure))
            raise RuntimeError("\n".join(errors))
