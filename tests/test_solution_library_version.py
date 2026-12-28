"""仅在临时安装目录和公共目录中验证版本切换、筛选和数据保护。"""

import json
from dataclasses import replace
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import pytest
import win32api

from core import path_config, solution_library_resources as library
from core.path_config import PathConfig, PathConfigurationError, load_paths
from core.settings_config import load_settings
from test_support import solution_library_images as images
from test_support.case_data import protect_data


@pytest.fixture
def installations(tmp_path, monkeypatch):
    monkeypatch.setattr(PathConfig, "_cache", {})
    monkeypatch.delenv("SOLUTION_LIBRARY_DIR", raising=False)
    monkeypatch.setattr(path_config, "_public_documents", lambda: tmp_path)
    versions = {}

    def install(folder, patch):
        exe = tmp_path / folder / "mmind_vision.exe"
        exe.parent.mkdir()
        exe.touch()
        versions[exe] = {"FileVersionMS": (2 << 16) | 2, "FileVersionLS": (patch << 16) | 37}
        directory = tmp_path / f"Mech-Mind/Mech-Vision-2.2.{patch}/resource/solution_library"
        return exe, directory

    old = install("old", 3)
    new = install("new", 4)
    monkeypatch.setattr(win32api, "GetFileVersionInfo", lambda exe, key: versions[Path(exe)])
    monkeypatch.setenv("MECH_VISION_EXE", str(new[0]))
    return old, new


def test_application_template_docs_use_current_language(tmp_path, monkeypatch):
    folder = tmp_path / "resource_89"
    config = folder / "config"
    config.mkdir(parents=True)
    monkeypatch.setattr(library, "online_resource_dirs", lambda: [folder])
    settings = replace(load_settings(), ui_language="vi")
    monkeypatch.setattr(library, "load_settings", lambda: settings)
    (config / "config_zh.json").write_text(json.dumps({
        "project_resource_translate_name": "模板", "docs_url": "https://example.org/zh/",
    }), encoding="utf-8")
    with pytest.raises(FileNotFoundError):
        library.application_template_info("模板")
    local = config / "config_vi.json"
    card = {"project_resource_translate_name": "Mẫu"}
    local.write_text(json.dumps(card), encoding="utf-8")
    with pytest.raises(KeyError, match="docs_url"):
        library.application_template_info("模板")
    for url, expected in [(None, False), ("https://example.org/vi/", True)]:
        local.write_text(json.dumps({**card, "docs_url": url}), encoding="utf-8")
        assert library.application_template_info("模板") == ("Mẫu", expected)


def test_version_switch_uses_matching_request_cache_and_library(installations, tmp_path, monkeypatch):
    """同一轮切换 EXE，空的安装目录不能抢占公共目录，也不能复用上一版 ZIP。"""
    (legacy_exe, _), (modern_exe, public) = installations
    legacy = legacy_exe.parent / "resource/vision/solution_library"
    (modern_exe.parent / "resource/vision/solution_library").mkdir(parents=True)
    monkeypatch.setattr(
        path_config, "_file_version",
        lambda exe: (2, 1, 2) if exe == legacy_exe else (2, 2, 4),
    )
    language = load_settings().ui_language
    requests = []

    def archive(version, lang):
        requests.append((version, lang))
        directory = {"2.1.2": legacy, "2.2.4": public}[version]
        output = BytesIO()
        with ZipFile(output, "w") as zip_file:
            zip_file.write(directory / "library_group.json", "library_group.json")
            for path in (directory / "online").rglob("*"):
                if path.is_file():
                    zip_file.write(path, path.relative_to(directory / "online"))
        return output.getvalue()

    monkeypatch.setattr(images, "_request_archive", archive)
    for directory, pack_id in ((legacy, 1), (public, 2)):
        package = directory / "online" / f"resource_{pack_id}"
        (package / "config").mkdir(parents=True)
        (package / "icon").mkdir()
        (directory / "library_group.json").write_text('{"group":[{"id":"base"}]}')
        (package / "package.json").write_text(json.dumps({
            "card_resource_pack_id": pack_id, "update_time": "123",
        }))
        (package / "config" / f"config_{language}.json").write_text(json.dumps({
            "project_resource_translate_name": str(pack_id), "group": "base",
        }))
        (package / "icon/background.png").write_bytes(bytes([pack_id]))

    for exe, directory, other in (
        (legacy_exe, legacy, public), (modern_exe, public, legacy), (legacy_exe, legacy, public),
    ):
        monkeypatch.setenv("MECH_VISION_EXE", str(exe))
        PathConfig.clear_cache()
        assert load_paths().solution_library_dir == directory
        server = images.fetch_server_resources(tmp_path)
        images.check_downloaded_resources(server)
        with protect_data({"online"}, tmp_path, {}):
            library.clear_online_resources()
            assert load_paths().solution_library_dir == directory
            assert not (directory / "online").exists()
            assert (other / "online").is_dir()
        images.check_downloaded_resources(server)
    assert requests == [("2.1.2", language), ("2.2.4", language)]


