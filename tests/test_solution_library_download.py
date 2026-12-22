"""不操作真实案例库，模拟资源分批写入和读取期间的变化。"""

import json
from types import SimpleNamespace

import pytest

from core import solution_library_resources as library


@pytest.fixture
def download(tmp_path, monkeypatch):
    paths = SimpleNamespace(solution_library_dir=tmp_path, mech_vision_version=(2, 2, 3))
    monkeypatch.setattr(library, "load_paths", lambda: paths)
    monkeypatch.setattr(library, "load_settings", lambda: SimpleNamespace(ui_language="fr"))
    group = {"group": [{"id": "demo", "name_fr": "Demo"}]}
    (tmp_path / "library_group.json").write_text(json.dumps(group), encoding="utf-8")
    resource = tmp_path / "online/resource_1"
    (resource / "config").mkdir(parents=True)
    (resource / "package.json").write_text('{"card_resource_pack_id": 1}', encoding="utf-8")
    clock = SimpleNamespace(now=0.0)
    clock.monotonic = lambda: clock.now
    clock.sleep = lambda seconds: setattr(clock, "now", clock.now + seconds)
    monkeypatch.setattr(library, "time", clock)
    return resource / "config/config_fr.json"


@pytest.mark.parametrize("content", [None, "", "{", "{}"])
def test_download_rejects_incomplete_localized_config(download, content):
    download.with_name("config_zh.json").write_text(
        '{"group":"demo","project_resource_translate_name":"fallback"}', encoding="utf-8"
    )
    if content is not None:
        download.write_text(content, encoding="utf-8")
    with pytest.raises(TimeoutError, match="未写入完成"):
        library.wait_for_downloaded_catalog(timeout=3)


def test_download_rechecks_files_changed_during_read(download, monkeypatch):
    def write_card(name):
        data = {"group": "demo", "project_resource_translate_name": name}
        download.write_text(json.dumps(data), encoding="utf-8")

    write_card("old")
    read_catalog = library.online_category_catalog

    def update_after_read():
        catalog = read_catalog()
        if catalog[0]["cards"] == ["old"]:
            write_card("updated")
        return catalog

    monkeypatch.setattr(library, "online_category_catalog", update_after_read)
    catalog = library.wait_for_downloaded_catalog(timeout=8)
    assert catalog[0]["cards"] == ["updated"]
    assert library.time.monotonic() >= 4
