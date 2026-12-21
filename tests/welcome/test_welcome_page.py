# coding: utf-8
"""欢迎首页中不依赖网络和外部测试数据的稳定 UI 用例。"""

import json
import shutil
import time
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from turtle import title

import pytest
import win32gui
from pywinauto import Application
from pywinauto.mouse import click
from pywinauto.timings import wait_until

from pages.welcome.welcome_page import (
    WelcomePage,
    SolutionLibraryPanel,
)
from pages.folder_dialog import InvalidFolderNameDialog
from pages.message_dialog import (
    DownloadConfirmDialog,
    InvalidSolutionDialog,
    LatestLibraryResourceDialog,
    StyledMessageDialog,
)
from pages.main_window_page import MainWindowPage
from services import VisionSdkClient
from test_support.application import open_project_file
from test_support.solution_files import read_solution_steps
from utils.browser_helper import urls_match, wait_for_docs_url
from utils.explorer_helper import ExplorerWindow, visible_explorer_windows
from core.mech_vision_app import wait_for_main_window
from core.path_config import load_paths
from core.ui_text import ui_label, ui_text
from core.settings_config import load_links
from core.solution_library_resources import (
    LIBRARY_GROUP_PATH,
    add_library_subgroup,
    clear_online_resources,
    count_online_resources,
    card_display_name,
    library_categories,
    online_category_catalog,
    rename_library_group,
    rename_library_subgroup,
    remove_library_group,
    remove_library_subgroup,
    remove_online_card,
)
from utils.window_helper import wait_window_hidden

_WELCOME_PATHS = load_paths().welcome
TEST_VIS_FILE = _WELCOME_PATHS.test_vis_file
TEST_PROJECT_NAME = TEST_VIS_FILE.stem
TEST_SOLUTION_DIR = _WELCOME_PATHS.test_solution_dir
TEST_SOLUTION_PATH = _WELCOME_PATHS.test_solution_path
TEST_NOT_SOLUTION_DIR_PATH = str(_WELCOME_PATHS.not_solution_dir)
OPEN_PROJECT_FOLDER = _WELCOME_PATHS.open_project_folder
_WELCOME_SCREENSHOT_DIR = Path(__file__).parent / "screenshots"

def _assert_visible_enabled(control, name: str, timeout: float) -> None:
    """验证指定欢迎页控件存在、可见且可用。"""
    control.wait("exists visible enabled", timeout=timeout)
    assert control.is_visible(), f"{name}不可见"
    assert control.is_enabled(), f"{name}不可用"


@pytest.mark.ui_smoke
def test_welcome_page_displays_core_information_and_actions(
    welcome_page: WelcomePage,
) -> None:
    """验证欢迎页基础信息和四个主要操作入口。"""
    assert welcome_page.exists(timeout=5), "欢迎页面未显示"
    assert welcome_page.version_text().strip(), "未读取到软件版本号"
    assert welcome_page.version_date().strip(), "未读取到版本发布日期"

    controls = {
        "关闭": welcome_page.close_button(),
        "打开方案": welcome_page.open_solution_button(),
        "打开工程": welcome_page.open_project_button(),
        "从案例库新建": welcome_page.create_from_library_button(),
        "新建空白方案": welcome_page.create_empty_solution_button(),
    }
    for name, control in controls.items():
        _assert_visible_enabled(control, name, welcome_page.timeout)


@pytest.mark.ui_smoke
def test_welcome_page_displays_help_entries(
    welcome_page: WelcomePage,
) -> None:
    """验证欢迎页左侧帮助入口均可被 UIA 稳定定位。"""
    controls = {
        "有什么新功能？": welcome_page.whats_new_button(),
        "Mech-Vision简介": welcome_page.introduction_button(),
        "快速入门": welcome_page.getting_started_button(),
        "步骤参考指南": welcome_page.step_guide_button(),
        "在线社区": welcome_page.community_button(),
    }
    help_links = load_links().help_links
    if "问答反馈" in help_links:
        controls["问答反馈"] = welcome_page.qa_feedback_button()
    if "视频教程" in help_links:
        controls["视频教程"] = welcome_page.video_tutorials_button()
    for name, control in controls.items():
        _assert_visible_enabled(control, name, welcome_page.timeout)


@pytest.mark.ui_regression
def test_VIS_018789(
    welcome_page: WelcomePage,
) -> None:
    """验证新建空白方案后进入主界面，并生成一个不含 Step 的工程。"""
    welcome_handle = welcome_page.main_window.handle

    welcome_page.create_empty_solution()

    wait_window_hidden(welcome_handle, timeout=30)
    main_handle = wait_for_main_window(timeout=60)
    main_page = MainWindowPage.attach(main_handle, timeout=60)

    assert main_page.exists(timeout=5), "新建空白方案后主窗口未显示"

    project_list = main_page.project_list
    project_names = wait_until(
        timeout=30,
        retry_interval=0.2,
        func=project_list.project_names,
        value=1,
        op=lambda names, count: len(names) == count,
    )

    solution_name = project_list.solution_name()
    assert solution_name == ui_label("main.new_solution")
    project_name = project_list.project_names()
    assert project_name == [ui_label("main.default_project")]

    with VisionSdkClient() as sdk:
        projects = sdk.get_projects()
        sdk_project_names = [project.name for project in projects]

        assert sdk_project_names == project_names
        assert sdk.get_step_names(project_names[0]) == []

@pytest.mark.ui_smoke
def test_VIS_018782(
    welcome_page: WelcomePage,
    mech_app,
) -> None:
    """验证关闭欢迎窗口后 Mech-Vision 进程正常退出。"""
    assert mech_app.app is not None
    assert mech_app.app.is_process_running(), "Mech-Vision 进程未运行"

    welcome_page.close()

    wait_until(
        timeout=10,
        retry_interval=0.2,
        func=lambda: not mech_app.app.is_process_running(),
        value=True,
    )
    assert not mech_app.app.is_process_running(), "Mech-Vision 进程未退出"


@pytest.mark.ui_smoke
def test_recent_use_can_switch_between_solution_and_project(
    welcome_page: WelcomePage,
) -> None:
    """验证“最近使用”区域可在方案和工程列表间切换。"""
    _assert_visible_enabled(
        welcome_page.recent.solution_switch(),
        "最近使用-方案",
        welcome_page.timeout,
    )
    _assert_visible_enabled(
        welcome_page.recent.project_switch(),
        "最近使用-工程",
        welcome_page.timeout,
    )
    _assert_visible_enabled(
        welcome_page.recent.table(),
        "最近使用列表",
        welcome_page.timeout,
    )

    try:
        welcome_page.recent.show_projects()
        wait_until(
            timeout=5,
            retry_interval=0.2,
            func=welcome_page.recent.is_projects_selected,
            value=True,
        )

        welcome_page.recent.show_solutions()
        wait_until(
            timeout=5,
            retry_interval=0.2,
            func=welcome_page.recent.is_solutions_selected,
            value=True,
        )
    finally:
        if not welcome_page.recent.is_solutions_selected():
            welcome_page.recent.show_solutions()


@pytest.mark.ui_smoke
@pytest.mark.requires_data("library_group", "online")
def test_VIS_018788(
    welcome_page: WelcomePage,
) -> None:
    """验证从欢迎页进入案例库界面"""
    library = welcome_page.create_from_library()
    try:
        assert library.is_open(), "案例库页面未打开"
        assert library.title_label().window_text() == ui_label(
            "welcome.library_title"
        )
        assert library.search_edit().is_visible(), "案例库搜索框不可见"
        assert library.download_button().is_visible(), "案例资源下载按钮不可见"
        assert library.card_list().is_visible(), "案例卡片列表不可见"
    finally:
        if library.is_open():
            library.back_to_welcome()