def test_cover_order_uses_group_difficulty_and_id_not_archive_order_or_name():
    teaching = ("0ef25f24-c3ff-4a2e-8f62-1dd63e192ff8", "example")
    application = ("application",)
    server = images.ServerResources("zh", {}, {})
    for pack_id, group, difficulty in [
        (7, teaching, "professional"),
        (5, teaching, "beginner"),
        (9, application, "beginner"),
        (2, teaching, "beginner"),
        (3, application, "professional"),
        (6, teaching, "intermediate"),
    ]:
        server.files[f"resource_{pack_id}/config/config_zh.json"] = json.dumps(
            {"difficulty_level": difficulty}
        ).encode()
        server.covers[pack_id] = images.CardCover(pack_id, group, "同名", b"png", True)
    server.covers[1] = images.CardCover(1, teaching, "不兼容", b"png", False)

    groups = server.ordered_cover_groups()
    assert [card.pack_id for card in groups[teaching]] == [2, 5, 6, 7]
    assert [card.pack_id for card in groups[application]] == [3, 9]


def test_two_initialized_libraries_stop_before_cleanup(installations):
    _, (exe, public) = installations
    bundled = exe.parent / "resource/vision/solution_library"
    for directory in (public, bundled):
        (directory / "online").mkdir(parents=True)
        (directory / "library_group.json").write_text('{"group":[]}')
    with pytest.raises(PathConfigurationError, match="两个已初始化"):
        library.clear_online_resources()
    assert (public / "online").is_dir() and (bundled / "online").is_dir()


def test_exe_controls_library_and_min_version(installations, monkeypatch):
    language = load_settings().ui_language
    name = f"name_{language}"
    groups = [
        {"id": "base", name: "base"},
        {"id": "new", name: "new", "min_version": 224, "subgroup": [
            {"id": "now", name: "now", "min_version": "2.2.4"},
            {"id": "later", name: "later", "min_version": 225},
        ]},
    ]
    for patch, (exe, directory) in enumerate(installations, start=3):
        monkeypatch.setenv("MECH_VISION_EXE", str(exe))
        PathConfig.clear_cache()
        directory.mkdir(parents=True)
        (directory / "library_group.json").write_text(json.dumps({"group": groups}))
        for minimum in (223, 224, 225):
            card = directory / "online" / f"resource_{minimum}"
            (card / "config").mkdir(parents=True)
            (card / "package.json").write_text(json.dumps({"card_resource_pack_id": minimum}))
            (card / "config" / f"config_{language}.json").write_text(json.dumps({
                "group": "base", "min_version": minimum,
                "project_resource_translate_name": str(minimum),
            }))

        assert load_paths().mech_vision_version == (2, 2, patch)
        assert library.library_group_path() == directory / "library_group.json"
        catalog = library.online_category_catalog()
        assert [g["id"] for g in catalog] == (["base"] if patch == 3 else ["base", "new"])
        assert catalog[0]["cards"] == (["223"] if patch == 3 else ["223", "224"])
        if patch == 4:
            assert [g["id"] for g in catalog[1]["subgroups"]] == ["now"]


def test_backup_clear_and_restore_only_active_version(installations, tmp_path):
    (_, old), (_, new) = installations
    for directory in (old, new):
        (directory / "online").mkdir(parents=True)
        (directory / "online/card").write_bytes(b"before")
        (directory / "library_group.json").write_bytes(b"original")
    assert load_paths().solution_library_dir == new
    with protect_data({"library_group", "online"}, tmp_path, {}):
        library.clear_online_resources()
        library.library_group_path().write_bytes(b"changed")
        assert not (new / "online").exists()
        assert (old / "online/card").read_bytes() == b"before"
        assert (old / "library_group.json").read_bytes() == b"original"
    assert (new / "online/card").read_bytes() == b"before"
    assert (new / "library_group.json").read_bytes() == b"original"


@pytest.mark.parametrize("problem", ["missing_library", "wrong_override", "missing_exe", "no_version"])
def test_invalid_version_or_directory_stops_before_cleanup(
    installations, tmp_path, monkeypatch, problem
):
    (_, old), (exe, new) = installations
    (old / "online").mkdir(parents=True)
    (old / "online/card").touch()
    if problem != "missing_library":
        (new / "online").mkdir(parents=True)
        (new / "library_group.json").write_text('{"group":[]}')
    if problem == "wrong_override":
        monkeypatch.setenv("SOLUTION_LIBRARY_DIR", str(old))
    elif problem == "missing_exe":
        exe.unlink()
    elif problem == "no_version":
        monkeypatch.setattr(win32api, "GetFileVersionInfo", lambda exe, key: {})

    with pytest.raises(PathConfigurationError):
        library.clear_online_resources()
    with pytest.raises(PathConfigurationError):
        with protect_data({"online"}, tmp_path, {}):
            pytest.fail("未校验版本就开始运行用例")
    assert (old / "online/card").exists()
    assert (new / "online").exists() == (problem != "missing_library")
    assert not list(tmp_path.rglob(".mv-backup-*"))
    with protect_data({"temp_solution"}, tmp_path, {}):
        pass
