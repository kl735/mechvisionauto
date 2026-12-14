# coding: utf-8
"""深度学习模型管理工具用例的公共夹具。"""

import time

import pytest

from pages.deeplearning.deep_learning_model_package_manager_page import (
    DeepLearningModelPackageManagerPage,
)
from pages.main_window_page import MainWindowPage
from services import VisionSdkClient
from test_support.application import open_main_page, start_mech_vision
from core.path_config import load_paths
from core.settings_config import load_settings
from core.ui_text import ui_text

SOLUTION_DIR = load_paths().deep_learning.solution_dir
SOLUTION_PATH = SOLUTION_DIR / ".msoln"
# 未迁移：方案文件未在英文界面打开，工程名仍按保存的原文比较。
PROJECT_NAME = "工程1"
MODEL_PACKAGE_PATH = (
    SOLUTION_DIR / load_settings().deep_learning.model_package_file
)
MODEL_NAME = MODEL_PACKAGE_PATH.stem

def expected_headers() -> list[str]:
    """返回当前语言下的模型包表头。"""
    value = ui_text("deep_learning.headers")
    return list(value) if isinstance(value, list) else [str(value)]


@pytest.fixture
def mech_app():
    """为每条深度学习模型包用例独立启动并清理 Mech-Vision。"""
    app = start_mech_vision()
    try:
        yield app
    finally:
        app.close()


@pytest.fixture
def main_page(mech_app) -> MainWindowPage:
    """新建空白方案并返回本用例所属的主窗口。"""
    return open_main_page(mech_app)


def close_opened_manager(main_page: MainWindowPage) -> None:
    """关闭上一次测试可能遗留的模型包管理窗口。"""
    try:
        page = DeepLearningModelPackageManagerPage.wait_for_open(
            main_page.handle,
            timeout=0.5,
        )
        page.close()
    except TimeoutError:
        pass


def open_dl_solution(main_page: MainWindowPage) -> None:
    """打开包含深度学习 Step 的方案并选中工程1。"""
    assert SOLUTION_PATH.is_file(), f"方案不存在：{SOLUTION_PATH}"

    with VisionSdkClient() as sdk:
        sdk.open_solution(SOLUTION_DIR)
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        if main_page.project_list.item(PROJECT_NAME).exists(timeout=0.2):
            break
        time.sleep(0.3)
    else:
        raise TimeoutError(f"工程列表中未出现方案：{SOLUTION_PATH.name}")

    main_page.project_list.select(PROJECT_NAME)


def is_dl_solution_open(main_page: MainWindowPage) -> bool:
    """当前打开的方案是否就是包含深度学习 Step 的方案。"""
    try:
        return main_page.project_list.solution_name() == SOLUTION_DIR.name
    except RuntimeError:
        return False


@pytest.fixture
def dl_main_page(main_page: MainWindowPage) -> MainWindowPage:
    """提供已打开深度学习方案的主窗口；只有前置条件需要方案的用例才依赖它。

    若当前已是该方案（例如前面的用例加载过），不会重复加载。
    """
    if not is_dl_solution_open(main_page):
        open_dl_solution(main_page)
    return main_page


def ensure_solution_open(main_page: MainWindowPage) -> None:
    """确保主窗口处于已打开方案的状态；没有方案时新建一个空白方案。"""
    try:
        main_page.project_list.solution_name()
        return
    except RuntimeError:
        pass
    main_page.create_empty_solution_in_editor()
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        try:
            main_page.project_list.solution_name()
            return
        except RuntimeError:
            time.sleep(0.3)
    raise TimeoutError("新建空白方案后工程列表中仍未出现方案")


@pytest.fixture
def manager_page(main_page: MainWindowPage) -> DeepLearningModelPackageManagerPage:
    """打开模型包管理窗口，结束后关闭。

    用例前置条件只要求“打开深度学习模型包管理”，因此不主动加载方案，
    在当前方案下打开；没有方案时该菜单项置灰，需先新建空白方案。
    """
    ensure_solution_open(main_page)
    close_opened_manager(main_page)
    main_page.focus()
    page = main_page.title_bar.open_deep_learning_model_package_manager()
    yield page
    if page.is_visible():
        page.close()
