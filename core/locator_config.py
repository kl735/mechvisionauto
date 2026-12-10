# coding: utf-8
"""从仓库唯一 YAML 文件解析 pywinauto UIA 定位器。"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
import re
from typing import Any

import yaml


DEFAULT_LOCATOR_FILE = (
    Path(__file__).resolve().parents[1]
    / "config"
    / "locators"
    / "ui_locators.yaml"
)
ALLOWED_SELECTOR_FIELDS = {
    "auto_id",
    "class_name",
    "control_type",
    "found_index",
    "title",
    "title_re",
}
_VARIABLE_PATTERN = re.compile(r"\$\{(vars|page\.vars)\.([a-z_][a-z0-9_]*)\}")


class LocatorConfigurationError(ValueError):
    """YAML 定位配置结构或变量引用无效。"""


class LocatorNotFoundError(LookupError):
    """候选定位器均未匹配到控件。"""


class LocatorConfig:
    """加载、校验并解析 ``config/locators/ui_locators.yaml`` 中的定位配置。"""

    _cache: dict[Path, dict[str, Any]] = {}

    def __init__(self, config_path: str | Path | None = None) -> None:
        self.config_path = Path(config_path or DEFAULT_LOCATOR_FILE).resolve()
        self._config = self._load(self.config_path)

    @classmethod
    def clear_cache(cls) -> None:
        """清空 YAML 缓存，供测试或运行时显式重新加载配置。"""
        cls._cache.clear()

    @classmethod
    def _load(cls, path: Path) -> dict[str, Any]:
        if path not in cls._cache:
            try:
                raw = yaml.safe_load(path.read_text(encoding="utf-8"))
            except FileNotFoundError as exc:
                raise LocatorConfigurationError(
                    f"定位配置文件不存在：{path}"
                ) from exc
            except yaml.YAMLError as exc:
                raise LocatorConfigurationError(
                    f"定位配置 YAML 格式错误：{path}"
                ) from exc
            cls._cache[path] = cls._validate_config(raw, path)
        return cls._cache[path]

    @classmethod
    def _validate_config(
        cls,
        raw: object,
        path: Path,
    ) -> dict[str, Any]:
        if not isinstance(raw, dict):
            raise LocatorConfigurationError(f"定位配置根节点必须是映射：{path}")
        if raw.get("schema_version") != 1:
            raise LocatorConfigurationError(
                "仅支持 schema_version: 1 的定位配置"
            )
        if not isinstance(raw.get("vars", {}), dict):
            raise LocatorConfigurationError("vars 必须是映射")
        pages = raw.get("pages")
        if not isinstance(pages, dict) or not pages:
            raise LocatorConfigurationError("pages 必须是非空映射")
        for page_id, page in pages.items():
            if not isinstance(page_id, str) or not isinstance(page, dict):
                raise LocatorConfigurationError("页面 ID 和页面定义必须是映射项")
            if not isinstance(page.get("vars", {}), dict):
                raise LocatorConfigurationError(
                    f"页面 {page_id!r} 的 vars 必须是映射"
                )
            locators = page.get("locators")
            if not isinstance(locators, dict) or not locators:
                raise LocatorConfigurationError(
                    f"页面 {page_id!r} 的 locators 必须是非空映射"
                )
            for locator_id, locator in locators.items():
                cls._validate_locator(page_id, locator_id, locator)
        return raw

    @classmethod
    def _validate_locator(
        cls,
        page_id: str,
        locator_id: object,
        locator: object,
    ) -> None:
        if not isinstance(locator_id, str) or not isinstance(locator, dict):
            raise LocatorConfigurationError(
                f"页面 {page_id!r} 的定位器必须是映射项"
            )
        has_any_of = "any_of" in locator
        if has_any_of:
            if set(locator) != {"any_of"}:
                raise LocatorConfigurationError(
                    f"{page_id}.{locator_id} 使用 any_of 时不能混入其他字段"
                )
            candidates = locator["any_of"]
            if not isinstance(candidates, list) or not candidates:
                raise LocatorConfigurationError(
                    f"{page_id}.{locator_id}.any_of 必须是非空列表"
                )
        else:
            candidates = [locator]
        for candidate in candidates:
            if not isinstance(candidate, dict) or not candidate:
                raise LocatorConfigurationError(
                    f"{page_id}.{locator_id} 的候选定位器必须是非空映射"
                )
            unknown = set(candidate) - ALLOWED_SELECTOR_FIELDS
            if unknown:
                raise LocatorConfigurationError(
                    f"{page_id}.{locator_id} 包含不支持字段：{sorted(unknown)}"
                )

    def criteria(
        self,
        page_id: str,
        locator_id: str,
        **values: object,
    ) -> list[dict[str, object]]:
        """返回已插值的 pywinauto 查询条件列表。"""
        page = self._page(page_id)
        locator = self._locator(page_id, locator_id)
        candidates = locator.get("any_of", [locator])
        variables = self._variables(page_id, page)
        return [
            {
                key: self._interpolate(value, variables, values)
                for key, value in candidate.items()
            }
            for candidate in candidates
        ]

    def resolve(
        self,
        root,
        page_id: str,
        locator_id: str,
        *,
        candidate_timeout: float = 0.2,
        **values: object,
    ):
        """基于 root 返回定位控件；``any_of`` 会按顺序探测候选项。"""
        criteria_list = self.criteria(page_id, locator_id, **values)
        if len(criteria_list) == 1:
            return root.child_window(**criteria_list[0])

        for criteria in criteria_list:
            candidate = root.child_window(**criteria)
            if candidate.exists(timeout=candidate_timeout):
                return candidate
        raise LocatorNotFoundError(
            f"未找到定位器 {page_id}.{locator_id}，"
            f"候选条件：{criteria_list!r}"
        )

    def _page(self, page_id: str) -> Mapping[str, object]:
        page = self._config["pages"].get(page_id)
        if page is None:
            raise LocatorConfigurationError(f"未定义页面定位：{page_id!r}")
        return page

    def _locator(
        self,
        page_id: str,
        locator_id: str,
    ) -> Mapping[str, object]:
        locator = self._page(page_id)["locators"].get(locator_id)
        if locator is None:
            raise LocatorConfigurationError(
                f"页面 {page_id!r} 未定义定位器：{locator_id!r}"
            )
        return locator

    def _variables(
        self,
        page_id: str,
        page: Mapping[str, object],
    ) -> dict[str, dict[str, str]]:
        global_vars = self._resolve_variable_map(
            self._config.get("vars", {}),
            {"vars": {}, "page.vars": {}},
            f"vars ({page_id})",
            target_namespace="vars",
        )
        page_vars = self._resolve_variable_map(
            page.get("vars", {}),
            {"vars": global_vars, "page.vars": {}},
            f"pages.{page_id}.vars",
            target_namespace="page.vars",
        )
        return {"vars": global_vars, "page.vars": page_vars}

    def _resolve_variable_map(
        self,
        raw: object,
        variables: dict[str, dict[str, str]],
        description: str,
        *,
        target_namespace: str,
    ) -> dict[str, str]:
        if not isinstance(raw, Mapping):
            raise LocatorConfigurationError(f"{description} 必须是映射")
        resolved: dict[str, str] = {}
        pending = dict(raw)
        while pending:
            progressed = False
            for key, value in list(pending.items()):
                if not isinstance(key, str) or not isinstance(value, str):
                    raise LocatorConfigurationError(
                        f"{description} 的变量名和值必须是字符串"
                    )
                try:
                    resolved[key] = self._substitute(
                        value,
                        {
                            **variables,
                            target_namespace: {
                                **variables[target_namespace],
                                **resolved,
                            },
                        },
                    )
                except LocatorConfigurationError:
                    continue
                del pending[key]
                progressed = True
            if not progressed:
                raise LocatorConfigurationError(
                    f"{description} 存在未定义或循环变量：{sorted(pending)}"
                )
        return resolved

    def _interpolate(
        self,
        value: object,
        variables: dict[str, dict[str, str]],
        runtime_values: Mapping[str, object],
    ) -> object:
        if not isinstance(value, str):
            return value
        substituted = self._substitute(value, variables)
        try:
            return substituted.format(**runtime_values)
        except KeyError as exc:
            raise LocatorConfigurationError(
                f"定位器缺少运行时变量：{exc.args[0]!r}"
            ) from exc

    @staticmethod
    def _substitute(
        value: str,
        variables: Mapping[str, Mapping[str, str]],
    ) -> str:
        def replace(match: re.Match[str]) -> str:
            namespace, name = match.groups()
            try:
                return variables[namespace][name]
            except KeyError as exc:
                raise LocatorConfigurationError(
                    f"未定义配置变量：{match.group(0)}"
                ) from exc

        return _VARIABLE_PATTERN.sub(replace, value)