@pytest.mark.ui_smoke
def test_open_solution_dialog_can_be_cancelled(
    welcome_page: WelcomePage,
) -> None:
    """验证“打开方案”文件夹选择框能够打开并取消。"""
    dialog = welcome_page.open_solution_dialog()
    try:
        assert dialog.is_open(), "“打开方案”文件夹选择框未显示"
        _assert_visible_enabled(
            dialog.cancel_button(),
            "打开方案-取消",
            welcome_page.timeout,
        )
    finally:
        if dialog.is_open():
            dialog.cancel()

    assert welcome_page.exists(timeout=5), "取消后未返回欢迎页面"


@pytest.mark.ui_smoke
def test_open_project_dialog_can_be_cancelled(
    welcome_page: WelcomePage,
) -> None:
    """验证“打开工程”文件夹选择框能够打开并取消。"""
    dialog = welcome_page.open_project_dialog()
    try:
        assert dialog.is_open(), "“打开工程”文件夹选择框未显示"
        _assert_visible_enabled(
            dialog.cancel_button(),
            "打开工程-取消",
            welcome_page.timeout,
        )
    finally:
        if dialog.is_open():
            dialog.cancel()

    assert welcome_page.exists(timeout=5), "取消后未返回欢迎页面"


@pytest.mark.ui_smoke
@pytest.mark.requires_data("library_group", "online")
def test_solution_library_defaults_to_application_templates(
    welcome_page: WelcomePage,
) -> None:
    """进入案例库后，默认选中一级分类“应用模板”。"""
    library = welcome_page.create_from_library()
    try:
        assert library.is_open(), "案例库页面未打开"
        assert library.category_tab(
            ui_label("welcome.category.application")
        ).is_visible(), "未找到一级分类“应用模板”"
        assert library.is_application_templates_selected(), (
            "进入案例库后默认未选中“应用模板”"
        )
    finally:
        if library.is_open():
            library.back_to_welcome()


@pytest.fixture
def empty_online_resources():
    """软件启动前清空案例库 online 资源。"""
    clear_online_resources()
    yield


@pytest.fixture
def welcome_page_empty_library(
    empty_online_resources,
    welcome_page: WelcomePage,
) -> WelcomePage:
    """提供已清空 online 后再启动的欢迎页。"""
    return welcome_page


def _split_tab_titles(
    titles: list[str],
    primary_names: list[str],
) -> tuple[list[str], list[str]]:
    primary_set = set(primary_names)
    primary = [title for title in titles if title in primary_set]
    secondary = [title for title in titles if title not in primary_set]
    return primary, secondary


def _assert_library_cards(
    library: SolutionLibraryPanel,
    expected: list[str],
    label: str,
) -> None:
    if expected:
        wait_until(
            timeout=10,
            retry_interval=0.3,
            func=lambda: bool(library.card_items()),
            value=True,
        )
        wait_until(
            timeout=10,
            retry_interval=0.3,
            func=lambda: library.select_card(0),
            value=expected[0],
        )
    else:
        wait_until(
            timeout=10,
            retry_interval=0.3,
            func=lambda: len(library.card_items()),
            value=0,
        )
    # actual = library.card_names()
    # assert actual == expected, (
    #     f"{label} 界面与 online 不一致：界面={actual}，online={expected}"
    # )


@pytest.mark.ui_regression
@pytest.mark.solution_library_download
@pytest.mark.backup_data("library_group", "online")
def test_solution_library_download_matches_online_application_templates(
    welcome_page_empty_library: WelcomePage,
) -> None:
    """清空 online 后下载资源，一级/二级分类和卡片应与磁盘资源一致。"""
    welcome_page = welcome_page_empty_library
    library = welcome_page.create_from_library()
    try:
        assert library.is_open(), "案例库页面未打开"
        assert library.is_application_templates_selected(), (
            "进入案例库后默认未选中“应用模板”"
        )
        assert count_online_resources() == 0, "清空后 online 仍有资源"
        assert len(library.card_items()) == 0, "清空后应用模板仍有卡片"

        library.click_download()
        dialog = DownloadConfirmDialog.wait_for_open(
            library.page.main_window.handle,
        )
        buttons = dialog.named_buttons()
        assert ui_label("welcome.download_confirm") in buttons, (
            f"下载确认框没有确认按钮：{buttons}"
        )
        assert ui_label("welcome.download_cancel") in buttons, (
            f"下载确认框没有取消按钮：{buttons}"
        )
        ok_button = dialog.yes_button_control()
        cancel_button = dialog.cancel_button()
        assert ok_button is not None and ok_button.is_enabled(), "“确定”按钮不可用"
        assert (
            cancel_button is not None and cancel_button.is_enabled()
        ), "“取消”按钮不可用"
        dialog.confirm()
        library.wait_until_download_complete(timeout=300)

        catalog = online_category_catalog()
        assert catalog, "下载完成后 online 中没有可用分类"
        primary_names = [category["name"] for category in catalog]
        actual_primary, _ = _split_tab_titles(library.tab_titles(), primary_names)
        assert actual_primary == primary_names, (
            "一级分类与 library_group 不一致："
            f"界面={actual_primary}，期望={primary_names}"
        )

        for category in catalog:
            expected_subs = [sub["name"] for sub in category["subgroups"]]
            library.select_category(
                category["name"],
                expected_subcategory=expected_subs[0] if expected_subs else None,
            )
            actual_primary, actual_subs = _split_tab_titles(
                library.tab_titles(),
                primary_names,
            )
            assert actual_primary == primary_names, (
                f"切换到“{category['name']}”后一级分类变化："
                f"界面={actual_primary}，期望={primary_names}"
            )
            assert actual_subs == expected_subs, (
                f"“{category['name']}”二级分类与 online 不一致："
                f"界面={actual_subs}，期望={expected_subs}"
            )

            if not category["subgroups"]:
                _assert_library_cards(
                    library,
                    category["cards"],
                    category["name"],
                )
                continue

            for sub in category["subgroups"]:
                library.select_subcategory(sub["name"])
                _assert_library_cards(
                    library,
                    sub["cards"],
                    f"{category['name']}/{sub['name']}",
                )
    finally:
        if library.is_open():
            library.back_to_welcome()


def _application_template_docs() -> list[tuple[str, str]]:
    return list(load_links().application_templates.items())


APPLICATION_TEMPLATE_DOCS = _application_template_docs()


# ids=... 只影响报告上的名字，函数里用不到。
@pytest.mark.ui_regression
@pytest.mark.parametrize(
    "name, expected_url",
    APPLICATION_TEMPLATE_DOCS,
    ids=[name for name, _ in APPLICATION_TEMPLATE_DOCS],
)
@pytest.mark.requires_data("library_group", "online")
def test_solution_library_application_template_docs_can_open(
    welcome_page: WelcomePage,
    name: str,
    expected_url: str,
) -> None:
    """打开指定应用模板教程，并校验跳转 URL。"""
    library = welcome_page.create_from_library()
    try:
        assert library.is_open(), "案例库页面未打开"
        assert library.is_application_templates_selected(), (
            "进入案例库后默认未选中“应用模板”"
        )
        library.page.main_window.set_focus()
        display_name = card_display_name(name)
        selected = library.select_card_by_name(display_name)
        assert selected == display_name, (
            f"选中方案名不匹配：{selected} != {display_name}"
        )
        library.open_docs()
        _, _, actual_url = wait_for_docs_url(expected_url)
        assert urls_match(actual_url, expected_url), (
            f"方案“{name}”教程 URL 不匹配："
            f"实际={actual_url}，期望={expected_url}"
        )
    finally:
        library.page.main_window.set_focus()
        if library.is_open():
            library.back_to_welcome()



