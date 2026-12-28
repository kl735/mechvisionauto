# coding: utf-8
"""从 ``config/paths.yaml`` 读取机器相关的固定路径。"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from functools import cached_property
import os
from pathlib import Path
from typing import Any

import yaml


DEFAULT_PATHS_FILE = (
    Path(__file__).resolve().parents[1] / "config" / "paths.yaml"
)
_ENV_OVERRIDES = {
    ("mech_vision_exe",): "MECH_VISION_EXE",
    ("camera", "solution_dir"): "CAMERA_SOLUTION_DIR",
    ("camera", "solution_backup_dir"): "CAMERA_SOLUTION_BACKUP_DIR",
    ("deep_learning", "solution_dir"): "DL_SOLUTION_DIR",
}


class PathConfigurationError(ValueError):
    """路径配置缺失、类型错误或包含未知字段。"""


def _file_version(exe: Path) -> tuple[int, int, int]:
    """读取 Windows 文件版本的前三段，不依赖安装文件夹名称或构建号。"""
    import win32api

    if exe.name.lower() != "mmind_vision.exe" or not exe.is_file():
        raise PathConfigurationError(f"请检查 Mech-Vision 启动路径：{exe}")
    try:
        info = win32api.GetFileVersionInfo(str(exe), "\\")
        ms, ls = info["FileVersionMS"], info["FileVersionLS"]
    except (win32api.error, KeyError) as exc:
        raise PathConfigurationError(f"无法读取 Mech-Vision 文件版本：{exe}") from exc
    version = (ms >> 16, ms & 0xFFFF, ls >> 16)
    if version == (0, 0, 0):
        raise PathConfigurationError(f"Mech-Vision 文件版本无效：{exe}")
    return version


def _public_documents() -> Path:
    from win32com.shell import shell, shellcon  # pyright: ignore[reportMissingModuleSource]

    return Path(shell.SHGetFolderPath(0, shellcon.CSIDL_COMMON_DOCUMENTS, 0, 0))


@dataclass(frozen=True)
class WelcomePaths:
    """欢迎页用例使用的本机方案和工程路径。"""

    test_vis_file: Path
    test_solution_dir: Path
    test_solution_path: Path
    not_solution_dir: Path
    open_project_folder: Path


@dataclass(frozen=True)
class CameraPaths:
    """相机管理用例使用的方案目录。"""

    solution_dir: Path
    solution_backup_dir: Path


@dataclass(frozen=True)
class DeepLearningPaths:
    """深度学习模型包用例使用的方案目录。"""

    solution_dir: Path


@dataclass(frozen=True)
class AppPaths:
    """仓库里需要按机器调整的固定路径。"""

    mech_vision_exe: Path
    text_font: Path
    dl_model_cache: Path
    welcome: WelcomePaths
    camera: CameraPaths
    deep_learning: DeepLearningPaths

    @cached_property
    def mech_vision_version(self) -> tuple[int, int, int]:
        return _file_version(self.mech_vision_exe)

    @property
    def mech_vision_version_text(self) -> str:
        """接口 version、快照文件名和公共目录使用相同的三段 EXE 版本。"""
        return ".".join(map(str, self.mech_vision_version))

    @property
    def solution_library_dir(self) -> Path:
        """只在当前 EXE 的安装目录和同版本公共目录中选择唯一已初始化的案例库。"""
        version = self.mech_vision_version_text
        root = _public_documents() / "Mech-Mind"
        product = root / f"Mech-Vision-{version}"
        public = product / "resource" / "solution_library"
        install = self.mech_vision_exe.parent
        bundled = install / "resource" / "vision" / "solution_library"
        candidates = (
            (public, (root, product)),
            (bundled, (self.mech_vision_exe, install, install / "resource")),
        )
        initialized = []
        for directory, ancestors in candidates:
            group = directory / "library_group.json"
            for path in (*ancestors, directory.parent, directory, group, directory / "online"):
                if path.is_symlink() or path.is_junction():
                    raise PathConfigurationError(f"案例库路径不能使用符号链接或目录联接：{path}")
            # 新版安装目录也可能有空壳；online 则会在全量下载测试中被主动清空。
            if group.is_file():
                initialized.append(directory)
        if not initialized:
            raise PathConfigurationError(
                f"Mech-Vision {version} 案例库未初始化，未找到 library_group.json："
                f"{public} 或 {bundled}。请先启动 {self.mech_vision_exe} 并初始化案例库。"
            )
        if len(initialized) > 1:
            raise PathConfigurationError(
                f"Mech-Vision {version} 存在两个已初始化的案例库，无法确定客户端使用的目录："
                f"{public} 和 {bundled}。已停止操作。"
            )
        library = initialized[0]
        override = os.environ.get("SOLUTION_LIBRARY_DIR", "").strip()
        if override and Path(override) != library:
            raise PathConfigurationError(
                f"SOLUTION_LIBRARY_DIR={override} 与启动版本不符，请清除此变量。"
                f"预期案例库：{library}"
            )
        return library


class PathConfig:
    """加载并校验 ``config/paths.yaml``。"""

    _cache: dict[Path, AppPaths] = {}

    def __init__(self, config_path: str | Path | None = None) -> None:
        self.config_path = Path(config_path or DEFAULT_PATHS_FILE).resolve()
        self.paths = self._load(self.config_path)

    @classmethod
    def clear_cache(cls) -> None:
        """清空路径缓存，供测试或运行时显式重新加载配置。"""
        cls._cache.clear()

    @classmethod
    def _load(cls, path: Path) -> AppPaths:
        if path not in cls._cache:
            try:
                raw = yaml.safe_load(path.read_text(encoding="utf-8"))
            except FileNotFoundError as exc:
                raise PathConfigurationError(
                    f"路径配置文件不存在：{path}"
                ) from exc
            except yaml.YAMLError as exc:
                raise PathConfigurationError(
                    f"路径配置 YAML 格式错误：{path}"
                ) from exc
            cls._cache[path] = cls._validate(raw, path)
        return cls._cache[path]

    @classmethod
    def _validate(cls, raw: object, path: Path) -> AppPaths:
        if not isinstance(raw, dict):
            raise PathConfigurationError(f"路径配置根节点必须是映射：{path}")
        if raw.get("schema_version") != 1:
            raise PathConfigurationError("仅支持 schema_version: 1 的路径配置")
        unknown = set(raw) - {"schema_version", "paths"}
        if unknown:
            raise PathConfigurationError(
                f"路径配置包含不支持字段：{sorted(unknown)}"
            )
        paths = _mapping(raw.get("paths"), "paths")
        _check_keys(paths, set(AppPaths.__dataclass_fields__), "paths")
        repo_root = path.parents[1]
        return AppPaths(
            mech_vision_exe=_leaf(
                paths, "mech_vision_exe", repo_root
            ),
            text_font=_leaf(paths, "text_font", repo_root),
            dl_model_cache=_leaf(paths, "dl_model_cache", repo_root),
            welcome=_welcome_paths(paths, repo_root),
            camera=_camera_paths(paths, repo_root),
            deep_learning=_deep_learning_paths(paths, repo_root),
        )


def load_paths(config_path: str | Path | None = None) -> AppPaths:
    """返回已解析的固定路径；同一文件只读取一次。"""
    return PathConfig(config_path).paths


def _welcome_paths(paths: Mapping[str, Any], repo_root: Path) -> WelcomePaths:
    group = _group(paths, "welcome", WelcomePaths.__dataclass_fields__)
    return WelcomePaths(
        **{
            name: _leaf(group, name, repo_root, ("welcome", name))
            for name in WelcomePaths.__dataclass_fields__
        }
    )


def _camera_paths(paths: Mapping[str, Any], repo_root: Path) -> CameraPaths:
    group = _group(paths, "camera", CameraPaths.__dataclass_fields__)
    return CameraPaths(
        **{
            name: _leaf(group, name, repo_root, ("camera", name))
            for name in CameraPaths.__dataclass_fields__
        }
    )


def _deep_learning_paths(
    paths: Mapping[str, Any],
    repo_root: Path,
) -> DeepLearningPaths:
    group = _group(
        paths,
        "deep_learning",
        DeepLearningPaths.__dataclass_fields__,
    )
    return DeepLearningPaths(
        **{
            name: _leaf(group, name, repo_root, ("deep_learning", name))
            for name in DeepLearningPaths.__dataclass_fields__
        }
    )


def _group(
    raw: Mapping[str, Any],
    name: str,
    fields: Mapping[str, object],
) -> Mapping[str, Any]:
    group = _mapping(raw.get(name), name)
    _check_keys(group, set(fields), name)
    return group


def _check_keys(
    raw: Mapping[str, Any],
    allowed: set[str],
    label: str,
) -> None:
    unknown = set(raw) - allowed
    missing = allowed - set(raw)
    if unknown or missing:
        raise PathConfigurationError(
            f"{label} 路径字段不匹配，缺少 {sorted(missing)}，"
            f"多余 {sorted(unknown)}"
        )


def _mapping(raw: object, label: str) -> Mapping[str, Any]:
    if not isinstance(raw, dict) or not raw:
        raise PathConfigurationError(f"{label} 必须是非空映射")
    return raw


def _leaf(
    raw: Mapping[str, Any],
    key: str,
    repo_root: Path,
    env_path: tuple[str, ...] | None = None,
) -> Path:
    label = ".".join(env_path or (key,))
    if key not in raw:
        raise PathConfigurationError(f"缺少路径：{label}")
    value = raw[key]
    override_name = _ENV_OVERRIDES.get(env_path or (key,))
    if override_name:
        override = os.environ.get(override_name, "").strip()
        if override:
            value = override
    if not isinstance(value, str) or not value.strip():
        raise PathConfigurationError(f"{label} 必须是非空字符串")
    path = Path(value.strip())
    if not path.is_absolute():
        path = repo_root / path
    return path
