# coding: utf-8
"""管理当前启动版本的案例库分组配置和在线资源缓存。"""

from __future__ import annotations

import json
import os
import shutil
import stat
import time
import uuid
from pathlib import Path

from core.path_config import load_paths
from core.settings_config import load_settings


# 教学示例的分类 ID 跨语言不变。
_TEACHING_CATEGORY_ID = "0ef25f24-c3ff-4a2e-8f62-1dd63e192ff8"
DIFFICULTY_ORDER = {
    "beginner": 0,
    "intermediate": 1,
    "professional": 2,
}


def _remove_readonly(func, path, _exc_info) -> None:
    os.chmod(path, stat.S_IWRITE)
    func(path)


def library_group_path() -> Path:
    """在访问分组文件前校验启动版本对应的案例库。"""
    return load_paths().solution_library_dir / "library_group.json"


def clear_online_resources() -> None:
    """删除本地 online 目录，不影响 library_group.json。"""
    online = load_paths().solution_library_dir / "online"
    if online.exists():
        shutil.rmtree(online, onexc=_remove_readonly)


def online_resource_dirs() -> list[Path]:
    """返回 online 下的 resource_* 目录。"""
    online = load_paths().solution_library_dir / "online"
    if not online.is_dir():
        return []
    return sorted(
        path
        for path in online.iterdir()
        if path.is_dir() and path.name.startswith("resource_")
    )


def count_online_resources() -> int:
    """返回已下载的 online 资源目录数量。"""
    return len(online_resource_dirs())


def _download_snapshot() -> dict[Path, tuple[int, int]]:
    """记录分组及每个包的文件大小和修改时间，不能只看目录数量。"""
    resources = online_resource_dirs()
    if not resources:
        raise ValueError("online 中尚无 resource_* 资源目录")
    files = {library_group_path()}
    language = load_settings().ui_language
    for directory in resources:
        # 下载验证要求本语言配置已落盘，不能把中文回退误认为下载完成。
        package_path = directory / "package.json"
        config_path = directory / "config" / f"config_{language}.json"
        package = _load_json(package_path)
        config = _load_json(config_path)
        if not isinstance(package, dict) or not package.get("card_resource_pack_id"):
            raise ValueError(f"缺少资源包编号：{package_path}")
        if not isinstance(config, dict) or not config.get("project_resource_translate_name"):
            raise ValueError(f"缺少卡片名称：{config_path}")
        files.update(path for path in directory.rglob("*") if path.is_file())
    snapshot = {}
    for path in files:
        info = path.stat()
        if not info.st_size:
            raise ValueError(f"文件仍为空：{path}")
        snapshot[path] = (info.st_size, info.st_mtime_ns)
    return snapshot


def wait_for_downloaded_catalog(timeout: float = 30) -> list[dict]:
    """界面结束下载后，等文件稳定并在读取前后核对快照，避免使用半写入的目录。"""
    deadline = time.monotonic() + timeout
    previous = None
    stable_since = 0.0
    reason = "尚未读取资源"
    while time.monotonic() < deadline:
        try:
            snapshot = _download_snapshot()
            if snapshot != previous:
                previous = snapshot
                stable_since = time.monotonic()
                reason = f"资源文件还在变化（{len(snapshot)} 个文件）"
            elif time.monotonic() - stable_since >= 2:
                catalog = online_category_catalog()
                if not any(c["cards"] or any(s["cards"] for s in c["subgroups"]) for c in catalog):
                    raise ValueError("当前版本没有可见的案例卡片")
                if snapshot == _download_snapshot():
                    return catalog
                reason = "读取分类和卡片期间文件发生变化"
                previous = None
        except (OSError, ValueError, KeyError) as exc:
            previous = None
            reason = str(exc)
        time.sleep(0.3)
    raise TimeoutError(f"{timeout} 秒内案例库未写入完成：{reason}")


def parse_version(value) -> tuple[int, ...]:
    """把卡片 min_version 转成可比较的版本元组。"""
    if value is None or value == "":
        return (0,)
    if isinstance(value, (int, float)):
        text = str(int(value))
        if len(text) == 3:
            return (int(text[0]), int(text[1]), int(text[2]))
        return (int(value),)
    parts: list[int] = []
    for item in str(value).split("."):
        digits = "".join(ch for ch in item if ch.isdigit())
        parts.append(int(digits) if digits else 0)
    return tuple(parts) if parts else (0,)


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _group_parts(group: str) -> tuple[str, ...]:
    return tuple(
        item.strip()
        for item in (group or "").split(",")
        if item.strip()
    )


def _display_name_key() -> str:
    """案例库分组在当前界面语言下使用的名称字段。"""
    return f"name_{load_settings().ui_language}"


def _display_name(item: dict) -> str:
    return str(item.get(_display_name_key()) or "").strip()


