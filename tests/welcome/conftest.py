# coding: utf-8
"""欢迎页测试专用夹具。"""

import os
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

import pytest

from core.mech_vision_app import MechVisionApp, wait_for_main_window
from core.path_config import load_paths
from core.settings_config import load_settings
from pages.main_window_page import MainWindowPage
from pages.welcome.welcome_page import SolutionLibraryPanel, WelcomePage
from test_support.application import open_main_page, start_mech_vision
from test_support.solution_files import read_solution_steps
from test_support.solution_library_images import ServerResources, fetch_server_resources
from utils.ui_wait import wait_until


_LIBRARY_CACHE_ENV = "MECH_TEST_LIBRARY_SNAPSHOT_DIR"


def pytest_collection_finish(session):
    """隔离模式每个场景启动一个子进程，父进程只为本轮多条案例库用例共享临时 ZIP。"""
    if not session.config.option.ui_timeout or session.config.option.collectonly:
        return
    if sum("server_resources" in item.fixturenames for item in session.items) < 2:
        return
    cache = TemporaryDirectory(prefix="mv-library-")
    session.config.add_cleanup(cache.cleanup)
    patch = pytest.MonkeyPatch()
    patch.setenv(_LIBRARY_CACHE_ENV, cache.name)
    session.config.add_cleanup(patch.undo)


@pytest.fixture(scope="session")
def server_resources() -> ServerResources:
    paths = load_paths()
    print(
        f"案例库基线：version={paths.mech_vision_version_text}，"
        f"language={load_settings().ui_language}，本地目录={paths.solution_library_dir}"
    )
    directory = os.environ.get(_LIBRARY_CACHE_ENV)
    return fetch_server_resources(Path(directory) if directory else None)


@pytest.fixture
def mech_app():
    """为每条欢迎页用例独立启动并清理 Mech-Vision。"""
    app = start_mech_vision()
    try:
        yield app
    finally:
        app.close()


@pytest.fixture
def main_page(mech_app) -> MainWindowPage:
    """提供本次用例的主窗口；程序已在主窗口时直接连接。"""
    return open_main_page(
        mech_app,
        reuse_existing_main_window=True,
    )


@pytest.fixture
def welcome_page(mech_app) -> WelcomePage:
    """提供已进入欢迎页的 Mech-Vision 欢迎页 Page。"""
    if mech_app.app is None:
        raise RuntimeError("Mech-Vision 尚未启动")
    return WelcomePage.attach(mech_app.app, timeout=30)


@pytest.fixture(scope="module")
def recent_project_dir(tmp_path_factory: pytest.TempPathFactory):
    """方案内的工程只会写入最近方案；用独立副本生成最近工程，模块结束时清理。"""
    paths = load_paths().welcome
    projects = read_solution_steps(paths.test_solution_dir)
    name = paths.test_vis_file.stem
    if name not in projects:
        name = next(iter(projects))
    source = paths.test_solution_dir / name
    with TemporaryDirectory(prefix="MVRecent_", dir=tmp_path_factory.getbasetemp()) as tmp:
        target = Path(tmp)
        shutil.copytree(source, target, dirs_exist_ok=True)
        (target / f"{name}.vis").rename(target / f"{target.name}.vis")
        yield target


def _restart_welcome(mech_app: MechVisionApp) -> WelcomePage:
    """只重启当前用例的进程，重新获取欢迎页控件。"""
    mech_app.close()
    mech_app.start()
    return WelcomePage.attach(mech_app.app, timeout=30)


@pytest.fixture
def welcome_page_with_recent_solution(mech_app, welcome_page: WelcomePage):
    """缺少指定方案时通过正常打开流程补齐，不依赖最近记录的顺序。"""
    directory = load_paths().welcome.test_solution_dir
    if not (directory / ".msoln").is_file():
        raise FileNotFoundError(f"测试方案文件不存在：{directory / '.msoln'}")
    welcome_page.recent.show_solutions()
    if directory.name not in welcome_page.recent.name_texts():
        welcome_page.open_solution_dialog().open_folder(directory)
        handle = wait_for_main_window(process_id=mech_app.app.process)
        main = MainWindowPage.attach(handle, timeout=60)
        wait_until(
            lambda: main.project_list.solution_name() == directory.name,
            timeout=30, description=f"准备最近方案：{directory}",
        )
        welcome_page = _restart_welcome(mech_app)
        welcome_page.recent.show_solutions()
    welcome_page.recent.row_by_name(directory.name)
    return welcome_page, directory.name


@pytest.fixture
def welcome_page_with_recent_data(
    mech_app, welcome_page_with_recent_solution, recent_project_dir: Path,
):
    """补齐最近工程并核对两条记录，返回时保持方案列表选中。"""
    page, solution_name = welcome_page_with_recent_solution
    project_name = recent_project_dir.name
    page.recent.show_projects()
    if project_name not in page.recent.name_texts():
        page.open_project_dialog().open_folder(recent_project_dir)
        handle = page.wait_for_project_main_window(mech_app.app.process)
        main = MainWindowPage.attach(handle, timeout=60)
        wait_until(
            lambda: project_name in main.project_list.project_names(),
            timeout=30, description=f"准备最近工程：{recent_project_dir}",
        )
        page = _restart_welcome(mech_app)
        page.recent.show_projects()
    page.recent.row_by_name(project_name)
    page.recent.show_solutions()
    page.recent.row_by_name(solution_name)
    return page, solution_name, project_name


@pytest.fixture
def library(welcome_page: WelcomePage) -> SolutionLibraryPanel:
    panel = welcome_page.create_from_library()
    try:
        yield panel
    finally:
        if panel.is_open():
            panel.back_to_welcome()


@pytest.fixture(autouse=True)
def skip_without_required_recent_solution(request):
    """requires_recent_solution 标记的用例，最近使用一个方案都没有时跳过。"""
    marker = request.node.get_closest_marker("requires_recent_solution")
    if marker is None:
        return
    welcome_page = request.getfixturevalue("welcome_page")
    if not welcome_page.exists(timeout=10):
        pytest.skip("欢迎页面未显示")
    if not welcome_page.recent.is_solutions_selected():
        pytest.skip("方案列表未选中")
    recent_names = [name for name in welcome_page.recent.name_texts() if name]
    if not recent_names:
        pytest.skip("最近使用中一个方案都没有")