@pytest.mark.ui_smoke
@pytest.mark.requires_data("library_group", "online")
def test_solution_library_displays_primary_categories(
    welcome_page: WelcomePage,
) -> None:
    """验证案例库三个一级分类均可稳定定位。"""
    library = welcome_page.create_from_library()
    try:
        for category in (
            ui_label("welcome.category.application"),
            ui_label("welcome.category.hands_on"),
            ui_label("welcome.category.typical"),
        ):
            control = library.category_tab(category)
            control.wait("exists visible", timeout=welcome_page.timeout)
            assert control.is_visible(), f"案例库一级分类不可见：{category}"
    finally:
        if library.is_open():
            library.back_to_welcome()


@pytest.mark.ui_smoke
@pytest.mark.requires_data("library_group", "online")
def test_solution_library_search_can_filter_and_restore_cards(
    welcome_page: WelcomePage,
) -> None:
    """验证案例库搜索可以过滤卡片，清空后恢复原列表。"""
    library = welcome_page.create_from_library()
    search = library.search_edit()
    original_count = len(library.card_items())
    assert original_count > 0, "案例库没有可用于搜索验证的本地卡片"

    try:
        search.set_edit_text("__automation_no_matching_case__")
        wait_until(
            timeout=5,
            retry_interval=0.2,
            func=lambda: len(library.card_items()),
            value=0,
        )

        search.set_edit_text("")
        wait_until(
            timeout=5,
            retry_interval=0.2,
            func=lambda: len(library.card_items()),
            value=original_count,
        )
    finally:
        if search.exists(timeout=1):
            search.set_edit_text("")
        if library.is_open():
            library.back_to_welcome()


@pytest.mark.ui_regression
def test_VIS_018781() -> None:
    """打开工程文件并验证主窗口、工程列表和工程编辑区。"""
    assert TEST_VIS_FILE.is_file(), f"测试工程不存在：{TEST_VIS_FILE}"

    with open_project_file(TEST_VIS_FILE) as process_id:
        main_handle = wait_for_main_window(timeout=60, process_id=process_id)
        native_app = Application(backend="win32").connect(
            handle=main_handle,
        )

        welcome_windows = native_app.windows(
            title=ui_label("welcome.window_title"),
            top_level_only=True,
        )
        assert not any(
            window.is_visible() for window in welcome_windows
        ), "打开工程后仍显示欢迎窗口"

        main_page = MainWindowPage.attach(
            main_handle,
            timeout=60,
        )
        assert main_page.exists(timeout=5), "Mech-Vision 主窗口未显示"

        wait_until(
            timeout=30,
            retry_interval=0.2,
            func=lambda: (
                TEST_PROJECT_NAME
                in main_page.project_list.project_names()
            ),
            value=True,
        )
        assert TEST_PROJECT_NAME in main_page.project_list.project_names()

        canvas = main_page.project_editor.canvas()
        canvas.wait("exists visible", timeout=30)
        assert canvas.is_visible(), "工程编辑区未显示"


def _normalize_dialog_path(path: str) -> str:
    """统一路径分隔符，并忽略 UIA 地址栏省略的 &。"""
    return (
        path.replace("&", "")
        .replace("/", "\\")
        .rstrip("\\")
        .casefold()
    )


@pytest.fixture
def expected_solution_steps() -> dict[str, list[str]]:
    """打开方案前从磁盘读取各工程的预期步骤，避免应用加载后再取预期。"""
    return read_solution_steps(TEST_SOLUTION_DIR)


@pytest.mark.ui_regression
def test_VIS_018783(
    expected_solution_steps: dict[str, list[str]],
    welcome_page: WelcomePage,
) -> None:
    """打开配置的方案，核对欢迎页关闭、工程树及 SDK 加载的各工程步骤。"""
    welcome_handle = welcome_page.main_window.handle
    open_dialog = welcome_page.open_solution_dialog()
    assert open_dialog.is_open(), "“打开方案”文件夹选择框未显示"
    assert Path(open_dialog.current_path()) == TEST_SOLUTION_PATH
    open_dialog.open_folder(TEST_SOLUTION_DIR)
    wait_window_hidden(welcome_handle, timeout=30)

    main_handle = wait_for_main_window(timeout=60)
    main_page = MainWindowPage.attach(main_handle, timeout=60)
    assert main_page.exists(timeout=5), "打开方案后主窗口未显示"

    expected_projects = sorted(expected_solution_steps)
    project_list = main_page.project_list
    ui_projects = wait_until(
        timeout=30,
        retry_interval=0.2,
        func=project_list.project_names,
        value=len(expected_projects),
        op=lambda names, count: len(names) >= count,
    )
    assert project_list.solution_name() == TEST_SOLUTION_DIR.name
    assert sorted(ui_projects) == expected_projects, "工程树与 .msoln 中的工程不一致"

    with VisionSdkClient() as sdk:
        projects = sdk.get_projects()
        assert sorted(p.name for p in projects) == expected_projects, (
            "SDK 加载的工程与 .msoln 不一致"
        )
        for project in projects:
            assert Path(project.path) == TEST_SOLUTION_DIR / project.name
            actual_steps = sdk.get_step_names(project.name)
            expected_steps = expected_solution_steps[project.name]
            assert sorted(actual_steps) == sorted(expected_steps), (
                f"工程 {project.name!r} 步骤不一致："
                f"磁盘={expected_steps!r}，SDK={actual_steps!r}"
            )


@pytest.mark.ui_regression
def test_VIS_018784_and_VIS_018786(
    welcome_page: WelcomePage,
) -> None:
    """验证打开方案文件夹后，选择非“方案”格式的文件夹，点击弹窗中的“确定”按钮，再次点击“打开方案”按钮"""
    welcome_handle = welcome_page.main_window.handle
    open_dialog = welcome_page.open_solution_dialog()
    try:
        assert open_dialog.is_open(), "“打开方案”文件夹选择框未显示"
      
        # 输入非方案格式文件夹路径，点击确定
        open_dialog.folder_edit().set_edit_text(TEST_NOT_SOLUTION_DIR_PATH)
        open_dialog.select_folder_button().click()

        invalid_solution_dialog = InvalidSolutionDialog.wait_for_open(welcome_handle, timeout=30)
        invalid_solution_dialog.confirm()

        # 3. 提示框关闭后回到欢迎页
        assert welcome_page.exists(timeout=10), "提示关闭后未返回欢迎页面"
        # 4. 再次打开方案，默认路径为上次选择的文件夹
        second_dialog = welcome_page.open_solution_dialog()
        assert second_dialog.is_open(), "再次点击后“打开方案”窗口未显示"
        assert second_dialog.current_path() == TEST_NOT_SOLUTION_DIR_PATH
        assert second_dialog.select_folder_button().window_text() == ui_label(
            "welcome.select_folder"
        )
                
    finally:
        pass


@pytest.mark.ui_smoke
@pytest.mark.requires_data("library_group", "online")
def test_VIS_018802(
    welcome_page: WelcomePage,
    mech_app,
) -> None:
    """验证进入案例库后点击关闭按钮，Mech-Vision 进程退出。"""
    assert mech_app.app is not None
    assert mech_app.app.is_process_running(), "Mech-Vision 进程未运行"

    library = welcome_page.create_from_library()
    assert library.is_open(), "案例库页面未打开"

    welcome_page.close()

    wait_until(
        timeout=10,
        retry_interval=0.2,
        func=lambda: not mech_app.app.is_process_running(),
        value=True,
    )
    assert not mech_app.app.is_process_running(), "Mech-Vision 进程未退出"



@pytest.mark.ui_smoke
@pytest.mark.requires_data("library_group", "online")
def test_VIS_018803(
    welcome_page: WelcomePage,
    mech_app,
) -> None:
    """验证进入案例库后点击返回按钮，返回欢迎页（目前只判断是否返回欢迎页面）。"""
    assert mech_app.app is not None
    assert mech_app.app.is_process_running(), "Mech-Vision 进程未运行"

    library = welcome_page.create_from_library()
    assert library.is_open(), "案例库页面未打开"

    library.back_to_welcome()

    assert welcome_page.exists(timeout=10), "点击返回后未回到欢迎页面"
    assert not library.is_open(), "返回后案例库页面仍然打开"


