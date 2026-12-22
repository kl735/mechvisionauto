"""界面多语言配置回归。"""

import pytest

from core.locator_config import LocatorConfig
from core.settings_config import UI_LANGUAGES, SettingsConfig, load_links
from core.ui_text import UiTextConfig, ui_label, ui_text


@pytest.mark.parametrize("language", UI_LANGUAGES)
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
        elif language == "de":
            assert title == "Verwerfen"
            assert new_solution == "Neu Lösung"
            assert ui_label("main.new_solution") == "Neue Lösung"
        elif language == "es":
            assert title == "Discard"
            assert ui_label("solution.unsaved.save") == "Save"
            assert ui_label("solution.unsaved.cancel") == "Cancel"
            assert new_solution == "Nuevo solución"
            assert ui_label("main.new_solution") == "Nueva solución"
        elif language == "fr":
            assert title == "Ne pas tenir compte"
            assert ui_label("solution.unsaved.save") == "Enregistrer"
            assert ui_label("solution.unsaved.cancel") == "Annuler"
            assert new_solution == "Nouveau solution"
            assert ui_label("main.new_solution") == "Nouvelle solution"
        assert ui_label("solution.unsaved.temporary") != ui_label("solution.unsaved.saved")
    finally:
        SettingsConfig.clear_cache()


@pytest.mark.parametrize(
    ("language", "title"),
    [
        ("zh", "是(Y)"), ("en", "Yes"), ("ja", "はい(Y)"),
        ("ko", "예(Y)"), ("de", "Ja"), ("es", "Yes"), ("fr", "Oui"),
    ],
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


@pytest.mark.parametrize("language", UI_LANGUAGES)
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
        elif language == "de":
            assert (confirm, cancel) == ("Ja", "Nein")
        elif language == "es":
            assert (confirm, cancel) == ("Yes", "No")
            assert ui_label("accuracy.choice.yes") == "Sí"
        elif language == "fr":
            assert (confirm, cancel) == ("Oui", "Non")
    finally:
        SettingsConfig.clear_cache()


@pytest.mark.parametrize("language", UI_LANGUAGES)
def test_light_source_limit_confirm_prefix(monkeypatch, language):
    """上限弹窗的按钮前缀不包含变化的倒计时。"""
    monkeypatch.setenv("MECH_UI_LANGUAGE", language)
    SettingsConfig.clear_cache()
    try:
        prefix = ui_label("light_source.max_confirm_prefix")
        assert not any(char.isdigit() for char in prefix)
        if language in ("ja", "de"):
            assert prefix == "OK"
        elif language == "es":
            assert prefix == "Aceptar"
        elif language == "fr":
            assert prefix == "Ok"
    finally:
        SettingsConfig.clear_cache()


@pytest.mark.parametrize(
    ("language", "project_header"),
    [
        ("zh", "使用工程"),
        ("en", "Project name"),
        ("ja", "モデルを使用するプロジェクト"),
        ("ko", "프로젝트 이름"),
        ("de", "Projektname"),
        ("es", "Nombre del proyecto"),
        ("fr", "Nom du projet"),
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
    [
        ("zh", "确定"), ("en", "OK"), ("ja", "OK"),
        ("ko", "확인"), ("de", "OK"), ("es", "OK"), ("fr", "OK"),
    ],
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


@pytest.mark.parametrize("language", UI_LANGUAGES)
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


@pytest.mark.parametrize(
    ("language", "welcome_title", "model_manager"),
    [
        ("de", "Willkommen bei Mech-Vision", "Modellverwaltungstool"),
        ("es", "Bienvenido a Mech-Vision", "Herramienta de gestión de modelos"),
        ("fr", "Bienvenue à Mech-Vision", "Outil de gestion de modèles"),
    ],
)
def test_catalog_and_international_download_links(
    monkeypatch, language, welcome_title, model_manager
):
    """检查整份文案及实机打开的两个国际站下载入口。"""
    monkeypatch.setenv("MECH_UI_LANGUAGE", language)
    SettingsConfig.clear_cache()
    try:
        for key in UiTextConfig.load():
            assert ui_text(key), key
        assert ui_label("welcome.window_title") == welcome_title
        assert ui_label("deep_learning.parameter") == model_manager
        links = load_links()
        assert links.download_center == "https://downloads.mech-mind.com/?tab=tab-dlmodels"
        assert links.camera_materials == "https://downloads.mech-mind.com/?tab=tab-aic-materials"
    finally:
        SettingsConfig.clear_cache()


def test_french_ui_controls_and_help_links(monkeypatch):
    """2.2.3 法语实机的按钮换行、无重音相机标签和社区链接。"""
    monkeypatch.setenv("MECH_UI_LANGUAGE", "fr")
    SettingsConfig.clear_cache()
    try:
        assert ui_label("welcome.create_from_library") == "Créer à partir de la \nbibliothèque de \nsolutions"
        assert ui_label("main.default_project") == "Projet1"
        assert ui_label("camera.manager.window_title") == "Gestion des cameras 2D"
        assert ui_label("camera.manager.serial_number") == "Numero de serie"
        # ui_label 会去除首尾空格，直接检查配置能否还原实机完整提示。
        texts = UiTextConfig.load()
        prefix = texts["camera.connect_prefix"]["fr"]
        suffix = texts["camera.connect_suffix"]["fr"]
        assert f"{prefix}192.0.2.1{suffix}" == "Caméra 192.0.2.1 connectée avec succès."
        assert ui_label("deep_learning.menu") == "Deep Learning(D)"
        assert ui_label("accuracy.menu.toolbox") == "Boîte à outils(T)"
        links = load_links()
        assert links.step_help == "https://docs.mech-mind.net/fr/home/latest/index.html"
        assert links.help_links["在线社区"] == "https://community.mech-mind.com/"
        assert links.help_links["视频教程"] == "https://community.mech-mind.com/t/topic/1002"
        assert links.help_links["问答反馈"] == "https://community.mech-mind.com/c/support/8"
    finally:
        SettingsConfig.clear_cache()


def test_spanish_ui_controls_and_help_links(monkeypatch):
    """2.2.3 西语界面的换行、标准按钮和社区入口以实际 UIA 为准。"""
    monkeypatch.setenv("MECH_UI_LANGUAGE", "es")
    SettingsConfig.clear_cache()
    try:
        assert ui_label("welcome.create_from_library") == "Crear desde la \nbiblioteca de \nsoluciones"
        assert ui_label("camera.add.confirm") == "OK"
        assert ui_label("camera.output.confirm") == "Aceptar"
        assert ui_label("deep_learning.menu") == "Aprendizaje profundo (D)"
        links = load_links()
        assert links.step_help == "https://docs.mech-mind.net/es/home/latest/index.html"
        assert links.help_links["在线社区"] == "https://community.mech-mind.com/"
        assert "视频教程" not in links.help_links
        assert "问答反馈" not in links.help_links
    finally:
        SettingsConfig.clear_cache()
