# coding: utf-8
"""深度学习模型管理工具（VIS_014176 ~ VIS_014187）自动化用例。

用例来源：自动化用例-01/深度学习模型管理工具-测试用例.xlsx
"""

import re
from urllib.parse import parse_qs, urlparse

import pytest
from pywinauto import keyboard

from core.ui_text import ui_label, ui_text
from pages.deeplearning.deep_learning_model_package_manager_page import (
    DeepLearningModelPackageManagerPage,
)
from pages.main_window_page import MainWindowPage
from utils.window_helper import wait_window_hidden

from .conftest import (
    MODEL_NAME,
    MODEL_PACKAGE_PATH,
    close_opened_manager,
    ensure_solution_open,
    open_dl_solution,
)


def assert_default_content(page: DeepLearningModelPackageManagerPage) -> None:
    """校验管理窗口默认内容：标题、按钮、表头、显存占用率。"""
    assert page.is_visible()
    assert page.title_label().window_text().strip() == ui_label(
        "deep_learning.window_title"
    )
    assert page.import_model_package_button().is_visible()
    assert page.import_model_package_button().is_enabled()
    assert page.open_cache_folder_button().is_visible()
    assert page.open_cache_folder_button().is_enabled()
    assert page.table_header_names() == ui_text("deep_learning.headers")
    memory_text = page.memory_usage_label().window_text().strip()
    assert re.fullmatch(
        ui_label("deep_learning.memory_pattern"),
        memory_text,
    ), f"显存占用率格式错误：{memory_text!r}"


@pytest.mark.ui_smoke
def test_VIS_014176(manager_page: DeepLearningModelPackageManagerPage) -> None:
    """从菜单栏进入：下拉菜单项可点击，窗口弹出且默认内容正确。"""
    # manager_page 夹具即通过“深度学习(D)”菜单打开
    assert_default_content(manager_page)


