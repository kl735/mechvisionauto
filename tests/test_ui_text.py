# coding: utf-8
"""界面文案按语言读取，不启动 Mech-Vision。"""

import pytest

from core.settings_config import SettingsConfig, SettingsConfigurationError
from core.ui_text import UiTextConfig, UiTextError, ui_label, ui_text
from pages.accuracy.accuracy_error_analysis_page import AccuracyErrorAnalysisPage


@pytest.fixture(autouse=True)
def _reset_ui_language(monkeypatch):
    monkeypatch.delenv("MECH_UI_LANGUAGE", raising=False)
    SettingsConfig.clear_cache()
    UiTextConfig.clear_cache()
    yield
    SettingsConfig.clear_cache()
    UiTextConfig.clear_cache()


def test_default_language_reads_english() -> None:
    assert ui_text("accuracy.window_title") == "Error Analysis"
    assert ui_label("accuracy.window_title") == "Error Analysis"
    assert AccuracyErrorAnalysisPage.window_title() == "Error Analysis"
    assert ui_label("accuracy.menu.toolbox") == "Toolkit(T)"
    assert ui_label("accuracy.menu.tool") == "Error Analysis Tool"


def test_env_selects_chinese(monkeypatch) -> None:
    monkeypatch.setenv("MECH_UI_LANGUAGE", "zh")
    SettingsConfig.clear_cache()
    assert ui_text("accuracy.window_title") == "误差分析"
    assert ui_label("accuracy.menu.toolbox") == "工具箱(T)"
    assert ui_text("accuracy.camera_home_cards") == ["检查相机内参"]
    recommendations = ui_text("accuracy.absolute_recommendations")
    assert recommendations[1] == (
        "1. 当通过前序步骤检测到的机器人绝对精度无法满足需求时，请优先联系机器人厂家进行精度校正。\n"
        "2. 若机器人厂家无法进行精度校正或校正后精度仍然无法满足要求，可尝试在不同位置制作不同的点云模板，或示教不同的抓取点，来补偿机器人绝对精度。"
    )


def test_env_selects_confirmed_english(monkeypatch) -> None:
    monkeypatch.setenv("MECH_UI_LANGUAGE", "en")
    SettingsConfig.clear_cache()
    assert ui_text("accuracy.window_title") == "Error Analysis"
    assert AccuracyErrorAnalysisPage.window_title() == "Error Analysis"
    assert ui_label("accuracy.menu.toolbox") == "Toolkit(T)"
    assert ui_label("accuracy.menu.tool") == "Error Analysis Tool"
    assert ui_label("accuracy.menu.python_package") == "Python Package Manager"
    assert ui_label("accuracy.confirm_button") == "OK"


def test_unknown_key_raises() -> None:
    with pytest.raises(UiTextError, match="未找到界面文案"):
        ui_text("accuracy.missing")


def test_empty_english_raises(monkeypatch) -> None:
    monkeypatch.setenv("MECH_UI_LANGUAGE", "en")
    SettingsConfig.clear_cache()
    with pytest.raises(UiTextError, match="accuracy.choice.expand.en"):
        ui_text("accuracy.choice.expand")


def test_env_selects_filled_english(monkeypatch, tmp_path) -> None:
    path = tmp_path / "ui_texts.yaml"
    path.write_text(
        "\n".join(
            (
                "schema_version: 1",
                "texts:",
                "  sample.title:",
                "    zh: 中文标题",
                "    en: English Title",
            )
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("MECH_UI_LANGUAGE", "en")
    SettingsConfig.clear_cache()
    assert ui_text("sample.title", texts_path=path) == "English Title"


def test_invalid_language_rejected(monkeypatch) -> None:
    monkeypatch.setenv("MECH_UI_LANGUAGE", "fr")
    SettingsConfig.clear_cache()
    with pytest.raises(SettingsConfigurationError, match="ui_language"):
        ui_text("accuracy.window_title")