def _config_file(resource_dir: Path) -> Path:
    """卡片文案文件。当前语言没有对应文件时仍读中文配置。"""
    language = load_settings().ui_language
    preferred = resource_dir / "config" / f"config_{language}.json"
    if preferred.is_file():
        return preferred
    return resource_dir / "config" / "config_zh.json"


def library_categories() -> list[dict]:
    """读取 library_group.json，返回当前版本可见的一级/二级分类。"""
    data = _load_json(library_group_path())
    version = load_paths().mech_vision_version
    categories: list[dict] = []
    for group in data.get("group") or []:
        if parse_version(group.get("min_version")) > version:
            continue
        subgroups: list[dict] = []
        for sub in group.get("subgroup") or []:
            if parse_version(sub.get("min_version")) > version:
                continue
            subgroups.append(
                {
                    "id": sub["id"],
                    "name": _display_name(sub),
                }
            )
        categories.append(
            {
                "id": group["id"],
                "name": _display_name(group),
                "subgroups": subgroups,
            }
        )
    return categories


def remove_library_group(name: str) -> dict | None:
    """从 library_group.json 的 group 中删除指定中文分组。"""
    path = library_group_path()
    data = _load_json(path)
    groups = data.get("group") or []
    for index, group in enumerate(groups):
        if _display_name(group) != name:
            continue
        removed = groups.pop(index)
        path.write_text(
            json.dumps(data, ensure_ascii=False, indent=4),
            encoding="utf-8",
        )
        return removed
    return None


def rename_library_group(old_name: str, new_name: str) -> bool:
    """修改 library_group.json 中指定分组的中文名称。"""
    path = library_group_path()
    data = _load_json(path)
    for group in data.get("group") or []:
        if _display_name(group) != old_name:
            continue
        group[_display_name_key()] = new_name
        path.write_text(
            json.dumps(data, ensure_ascii=False, indent=4),
            encoding="utf-8",
        )
        return True
    return False


def rename_library_subgroup(
    group_name: str,
    old_name: str,
    new_name: str,
) -> bool:
    """修改指定一级分组下子分组的中文名称。"""
    path = library_group_path()
    data = _load_json(path)
    for group in data.get("group") or []:
        if _display_name(group) != group_name:
            continue
        for subgroup in group.get("subgroup") or []:
            if _display_name(subgroup) != old_name:
                continue
            subgroup[_display_name_key()] = new_name
            path.write_text(
                json.dumps(data, ensure_ascii=False, indent=4),
                encoding="utf-8",
            )
            return True
        return False
    return False


def add_library_subgroup(
    group_name: str,
    subgroup_name: str,
) -> str | None:
    """在指定一级分组下新增子分组，返回新分组 UUID。"""
    path = library_group_path()
    data = _load_json(path)
    for group in data.get("group") or []:
        if _display_name(group) != group_name:
            continue
        subgroups = group.setdefault("subgroup", [])
        if any(_display_name(item) == subgroup_name for item in subgroups):
            return None
        subgroup_id = str(uuid.uuid4())
        subgroups.append(
            {
                "id": subgroup_id,
                "name_zh": subgroup_name,
                "name_en": subgroup_name,
                "name_ja": subgroup_name,
                "name_ko": subgroup_name,
                "name_de": subgroup_name,
                "name_fr": subgroup_name,
                "name_es": subgroup_name,
                "name_it": subgroup_name,
                "name_pt": subgroup_name,
                "name_vi": subgroup_name,
                "introduction_zh": None,
                "introduction_en": None,
                "introduction_ja": None,
                "introduction_ko": None,
                "introduction_de": None,
                "introduction_fr": None,
                "introduction_es": None,
                "introduction_it": None,
                "introduction_pt": None,
                "introduction_vi": None,
                "features": [],
                "min_version": 200,
                "subgroup": [],
            }
        )
        path.write_text(
            json.dumps(data, ensure_ascii=False, indent=4),
            encoding="utf-8",
        )
        return subgroup_id
    return None


def remove_library_subgroup(
    group_name: str,
    subgroup_name: str,
) -> dict | None:
    """从指定一级分组中删除子分组，并返回被删除的数据。"""
    path = library_group_path()
    data = _load_json(path)
    for group in data.get("group") or []:
        if _display_name(group) != group_name:
            continue
        subgroups = group.get("subgroup") or []
        for index, subgroup in enumerate(subgroups):
            if _display_name(subgroup) != subgroup_name:
                continue
            removed = subgroups.pop(index)
            path.write_text(
                json.dumps(data, ensure_ascii=False, indent=4),
                encoding="utf-8",
            )
            return removed
        return None
    return None


