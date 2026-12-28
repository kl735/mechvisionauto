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
        elif language in ("it", "pt", "vi"):
            assert title == "Discard"
            assert ui_label("solution.unsaved.save") == "Save"
            assert ui_label("solution.unsaved.cancel") == "Cancel"
            if language == "it":
                assert new_solution == "Nuovo soluzione"
                assert ui_label("main.new_solution") == "Nuova soluzione"
            elif language == "pt":
                assert new_solution == "Novo solução"
                assert ui_label("main.new_solution") == "Novo Solução"
            else:
                assert new_solution == "Tạo mới giải pháp"
                assert ui_label("main.new_solution") == "Giải pháp mới"
        assert ui_label("solution.unsaved.temporary") != ui_label("solution.unsaved.saved")
    finally:
        SettingsConfig.clear_cache()


@pytest.mark.parametrize(
    ("language", "title"),
    [
        ("zh", "是(Y)"), ("en", "Yes"), ("ja", "はい(Y)"),
        ("ko", "예(Y)"), ("de", "Ja"), ("es", "Yes"), ("fr", "Oui"),
        ("it", "Yes"), ("pt", "Yes"), ("vi", "Yes"),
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
        elif language == "it":
            assert (confirm, cancel) == ("Sì", "No")
        elif language == "pt":
            assert (confirm, cancel) == ("Yes", "No")
            assert ui_label("accuracy.choice.yes") == "Sim"
        elif language == "vi":
            assert (confirm, cancel) == ("Yes", "No")
            assert ui_label("accuracy.choice.yes") == "Có"
            assert ui_label("accuracy.choice.no") == "Không"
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
        if language in ("ja", "de", "it", "vi"):
            assert prefix == "OK"
        elif language == "es":
            assert prefix == "Aceptar"
        elif language in ("fr", "pt"):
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
        ("it", "Nome progetto"),
        ("pt", "Projeto nome"),
        ("vi", "Tên dự án"),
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
        ("it", "OK"), ("pt", "OK"), ("vi", "OK"),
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
        ("it", "Benvenuto in Mech-Vision", "Strumento gestione modelli"),
        ("pt", "Bem-vindo ao Mech-Vision", "Ferramenta de gerenciamento de pacotes de modelo"),
        ("vi", "Chào mừng đến Mech-Vision", "Công cụ quản lý mô hình"),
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


def test_vietnamese_ui_controls_and_help_links(monkeypatch):
    """越南语欢迎页的换行、相机提示拼接和社区入口。"""
    monkeypatch.setenv("MECH_UI_LANGUAGE", "vi")
    SettingsConfig.clear_cache()
    try:
        assert ui_label("welcome.create_from_library") == "Tạo từ thư viện giải \npháp"
        assert ui_label("camera.message.yes") == "Yes"
        assert ui_label("camera.message.no") == "No"
        texts = UiTextConfig.load()
        prefix = texts["camera.connect_prefix"]["vi"]
        suffix = texts["camera.connect_suffix"]["vi"]
        assert f"{prefix}192.0.2.1{suffix}" == "Camera 192.0.2.1 kết nối thành công."
        links = load_links()
        assert links.step_help == "https://docs.mech-mind.net/vi/home/latest/index.html"
        assert links.help_links["在线社区"] == "https://community.mech-mind.com/"
        assert "视频教程" not in links.help_links
        assert "问答反馈" not in links.help_links
    finally:
        SettingsConfig.clear_cache()


def test_portuguese_ui_controls_and_help_links(monkeypatch):
    """工程说明使用完整按钮名，输出信号窗口使用缩写。"""
    monkeypatch.setenv("MECH_UI_LANGUAGE", "pt")
    SettingsConfig.clear_cache()
    try:
        assert ui_label("welcome.create_from_library") == "Criar a partir da \nbiblioteca de \nsoluções"
        assert ui_label("camera.output.select_camera") == "Sel. câmera"
        assert ui_label("camera.message.yes") == "Yes"
        for key in ("repeatability_home_steps", "eih_project_steps", "eth_project_steps"):
            assert 'botão "Selecionar câmera"' in ui_text(f"accuracy.{key}")[0][1]
        links = load_links()
        assert links.step_help == "https://docs.mech-mind.net/pt/home/latest/index.html"
        assert links.help_links["在线社区"] == "https://community.mech-mind.com/"
        assert "视频教程" not in links.help_links
        assert "问答反馈" not in links.help_links
    finally:
        SettingsConfig.clear_cache()


def test_italian_ui_controls_and_help_links(monkeypatch):
    """2.2.3 意大利语界面的换行、动态连接消息和社区入口。"""
    monkeypatch.setenv("MECH_UI_LANGUAGE", "it")
    SettingsConfig.clear_cache()
    try:
        assert ui_label("welcome.create_from_library") == "Crea dalla libreria \nsoluzioni"
        assert ui_label("main.default_project") == "Progetto1"
        assert ui_label("accuracy.menu.toolbox") == "Strumenti(T)"
        assert ui_label("camera.output.select_camera") == "Seleziona fotocamera"
        assert ui_label("camera.message.yes") == "Yes"
        assert ui_label("accuracy.choice.yes") == "Sì"
        for key in ("repeatability_home_steps", "eih_project_steps", "eth_project_steps"):
            assert 'pulsante "Seleziona fotocamera"' in ui_text(f"accuracy.{key}")[0][1]
        texts = UiTextConfig.load()
        prefix = texts["camera.connect_prefix"]["it"]
        suffix = texts["camera.connect_suffix"]["it"]
        assert f"{prefix}192.0.2.1{suffix}" == "Telecamera 192.0.2.1 connessa con successo."
        links = load_links()
        assert links.step_help == "https://docs.mech-mind.net/it/home/latest/index.html"
        assert links.help_links["在线社区"] == "https://community.mech-mind.com/"
        assert "视频教程" not in links.help_links
        assert "问答反馈" not in links.help_links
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