@pytest.mark.ui_regression
def test_VIS_014177(main_page: MainWindowPage) -> None:
    """空白方案中新建深度学习推理 Step，从步骤参数“模型包管理工具”进入。

    不加载方案：拖入的 Step 处于选中状态，步骤参数已直接可用，
    无需在画布上定位；结束时撤销，以免影响后续用例。
    """
    main_page.add_step(
        ui_label("deep_learning.step"),
        ui_label("deep_learning.parameter"),
    )
    try:
        close_opened_manager(main_page)
        value_item = main_page.step_param_value_item(
            ui_label("deep_learning.parameter")
        )
        rect = value_item.rectangle()
        value_item.click_input(
            coords=(round(rect.width() * 0.1), rect.height() // 2)
        )
        page = DeepLearningModelPackageManagerPage.wait_for_open(
            main_page.handle,
            timeout=10,
        )
        try:
            assert_default_content(page)
        finally:
            page.close()
    finally:
        main_page.undo_last_change(ui_label("deep_learning.parameter"))


@pytest.mark.ui_regression
def test_VIS_014178(main_page: MainWindowPage) -> None:
    """关闭方案后，“深度学习(D)”菜单中的“模型包管理工具”不可点击。

    启动后的空白方案无法通过“关闭方案”关闭，因此先打开方案再关闭。
    """
    close_opened_manager(main_page)
    open_dl_solution(main_page)
    project_list = main_page.project_list
    solution_menu = project_list.open_solution_menu(project_list.solution_name())
    solution_menu.click_item(ui_label("project_list.menu.close_solution"))
    main_page.focus()
    try:
        menu_item = main_page.title_bar.popup_menu_item(
            ui_label("deep_learning.menu"),
            ui_label("deep_learning.tool"),
        )
        assert menu_item.is_visible()
        assert not menu_item.is_enabled(), (
            "关闭方案后“模型包管理工具”应不可点击"
        )
    finally:
        keyboard.send_keys("{ESC}")
        # 恢复到空白方案，避免后续不依赖方案的用例处于无方案状态
        ensure_solution_open(main_page)


@pytest.mark.ui_regression
def test_VIS_014179(
    dl_main_page: MainWindowPage,
    manager_page: DeepLearningModelPackageManagerPage,
) -> None:
    """已添加模型包的方案打开管理窗口：显示已有模型。"""
    assert_default_content(manager_page)
    rows = manager_page.table_rows()
    assert MODEL_NAME in manager_page.model_names()
    model_row = next(row for row in rows if row[0] == MODEL_NAME)
    # 未迁移：模型包未在英文界面打开，类型、运行模式、硬件类型仍按方案里的原文比较。
    assert model_row[2] == "实例分割"
    assert model_row[3] == "共享模式"
    assert model_row[4] == "GPU（默认）"


@pytest.mark.ui_smoke
def test_VIS_014180(manager_page: DeepLearningModelPackageManagerPage) -> None:
    """运行模式表头提示文案。"""
    tip = manager_page.header_tip(ui_label("deep_learning.operation_mode"))
    for phrase in ui_text("deep_learning.operation_mode_phrases"):
        assert phrase in tip, f"运行模式提示应包含 {phrase!r}，实际 {tip!r}"


@pytest.mark.ui_smoke
def test_VIS_014181(manager_page: DeepLearningModelPackageManagerPage) -> None:
    """硬件类型表头提示文案。"""
    tip = manager_page.header_tip(ui_label("deep_learning.hardware_type"))
    for phrase in ui_text("deep_learning.hardware_phrases"):
        assert phrase in tip, f"硬件类型提示应包含 {phrase!r}，实际 {tip!r}"
    assert re.search(ui_label("deep_learning.hardware_duration"), tip), tip


@pytest.mark.ui_smoke
def test_VIS_014182(manager_page: DeepLearningModelPackageManagerPage) -> None:
    """模型效率表头提示文案。"""
    tip = manager_page.header_tip(ui_label("deep_learning.model_efficiency"))
    assert ui_label("deep_learning.efficiency_phrase") in tip


@pytest.mark.ui_smoke
def test_VIS_014183(manager_page: DeepLearningModelPackageManagerPage) -> None:
    """左上角提示文案。"""
    assert manager_page.download_tip_label().window_text().strip() == ui_label(
        "deep_learning.download_tip"
    )


@pytest.mark.ui_regression
def test_VIS_014184(manager_page: DeepLearningModelPackageManagerPage) -> None:
    """导入模型包：导入成功并在列表中显示模型包信息。"""
    assert MODEL_PACKAGE_PATH.is_file(), f"模型包不存在：{MODEL_PACKAGE_PATH}"
    # 导入源与方案内已有模型包同名，需先删除再导入
    manager_page.remove_model_if_exists(MODEL_NAME)
    before_count = len(manager_page.model_names())

    try:
        manager_page.import_model_package(MODEL_PACKAGE_PATH)
        manager_page.wait_for_model(MODEL_NAME, present=True, timeout=60)

        names = manager_page.model_names()
        assert names.count(MODEL_NAME) == 1
        assert len(names) == before_count + 1
        model_row = next(
            row for row in manager_page.table_rows() if row[0] == MODEL_NAME
        )
        assert model_row[1] != ""
        # 未迁移：模型包类型未在英文界面读到，仍按方案里的原文比较。
        assert model_row[2] == "实例分割"
    finally:
        # 失败时也要把方案原有的模型包恢复回缓存
        if not manager_page.has_model(MODEL_NAME):
            manager_page.import_model_package(MODEL_PACKAGE_PATH)
            manager_page.wait_for_model(MODEL_NAME, present=True, timeout=60)


@pytest.mark.ui_regression
def test_VIS_014185(manager_page: DeepLearningModelPackageManagerPage) -> None:
    """打开缓存文件夹：默认打开 C:\\TEMP\\dl_model_lib。"""
    path = manager_page.open_cache_folder()
    assert path.lower() == manager_page.EXPECTED_CACHE_FOLDER.lower()


@pytest.mark.ui_regression
def test_VIS_014186(manager_page: DeepLearningModelPackageManagerPage) -> None:
    """点击“下载中心”跳转到深度学习模型包下载页。"""
    url = manager_page.click_download_center()
    actual = urlparse(url)
    expected = urlparse(manager_page.DOWNLOAD_CENTER_URL)
    assert actual.netloc.lower() in {
        expected.netloc.lower(),
        "downloads.mech-mind.com",
    }, f"下载中心域名不符：期望 {expected.netloc!r}，实际 {url!r}"
    assert parse_qs(actual.query).get("tab") == parse_qs(expected.query).get(
        "tab"
    ), f"下载中心 tab 不符：期望 {manager_page.DOWNLOAD_CENTER_URL!r}，实际 {url!r}"


@pytest.mark.ui_smoke
def test_VIS_014187(manager_page: DeepLearningModelPackageManagerPage) -> None:
    """点击右上角关闭按钮正常关闭管理界面。"""
    handle = manager_page.handle
    manager_page.close_button().click_input()
    wait_window_hidden(handle, 10)
    assert not manager_page.is_visible()