def _visible_online_cards() -> list[dict]:
    cards: list[dict] = []
    version = load_paths().mech_vision_version
    for resource_dir in online_resource_dirs():
        config_path = _config_file(resource_dir)
        package_path = resource_dir / "package.json"
        if not config_path.is_file() or not package_path.is_file():
            continue
        config = _load_json(config_path)
        if parse_version(config.get("min_version")) > version:
            continue
        name = str(config.get("project_resource_translate_name") or "").strip()
        if not name:
            continue
        package = _load_json(package_path)
        cards.append(
            {
                "name": name,
                "pack_id": int(package.get("card_resource_pack_id") or 0),
                "difficulty": config.get("difficulty_level") or "",
                "group_parts": _group_parts(config.get("group", "")),
            }
        )
    return cards


def card_display_order(category_id: str, difficulty: str, pack_id: int) -> tuple[int, int]:
    """分类内的展示顺序与 ZIP 条目顺序无关；仅教学示例优先按难度排序。"""
    rank = DIFFICULTY_ORDER.get(difficulty, 99) if category_id == _TEACHING_CATEGORY_ID else 0
    return rank, pack_id


def _sorted_card_names(cards: list[dict]) -> list[str]:
    ordered = sorted(
        cards,
        key=lambda card: card_display_order(card["group_parts"][0], card["difficulty"], card["pack_id"]),
    )
    return [card["name"] for card in ordered]


def online_category_catalog() -> list[dict]:
    """按 library_group 结构汇总 online 中可见的分类、二级标题和方案名。"""
    buckets: dict[tuple[str, ...], list[dict]] = {}
    for card in _visible_online_cards():
        buckets.setdefault(card["group_parts"], []).append(card)

    catalog: list[dict] = []
    for category in library_categories():
        if category["subgroups"]:
            subgroups = []
            for sub in category["subgroups"]:
                names = _sorted_card_names(buckets.get((category["id"], sub["id"]), []))
                subgroups.append(
                    {
                        "id": sub["id"],
                        "name": sub["name"],
                        "cards": names,
                    }
                )
            catalog.append(
                {
                    "id": category["id"],
                    "name": category["name"],
                    "subgroups": subgroups,
                    "cards": [],
                }
            )
            continue
        catalog.append(
            {
                "id": category["id"],
                "name": category["name"],
                "subgroups": [],
                "cards": _sorted_card_names(buckets.get((category["id"],), [])),
            }
        )
    return catalog


def _card_name(resource_dir: Path) -> str:
    config_path = _config_file(resource_dir)
    if not config_path.is_file():
        return ""
    return str(
        _load_json(config_path).get("project_resource_translate_name") or ""
    ).strip()


def _find_card_dir(name: str) -> Path | None:
    for resource_dir in online_resource_dirs():
        config_dir = resource_dir / "config"
        if not config_dir.is_dir():
            continue
        known: set[str] = set()
        for path in config_dir.glob("config_*.json"):
            try:
                translated = str(
                    _load_json(path).get("project_resource_translate_name") or ""
                ).strip()
            except (OSError, json.JSONDecodeError):
                continue
            if translated:
                known.add(translated)
        if name in known:
            return resource_dir
    return None


def card_display_name(name: str) -> str:
    """把任意语言的卡片名换成当前界面上显示的名称。"""
    directory = _find_card_dir(name)
    return (_card_name(directory) or name) if directory else name


def application_template_info(name: str) -> tuple[str, bool]:
    """严格读取本语言的模板名和教程可用性，只有显式 null 表示无教程。"""
    directory = _find_card_dir(name)
    if directory is None:
        raise LookupError(f"未找到应用模板资源：{name}")
    path = directory / "config" / f"config_{load_settings().ui_language}.json"
    config = _load_json(path)
    title = config.get("project_resource_translate_name")
    if not isinstance(title, str) or not title.strip():
        raise ValueError(f"缺少应用模板名称：{path}")
    url = config["docs_url"]
    if url is not None and (not isinstance(url, str) or not url.strip()):
        raise ValueError(f"应用模板 docs_url 无效：{path}")
    return title.strip(), url is not None


def remove_online_card(name: str) -> str | None:
    """从 online 删除指定卡片，找不到则返回 None。

    名称可以是任意语言配置里的卡片名，删除的是同一份资源。
    """
    for resource_dir in online_resource_dirs():
        names = {_card_name(resource_dir)}
        config_dir = resource_dir / "config"
        if config_dir.is_dir():
            for path in config_dir.glob("config_*.json"):
                try:
                    translated = str(
                        _load_json(path).get("project_resource_translate_name")
                        or ""
                    ).strip()
                except (OSError, json.JSONDecodeError):
                    continue
                if translated:
                    names.add(translated)
        if name not in names:
            continue
        shutil.rmtree(resource_dir, onexc=_remove_readonly)
        return resource_dir.name
    return None