"""界面多语言配置回归。"""

import pytest

from core.locator_config import LocatorConfig
from core.settings_config import SettingsConfig
from core.ui_text import ui_label, ui_text


@pytest.mark.parametrize("language", ["zh", "en", "ja", "ko"])
def test_temporary_solution_action_names(monkeypatch, language):
    """关闭临时方案再新建时，按编辑区与弹窗的完整按钮名称定位。"""
    monkeypatch.setenv("MECH_UI_LANGUAGE", language)
    SettingsConfig.clear_cache()
    try:
        title = ui_label("solution.unsaved.discard")
        new_solution = ui_label("main.new_solution_button")
        assert len({
            ui_label("solution.unsaved.save"),
            ui_label("solution.unsaved.cancel"),
            title,
        }) == 3, "保存、取消和丢弃按钮必须能按名称区分"
        locators = LocatorConfig()
        assert locators.criteria("unsaved_solution_dialog", "button", title=title) == [
            {"title": title, "control_type": "Button"}
        ]
        assert locators.criteria(
            "main_window", "create_empty_solution", title=new_solution
        ) == [{"title": new_solution, "control_type": "Button"}]
        if language == "ja":
            assert title == "変更を破棄"
            assert new_solution == "ソリューションを新規作成"
        elif language == "ko":
            assert title == "무시"
            assert new_solution == "솔루션 새로 만들기"
            assert ui_label("main.new_solution") == "새로운 솔루션"
    finally:
        SettingsConfig.clear_cache()


@pytest.mark.parametrize(
    ("language", "title"),
    [("zh", "是(Y)"), ("en", "Yes"), ("ja", "はい(Y)"), ("ko", "예(Y)")],
)
def test_message_dialog_yes_button(monkeypatch, language, title):
    """全局变量删除框只匹配当前语言的“是”按钮，不跨语言查找。"""
    monkeypatch.setenv("MECH_UI_LANGUAGE", language)
    SettingsConfig.clear_cache()
    try:
        criteria = LocatorConfig().criteria(
            "message_dialog", "yes_button", title=ui_label("message_dialog.yes")
        )
        assert criteria == [{"title": title, "control_type": "Button"}]
    finally:
        SettingsConfig.clear_cache()


@pytest.mark.parametrize("language", ["zh", "en", "ja", "ko"])
def test_light_source_delete_button_names(monkeypatch, language):
    """删除确认框用 Name 区分按钮，韩语 UIA 名称包含快捷键后缀。"""
    monkeypatch.setenv("MECH_UI_LANGUAGE", language)
    SettingsConfig.clear_cache()
    try:
        confirm = ui_label("light_source.delete_confirm")
        cancel = ui_label("light_source.delete_cancel")
        assert confirm != cancel
        if language == "ko":
            assert (confirm, cancel) == ("예(Y)", "아니요(N)")
    finally:
        SettingsConfig.clear_cache()


@pytest.mark.parametrize("language", ["zh", "en", "ja", "ko"])
def test_light_source_limit_confirm_prefix(monkeypatch, language):
    """上限弹窗的按钮前缀不包含变化的倒计时。"""
    monkeypatch.setenv("MECH_UI_LANGUAGE", language)
    SettingsConfig.clear_cache()
    try:
        prefix = ui_label("light_source.max_confirm_prefix")
        assert not any(char.isdigit() for char in prefix)
        if language == "ja":
            assert prefix == "OK"
    finally:
        SettingsConfig.clear_cache()


@pytest.mark.parametrize(
    ("language", "project_header"),
    [
        ("zh", "使用工程"),
        ("en", "Project name"),
        ("ja", "モデルを使用するプロジェクト"),
        ("ko", "프로젝트 이름"),
    ],
)
def test_deep_learning_model_package_headers(monkeypatch, language, project_header):
    """模型包表格的 Project name 使用专属翻译，与其他窗口的工程名不同。"""
    monkeypatch.setenv("MECH_UI_LANGUAGE", language)
    SettingsConfig.clear_cache()
    try:
        headers = ui_text("deep_learning.headers")
        assert isinstance(headers, list) and len(headers) == 8
        assert headers[1] == project_header
    finally:
        SettingsConfig.clear_cache()


@pytest.mark.parametrize(
    ("language", "confirm_title"),
    [("zh", "确定"), ("en", "OK"), ("ja", "OK"), ("ko", "확인")],
)
def test_pose_validation_labels(monkeypatch, language, confirm_title):
    """校验按钮 Name 区分大小写，全零提示不能复用元素数量错误。"""
    monkeypatch.setenv("MECH_UI_LANGUAGE", language)
    SettingsConfig.clear_cache()
    try:
        assert ui_label("accuracy.pose_input_confirm_button") == confirm_title
        assert ui_label("accuracy.pose_zero_error") != ui_label("accuracy.pose_count_error")
    finally:
        SettingsConfig.clear_cache()


@pytest.mark.parametrize("language", ["zh", "en", "ja", "ko"])
def test_accuracy_instructions(monkeypatch, language):
    """各语言都应包含独立的固定抓取说明和完整的 EIH、ETH 步骤。"""
    monkeypatch.setenv("MECH_UI_LANGUAGE", language)
    SettingsConfig.clear_cache()
    try:
        assert ui_label("accuracy.fixed_grasp_repeatability_method") != ui_label(
            "accuracy.repeatability_method"
        )
        assert ui_label("accuracy.fixed_grasp_repeatability_operation_steps") != ui_label(
            "accuracy.repeatability_operation_steps"
        )
        for branch, count in (("eih", 5), ("eth", 4)):
            steps = ui_text(f"accuracy.{branch}_project_steps")
            assert len(steps) == count
            assert all(isinstance(step, list) and len(step) == 2 for step in steps)
        assert ui_label("accuracy.eih_operation_steps")
        assert len(ui_text("accuracy.eth_operation_steps")) == 3
        assert len(ui_text("accuracy.eth_recommendations")) == 2
    finally:
        SettingsConfig.clear_cache()
