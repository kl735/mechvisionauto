"""案例库接口快照及本地资源校验。接口 ZIP 不解压到客户端目录。"""

import hashlib
import json
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path, PurePosixPath
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener
from zipfile import ZipFile

from core.path_config import load_paths
from core.settings_config import load_settings
from core.solution_library_resources import (
    card_display_order,
    library_group_path,
    online_resource_dirs,
    parse_version,
)


_CARD_INFO_URL = "http://support.mech-mind.net:9999/card_info"
_MAX_RESPONSE = 64 * 1024 * 1024


@dataclass(frozen=True)
class CardCover:
    pack_id: int
    group: tuple[str, ...]
    name: str
    png: bytes
    visible: bool


@dataclass(frozen=True)
class ServerResources:
    language: str
    files: dict[str, bytes]
    covers: dict[int, CardCover]

    def config(self, pack_id: int) -> dict:
        return json.loads(self.files[f"resource_{pack_id}/config/config_{self.language}.json"])

    def ordered_cover_groups(self) -> dict[tuple[str, ...], list[CardCover]]:
        """按服务端分类路径分组，使用与文本用例相同的展示规则，保留同名资源。"""
        groups: dict[tuple[str, ...], list[CardCover]] = {}
        for cover in self.covers.values():
            if cover.visible:
                groups.setdefault(cover.group, []).append(cover)

        def display_order(cover: CardCover) -> tuple[int, int]:
            difficulty = self.config(cover.pack_id).get("difficulty_level") or ""
            return card_display_order(cover.group[0], difficulty, cover.pack_id)

        for covers in groups.values():
            covers.sort(key=display_order)
        return groups


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _request_archive(version: str, language: str) -> bytes:
    query = urlencode({"version": version, "language": language, "soft": "vision"})
    request = Request(
        f"{_CARD_INFO_URL}?{query}",
        data=json.dumps({"group": {"update_time": "0"}, "cards": []}).encode(),
        headers={"Content-Type": "application/json"},
    )
    with build_opener(_NoRedirect).open(request, timeout=30) as response:
        data = response.read(_MAX_RESPONSE + 1)
    if len(data) > _MAX_RESPONSE:
        raise ValueError(f"案例库响应超过 {_MAX_RESPONSE} 字节：{query}")
    return data


def fetch_server_resources(cache_dir: Path | None = None) -> ServerResources:
    """按 EXE 版本和测试语言请求空清单；只在同一轮串行 pytest 中共享有效快照。"""
    paths = load_paths()
    number = paths.mech_vision_version_text
    language = load_settings().ui_language
    cached = cache_dir / f"vision-{number}-{language}.zip" if cache_dir else None
    data = cached.read_bytes() if cached and cached.is_file() else _request_archive(number, language)
    with ZipFile(BytesIO(data)) as archive:
        if sum(entry.file_size for entry in archive.infolist()) > 2 * _MAX_RESPONSE:
            raise ValueError("案例库压缩包展开后超过大小限制")
        files = {}
        for entry in archive.infolist():
            if entry.is_dir():
                continue
            path = entry.filename.replace("\\", "/")
            if path in files or not entry.file_size:
                raise ValueError(f"服务端返回重复文件或空文件：{path}")
            files[path] = archive.read(entry)

    if not json.loads(files["library_group.json"])["group"]:
        raise ValueError("服务端没有返回案例库分组")
    covers = {}
    resources = ServerResources(language, files, covers)
    for path in files:
        if not path.endswith("/package.json"):
            continue
        folder = PurePosixPath(path).parent
        package = json.loads(files[path])
        pack_id = int(package["card_resource_pack_id"])
        if pack_id in covers or str(folder) != f"resource_{pack_id}" or not package["update_time"]:
            raise ValueError(f"服务端案例包编号、路径或更新时间异常：{pack_id}，{path}")
        config = resources.config(pack_id)
        covers[pack_id] = CardCover(
            pack_id=pack_id,
            group=tuple(part.strip() for part in config["group"].split(",")),
            name=config["project_resource_translate_name"].strip(),
            png=files[f"{folder}/icon/background.png"],
            visible=parse_version(config.get("min_version")) <= paths.mech_vision_version,
        )
    if not covers:
        raise ValueError(f"服务端没有返回任何案例封面：{number}，{language}")
    if cached and not cached.exists():
        pending = cached.with_suffix(".tmp")
        pending.write_bytes(data)
        pending.replace(cached)
    return resources


def _local_files() -> dict[str, Path]:
    group = library_group_path()
    files = {group.name: group} if group.is_file() else {}
    for directory in online_resource_dirs():
        for path in directory.rglob("*"):
            if path.is_file():
                files[path.relative_to(directory.parent).as_posix()] = path
    return files


def resource_differences(server: ServerResources) -> list[str]:
    """核对完整清单、所有语言 JSON（包括包编号和时间）及 PNG 原始字节。"""
    local = _local_files()
    errors = [f"缺失 {key}" for key in sorted(server.files.keys() - local.keys())]
    errors.extend(f"多余 {key}" for key in sorted(local.keys() - server.files.keys()))
    for key in sorted(server.files.keys() & local.keys()):
        actual = local[key].read_bytes()
        expected = server.files[key]
        if key.endswith(".json"):
            reference = json.loads(expected)
            try:
                if json.loads(actual) == reference:
                    continue
            except (ValueError, UnicodeError):
                errors.append(f"无效 JSON {key}")
                continue
        elif actual == expected:
            continue
        errors.append(f"内容不同 {key}")
    return errors


def check_downloaded_resources(server: ServerResources) -> None:
    errors = resource_differences(server)
    if errors:
        raise AssertionError(f"案例库与接口快照存在 {len(errors)} 处差异：\n" + "\n".join(errors[:20]))


def collect_resource_snapshot() -> dict[str, tuple[str, int]]:
    """记录更新前后的文件内容摘要和时间，区分内容变化与仅重写文件。"""
    return {
        key: (hashlib.sha256(path.read_bytes()).hexdigest(), path.stat().st_mtime_ns)
        for key, path in _local_files().items()
    }
