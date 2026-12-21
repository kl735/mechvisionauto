# coding: utf-8
"""从 ``config/links.yaml`` 和 ``config/settings.yaml`` 读取固定配置。"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
import os
from pathlib import Path
from typing import Any

import yaml


_CONFIG_DIR = Path(__file__).resolve().parents[1] / "config"
DEFAULT_LINKS_FILE = _CONFIG_DIR / "links.yaml"
DEFAULT_SETTINGS_FILE = _CONFIG_DIR / "settings.yaml"
_CAMERA_SN_ENV = "CAMERA_SN"
_UI_LANGUAGE_ENV = "MECH_UI_LANGUAGE"
UI_LANGUAGES = ("zh", "en", "ja", "ko", "de", "es")


class SettingsConfigurationError(ValueError):
    """配置缺失、类型错误或包含未知字段。"""


@dataclass(frozen=True)
class AppLinks:
    """外部文档和下载地址。"""

    docs_host: str
    download_center: str
    camera_materials: str
    step_help: str
    application_templates: dict[str, str]
    help_links: dict[str, str]


@dataclass(frozen=True)
class SolutionLibrarySettings:
    """案例库版本。"""

    version: tuple[int, ...]


@dataclass(frozen=True)
class CameraSettings:
    """相机管理用例使用的设备参数。"""

    serial_number: str


@dataclass(frozen=True)
class DeepLearningSettings:
    """深度学习模型包用例使用的资源文件名。"""

    model_package_file: str


@dataclass(frozen=True)
class AppSettings:
    """不随路径变化、但仍需集中调整的参数。"""

    ui_language: str
    solution_library: SolutionLibrarySettings
    camera: CameraSettings
    deep_learning: DeepLearningSettings


class SettingsConfig:
    """加载并校验链接和环境参数。"""

    _links_cache: dict[tuple[Path, str], AppLinks] = {}
    _settings_cache: dict[Path, AppSettings] = {}

    @classmethod
    def clear_cache(cls) -> None:
        """清空配置缓存，供测试或运行时显式重新加载。"""
        cls._links_cache.clear()
        cls._settings_cache.clear()

    @classmethod
    def links(cls, config_path: str | Path | None = None) -> AppLinks:
        path = Path(config_path or DEFAULT_LINKS_FILE).resolve()
        language = cls.settings().ui_language
        cache_key = (path, language)
        if cache_key not in cls._links_cache:
            cls._links_cache[cache_key] = _validate_links(
                _read_yaml(path),
                path,
                language,
            )
        return cls._links_cache[cache_key]

    @classmethod
    def settings(cls, config_path: str | Path | None = None) -> AppSettings:
        path = Path(config_path or DEFAULT_SETTINGS_FILE).resolve()
        if path not in cls._settings_cache:
            cls._settings_cache[path] = _validate_settings(
                _read_yaml(path),
                path,
            )
        return cls._settings_cache[path]


def load_links(config_path: str | Path | None = None) -> AppLinks:
    """返回已解析的外部链接；同一文件只读取一次。"""
    return SettingsConfig.links(config_path)


def load_settings(config_path: str | Path | None = None) -> AppSettings:
    """返回已解析的环境参数；同一文件只读取一次。"""
    return SettingsConfig.settings(config_path)


def _read_yaml(path: Path) -> dict[str, Any]:
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise SettingsConfigurationError(f"配置文件不存在：{path}") from exc
    except yaml.YAMLError as exc:
        raise SettingsConfigurationError(f"配置 YAML 格式错误：{path}") from exc
    if not isinstance(raw, dict):
        raise SettingsConfigurationError(f"配置根节点必须是映射：{path}")
    if raw.get("schema_version") != 1:
        raise SettingsConfigurationError("仅支持 schema_version: 1 的配置")
    return raw


def _validate_links(
    raw: Mapping[str, Any],
    path: Path,
    language: str,
) -> AppLinks:
    allowed = set(AppLinks.__dataclass_fields__) | {"schema_version"}
    _check_keys(raw, allowed, f"链接配置 {path.name}")
    return AppLinks(
        docs_host=_text(raw, "docs_host"),
        download_center=_apply_language(
            _localized_text(raw.get("download_center"), language, "download_center"),
            language,
        ),
        camera_materials=_apply_language(
            _localized_text(raw.get("camera_materials"), language, "camera_materials"),
            language,
        ),
        step_help=_apply_language(_text(raw, "step_help"), language),
        application_templates=_text_map(
            raw,
            "application_templates",
            language=language,
        ),
        help_links=_text_map(
            raw,
            "help_links",
            language=language,
            skip_missing_language=True,
        ),
    )


def _validate_settings(raw: Mapping[str, Any], path: Path) -> AppSettings:
    _check_keys(
        raw,
        {
            "schema_version",
            "ui_language",
            "solution_library",
            "camera",
            "deep_learning",
        },
        f"环境配置 {path.name}",
    )
    ui_language = _text(raw, "ui_language", env_name=_UI_LANGUAGE_ENV)
    if ui_language not in UI_LANGUAGES:
        raise SettingsConfigurationError(f"ui_language 只能是 {'/'.join(UI_LANGUAGES)}")
    library = _group(
        raw,
        "solution_library",
        {"version"},
    )
    camera = _group(raw, "camera", {"serial_number"})
    deep_learning = _group(
        raw,
        "deep_learning",
        {"model_package_file"},
    )
    return AppSettings(
        ui_language=ui_language,
        solution_library=SolutionLibrarySettings(
            version=_version(_text(library, "version"), "solution_library.version"),
        ),
        camera=CameraSettings(
            serial_number=_text(
                camera,
                "serial_number",
                env_name=_CAMERA_SN_ENV,
            ),
        ),
        deep_learning=DeepLearningSettings(
            model_package_file=_text(deep_learning, "model_package_file"),
        ),
    )


def _group(
    raw: Mapping[str, Any],
    name: str,
    fields: set[str],
) -> Mapping[str, Any]:
    group = raw.get(name)
    if not isinstance(group, dict) or not group:
        raise SettingsConfigurationError(f"{name} 必须是非空映射")
    _check_keys(group, fields, name)
    return group


def _check_keys(
    raw: Mapping[str, Any],
    allowed: set[str],
    label: str,
) -> None:
    unknown = set(raw) - allowed
    missing = allowed - set(raw)
    if unknown or missing:
        raise SettingsConfigurationError(
            f"{label} 字段不匹配，缺少 {sorted(missing)}，多余 {sorted(unknown)}"
        )


def _text(
    raw: Mapping[str, Any],
    key: str,
    *,
    env_name: str | None = None,
) -> str:
    value = raw.get(key)
    if env_name:
        override = os.environ.get(env_name, "").strip()
        if override:
            value = override
    if not isinstance(value, str) or not value.strip():
        raise SettingsConfigurationError(f"{key} 必须是非空字符串")
    return value.strip()


def _text_map(
    raw: Mapping[str, Any],
    key: str,
    *,
    language: str | None = None,
    skip_missing_language: bool = False,
) -> dict[str, str]:
    group = raw.get(key)
    if not isinstance(group, dict) or not group:
        raise SettingsConfigurationError(f"{key} 必须是非空映射")
    resolved: dict[str, str] = {}
    for name, value in group.items():
        if not isinstance(name, str) or not name.strip():
            raise SettingsConfigurationError(f"{key} 的键必须是非空字符串")
        if (
            skip_missing_language
            and language is not None
            and isinstance(value, Mapping)
            and language not in value
        ):
            continue
        text = _localized_text(value, language, f"{key}.{name}")
        if language is not None:
            text = _apply_language(text, language)
        resolved[name] = text
    return resolved


def _localized_text(value: Any, language: str | None, label: str) -> str:
    """字符串直接使用；语言映射按当前语言取值。"""
    if isinstance(value, str) and value.strip():
        return value.strip()
    if not isinstance(value, Mapping):
        raise SettingsConfigurationError(f"{label} 必须是非空字符串或界面语言映射")
    extra = set(value).difference(UI_LANGUAGES)
    if extra:
        raise SettingsConfigurationError(
            f"{label} 只允许 {'/'.join(UI_LANGUAGES)}，多余键：{sorted(extra)}"
        )
    if language is None:
        raise SettingsConfigurationError(f"{label} 按语言配置时必须传入 language")
    text = value.get(language)
    if not isinstance(text, str) or not text.strip():
        raise SettingsConfigurationError(f"{label}.{language} 必须是非空字符串")
    return text.strip()


def _apply_language(value: str, language: str) -> str:
    return value.replace("{language}", language)


def _version(value: str, label: str) -> tuple[int, ...]:
    parts = value.split(".")
    if not parts or any(not part.isdigit() for part in parts):
        raise SettingsConfigurationError(f"{label} 必须是点分数字版本")
    return tuple(int(part) for part in parts)