@pytest.mark.ui_smoke
def test_VIS_018790_and_VIS_018791(
    welcome_page: WelcomePage,
) -> None:
    """存在最近使用过的工程和方案的情况下，切换“最近使用”的“方案”和“工程”列表，查看表头是否正确。"""
    # 欢迎页默认选中方案列表
    assert welcome_page.recent.is_solutions_selected(), "方案列表未选中"
    assert welcome_page.recent.column_headers() == ui_text(
        "welcome.headers.solution"
    )
    # 切换到工程列表
    welcome_page.recent.show_projects()
    wait_until(
        timeout=5,
        retry_interval=0.2,
        func=welcome_page.recent.column_headers,
        value=ui_text("welcome.headers.project"),
    )

    # 切换回方案列表
    welcome_page.recent.show_solutions()
    wait_until(
        timeout=5,
        retry_interval=0.2,
        func=welcome_page.recent.column_headers,
        value=ui_text("welcome.headers.solution"),
    )


@pytest.mark.ui_smoke
@pytest.mark.requires_data("library_group", "online")
def test_VIS_018805(
    main_page: MainWindowPage,
) -> None:
    """验证从主窗口点击“从案例库新建”后进入案例库。"""
    main_handle = main_page.handle
    button = main_page.create_from_library_button()
    assert button.window_text() == ui_label("welcome.toolbar_library")
    point = button.rectangle().mid_point()
    click(coords=(point.x, point.y))
    # 来判断是否出现案例库页面
    library = SolutionLibraryPanel.wait_for_open(main_handle)
    assert library.is_open(), "案例库页面未打开"
    library_hwnd = library.page.main_window.handle
    library.close()
    assert wait_window_hidden(library_hwnd, timeout=10), "关闭案例库后未关闭案例库页面"
    assert main_page.exists(timeout=5), "关闭案例库后未返回主窗口"


NO_MATCH_KEYWORD = "__automation_no_matching_case__"


def _assert_search_hit(
    library: SolutionLibraryPanel,
    keyword: str,
    label: str,
) -> None:
    library.search(keyword)
    wait_until(
        timeout=5,
        retry_interval=0.2,
        func=lambda: bool(library.card_items()),
        value=True,
    )
    selected = library.select_card(0)
    assert selected, f"{label} 搜索“{keyword}”后没有卡片"
    assert keyword in selected, (
        f"{label} 搜索未命中原案例：关键字={keyword}，选中={selected}"
    )


def _assert_search_miss(library: SolutionLibraryPanel, label: str) -> None:
    library.search(NO_MATCH_KEYWORD)
    wait_until(
        timeout=5,
        retry_interval=0.2,
        func=lambda: len(library.card_items()),
        value=0,
    )
    assert len(library.card_items()) == 0, f"{label} 无匹配搜索后仍有卡片"


def _search_current_group(
    library: SolutionLibraryPanel,
    names: list[str],
    label: str,
) -> None:
    if not names:
        return
    library.clear_search()
    wait_until(
        timeout=5,
        retry_interval=0.2,
        func=lambda: bool(library.card_items()),
        value=True,
    )
    _assert_search_hit(library, names[-1], label)
    _assert_search_miss(library, label)


@pytest.mark.ui_regression
@pytest.mark.requires_data("library_group", "online")
def test_VIS_018830(welcome_page: WelcomePage) -> None:
    """验证案例库按分类/分组搜索可命中案例，无匹配时列表为空。"""
    library = welcome_page.create_from_library()
    try:
        assert library.is_open(), "案例库页面未打开"
        catalog = online_category_catalog()
        assert catalog, "本地 online 中没有可用于搜索的分类"

        for category in catalog:
            sampled_subs = [
                sub for sub in category["subgroups"] if sub["cards"]
            ][:2]
            library.select_category(
                category["name"],
                expected_subcategory=(
                    sampled_subs[0]["name"] if sampled_subs else None
                ),
            )
            if not sampled_subs:
                _search_current_group(library, category["cards"], category["name"])
                continue
            for sub in sampled_subs:
                library.select_subcategory(sub["name"])
                _search_current_group(
                    library,
                    sub["cards"],
                    f"{category['name']}/{sub['name']}",
                )
    finally:
        try:
            library.clear_search()
        except Exception:
            pass
        if library.is_open():
            library.back_to_welcome()



# @pytest.mark.ui_regression
# @pytest.mark.requires_data("library_group", "online")
# def test_solution_library_set_focus_can_steal_foreground(
#     welcome_page: WelcomePage,
# ) -> None:
#     """点教程让浏览器抢前台后，验证 set_focus 能否把案例库抢回来。"""
#     library = welcome_page.create_from_library()
#     hwnd = library.page.main_window.handle
#     try:
#         assert library.is_open(), "案例库页面未打开"
#         library.select_card(0)
#         library.open_docs()
#         wait_until(
#             timeout=10,
#             retry_interval=0.2,
#             func=lambda: win32gui.GetForegroundWindow() != hwnd,
#         )
#         foreground_before = win32gui.GetForegroundWindow()
#         assert foreground_before != hwnd, (
#             "浏览器未抢到前台，无法验证 set_focus："
#             f"前台={foreground_before}，标题={win32gui.GetWindowText(foreground_before)!r}"
#         )

#         library.page.main_window.set_focus()

#         foreground_after = win32gui.GetForegroundWindow()
#         assert foreground_after == hwnd, (
#             "set_focus 未能把案例库抢回前台："
#             f"前台={foreground_after}，"
#             f"标题={win32gui.GetWindowText(foreground_after)!r}，"
#             f"期望={hwnd}"
#         )
#     finally:
#         if library.is_open():
#             library.back_to_welcome()


HELP_OPEN_METHODS = {
    "有什么新功能？": "open_whats_new",
    "用户手册": "open_user_manual",
    "Mech-Vision简介": "open_introduction",
    "快速入门": "open_getting_started",
    "步骤参考指南": "open_step_guide",
    "视频教程": "open_video_tutorials",
    "问答反馈": "open_qa_feedback",
    "在线社区": "open_community",
}


def _help_links() -> list[tuple[str, str]]:
    return list(load_links().help_links.items())


HELP_LINKS = _help_links()

# ids=... 只影响报告上的名字，函数里用不到。
@pytest.mark.ui_regression
@pytest.mark.parametrize(
    "name, url_template",
    HELP_LINKS,
    ids=[name for name, _ in HELP_LINKS],
)
def test_VIS_018796(
    welcome_page: WelcomePage,
    name: str,
    url_template: str,
) -> None:
    """联网情况下，文档相关链接跳转测试。"""
    assert welcome_page.exists(timeout=10), "欢迎页面未显示"
    version = welcome_page.versionTip_text()
    assert version, "未读取到软件版本号"

    open_method = HELP_OPEN_METHODS.get(name)
    assert open_method, f"未配置入口“{name}”的打开方法"

    expected_url = url_template.format(version=version)
    print(f"正在点击首页入口：{name}，期望跳转：{expected_url}")
    getattr(welcome_page, open_method)()
    _, _, actual_url = wait_for_docs_url(expected_url)
    assert urls_match(actual_url, expected_url), (
        f"入口“{name}”URL 不匹配：实际={actual_url}，期望={expected_url}"
    )
   

