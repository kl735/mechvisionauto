# coding: utf-8
"""按当前界面语言读取断言期待文案。"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from core.settings_config import load_settings


DEFAULT_UI_TEXTS_FILE = (
    Path(__file__).resolve().parents[1]
    / "config"
    / "expectations"
    / "ui_texts.yaml"
)
_LANGUAGES = ("zh", "en", "ja", "ko")


class UiTextError(LookupError):
    """文案键不存在，或当前语言的文案未填写。"""


class UiTextConfig:
    """加载并校验 ``config/expectations/ui_texts.yaml``。"""

    _cache: dict[Path, dict[str, dict[str, Any]]] = {}

    @classmethod
    def clear_cache(cls) -> None:
        """清空文案缓存，供测试在切换语言后重新读取。"""
        cls._cache.clear()

    @classmethod
    def load(cls, texts_path: str | Path | None = None) -> dict[str, dict[str, Any]]:
        """返回已校验的文案表；同一文件只读取一次。"""
        path = Path(texts_path or DEFAULT_UI_TEXTS_FILE).resolve()
        if path not in cls._cache:
            cls._cache[path] = _load(path)
        return cls._cache[path]


def ui_text(key: str, *, texts_path: str | Path | None = None) -> str | list[Any]:
    """返回 ``key`` 在当前 ``ui_language`` 下的字符串或列表。

    当前语言的值为空字符串或空列表时抛出 ``UiTextError``，不回退到另一种语言。
    """
    catalog = UiTextConfig.load(texts_path)
    if key not in catalog:
        raise UiTextError(f"未找到界面文案：{key}")
    language = load_settings().ui_language
    return _filled(catalog[key][language], f"{key}.{language}")


def ui_label(key: str, *, texts_path: str | Path | None = None) -> str:
    """返回当前语言下的单条文案，供窗口名和控件 Name 使用。"""
    value = ui_text(key, texts_path=texts_path)
    if not isinstance(value, str):
        raise UiTextError(f"{key} 必须是字符串")
    return value


class UiTextAttribute:
    """类属性：读取时才按当前语言取值，避免在类体里冻结文案。"""

    def __init__(self, key: str, *, many: bool = False) -> None:
        self.key = key
        self.many = many

    def __get__(self, obj: object, objtype: type | None = None):
        if self.many:
            value = ui_text(self.key)
            if isinstance(value, list):
                return list(value)
            return value
        return ui_label(self.key)


def _load(path: Path) -> dict[str, dict[str, Any]]:
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise UiTextError(f"界面文案文件不存在：{path}") from exc
    except yaml.YAMLError as exc:
        raise UiTextError(f"界面文案 YAML 格式错误：{path}") from exc
    if not isinstance(raw, dict):
        raise UiTextError(f"界面文案根节点必须是映射：{path}")
    if raw.get("schema_version") != 1:
        raise UiTextError("仅支持 schema_version: 1 的界面文案")
    texts = raw.get("texts")
    if not isinstance(texts, dict) or not texts:
        raise UiTextError("texts 必须是非空映射")
    catalog: dict[str, dict[str, Any]] = {}
    for key, entry in texts.items():
        if not isinstance(key, str) or not key.strip():
            raise UiTextError("文案键必须是非空字符串")
        if not isinstance(entry, dict) or set(entry) != set(_LANGUAGES):
            raise UiTextError(f"{key} 必须只包含 zh、en、ja 和 ko")
        for language in _LANGUAGES:
            _check_shape(entry[language], f"{key}.{language}")
        catalog[key] = entry
    return catalog


def _check_shape(value: object, label: str) -> None:
    if isinstance(value, str):
        return
    if isinstance(value, list):
        for item in value:
            _check_shape(item, label)
        return
    raise UiTextError(f"{label} 必须是字符串或列表")


def _filled(value: object, label: str) -> str | list[Any]:
    if isinstance(value, str):
        text = value.strip()
        if not text:
            raise UiTextError(f"界面文案 {label} 未填写")
        return text
    if isinstance(value, list):
        if not value:
            raise UiTextError(f"界面文案 {label} 未填写")
        return [_filled(item, label) for item in value]
    raise UiTextError(f"界面文案 {label} 必须是字符串或列表")
