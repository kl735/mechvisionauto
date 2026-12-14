# coding: utf-8
"""界面文案按语言读取，不启动 Mech-Vision。"""

import pytest

from core.settings_config import (
    SettingsConfig,
    SettingsConfigurationError,
    load_links,
)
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
    assert ui_label("light_source.window_title") == "光源管理"
    assert ui_label("light_source.menu.camera") == "相机助手(C)"
    assert ui_label("light_source.menu.tool") == "光源管理"
    assert ui_label("camera.menu.output") == "2D相机输出信号配置"
    assert ui_label("camera.output.window_title") == "2D相机输出信号配置"
    assert ui_label("camera.output.empty") == "暂无内容，请先选择相机"
    assert ui_label("camera.output.close") == "关闭"
    assert ui_label("camera.output.confirm") == "确认"
    assert ui_label("camera.delete_prefix") == "确定要删除相机"
    assert ui_label("global_variables.select_step_and_parameters") == (
        "选择步骤和参数"
    )
    assert ui_label("light_source.delete_message") == "确定要删除所选设备吗？"
    assert ui_label("light_source.max_message") == "支持添加最多16个光源设备。"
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
    assert ui_label("light_source.menu.camera") == "Camera(C)"
    assert ui_label("light_source.menu.tool") == "Light Source Management"
    assert ui_label("light_source.window_title") == "Light Source Management"
    assert ui_label("light_source.add_window_title") == "Add a Device"
    assert ui_label("light_source.rename_window_title") == "Rename"
    assert ui_label("light_source.empty_device") == "No device added yet"
    assert ui_label("light_source.empty_property") == "No content yet"
    assert ui_label("light_source.brand_label") == "Device brand"
    assert ui_label("light_source.name_label") == "Device name"
    assert ui_label("light_source.confirm") == "OK"
    assert ui_label("light_source.cancel") == "Cancel"
    assert ui_label("light_source.menu.rename") == "Rename"
    assert ui_label("light_source.menu.delete") == "Delete"
    assert ui_label("light_source.delete_confirm") == "Yes"
    assert ui_label("light_source.delete_cancel") == "No"
    assert ui_label("light_source.delete_message") == (
        "Are you sure you want to delete the selected device?"
    )
    assert ui_label("light_source.max_message") == (
        "Supports adding up to 16 light source devices."
    )
    assert ui_label("light_source.max_confirm_prefix") == "Ok"
    assert ui_label("light_source.name_exists") == "Name already exists."
    assert ui_label("light_source.name_empty") == "Name cannot be empty."
    assert ui_label("light_source.name_too_long") == (
        "The name length must not exceed 30 characters."
    )
    assert ui_label("camera.menu.manager") == "2D Camera Management"
    assert ui_label("camera.menu.output") == "2D Camera Output Signal Configuration"
    assert ui_label("camera.manager.window_title") == "2D Camera Management"
    assert ui_label("camera.manager.empty_list") == (
        "No camera added yet\nPlease add a camera first"
    )
    assert ui_label("camera.manager.no_camera") == "No camera connected"
    assert ui_label("camera.add.window_title") == "Add Camera"
    assert ui_label("camera.add.confirm") == "OK"
    assert ui_label("camera.message.yes") == "Yes"
    assert ui_label("camera.message.no") == "No"
    assert ui_label("camera.connect_prefix") == "Camera"
    assert ui_label("camera.connect_suffix") == "connected successfully."
    assert ui_label("camera.output.window_title") == (
        "2D Camera Output Signal Configuration"
    )
    assert ui_label("camera.output.empty") == (
        "No content yet\nPlease select a camera first"
    )
    assert ui_label("camera.output.select_camera") == "Select camera"
    assert ui_label("camera.output.tooltip") == (
        "Parameters cannot be configured for disconnected cameras."
    )
    assert ui_label("camera.output.camera_management") == "Camera management"
    assert ui_label("camera.output.trigger_order_tab") == "Project trigger order"
    assert ui_label("camera.output.output_tab") == "Output line configuration"
    assert ui_label("camera.output.select_projects") == (
        "Select the projects to trigger"
    )
    assert ui_label("camera.output.select_project") == "Select project"
    assert ui_label("camera.output.confirm") == "OK"
    assert ui_label("camera.output.cancel") == "Cancel"
    assert ui_label("camera.output.close") == "Close"
    assert ui_label("camera.output.connected") == "Connected"
    assert ui_label("camera.output.not_connected") == "Not connected"
    assert ui_label("camera.delete_prefix") == (
        "Are you sure you want to delete camera"
    )
    assert ui_label("main.project_list") == "Project List"
    assert ui_label("main.new_solution") == "New Solution"
    assert ui_label("main.new_solution_button") == "New solution"
    assert ui_label("global_variables.menu") == "Global Variable Management"
    assert ui_label("global_variables.window_title") == "Global Variable Management"
    assert ui_label("global_variables.add") == "Add a variable"
    assert ui_label("global_variables.default_mode") == "Single result"
    assert ui_label("global_variables.default_type") == "Matches data flow"
    assert ui_label("global_variables.select_step_and_parameters") == (
        "Select Step and Parameters"
    )
    assert ui_label("global_variables.delete_prefix") == (
        "Are you sure you want to delete global variable"
    )
    assert ui_label("deep_learning.menu") == "Deep Learning(D)"
    assert ui_label("deep_learning.tool") == (
        "Deep Learning Model Package Management Tool"
    )
    assert ui_label("deep_learning.window_title") == (
        "Deep Learning Model Package Management"
    )
    assert ui_label("deep_learning.step") == (
        "Deep Learning Model Package Inference"
    )
    assert ui_label("deep_learning.parameter") == "Model Manager Tool"
    assert ui_label("deep_learning.file_dialog") == "Select Files"
    assert ui_label("main.step_library") == "Step Library"
    assert ui_label("main.step_parameters") == "Step Parameters"
    assert ui_label("project_list.menu.close_solution") == "Close Solution"
    assert ui_label("project_list.menu.new_project") == "New Project"
    assert ui_label("welcome.library_title") == "Solution Library"
    assert ui_label("welcome.open_solution_dialog") == "Open Solution"
    assert ui_label("welcome.open_project_dialog") == "Open Project"
    assert ui_label("welcome.save_to_dialog") == "Save To"
    assert ui_label("welcome.toolbar_library") == "Create from Solution Library"
    assert ui_label("welcome.invalid_solution") == "Not a valid solution folder."
    assert ui_label("welcome.download_confirm") == "Confirm"
    assert ui_label("main.default_project") == "Project1"
    assert ui_text("welcome.headers.project") == [
        "Name",
        "Version",
        "Time modified",
        "Open in explorer",
    ]
    assert ui_label("welcome.category.application") == "Application templates"
    assert ui_label("solution.unsaved.discard") == "Discard"
    assert ui_label("solution.unsaved.temporary") == (
        "The solution is stored in a temporary directory. "
        "Do you want to save all the changes made to the solution and then close?"
    )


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


def test_docs_links_follow_english_language() -> None:
    links = load_links()
    assert "/en/" in links.step_help
    assert "/zh/" not in links.step_help
    assert "/en/" in links.help_links["有什么新功能？"]
    assert "{version}" in links.help_links["用户手册"]
    assert "/en/" in links.application_templates["有序工件上料"]
    assert "community.mech-mind.com.cn" in links.help_links["在线社区"]


def test_docs_links_follow_chinese_language(monkeypatch) -> None:
    monkeypatch.setenv("MECH_UI_LANGUAGE", "zh")
    SettingsConfig.clear_cache()
    links = load_links()
    assert "/zh/" in links.step_help
    assert "/en/" not in links.step_help
    assert "/zh/" in links.help_links["步骤参考指南"]
    assert "/zh/" in links.application_templates["单品类拆垛"]