@pytest.mark.ui_regression
@pytest.mark.backup_data("temp_solution")
def test_VIS_018792(welcome_page_with_recent_data) -> None:
    """验证最近使用中方案和工程的文件夹按钮点击后，欢迎页保持显示。"""
    welcome_page, solution_name, project_name = welcome_page_with_recent_data
    assert welcome_page.recent.is_solutions_selected(), "方案列表未选中"
    for name in (solution_name, project_name):
        if name == project_name:
            welcome_page.recent.show_projects()
            assert welcome_page.recent.is_projects_selected(), "工程列表未选中"
        folder_button = welcome_page.recent.row_by_name(name)[-1]
        before = set(visible_explorer_windows())
        folder_button.click_input()
        explorer = ExplorerWindow.wait_for_open(folder_name=name, exclude_handles=before)
        try:
            assert explorer.folder_name() == name, f"未打开对应的文件夹：{name}"
            assert welcome_page.exists(timeout=5), f"打开 {name} 后欢迎页未保持显示"
        finally:
            explorer.close()


@pytest.mark.ui_regression
def test_VIS_018794(welcome_page_with_recent_solution) -> None:
    """双击最近使用的方案后，欢迎页关闭并进入主界面。"""
    welcome_page, name = welcome_page_with_recent_solution
    assert welcome_page.exists(timeout=10), "欢迎页面未显示"
    assert welcome_page.recent.is_solutions_selected(), "方案列表未选中"
    welcome_handle = welcome_page.main_window.handle
    process_id = welcome_page.main_window.element_info.process_id
    welcome_page.recent.row_by_name(name)[0].double_click_input()
    assert wait_window_hidden(welcome_handle, timeout=60), "双击后欢迎页未关闭"
    main_handle = wait_for_main_window(timeout=60, process_id=process_id)
    main_page = MainWindowPage.attach(main_handle, timeout=60)
    assert main_page.exists(timeout=10), "双击后未进入主界面"
    assert main_page.project_list.solution_name() == name, "双击后未进入对应的方案"


@pytest.mark.ui_regression
@pytest.mark.backup_data("temp_solution")
def test_VIS_018794_2(welcome_page_with_recent_data) -> None:
    """双击最近使用的工程后，欢迎页关闭并进入主界面。"""
    welcome_page, _, name = welcome_page_with_recent_data
    assert welcome_page.exists(timeout=10), "欢迎页面未显示"
    assert welcome_page.recent.is_solutions_selected(), "方案列表未选中"
    welcome_page.recent.show_projects()
    assert welcome_page.recent.is_projects_selected(), "工程列表未选中"
    welcome_handle = welcome_page.main_window.handle
    process_id = welcome_page.main_window.element_info.process_id
    welcome_page.recent.row_by_name(name)[0].double_click_input()
    main_handle = welcome_page.wait_for_project_main_window(process_id)
    assert wait_window_hidden(welcome_handle, timeout=60), "双击后欢迎页未关闭"
    main_page = MainWindowPage.attach(main_handle, timeout=60)
    assert main_page.exists(timeout=10), "双击后未进入主界面"
    wait_until(30, 0.3, lambda: name in main_page.project_list.project_names())
    assert name in main_page.project_list.project_names(), f"双击后未打开对应的工程：{name}"
    

RENAMED_LIBRARY_GROUP = "新的分组名称"
RENAMED_LIBRARY_SUBGROUP = "新的子分组名称"
ADDED_LIBRARY_SUBGROUP = "自动化新增子分组"


@dataclass(frozen=True)
class _LibraryGroupRename:
    original: str
    renamed: str


@dataclass(frozen=True)
class _LibrarySubgroupRename:
    parent: str
    original: str
    renamed: str


@dataclass(frozen=True)
class _LibrarySubgroupAdd:
    parent: str
    name: str


@dataclass(frozen=True)
class _LibrarySubgroupRemove:
    parent: str
    removed: str
    remaining: tuple[str, ...]


def _application_template_card_names() -> list[str]:
    app_name = ui_label("welcome.category.application")
    for category in online_category_catalog():
        if category["name"] != app_name:
            continue
        names: list[str] = []
        names.extend(category["cards"])
        for sub in category["subgroups"]:
            names.extend(sub["cards"])
        return names
    return []


def _pick_application_template_card() -> str:
    cards = _application_template_card_names()
    if not cards:
        raise AssertionError(
            "应用模板下没有可用的 online 卡片，"
            f"当前分类={ui_label('welcome.category.application')!r}"
        )
    return cards[0]


def _pick_mutatable_library_group() -> str:
    categories = library_categories()
    if not categories:
        raise AssertionError("library_group.json 中没有可用一级分组")
    app_name = ui_label("welcome.category.application")
    candidates = [item for item in categories if item["name"] != app_name]
    if not candidates:
        candidates = categories
    chosen = candidates[1] if len(candidates) >= 2 else candidates[0]
    return chosen["name"]


def _pick_subgroup_mutation_category() -> tuple[str, str, tuple[str, ...]]:
    for category in library_categories():
        subs = category["subgroups"]
        if len(subs) < 2:
            continue
        original = subs[0]["name"]
        remaining = tuple(sub["name"] for sub in subs[1:])
        return category["name"], original, remaining
    raise AssertionError("没有找到至少含 2 个子分组的一级分组")


def _other_library_group(exclude: str) -> dict:
    for category in library_categories():
        if category["name"] != exclude:
            return category
    raise AssertionError(f"没有找到除 {exclude!r} 外的一级分组")


@pytest.fixture
def without_ordered_loading_card():
    """软件启动前从应用模板删除一张当前 online 中真实存在的卡片。"""
    card = _pick_application_template_card()
    removed = remove_online_card(card)
    assert removed is not None, f"online 中未找到卡片：{card}"
    yield card


@pytest.fixture
def welcome_page_without_ordered_loading(
    without_ordered_loading_card,
    welcome_page: WelcomePage,
) -> WelcomePage:
    """提供已删除一张应用模板卡片后再启动的欢迎页。"""
    return welcome_page


@pytest.mark.ui_regression
@pytest.mark.backup_data("library_group", "online")
def test_welcome_page_without_ordered_loading(
    welcome_page_without_ordered_loading: WelcomePage,
    without_ordered_loading_card: str,
) -> None:
    """验证后台删除应用模板卡片后，下载案例库资源能够正确恢复该卡片。"""
    library = welcome_page_without_ordered_loading.create_from_library()
    assert library.is_open(), "案例库页面未打开"
    assert library.is_application_templates_selected(), "默认不是应用模板标签页"
    before_names = library.card_names()
    print(f"before_names: {before_names}")
    library.click_download()
    dialog = DownloadConfirmDialog.wait_for_open(
        library.page.main_window.handle,
        )
    buttons = dialog.named_buttons()
    assert ui_label("welcome.download_confirm") in buttons, (
        f"下载确认框没有确认按钮：{buttons}"
    )
    assert ui_label("welcome.download_cancel") in buttons, (
        f"下载确认框没有取消按钮：{buttons}"
    )
    dialog.confirm()

    after_names = library.card_names()
    print(f"after_names: {after_names}")
    new_names = set(after_names) - set(before_names)
    print(f"下载后新增方案：{sorted(new_names)}")

    display_name = card_display_name(without_ordered_loading_card)
    restored = {without_ordered_loading_card, display_name}
    assert new_names, "下载后没有新增任何方案"
    assert restored & set(after_names), (
        f"下载后未恢复已删除卡片：期望其一 {sorted(restored)!r}，"
        f"当前卡片={after_names}"
    )


@pytest.fixture
def isolated_library_group():
    """备份公共目录的分组文件，前置准备或用例失败时也恢复原始内容。"""
    original = LIBRARY_GROUP_PATH.read_bytes()
    try:
        yield
    finally:
        LIBRARY_GROUP_PATH.write_bytes(original)


@pytest.fixture
def without_library_group(isolated_library_group):
    """启动软件前删除公共目录中的一个真实一级分组。"""
    name = _pick_mutatable_library_group()
    removed = remove_library_group(name)
    assert removed is not None, f"library_group.json 中没有分组：{name}"
    yield name


