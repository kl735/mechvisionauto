"""仅在临时公共目录中验证版本切换、筛选和数据保护。"""

import json
from pathlib import Path

import pytest
import win32api

from core import path_config, solution_library_resources as library
from core.path_config import PathConfig, PathConfigurationError, load_paths
from core.settings_config import load_settings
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