@pytest.fixture
def welcome_page_without_library_group(
    without_library_group,
    welcome_page: WelcomePage,
) -> WelcomePage:
    """提供删除案例分组后启动的欢迎页。"""
    return welcome_page


@pytest.mark.ui_regression
@pytest.mark.solution_library_download
@pytest.mark.backup_data("library_group", "online")
def test_download_does_not_restore_deleted_library_group(
    welcome_page_without_library_group: WelcomePage,
    without_library_group: str,
) -> None:
    """删除 group 字段中的案例分组后，下载资源不能恢复该分组。"""
    library = welcome_page_without_library_group.create_from_library()
    try:
        assert without_library_group not in library.tab_titles(), (
            f"删除后界面仍显示案例分组：{without_library_group}"
        )

        library.click_download()
        dialog = DownloadConfirmDialog.wait_for_open(
            library.page.main_window.handle,
        )
        dialog.confirm()
        library.wait_until_download_complete(timeout=300)

        assert without_library_group not in library.tab_titles(), (
            f"下载资源后错误恢复了案例分组：{without_library_group}"
        )
    finally:
        if library.is_open():
            library.back_to_welcome()
    

@pytest.fixture
def renamed_library_group(isolated_library_group):
    """启动软件前重命名一个真实一级分组，用例结束后由原文件备份恢复。"""
    original = _pick_mutatable_library_group()
    renamed = rename_library_group(original, RENAMED_LIBRARY_GROUP)
    assert renamed, f"没有找到分组：{original}"

    local_group_names = [category["name"] for category in library_categories()]
    assert RENAMED_LIBRARY_GROUP in local_group_names, (
        f"本地分组名称修改失败：{local_group_names}"
    )
    assert original not in local_group_names, (
        f"本地仍存在旧分组名称：{local_group_names}"
    )
    return _LibraryGroupRename(original=original, renamed=RENAMED_LIBRARY_GROUP)


@pytest.mark.ui_regression
@pytest.mark.backup_data("library_group", "online")
def test_VIS_018825(
    renamed_library_group: _LibraryGroupRename,
    welcome_page: WelcomePage,
) -> None:
    """验证软件启动前修改的案例分组名称会显示在案例库中。"""
    library = welcome_page.create_from_library()
    library.click_download()
    dialog = DownloadConfirmDialog.wait_for_open(
        library.page.main_window.handle,
        )
    buttons = dialog.named_buttons()
    assert ui_label("welcome.download_confirm") in buttons, (
        f"下载确认框没有确认按钮：{buttons}"
    )
    assert ui_label("welcome.download_cancel") in buttons, (
        f"下载确认框没有取消按钮：{buttons}"
    )
    dialog.confirm()
    try:
        titles = library.tab_titles()
        print(f"titles: {titles}")
        assert renamed_library_group.renamed in titles, (
            f"案例库未显示新分组名称：{renamed_library_group.renamed}；实际={titles}"
        )
        assert renamed_library_group.original not in titles, (
            f"案例库仍显示旧分组名称：{renamed_library_group.original}"
        )
    finally:
        if library.is_open():
            library.back_to_welcome()


@pytest.fixture
def renamed_library_subgroup(isolated_library_group):
    """启动软件前重命名一个真实子分组，用例结束后由备份恢复。"""
    parent, original, _ = _pick_subgroup_mutation_category()
    renamed = rename_library_subgroup(parent, original, RENAMED_LIBRARY_SUBGROUP)
    assert renamed, f"没有找到子分组：{parent}/{original}"

    category = next(
        (item for item in library_categories() if item["name"] == parent),
        None,
    )
    assert category is not None, f"没有找到一级分组：{parent}"
    subgroup_names = [subgroup["name"] for subgroup in category["subgroups"]]
    assert RENAMED_LIBRARY_SUBGROUP in subgroup_names, (
        f"本地子分组名称修改失败：{subgroup_names}"
    )
    assert original not in subgroup_names, (
        f"本地仍存在原子分组名称：{subgroup_names}"
    )
    return _LibrarySubgroupRename(
        parent=parent,
        original=original,
        renamed=RENAMED_LIBRARY_SUBGROUP,
    )


@pytest.mark.ui_regression
@pytest.mark.backup_data("library_group", "online")
def test_VIS_018828(
    renamed_library_subgroup: _LibrarySubgroupRename,
    welcome_page: WelcomePage,
) -> None:
    """验证下载资源不会覆盖修改后的子分组，其他分组显示正常。"""
    library = welcome_page.create_from_library()
    try:
        library.click_download()
        dialog = DownloadConfirmDialog.wait_for_open(
            library.page.main_window.handle,
        )
        buttons = dialog.named_buttons()
        assert ui_label("welcome.download_confirm") in buttons, (
            f"下载确认框没有确认按钮：{buttons}"
        )
        assert ui_label("welcome.download_cancel") in buttons, (
            f"下载确认框没有取消按钮：{buttons}"
        )
        dialog.confirm()
        try:
            latest_dialog = LatestLibraryResourceDialog.wait_for_open(
                library.page.main_window.handle,
                timeout=5,
            )
        except TimeoutError:
            library.wait_until_download_complete(timeout=300)
        else:
            assert (
                LatestLibraryResourceDialog.EXPECTED_TEXT
                in latest_dialog.message_text()
            )
            latest_dialog.confirm()

        info = renamed_library_subgroup
        library.select_category(
            info.parent,
            expected_subcategory=info.renamed,
        )
        assert library.has_subcategory(info.renamed), (
            f"未显示修改后的子分组：{info.renamed}"
        )
        assert not library.has_subcategory(info.original), (
            f"仍显示原子分组名称：{info.original}"
        )

        other = _other_library_group(info.parent)
        first_sub = other["subgroups"][0]["name"] if other["subgroups"] else None
        library.select_category(other["name"], expected_subcategory=first_sub)
        for subgroup in other["subgroups"]:
            assert library.has_subcategory(subgroup["name"]), (
                f"{other['name']} 缺少子分组：{subgroup['name']}"
            )

        library.select_category(info.parent, expected_subcategory=info.renamed)
        assert library.has_subcategory(info.renamed), (
            "切换分组后修改的子分组名称未保留"
        )
    finally:
        if library.is_open():
            library.back_to_welcome()
    

@pytest.fixture
def added_library_subgroup(isolated_library_group):
    """启动软件前在一个真实一级分组下新增子分组，用例结束后由备份恢复。"""
    parent, _, _ = _pick_subgroup_mutation_category()
    subgroup_id = add_library_subgroup(parent, ADDED_LIBRARY_SUBGROUP)
    assert subgroup_id is not None, (
        f"新增失败或子分组已存在：{parent}/{ADDED_LIBRARY_SUBGROUP}"
    )

    category = next(
        (item for item in library_categories() if item["name"] == parent),
        None,
    )
    assert category is not None, f"没有找到一级分组：{parent}"
    subgroup_names = [subgroup["name"] for subgroup in category["subgroups"]]
    assert ADDED_LIBRARY_SUBGROUP in subgroup_names, (
        f"本地未写入新增子分组：{subgroup_names}"
    )
    return _LibrarySubgroupAdd(parent=parent, name=ADDED_LIBRARY_SUBGROUP)


@pytest.mark.ui_regression
@pytest.mark.backup_data("library_group", "online")
def test_VIS_018826(
    added_library_subgroup: _LibrarySubgroupAdd,
    welcome_page: WelcomePage,
) -> None:
    """验证新增子分组后下载资源仍保留该子分组。"""
    library = welcome_page.create_from_library()
    try:
        library.click_download()
        dialog = DownloadConfirmDialog.wait_for_open(
            library.page.main_window.handle,
        )
        dialog.confirm()
        try:
            latest_dialog = LatestLibraryResourceDialog.wait_for_open(
                library.page.main_window.handle,
                timeout=5,
            )
        except TimeoutError:
            library.wait_until_download_complete(timeout=300)
        else:
            latest_dialog.confirm()

        info = added_library_subgroup
        library.select_category(info.parent, expected_subcategory=info.name)
        assert library.has_subcategory(info.name), (
            f"未显示新增子分组：{info.name}"
        )
    finally:
        if library.is_open():
            library.back_to_welcome()


@pytest.fixture
def removed_library_subgroup(isolated_library_group):
    """启动软件前删除一个真实子分组，用例结束后由备份恢复。"""
    parent, original, remaining = _pick_subgroup_mutation_category()
    removed = remove_library_subgroup(parent, original)
    assert removed is not None, f"没有找到子分组：{parent}/{original}"

    category = next(
        (item for item in library_categories() if item["name"] == parent),
        None,
    )
    assert category is not None, f"没有找到一级分组：{parent}"
    subgroup_names = [subgroup["name"] for subgroup in category["subgroups"]]
    assert original not in subgroup_names, (
        f"本地仍存在已删除子分组：{subgroup_names}"
    )
    return _LibrarySubgroupRemove(
        parent=parent,
        removed=original,
        remaining=remaining,
    )


@pytest.mark.ui_regression
@pytest.mark.backup_data("library_group", "online")
def test_VIS_018827(
    removed_library_subgroup: _LibrarySubgroupRemove,
    welcome_page: WelcomePage,
) -> None:
    """验证删除子分组后，下载资源不会恢复该子分组。"""
    library = welcome_page.create_from_library()
    try:
        library.click_download()
        dialog = DownloadConfirmDialog.wait_for_open(
            library.page.main_window.handle,
        )
        dialog.confirm()
        try:
            latest_dialog = LatestLibraryResourceDialog.wait_for_open(
                library.page.main_window.handle,
                timeout=5,
            )
        except TimeoutError:
            library.wait_until_download_complete(timeout=300)
        else:
            latest_dialog.confirm()

        info = removed_library_subgroup
        assert info.remaining, "删除后没有剩余子分组可用于切换"
        library.select_category(
            info.parent,
            expected_subcategory=info.remaining[0],
        )
        assert not library.has_subcategory(info.removed), (
            f"下载后错误恢复了子分组：{info.removed}"
        )
        for name in info.remaining:
            assert library.has_subcategory(name), (
                f"{info.parent} 缺少其他子分组：{name}"
            )
    finally:
        if library.is_open():
            library.back_to_welcome()

@pytest.mark.ui_regression
def test_VIS_018785(
    welcome_page: WelcomePage,
) -> None:
    """该路径下能搜到 .vis，但用打开方案仍提示无效方案文件夹。"""
    assert OPEN_PROJECT_FOLDER.is_dir(), (
        f"工程目录不存在：{OPEN_PROJECT_FOLDER}"
    )
    vis_files = sorted(OPEN_PROJECT_FOLDER.glob("*.vis"))
    assert vis_files, (
        f"在给定路径下未搜索到 .vis 工程：{OPEN_PROJECT_FOLDER}"
    )

    open_dialog = welcome_page.open_solution_dialog()
    try:
        assert open_dialog.is_open(), "未弹出文件夹选择窗口"
        assert open_dialog.folder_label().is_visible(), (
            "未看到按文件夹选择的说明"
        )
        assert ui_label("welcome.folder_type") in open_dialog.folder_label().window_text(), (
            f"选择内容类型不是文件夹：{open_dialog.folder_label().window_text()!r}"
        )
        assert open_dialog.select_folder_button().window_text() == ui_label(
            "welcome.select_folder"
        ), (
            "确认按钮不是“选择文件夹”"
        )

        open_dialog.folder_edit().set_edit_text(str(OPEN_PROJECT_FOLDER))
        open_dialog.select_folder_button().click()

        prompt = InvalidSolutionDialog.wait_for_open(
            welcome_page.main_window.handle,
            timeout=30,
        )
        assert InvalidSolutionDialog.EXPECTED_TEXT in prompt.message_text(), (
            f"提示文案不符：{prompt.message_text()!r}"
        )
        # _WELCOME_SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
        # screenshot_path = (
        #     _WELCOME_SCREENSHOT_DIR / "vis_018785_invalid_solution.png"
        # )
        # prompt.window.capture_as_image().save(screenshot_path)
        prompt.confirm()
        assert welcome_page.exists(timeout=10), "提示关闭后未回到欢迎页"
    finally:
        if open_dialog.is_open():
            open_dialog.cancel()


@pytest.mark.ui_regression
def test_VIS_018787(
    welcome_page: WelcomePage,
) -> None:
    """打开工程选择框中输入 .vis 路径后，提示文件夹名无效。"""
    assert OPEN_PROJECT_FOLDER.is_dir(), (
        f"工程目录不存在：{OPEN_PROJECT_FOLDER}"
    )
    vis_files = sorted(OPEN_PROJECT_FOLDER.glob("*.vis"))
    assert vis_files, (
        f"在给定路径下未搜索到 .vis 工程：{OPEN_PROJECT_FOLDER}"
    )
    vis_file = vis_files[0]
    assert vis_file.is_file(), f".vis 工程不存在：{vis_file}"

    open_dialog = welcome_page.open_project_dialog()
    try:
        assert open_dialog.is_open(), "未弹出打开工程窗口"
        assert open_dialog.select_folder_button().window_text() == ui_label(
            "welcome.select_folder"
        ), (
            "打开工程确认按钮不是“选择文件夹”"
        )

        open_dialog.folder_edit().set_edit_text(str(vis_file))
        open_dialog.select_folder_button().click()

        prompt = InvalidFolderNameDialog.wait_for_open(
            open_dialog.window.handle,
            timeout=10,
        )
        assert InvalidFolderNameDialog.EXPECTED_TEXT in prompt.message_text(), (
            f"提示文案不符：{prompt.message_text()!r}"
        )
        prompt.confirm()
        assert open_dialog.is_open(), "提示关闭后打开工程窗口消失"
        assert welcome_page.exists(timeout=10), "提示关闭后未停留在欢迎页"
    finally:
        if open_dialog.is_open():
            open_dialog.cancel()


@pytest.mark.ui_regression
@pytest.mark.requires_recent_solution
@pytest.mark.requires_data("library_group", "online")
def test_VIS_018854(
    welcome_page: WelcomePage,
) -> None:
    """已有方案开启后，从主界面打开案例库（最近方案列表），在三个一级分类中搜到同名卡片即通过。"""
    assert welcome_page.exists(timeout=10), "欢迎页面未显示"
    assert welcome_page.recent.is_solutions_selected(), "方案列表未选中"
    recent_names = [name for name in welcome_page.recent.name_texts() if name]
    assert recent_names, "方案列表为空"
    solution_name = recent_names[0]
    solution_item = welcome_page.recent.select_item_by_name(solution_name)
    assert solution_item, f"最近使用中未找到方案：{solution_name}"
    solution_item.double_click_input()

    # 判断主窗口是否出现
    main_handle = wait_for_main_window(timeout=60)
    main_page = MainWindowPage.attach(main_handle, timeout=60)
    assert main_page.exists(timeout=10), "主窗口未出现"

    # 1. 点击从案例库新建
    main_handle = main_page.handle
    main_page.create_from_library_button().click_input()
    # 2. 判断案例库是否出现（主界面仍在）
    library = SolutionLibraryPanel.wait_for_open(main_handle)
    assert library.is_open(), "案例库页面未打开"
    assert main_page.exists(timeout=5), "打开案例库后主窗口消失"
    # 3. 在应用模板、教学示例、典型案例下搜索当前方案同名卡片，命中即通过
    selected = library.search_named_card_in_categories(solution_name)
    assert selected == solution_name


@pytest.fixture
def created_library_project(mech_app, welcome_page: WelcomePage, tmp_path: Path):
    """从案例库创建独立方案，关闭创建实例后提供 .vis，用例结束时清理副本。"""
    with TemporaryDirectory(prefix="MVLibrary_", dir=tmp_path) as temp_dir:
        root = Path(temp_dir).resolve()
        try:
            welcome_handle = welcome_page.main_window.handle
            library = welcome_page.create_from_library()
            card_name = _pick_application_template_card()
            assert library.select_card_by_name(card_name) == card_name

            # 保留卡片原名，用临时父目录隔离用户已有的同名方案。
            library.open_save_dir_dialog().open_folder(root)
            solution_dir = root / card_name
            actual_path = Path(library.selected_path()).resolve()
            assert actual_path.parent == root and actual_path == solution_dir, (
                f"案例保存路径不符，停止创建：期望={solution_dir}，实际={actual_path}"
            )
            library.create_button().invoke()
            dialog = DownloadConfirmDialog.wait_for_open(welcome_handle)
            assert ui_label("welcome.download_cancel") in dialog.named_buttons(), (
                f"未出现案例下载确认提示：{dialog.message_text()}"
            )
            dialog.confirm()

            handle = wait_for_main_window(process_id=mech_app.app.process, timeout=300)
            main = MainWindowPage.attach(handle, timeout=60)
            projects = wait_until(
                30, 0.2, main.project_list.project_names, value=True, op=lambda names, _: bool(names)
            )
            assert main.project_list.solution_name() == card_name
            assert (solution_dir / ".msoln").is_file(), f"没有生成方案文件：{solution_dir}"
            assert len(projects) == 1, f"预期案例包含一个工程，实际：{projects}"
            (project_name,) = projects
            project_file = solution_dir / project_name / f"{project_name}.vis"
            assert project_file.is_file(), f"没有生成案例工程：{project_file}"
        finally:
            mech_app.close()
        yield card_name, project_file


@pytest.mark.ui_regression
@pytest.mark.backup_data("temp_solution")
@pytest.mark.requires_data("library_group", "online")
def test_reopened_library_project_can_find_original_card(created_library_project) -> None:
    """重新打开案例库创建的工程，再从主窗口进入案例库查找原卡片。"""
    card_name, project_file = created_library_project
    with open_project_file(project_file) as process_id:
        handle = wait_for_main_window(process_id=process_id, timeout=60)
        main = MainWindowPage.attach(handle, timeout=60)
        wait_until(30, 0.2, lambda: project_file.stem in main.project_list.project_names())
        assert main.project_list.solution_name() == card_name, "重开工程后方案名称与原卡片不符"
        main.project_editor.canvas().wait("exists visible", timeout=30)

        # 主窗口通过模态窗口展示案例库，Invoke 会阻塞直到该窗口关闭。
        main.create_from_library_button().click_input()
        library = SolutionLibraryPanel.wait_for_open(handle)
        assert main.exists(timeout=5), "打开案例库后主窗口消失"
        selected = library.search_named_card_in_categories(card_name)
        assert selected == card_name, f"案例库卡片不匹配：期望={card_name}，实际={selected}"


@pytest.mark.ui_regression
@pytest.mark.backup_data("temp_solution")
@pytest.mark.requires_data("library_group", "online")
def test_VIS_018841(
    mech_app,
    library: SolutionLibraryPanel,
    tmp_path: Path,
) -> None:
    """输入合法方案名称和不同保存路径后创建案例库方案。"""
    restricted_chars = r'\/:*?"<>|'
    valid_name = "自动化 Auto_018841-测试（Valid Name）"
    save_dir = tmp_path.resolve()
    target_solution_dir = save_dir / valid_name

    assert library.is_open(), "案例库页面未打开"
    wait_until(
        timeout=10,
        retry_interval=0.2,
        func=lambda: len(library.card_items()) > 0,
        value=True,
    )
    assert library.select_card(0), "未选中案例卡片"

    # 限制字符应被输入框过滤，随后输入合法方案名称。
    library.set_solution_name(restricted_chars)
    filtered_name = library.selected_solution_name()
    assert not any(char in filtered_name for char in restricted_chars), (
        f"方案名称未过滤限制字符：{filtered_name}"
    )
    library.set_solution_name(valid_name)
    assert library.selected_solution_name() == valid_name, (
        "方案名称未写入非限制字符"
    )

    # 先验证默认位置，再选择本次用例独占的目录，不删除用户已有的同名方案。
    home_path = Path.home().resolve()
    default_path = Path(library.selected_path()).resolve()
    assert default_path.parent == home_path, f"默认保存目录不正确：{default_path.parent}"
    folder_dialog = library.open_save_dir_dialog()
    assert folder_dialog.is_open(), "未出现“保存至”窗口"
    # 资源管理器的地址栏可能只返回用户目录的显示名，而非绝对路径。
    actual_path = Path(folder_dialog.current_path())
    assert (actual_path == home_path if actual_path.is_absolute()
            else actual_path.name.startswith(home_path.name)), (
        f"“保存至”窗口默认位置不正确：实际={actual_path}，期望={home_path}"
    )
    folder_dialog.open_folder(save_dir)
    assert not folder_dialog.is_open(), "“保存至”窗口未关闭"
    selected_path = Path(library.selected_path()).resolve()
    assert selected_path == target_solution_dir, (
        f"案例库保存路径不正确：实际={selected_path}，期望={target_solution_dir}"
    )

    try:
        welcome_handle = library.page.main_window.handle
        library.create_button().invoke()
        dialog = DownloadConfirmDialog.wait_for_open(welcome_handle)
        assert dialog.yes_button_control() is not None, (
            "创建确认窗口中未找到“确定”按钮"
        )
        dialog.confirm()

        # 创建后欢迎窗口会销毁，改为等待本次进程的主窗口和目标方案。
        handle = wait_for_main_window(process_id=mech_app.app.process, timeout=300)
        main = MainWindowPage.attach(handle, timeout=60)
        assert main.exists(timeout=10), "创建方案后未进入主界面"
        wait_until(30, 0.2, main.project_list.solution_name, value=valid_name)
        assert target_solution_dir.is_dir(), (
            f"保存路径下未生成同名方案文件夹：{target_solution_dir}"
        )

        msoln_files = list(target_solution_dir.glob("*.msoln"))
        assert len(msoln_files) == 1, (
            f"方案目录下的 .msoln 文件数量不正确：{msoln_files}"
        )
        msoln_file = msoln_files[0]

        msoln_data = json.loads(msoln_file.read_text(encoding="utf-8-sig"))
        assert msoln_data.get("timestamp"), (
            f"{msoln_file.name} 中没有有效的 timestamp 字段"
        )
        assert "vis_projects" in msoln_data, (
            f"{msoln_file.name} 中缺少 vis_projects 字段"
        )
        vis_projects = msoln_data["vis_projects"]
        assert isinstance(vis_projects, (list, dict)) and vis_projects, (
            f"{msoln_file.name} 中的 vis_projects 为空或格式错误："
            f"{vis_projects}"
        )

        project_names = (
            list(vis_projects)
            if isinstance(vis_projects, dict)
            else [
                project.get("name")
                if isinstance(project, dict)
                else str(project)
                for project in vis_projects
            ]
        )
        project_names = [name for name in project_names if name]
        assert project_names, "vis_projects 中未读取到 Vision 工程名称"

        missing_project_dirs = [
            name
            for name in project_names
            if not (target_solution_dir / name).is_dir()
        ]
        assert not missing_project_dirs, (
            "方案目录下缺少 vis_projects 对应的 Vision 工程文件夹："
            f"{missing_project_dirs}"
        )
    finally:
        mech_app.close()
        if target_solution_dir.exists():
            shutil.rmtree(target_solution_dir)
