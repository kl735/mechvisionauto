# coding: utf-8
"""误差分析窗口打开、关闭与左侧导航可见性。"""

from pathlib import Path

import pytest

from pages.accuracy.accuracy_error_analysis_page import (
    AccuracyErrorAnalysisPage,
)
from pages.main_window_page import MainWindowPage
from pages.message_dialog import (
    InvalidDriftSolutionDialog,
    UnsavedSolutionDialog,
)
from pages.pose_input_dialog import PoseInputDialog, set_clipboard_text
from core.settings_config import load_links
from utils.browser_helper import (
    close_browser_window,
    wait_for_docs_url_containing,
)


def _goto_analysis_step(
    analysis_page: AccuracyErrorAnalysisPage,
    step_name: str,
) -> None:
    """进入误差分析中的指定页面，覆盖向导首页与中间步。"""
    if step_name == "工具介绍":
        analysis_page.click_tool_introduction()
        return
    if step_name == "相机内参":
        analysis_page.click_camera().click_intrinsic_check()
        return
    if step_name == "EIH操作提示":
        (
            analysis_page.click_extrinsic_parameters()
            .click_eih_extrinsic_analysis()
            .click_next()
        )
        return
    raise ValueError(f"未知步骤：{step_name!r}")


def _assert_analysis_operable_on_top(
    analysis_page: AccuracyErrorAnalysisPage,
) -> None:
    """关闭其他窗口后将误差分析置前，并确认仍能切换导航。"""
    analysis_page.focus()
    assert analysis_page.is_visible(), "关闭其他窗口后误差分析消失"
    camera = analysis_page.click_camera()
    assert camera.is_open(), "关闭其他窗口后未回到置顶的误差分析"


def _assert_main_window_operable(main_page: MainWindowPage) -> None:
    """关闭误差分析后，主窗口仍在且能再次打开该工具。"""
    assert main_page.exists(), "关闭误差分析后主窗口不存在"
    assert main_page.main_window.is_visible(), "关闭误差分析后主窗口不可见"
    reopened = main_page.title_bar.open_accuracy_error_analysis()
    try:
        assert reopened.is_visible(), "主窗口无法再次打开误差分析"
        assert reopened.is_tool_introduction_open()
    finally:
        if reopened.is_visible():
            reopened.close()


def test_open_window(main_page: MainWindowPage) -> None:
    """从工具箱打开误差分析窗口并校验窗口标识后关闭。"""
    try:
        opened = AccuracyErrorAnalysisPage.wait_for_open(
            main_page.handle,
            timeout=0.5,
        )
        opened.close()
    except TimeoutError:
        pass

    analysis_page = main_page.title_bar.open_accuracy_error_analysis()
    try:
        info = analysis_page.element_info
        assert info.name == AccuracyErrorAnalysisPage.TITLE
        assert info.class_name == AccuracyErrorAnalysisPage.CLASS_NAME
        assert (
            info.automation_id
            == AccuracyErrorAnalysisPage.AUTOMATION_ID
        )
        assert analysis_page.is_tool_introduction_open(), (
            "打开误差分析后未默认进入工具介绍页"
        )
    finally:
        if analysis_page.is_visible():
            analysis_page.close()
    assert not analysis_page.is_visible(), "关闭后误差分析窗口仍可见"

def test_navigation_panels_visible(
    analysis_page: AccuracyErrorAnalysisPage,
) -> None:
    """切换五个导航入口，校验卡片标题与关键按钮可见。"""
    assert analysis_page.is_tool_introduction_open()
    intro_panel = analysis_page.click_tool_introduction()
    assert intro_panel.is_open()
    assert intro_panel.intro_banner_text()
    assert intro_panel.prompt_label().is_visible()
    assert intro_panel.evaluate_button().is_visible()
    assert intro_panel.suggested_check_label().is_visible()

    camera_panel = analysis_page.click_camera()
    assert camera_panel.is_open()
    assert camera_panel.card_titles() == ["检查相机内参"]
    assert camera_panel.intrinsic_check_button().is_visible()

    robot_panel = analysis_page.click_robot()
    assert robot_panel.is_open()
    assert robot_panel.card_titles() == [
        "DH参数检查",
        "机器人绝对精度检查",
        "机器人重复精度检查",
    ]
    assert robot_panel.dh_parameter_check_button().is_visible()
    assert robot_panel.absolute_accuracy_check_button().is_visible()
    assert robot_panel.repeatability_check_button().is_visible()

    extrinsic_panel = analysis_page.click_extrinsic_parameters()
    assert extrinsic_panel.is_open()
    assert extrinsic_panel.card_titles() in (
        ["EIH外参误差评估", "ETH外参误差评估"],
        ["EIH外参误差分析", "ETH外参误差分析"],
    )
    assert extrinsic_panel.eih_extrinsic_analysis_button().is_visible()
    assert extrinsic_panel.eth_extrinsic_analysis_button().is_visible()

    drift_panel = analysis_page.click_drift_correction()
    assert drift_panel.is_open()
    assert drift_panel.card_titles() == [
        "EIH视觉系统漂移自校正",
        "ETH视觉系统漂移自校正",
    ]
    assert drift_panel.eih_drift_correction_button().is_visible()
    assert drift_panel.eth_drift_correction_button().is_visible()


_DRIFT_HOME_CARDS = [
    (
        "EIH视觉系统漂移自校正",
        "该功能可保障Eye in Hand场景中视觉系统长时间连续运行时的稳定性，减少后期维护成本。",
    ),
    (
        "ETH视觉系统漂移自校正",
        "该功能可保障Eye to Hand场景中视觉系统长时间连续运行时的稳定性，减少后期维护成本。",
    ),
]


def test_drift_correction_home_from_tool_intro(
    analysis_page: AccuracyErrorAnalysisPage,
) -> None:
    """从工具介绍点击左侧视觉系统漂移自校正，进入首页并校验两张卡片。"""
    assert analysis_page.is_tool_introduction_open(), (
        "未停留在默认工具介绍页"
    )

    drift_panel = analysis_page.click_drift_correction()
    assert drift_panel.is_open(), "未进入视觉系统漂移自校正首页"
    assert analysis_page.is_navigation_open("视觉系统漂移自校正"), (
        "左侧导航未选中视觉系统漂移自校正"
    )

    expected_titles = [title for title, _ in _DRIFT_HOME_CARDS]
    titles = drift_panel.card_titles()
    assert titles == expected_titles, f"首页卡片不符：{titles}"
    for title, description in _DRIFT_HOME_CARDS:
        button = drift_panel.card_button(title)
        assert button.is_visible(), f"{title} 卡片不可见"
        assert button.is_enabled(), f"{title} 卡片不可点"
        texts = drift_panel.card_texts(title)
        assert texts == [title, description], (
            f"{title} 卡片文案不符：{texts}"
        )


_EIH_INTRO_STEPS = [
    (
        "采集工位信息",
        "采集不同工件层的标定板位姿，用于计算所需的标定球拍照点。",
    ),
    (
        "固定标定球",
        "根据标定板位置信息和推荐的机器人法兰位姿，获取推荐的标定球固定位置。",
    ),
    (
        "验证拍照点",
        "在各拍照点统计标定球位姿的重复精度，以确保获得准确可靠的漂移校正数据。",
    ),
    (
        "启用自校正功能",
        "获取机器人程序后，还需启用自校正功能，用于在实际生产过程中校正视觉系统漂移。",
    ),
]


def test_eih_drift_introduction_from_home(
    analysis_page: AccuracyErrorAnalysisPage,
) -> None:
    """进入 EIH 介绍页，校验标题、详细文档、开始制作和步骤卡片后返回。"""
    drift_panel = analysis_page.click_drift_correction()
    intro = drift_panel.click_eih_drift_correction()
    assert intro.is_open(), "未进入 EIH 视觉系统漂移自校正介绍页"
    assert intro.title_label().window_text().strip() == intro.PAGE_TITLE
    assert intro.detailed_document_label().is_visible(), "详细文档不可见"
    assert intro.wizard_label().is_visible(), "部署向导不可见"
    assert intro.compensation_label().is_visible(), "系统漂移自动补偿不可见"
    assert intro.intro_description() == _DRIFT_HOME_CARDS[0][1], (
        f"介绍页说明不符：{intro.intro_description()!r}"
    )

    start = intro.start_making_button()
    assert start.is_visible(), "开始制作按钮不可见"
    assert start.is_enabled(), "开始制作按钮不可点"
    back = intro.back_button()
    assert back.is_visible(), "返回按钮不可见"
    assert back.is_enabled(), "返回按钮不可点"

    expected_titles = [title for title, _ in _EIH_INTRO_STEPS]
    titles = intro.card_titles()
    assert titles == expected_titles, f"介绍页步骤不符：{titles}"
    icons = intro.step_index_icons()
    assert len(icons) == len(_EIH_INTRO_STEPS), (
        f"步骤序号图数量不符：{len(icons)}"
    )
    for title, description in _EIH_INTRO_STEPS:
        button = intro.card_button(title)
        assert button.is_visible(), f"{title} 步骤卡片不可见"
        texts = intro.card_texts(title)
        assert texts == [title, description], (
            f"{title} 步骤文案不符：{texts}"
        )

    home = intro.click_previous()
    home_titles = [title for title, _ in _DRIFT_HOME_CARDS]
    assert home.card_titles() == home_titles, (
        f"返回后未回到漂移首页：{home.card_titles()}"
    )


def test_eih_start_making_unsaved_solution(
    analysis_page: AccuracyErrorAnalysisPage,
) -> None:
    """未保存临时方案时点击开始制作，提示先保存方案。"""
    intro = (
        analysis_page.click_drift_correction().click_eih_drift_correction()
    )
    assert intro.is_open(), "未进入 EIH 介绍页"
    intro.click_start_making()

    dialog = UnsavedSolutionDialog.wait_for_open(analysis_page.handle)
    message = dialog.message_text()
    assert UnsavedSolutionDialog.EXPECTED_TEXT in message, (
        f"未提示方案未保存：{message!r}"
    )
    assert UnsavedSolutionDialog.BODY_TEXT in message, (
        f"提示正文不符：{message!r}"
    )
    assert "确定" in dialog.named_buttons(), f"确定按钮缺失：{dialog.named_buttons()}"
    dialog.confirm()

    assert intro.is_open(), "关闭提示后离开了 EIH 介绍页"
    assert intro.start_making_button().is_enabled(), "关闭提示后开始制作不可点"


_ETH_INTRO_STEPS = [
    (
        "采集工位信息",
        "设置相机、标定球等工位信息，用于自动计算标定球拍照点数量和分布。",
    ),
    (
        "规划标定球拍照点",
        "根据工位信息，生成标定球拍照点的数量和分布。",
    ),
    (
        "手动验证拍照点",
        "手动将机器人移动至各拍照点，验证标定球重复定位精度。",
    ),
    (
        "生成样例程序",
        "导出机器人程序，供后续在生产过程中采集标定球位姿并生成漂移校正数据。",
    ),
    (
        "启用自校正功能",
        "在视觉工程中的“输出”或“路径规划”步骤中勾选“自动校正视觉系统漂移”参数，用于在实际生产过程中校正视觉系统的漂移。",
    ),
]


def test_eth_drift_introduction_from_home(
    analysis_page: AccuracyErrorAnalysisPage,
) -> None:
    """进入 ETH 介绍页，校验标题、详细文档、开始制作和步骤卡片后返回。"""
    drift_panel = analysis_page.click_drift_correction()
    intro = drift_panel.click_eth_drift_correction()
    assert intro.is_open(), "未进入 ETH 视觉系统漂移自校正介绍页"
    assert intro.title_label().window_text().strip() == intro.PAGE_TITLE
    assert intro.detailed_document_label().is_visible(), "详细文档不可见"
    assert intro.wizard_label().is_visible(), "部署向导不可见"
    assert intro.compensation_label().is_visible(), "系统漂移自动补偿不可见"
    assert intro.robot_model_label().is_visible(), "机器人型号不可见"
    assert intro.deploy_method_label().is_visible(), (
        "部署方法和机器人控制方式不可见"
    )
    assert intro.intro_description() == _DRIFT_HOME_CARDS[1][1], (
        f"介绍页说明不符：{intro.intro_description()!r}"
    )

    start = intro.start_making_button()
    assert start.is_visible(), "开始制作按钮不可见"
    assert start.is_enabled(), "开始制作按钮不可点"
    back = intro.back_button()
    assert back.is_visible(), "返回按钮不可见"
    assert back.is_enabled(), "返回按钮不可点"

    expected_titles = [title for title, _ in _ETH_INTRO_STEPS]
    titles = intro.card_titles()
    assert titles == expected_titles, f"介绍页步骤不符：{titles}"
    icons = intro.step_index_icons()
    assert len(icons) == len(_ETH_INTRO_STEPS), (
        f"步骤序号图数量不符：{len(icons)}"
    )
    for title, description in _ETH_INTRO_STEPS:
        button = intro.card_button(title)
        assert button.is_visible(), f"{title} 步骤卡片不可见"
        texts = intro.card_texts(title)
        assert texts == [title, description], (
            f"{title} 步骤文案不符：{texts}"
        )

    home = intro.click_previous()
    home_titles = [title for title, _ in _DRIFT_HOME_CARDS]
    assert home.card_titles() == home_titles, (
        f"返回后未回到漂移首页：{home.card_titles()}"
    )


def test_eth_start_making_invalid_solution(
    analysis_page: AccuracyErrorAnalysisPage,
) -> None:
    """方案无效时点击开始制作，提示打开已保存且含相机采集步骤的方案。"""
    intro = (
        analysis_page.click_drift_correction().click_eth_drift_correction()
    )
    assert intro.is_open(), "未进入 ETH 介绍页"
    intro.click_start_making()

    dialog = InvalidDriftSolutionDialog.wait_for_open(analysis_page.handle)
    message = dialog.message_text()
    assert InvalidDriftSolutionDialog.EXPECTED_TEXT in message, (
        f"未提示方案无效：{message!r}"
    )
    assert InvalidDriftSolutionDialog.BODY_TEXT in message, (
        f"提示正文不符：{message!r}"
    )
    assert "确定" in dialog.named_buttons(), f"确定按钮缺失：{dialog.named_buttons()}"
    dialog.confirm()

    assert intro.is_open(), "关闭提示后离开了 ETH 介绍页"
    assert intro.start_making_button().is_enabled(), "关闭提示后开始制作不可点"


def test_eih_and_eth_start_making_blocked(
    analysis_page: AccuracyErrorAnalysisPage,
) -> None:
    """先走 EIH 开始制作拦截，再返回首页走 ETH 开始制作拦截。"""
    eih = (
        analysis_page.click_drift_correction().click_eih_drift_correction()
    )
    assert eih.is_open(), "未进入 EIH 介绍页"
    eih.click_start_making()
    eih_dialog = UnsavedSolutionDialog.wait_for_open(analysis_page.handle)
    eih_message = eih_dialog.message_text()
    assert UnsavedSolutionDialog.EXPECTED_TEXT in eih_message, (
        f"EIH 未提示方案未保存：{eih_message!r}"
    )
    assert UnsavedSolutionDialog.BODY_TEXT in eih_message, (
        f"EIH 提示正文不符：{eih_message!r}"
    )
    assert "确定" in eih_dialog.named_buttons(), (
        f"EIH 确定按钮缺失：{eih_dialog.named_buttons()}"
    )
    eih_dialog.confirm()
    assert eih.is_open(), "关闭提示后离开了 EIH 介绍页"
    assert eih.start_making_button().is_enabled(), "关闭提示后 EIH 开始制作不可点"

    home = eih.click_previous()
    home_titles = [title for title, _ in _DRIFT_HOME_CARDS]
    assert home.card_titles() == home_titles, (
        f"返回后未回到漂移首页：{home.card_titles()}"
    )

    eth = home.click_eth_drift_correction()
    assert eth.is_open(), "未进入 ETH 介绍页"
    eth.click_start_making()
    # 同一条用例里方案仍是未保存临时方案，ETH 与 EIH 一样先拦截「未保存」。
    eth_dialog = UnsavedSolutionDialog.wait_for_open(analysis_page.handle)
    eth_message = eth_dialog.message_text()
    assert UnsavedSolutionDialog.EXPECTED_TEXT in eth_message, (
        f"ETH 未提示方案未保存：{eth_message!r}"
    )
    assert UnsavedSolutionDialog.BODY_TEXT in eth_message, (
        f"ETH 提示正文不符：{eth_message!r}"
    )
    assert "确定" in eth_dialog.named_buttons(), (
        f"ETH 确定按钮缺失：{eth_dialog.named_buttons()}"
    )
    eth_dialog.confirm()
    assert eth.is_open(), "关闭提示后离开了 ETH 介绍页"
    assert eth.start_making_button().is_enabled(), "关闭提示后 ETH 开始制作不可点"


@pytest.mark.parametrize(
    "step_name",
    ["工具介绍", "相机内参", "EIH操作提示"],
)
def test_close_analysis_from_any_step(
    main_page: MainWindowPage,
    analysis_page: AccuracyErrorAnalysisPage,
    step_name: str,
) -> None:
    """在误差分析任意步骤关闭工具后，回到主界面且主界面仍可操作。"""
    _goto_analysis_step(analysis_page, step_name)
    analysis_page.close()
    assert not analysis_page.is_visible(), (
        f"在{step_name}关闭后误差分析窗口仍可见"
    )
    _assert_main_window_operable(main_page)


def test_close_stacked_tool_windows(
    main_page: MainWindowPage,
    analysis_page: AccuracyErrorAnalysisPage,
) -> None:
    """误差分析开着时再打开其他工具窗，先关顶层再关误差分析，回到主窗口。"""
    assert analysis_page.is_visible()
    python_page = main_page.title_bar.open_python_package_manager()
    try:
        assert python_page.is_visible(), "未打开 Python 包管理工具"
        assert analysis_page.is_visible(), "打开其他窗口后误差分析被关闭"
        python_page.close()
        assert not python_page.is_visible(), "顶层工具窗口关闭后仍可见"
        _assert_analysis_operable_on_top(analysis_page)
    finally:
        if python_page.is_visible():
            python_page.close()

    analysis_page.close()
    assert not analysis_page.is_visible(), "关闭误差分析后窗口仍可见"
    _assert_main_window_operable(main_page)


def test_close_stacked_windows_analysis_first(
    main_page: MainWindowPage,
    analysis_page: AccuracyErrorAnalysisPage,
) -> None:
    """误差分析上再开其他窗口时，先关误差分析，应回到仍打开的工具窗。"""
    python_page = main_page.title_bar.open_python_package_manager()
    try:
        assert python_page.is_visible(), "未打开 Python 包管理工具"
        assert analysis_page.is_visible(), "打开其他窗口后误差分析被关闭"
        analysis_page.close()
        assert not analysis_page.is_visible(), "先关误差分析后窗口仍可见"
        assert python_page.is_visible(), "关误差分析后其他工具窗被一起关掉"
        python_page.focus()
        assert python_page.python_interpreter_label().is_visible(), (
            "关误差分析后顶层工具窗无法继续操作"
        )
    finally:
        if python_page.is_visible():
            python_page.close()
    _assert_main_window_operable(main_page)


def test_frequent_close_windows(
    main_page: MainWindowPage,
    analysis_page: AccuracyErrorAnalysisPage,
) -> None:
    """频繁多次关闭窗口，检查软件是否正常。"""
    current = analysis_page
    for step_name in ("工具介绍", "相机内参", "EIH操作提示"):
        _goto_analysis_step(current, step_name)
        current.close()
        assert not current.is_visible(), (
            f"在{step_name}关闭后误差分析窗口仍可见"
        )
        assert main_page.exists(), "关闭后主窗口不存在"
        assert main_page.main_window.is_visible(), "关闭后主窗口不可见"
        current = main_page.title_bar.open_accuracy_error_analysis()
        assert current.is_visible()
        assert current.is_tool_introduction_open()

    python_page = main_page.title_bar.open_python_package_manager()
    try:
        assert python_page.is_visible(), "未打开其他窗口"
        assert current.is_visible(), "打开其他窗口后误差分析被关闭"
        python_page.close()
        assert not python_page.is_visible(), "其他窗口关闭后仍可见"
        _assert_analysis_operable_on_top(current)
        current.close()
        assert not current.is_visible(), "关闭误差分析后窗口仍可见"
    finally:
        if python_page.is_visible():
            python_page.close()
        if current.is_visible():
            current.close()

    _assert_main_window_operable(main_page)



def test_tool_introduction_title_and_banner(
    analysis_page: AccuracyErrorAnalysisPage,
) -> None:
    """检查窗口标题，以及顶部提示默认折叠、展开后再收起。"""
    assert analysis_page.element_info.name == "误差分析"
    panel = analysis_page.click_tool_introduction()
    assert panel.is_open()

    assert not panel.is_intro_banner_expanded(), (
        f"默认应为折叠，高度 {panel.intro_banner_height()}"
    )
    assert panel.intro_banner_text(), "顶部提示文案为空"

    panel.expand_intro_banner()
    assert panel.is_intro_banner_expanded(), (
        f"展开后高度未超过临界值 {panel.BANNER_EXPAND_THRESHOLD}："
        f"{panel.intro_banner_height()}"
    )
    assert panel.intro_banner_text(), "展开后提示文案为空"

    panel.collapse_intro_banner()
    assert not panel.is_intro_banner_expanded(), (
        f"收起后高度仍不低于临界值 {panel.BANNER_EXPAND_THRESHOLD}："
        f"{panel.intro_banner_height()}"
    )


def test_tool_introduction_questionnaire(
    analysis_page: AccuracyErrorAnalysisPage,
) -> None:
    """工具介绍问卷：默认态、互斥/多选、取消选中、评估按钮禁用与再评估。"""
    panel = analysis_page.click_tool_introduction()
    assert panel.is_open()

    eih_yes = panel.eih_same_position_option("是")
    eih_no = panel.eih_same_position_option("否")
    near = panel.workpiece_position_option("位置相近")
    translate = panel.workpiece_position_option("有明显的XYZ方向平移")
    rotate = panel.workpiece_position_option("有明显的旋转")
    quality_yes = panel.point_cloud_quality_option("是")
    quality_no = panel.point_cloud_quality_option("否")

    for option in (
        eih_yes,
        eih_no,
        near,
        translate,
        rotate,
        quality_yes,
        quality_no,
    ):
        assert panel.option_toggle_state(option) == 0, (
            f"默认未选中失败：{option.window_text().strip()!r}"
        )
    assert not panel.is_evaluate_enabled(), "未选题时评估按钮应为禁用"
    assert panel.suggested_check_items() == [], "建议检查默认应为空"
    assert panel.suggested_check_label().is_visible()

    panel.select_eih_same_position("是")
    assert panel.option_toggle_state(eih_yes) == 1
    panel.select_eih_same_position("否")
    assert panel.option_toggle_state(eih_no) == 1
    assert panel.option_toggle_state(eih_yes) == 0

    panel.select_workpiece_position("位置相近")
    assert panel.option_toggle_state(near) == 1
    panel.select_workpiece_position("有明显的XYZ方向平移")
    assert panel.option_toggle_state(translate) == 1
    assert panel.option_toggle_state(near) == 0
    panel.select_workpiece_position("有明显的旋转")
    assert panel.option_toggle_state(translate) == 1
    assert panel.option_toggle_state(rotate) == 1
    assert panel.option_toggle_state(near) == 0
    panel.select_workpiece_position("位置相近")
    assert panel.option_toggle_state(near) == 1
    assert panel.option_toggle_state(translate) == 0
    assert panel.option_toggle_state(rotate) == 0

    panel.select_point_cloud_quality("是")
    assert panel.option_toggle_state(quality_yes) == 1
    panel.select_point_cloud_quality("否")
    assert panel.option_toggle_state(quality_no) == 1
    assert panel.option_toggle_state(quality_yes) == 0

    panel.select_eih_same_position("是")
    panel.deselect_eih_same_position("是")
    assert panel.option_toggle_state(eih_yes) == 0, "再次点击未能取消选中"

    panel.clear_all_options()
    assert not panel.is_evaluate_enabled(), "取消全部选项后评估按钮应为禁用"
    panel.select_eih_same_position("是")
    assert panel.is_evaluate_enabled(), "选中选项后评估按钮应变为可用"
    panel.deselect_eih_same_position("是")
    assert not panel.is_evaluate_enabled(), "取消选中后评估按钮应再次禁用"

    panel.select_eih_same_position("否")
    panel.select_workpiece_position("有明显的XYZ方向平移")
    panel.select_point_cloud_quality("否")
    panel.click_evaluate()
    first_items = panel.suggested_check_items()
    assert first_items, "评估后建议检查结果为空"
    assert "评估影响因素" in panel.evaluate_button_text()

    panel.select_eih_same_position("是")
    panel.select_workpiece_position("位置相近")
    panel.select_point_cloud_quality("是")
    panel.click_evaluate()
    second_items = panel.suggested_check_items()
    assert second_items, "重新评估后建议检查结果为空"


_ROBOT_HOME_CARDS = [
    "DH参数检查",
    "机器人绝对精度检查",
    "机器人重复精度检查",
]


def _assert_robot_home(robot_panel) -> None:
    """机器人首页：三张卡片可见、标题完整。"""
    assert robot_panel.is_open(), "未回到机器人首页"
    titles = robot_panel.card_titles()
    assert titles == _ROBOT_HOME_CARDS, f"首页卡片不符：{titles}"
    for title in titles:
        assert "…" not in title and "..." not in title, (
            f"卡片标题被折叠：{title!r}"
        )
        button = robot_panel.card_button(title)
        assert button.is_visible(), f"{title} 卡片不可见"
        assert button.is_enabled(), f"{title} 卡片不可点"


def test_robot_home_navigation(
    analysis_page: AccuracyErrorAnalysisPage,
) -> None:
    """机器人首页三张卡片进入与上一步返回。"""
    robot = analysis_page.click_robot()
    _assert_robot_home(robot)

    dh = robot.click_dh_parameter_check()
    assert dh.is_open()
    assert dh.title_label().is_visible()
    assert dh.previous_button().is_visible()
    robot = dh.click_previous()
    _assert_robot_home(robot)

    absolute = robot.click_absolute_accuracy_check()
    assert absolute.is_open()
    assert absolute.title_label().is_visible()
    assert absolute.previous_button().is_visible()
    robot = absolute.click_previous()
    _assert_robot_home(robot)

    repeat = robot.click_repeatability_check()
    assert repeat.is_open()
    assert repeat.title_label().is_visible()
    assert repeat.previous_button().is_visible()


# 原用例「一致/不一致」「正常/明显缺失」对应现界面第 1、3 题「是/否」。
_VIS_013728_CASES = (
    (
        "eih",
        "是",
        (
            "点云质量提升",
            "相机内参检查",
            "机器人重复精度检查",
            "视觉工程逻辑、参数调整",
        ),
    ),
    (
        "eih",
        "否",
        (
            "机器人绝对精度检查",
            "点云质量提升",
            "相机内参检查",
            "外参误差评估",
            "机器人重复精度检查",
            "视觉工程逻辑、参数调整",
        ),
    ),
    (
        "workpiece",
        "位置相近",
        (
            "相机内参检查",
            "机器人重复精度检查",
            "视觉工程逻辑、参数调整",
        ),
    ),
    (
        "workpiece",
        "有明显的XYZ方向平移",
        (
            "相机内参检查",
            "机器人绝对精度检查",
            "点云质量提升",
            "机器人重复精度检查",
            "视觉工程逻辑、参数调整",
        ),
    ),
    (
        "workpiece",
        "有明显的旋转",
        (
            "外参误差评估",
            "相机内参检查",
            "机器人绝对精度检查",
            "机器人重复精度检查",
            "视觉工程逻辑、参数调整",
        ),
    ),
    (
        "quality",
        "是",
        (
            "视觉工程逻辑、参数调整",
            "点云质量提升",
            "相机内参检查",
        ),
    ),
    (
        "quality",
        "否",
        (
            "点云质量提升",
            "视觉工程逻辑、参数调整",
            "相机内参检查",
        ),
    ),
)


def test_VIS_013728(
    analysis_page: AccuracyErrorAnalysisPage
) -> None:
    """只选一项再评估，查看对应建议检查文本。"""
    panel = analysis_page.click_tool_introduction()
    assert panel.is_open()

    actuals: list[tuple[str, str, tuple[str, ...]]] = []
    for kind, choice, expected in _VIS_013728_CASES:
        panel.clear_all_options()
        if kind == "eih":
            panel.select_eih_same_position(choice)
        elif kind == "workpiece":
            panel.select_workpiece_position(choice)
        else:
            panel.select_point_cloud_quality(choice)
        assert panel.is_evaluate_enabled(), f"只选{choice!r}后评估按钮仍禁用"
        panel.click_evaluate()
        items = tuple(panel.suggested_check_items())
        # print(f"只选{choice!r} → 建议检查：{'；'.join(items)}")
        actuals.append((kind, choice, items))

    expecteds = [
        (kind, choice, expected)
        for kind, choice, expected in _VIS_013728_CASES
    ]
    assert actuals == expecteds, (
        "建议检查与预期不一致：\n"
        f"实际={actuals}\n"
        f"期望={expecteds}"
    )



_VIS_013729_CASES: list[tuple[list[tuple[str, str]], tuple[str, ...]]] = [
    (
        [("eih", "是"), ("quality", "是")],
        (
            "视觉工程逻辑、参数调整",
            "点云质量提升",
            "相机内参检查",
            "机器人重复精度检查",
        ),
    ),
    (
        [("eih", "是"), ("quality", "否")],
        (
            "点云质量提升",
            "视觉工程逻辑、参数调整",
            "相机内参检查",
            "机器人重复精度检查",
        ),
    ),
    (
        [("eih", "否"), ("quality", "是")],
        (
            "机器人绝对精度检查",
            "视觉工程逻辑、参数调整",
            "点云质量提升",
            "相机内参检查",
            "外参误差评估",
            "机器人重复精度检查",
        ),
    ),
    (
        [("eih", "否"), ("quality", "否")],
        (
            "点云质量提升",
            "机器人绝对精度检查",
            "视觉工程逻辑、参数调整",
            "相机内参检查",
            "外参误差评估",
            "机器人重复精度检查",
        ),
    ),
    (
        [("eih", "是"), ("workpiece", "位置相近")],
        (
            "点云质量提升",
            "相机内参检查",
            "机器人重复精度检查",
            "视觉工程逻辑、参数调整",
        ),
    ),
    (
        [("eih", "是"), ("workpiece", "有明显的XYZ方向平移")],
        (
            "相机内参检查",
            "机器人绝对精度检查",
            "点云质量提升",
            "机器人重复精度检查",
            "视觉工程逻辑、参数调整",
        ),
    ),
    (
        [("eih", "是"), ("workpiece", "有明显的旋转")],
        (
            "外参误差评估",
            "点云质量提升",
            "相机内参检查",
            "机器人绝对精度检查",
            "机器人重复精度检查",
            "视觉工程逻辑、参数调整",
        ),
    ),
    (
        [("eih", "否"), ("workpiece", "位置相近")],
        (
            "机器人绝对精度检查",
            "点云质量提升",
            "相机内参检查",
            "外参误差评估",
            "机器人重复精度检查",
            "视觉工程逻辑、参数调整",
        ),
    ),
    (
        [("eih", "否"), ("workpiece", "有明显的XYZ方向平移")],
        (
            "相机内参检查",
            "机器人绝对精度检查",
            "点云质量提升",
            "外参误差评估",
            "机器人重复精度检查",
            "视觉工程逻辑、参数调整",
        ),
    ),
    (
        [("eih", "否"), ("workpiece", "有明显的旋转")],
        (
            "外参误差评估",
            "机器人绝对精度检查",
            "点云质量提升",
            "相机内参检查",
            "机器人重复精度检查",
            "视觉工程逻辑、参数调整",
        ),
    ),
    (
        [("workpiece", "位置相近"), ("quality", "是")],
        (
            "视觉工程逻辑、参数调整",
            "点云质量提升",
            "相机内参检查",
            "机器人重复精度检查",
        ),
    ),
    (
        [("workpiece", "有明显的XYZ方向平移"), ("quality", "是")],
        (
            "相机内参检查",
            "机器人绝对精度检查",
            "视觉工程逻辑、参数调整",
            "点云质量提升",
            "机器人重复精度检查",
        ),
    ),
    (
        [("workpiece", "有明显的旋转"), ("quality", "是")],
        (
            "外参误差评估",
            "视觉工程逻辑、参数调整",
            "点云质量提升",
            "相机内参检查",
            "机器人绝对精度检查",
            "机器人重复精度检查",
        ),
    ),
    (
        [("workpiece", "位置相近"), ("quality", "否")],
        (
            "点云质量提升",
            "视觉工程逻辑、参数调整",
            "相机内参检查",
            "机器人重复精度检查",
        ),
    ),
    (
        [("workpiece", "有明显的XYZ方向平移"), ("quality", "否")],
        (
            "点云质量提升",
            "相机内参检查",
            "机器人绝对精度检查",
            "视觉工程逻辑、参数调整",
            "机器人重复精度检查",
        ),
    ),
    (
        [("workpiece", "有明显的旋转"), ("quality", "否")],
        (
            "点云质量提升",
            "外参误差评估",
            "视觉工程逻辑、参数调整",
            "相机内参检查",
            "机器人绝对精度检查",
            "机器人重复精度检查",
        ),
    ),
]


def _select_intro_choices(panel, selections: list[tuple[str, str]]) -> None:
    for kind, choice in selections:
        if kind == "eih":
            panel.select_eih_same_position(choice)
        elif kind == "workpiece":
            panel.select_workpiece_position(choice)
        else:
            panel.select_point_cloud_quality(choice)


def test_VIS_013729(analysis_page: AccuracyErrorAnalysisPage) -> None:
    """选择两项后检查评估结果。"""
    panel = analysis_page.click_tool_introduction()
    assert panel.is_open()

    actuals: list[tuple[str, ...]] = []
    for selections, expected in _VIS_013729_CASES:
        panel.clear_all_options()
        _select_intro_choices(panel, selections)
        labels = " + ".join(repr(choice) for _, choice in selections)
        assert panel.is_evaluate_enabled(), f"选{labels}后评估按钮仍禁用"
        panel.click_evaluate()
        items = tuple(panel.suggested_check_items())
        print(f"选{labels} → 建议检查：{'；'.join(items)}")
        actuals.append(items)

    expecteds = [expected for _, expected in _VIS_013729_CASES]
    assert actuals == expecteds, (
        "建议检查与预期不一致：\n"
        f"实际={actuals}\n"
        f"期望={expecteds}"
    )


_VIS_013730_CASES: list[tuple[list[tuple[str, str]], tuple[str, ...]]] = [
    (
        [("eih", "是"), ("workpiece", "位置相近"), ("quality", "是")],
        (
            "视觉工程逻辑、参数调整",
            "点云质量提升",
            "相机内参检查",
            "机器人重复精度检查",
        ),
    ),
    (
        [("eih", "是"), ("workpiece", "位置相近"), ("quality", "否")],
        (
            "点云质量提升",
            "视觉工程逻辑、参数调整",
            "相机内参检查",
            "机器人重复精度检查",
        ),
    ),
    (
        [("eih", "否"), ("workpiece", "位置相近"), ("quality", "是")],
        (
            "机器人绝对精度检查",
            "视觉工程逻辑、参数调整",
            "点云质量提升",
            "相机内参检查",
            "外参误差评估",
            "机器人重复精度检查",
        ),
    ),
    (
        [("eih", "否"), ("workpiece", "位置相近"), ("quality", "否")],
        (
            "点云质量提升",
            "机器人绝对精度检查",
            "视觉工程逻辑、参数调整",
            "相机内参检查",
            "外参误差评估",
            "机器人重复精度检查",
        ),
    ),
    (
        [("eih", "是"), ("workpiece", "有明显的XYZ方向平移"), ("quality", "是")],
        (
            "相机内参检查",
            "机器人绝对精度检查",
            "视觉工程逻辑、参数调整",
            "点云质量提升",
            "机器人重复精度检查",
        ),
    ),
    (
        [("eih", "是"), ("workpiece", "有明显的XYZ方向平移"), ("quality", "否")],
        (
            "点云质量提升",
            "相机内参检查",
            "机器人绝对精度检查",
            "视觉工程逻辑、参数调整",
            "机器人重复精度检查",
        ),
    ),
    (
        [("eih", "否"), ("workpiece", "有明显的XYZ方向平移"), ("quality", "是")],
        (
            "相机内参检查",
            "机器人绝对精度检查",
            "视觉工程逻辑、参数调整",
            "点云质量提升",
            "外参误差评估",
            "机器人重复精度检查",
        ),
    ),
    (
        [("eih", "否"), ("workpiece", "有明显的XYZ方向平移"), ("quality", "否")],
        (
            "点云质量提升",
            "相机内参检查",
            "机器人绝对精度检查",
            "视觉工程逻辑、参数调整",
            "外参误差评估",
            "机器人重复精度检查",
        ),
    ),
    (
        [("eih", "是"), ("workpiece", "有明显的旋转"), ("quality", "是")],
        (
            "外参误差评估",
            "视觉工程逻辑、参数调整",
            "点云质量提升",
            "相机内参检查",
            "机器人绝对精度检查",
            "机器人重复精度检查",
        ),
    ),
    (
        [("eih", "是"), ("workpiece", "有明显的旋转"), ("quality", "否")],
        (
            "点云质量提升",
            "外参误差评估",
            "视觉工程逻辑、参数调整",
            "相机内参检查",
            "机器人绝对精度检查",
            "机器人重复精度检查",
        ),
    ),
    (
        [("eih", "否"), ("workpiece", "有明显的旋转"), ("quality", "是")],
        (
            "外参误差评估",
            "机器人绝对精度检查",
            "视觉工程逻辑、参数调整",
            "点云质量提升",
            "相机内参检查",
            "机器人重复精度检查",
        ),
    ),
    (
        [("eih", "否"), ("workpiece", "有明显的旋转"), ("quality", "否")],
        (
            "点云质量提升",
            "外参误差评估",
            "机器人绝对精度检查",
            "视觉工程逻辑、参数调整",
            "相机内参检查",
            "机器人重复精度检查",
        ),
    ),
    (
        [("eih", "是"), ("workpiece", "有明显的XYZ方向平移"), ("workpiece", "有明显的旋转")],
        (
            "相机内参检查",
            "外参误差评估",
            "机器人绝对精度检查",
            "点云质量提升",
            "机器人重复精度检查",
            "视觉工程逻辑、参数调整",
        ),
    ),
    (
        [("eih", "否"), ("workpiece", "有明显的XYZ方向平移"), ("workpiece", "有明显的旋转")],
        (
            "相机内参检查",
            "外参误差评估",
            "机器人绝对精度检查",
            "点云质量提升",
            "机器人重复精度检查",
            "视觉工程逻辑、参数调整",
        ),
    ),
    (
        [("quality", "是"), ("workpiece", "有明显的XYZ方向平移"), ("workpiece", "有明显的旋转")],
        (
            "相机内参检查",
            "外参误差评估",
            "机器人绝对精度检查",
            "视觉工程逻辑、参数调整",
            "点云质量提升",
            "机器人重复精度检查",
        ),
    ),
    (
        [("quality", "否"), ("workpiece", "有明显的XYZ方向平移"), ("workpiece", "有明显的旋转")],
        (
            "点云质量提升",
            "相机内参检查",
            "外参误差评估",
            "机器人绝对精度检查",
            "视觉工程逻辑、参数调整",
            "机器人重复精度检查",
        ),
    ),
]


def test_VIS_013730(analysis_page: AccuracyErrorAnalysisPage) -> None:
    """选择三项后检查评估结果。"""
    panel = analysis_page.click_tool_introduction()
    assert panel.is_open()

    actuals: list[tuple[str, ...]] = []
    for selections, expected in _VIS_013730_CASES:
        panel.clear_all_options()
        _select_intro_choices(panel, selections)
        labels = " + ".join(repr(choice) for _, choice in selections)
        assert panel.is_evaluate_enabled(), f"选{labels}后评估按钮仍禁用"
        panel.click_evaluate()
        items = tuple(panel.suggested_check_items())
        # print(f"选{labels} → 建议检查：{'；'.join(items)}")
        actuals.append(items)

    expecteds = [expected for _, expected in _VIS_013730_CASES]
    assert actuals == expecteds, (
        "建议检查与预期不一致：\n"
        f"实际={actuals}\n"
        f"期望={expecteds}"
    )


_VIS_013731_CASES: list[tuple[list[tuple[str, str]], tuple[str, ...]]] = [
    (
        [
            ("eih", "是"),
            ("quality", "是"),
            ("workpiece", "有明显的XYZ方向平移"),
            ("workpiece", "有明显的旋转"),
        ],
        (
            "相机内参检查",
            "外参误差评估",
            "机器人绝对精度检查",
            "视觉工程逻辑、参数调整",
            "点云质量提升",
            "机器人重复精度检查",
        ),
    ),
    (
        [
            ("eih", "是"),
            ("quality", "否"),
            ("workpiece", "有明显的XYZ方向平移"),
            ("workpiece", "有明显的旋转"),
        ],
        (
            "点云质量提升",
            "相机内参检查",
            "外参误差评估",
            "机器人绝对精度检查",
            "视觉工程逻辑、参数调整",
            "机器人重复精度检查",
        ),
    ),
    (
        [
            ("eih", "否"),
            ("quality", "是"),
            ("workpiece", "有明显的XYZ方向平移"),
            ("workpiece", "有明显的旋转"),
        ],
        (
            "相机内参检查",
            "外参误差评估",
            "机器人绝对精度检查",
            "视觉工程逻辑、参数调整",
            "点云质量提升",
            "机器人重复精度检查",
        ),
    ),
    (
        [
            ("eih", "否"),
            ("quality", "否"),
            ("workpiece", "有明显的XYZ方向平移"),
            ("workpiece", "有明显的旋转"),
        ],
        (
            "点云质量提升",
            "相机内参检查",
            "外参误差评估",
            "机器人绝对精度检查",
            "视觉工程逻辑、参数调整",
            "机器人重复精度检查",
        ),
    ),
]


def test_VIS_013731(analysis_page: AccuracyErrorAnalysisPage) -> None:
    """选择四项后检查评估结果。"""
    panel = analysis_page.click_tool_introduction()
    assert panel.is_open()

    actuals: list[tuple[str, ...]] = []
    for selections, expected in _VIS_013731_CASES:
        panel.clear_all_options()
        _select_intro_choices(panel, selections)
        labels = " + ".join(repr(choice) for _, choice in selections)
        assert panel.is_evaluate_enabled(), f"选{labels}后评估按钮仍禁用"
        panel.click_evaluate()
        items = tuple(panel.suggested_check_items())
        # print(f"选{labels} → 建议检查：{'；'.join(items)}")
        actuals.append(items)

    expecteds = [expected for _, expected in _VIS_013731_CASES]
    assert actuals == expecteds, (
        "建议检查与预期不一致：\n"
        f"实际={actuals}\n"
        f"期望={expecteds}"
    )


def test_VIS_013732(analysis_page: AccuracyErrorAnalysisPage) -> None:
    """相机首页、内参引导页结构、返回重进及步骤文案。"""
    expected_steps = [
        "连接相机",
        "打开“内参工具”",
        "检查相机内参",
        "查看检查结果",
    ]

    camera = analysis_page.click_camera()
    assert camera.is_open(), "未进入相机首页"
    assert camera.card_titles() == ["检查相机内参"], (
        f"相机首页卡片不符：{camera.card_titles()}"
    )
    assert camera.intrinsic_check_label().is_visible()
    assert camera.intrinsic_check_button().is_visible()

    intrinsic = camera.click_intrinsic_check()
    assert intrinsic.is_open(), "未进入相机内参引导页"
    assert intrinsic.card_titles() == expected_steps, (
        f"内参引导步骤不符：{intrinsic.card_titles()}"
    )
    assert intrinsic.previous_button().is_visible(), "上一步按钮不可见"
    assert intrinsic.detailed_document_label().is_visible(), (
        "详细文档不可见"
    )

    camera = intrinsic.click_previous()
    assert camera.is_open(), "点击上一步后未回到相机首页"
    assert camera.intrinsic_check_button().is_visible()

    intrinsic = camera.click_intrinsic_check()
    assert intrinsic.is_open(), "再次点击卡片未进入相机内参引导页"

    descriptions = intrinsic.step_descriptions()
    assert list(descriptions) == expected_steps, (
        f"步骤标题顺序不符：{list(descriptions)}"
    )
    for title, description in descriptions.items():
        assert description, f"{title!r} 的说明为空"
        assert "…" not in description and "..." not in description, (
            f"{title!r} 的说明被折叠：{description!r}"
        )

    connect_description = descriptions["连接相机"]
    assert (
        "Viewer" in connect_description or "相机" in connect_description
    ), f"连接相机说明不符：{connect_description!r}"
    assert "内参工具" in descriptions["打开“内参工具”"], (
        f"打开内参工具说明不符：{descriptions['打开“内参工具”']!r}"
    )
    assert "检查" in descriptions["检查相机内参"], (
        f"检查相机内参说明不符：{descriptions['检查相机内参']!r}"
    )
    assert "结果" in descriptions["查看检查结果"], (
        f"查看检查结果说明不符：{descriptions['查看检查结果']!r}"
    )


def test_VIS_013733(analysis_page: AccuracyErrorAnalysisPage) -> None:
    """连接相机卡片、Viewer 图标及打开按钮状态。"""
    camera = analysis_page.click_camera()
    assert camera.is_open(), "未进入相机首页"

    intrinsic = camera.click_intrinsic_check()
    assert intrinsic.is_open(), "未进入相机内参引导页"
    assert intrinsic.card_button("连接相机").is_visible(), (
        "连接相机卡片不可见"
    )

    description = intrinsic.connect_camera_description()
    assert description, "连接相机说明为空"
    assert "…" not in description and "..." not in description, (
        f"连接相机说明被折叠：{description!r}"
    )
    assert "Viewer" in description or "相机" in description, (
        f"连接相机说明不符：{description!r}"
    )
    assert intrinsic.viewer_icon().is_visible(), "Viewer 图标不可见"

    open_button = intrinsic.open_viewer_button()
    assert open_button.is_visible(), "打开按钮不可见"
    assert intrinsic.is_open_viewer_enabled(), "打开按钮不可点击"


def test_VIS_013735(analysis_page: AccuracyErrorAnalysisPage) -> None:
    """机器人精度首页卡片进入与上一步返回。"""
    robot = analysis_page.click_robot()
    _assert_robot_home(robot)

    dh = robot.click_dh_parameter_check()
    assert dh.is_open(), "未进入 DH 参数检查页"
    assert dh.title_label().window_text().strip() == "DH参数检查"
    assert dh.previous_button().is_visible(), "DH 页上一步按钮不可见"

    robot = dh.click_previous()
    _assert_robot_home(robot)

    absolute = robot.click_absolute_accuracy_check()
    assert absolute.is_open(), "未进入机器人绝对精度检查页"
    assert (
        absolute.title_label().window_text().strip()
        == "机器人绝对精度检查"
    )
    assert absolute.previous_button().is_visible(), (
        "绝对精度页上一步按钮不可见"
    )

    robot = absolute.click_previous()
    _assert_robot_home(robot)

    repeat = robot.click_repeatability_check()
    assert repeat.is_open(), "未进入机器人重复精度检查页"
    assert (
        repeat.title_label().window_text().strip()
        == "机器人重复精度检查"
    )
    assert repeat.previous_button().is_visible(), (
        "重复精度页上一步按钮不可见"
    )
 

_ABSOLUTE_DOCS_PATH = "accuracy-error-analysis-tool-robot-absolute"
_SCREENSHOT_DIR = Path(__file__).parent / "screenshots"


def _assert_text_complete(text: str, name: str) -> None:
    assert text, f"{name}为空"
    assert "…" not in text and "..." not in text, f"{name}被折叠：{text!r}"


def _open_absolute_docs_and_back(analysis_page, panel) -> str:
    panel.click_detailed_document()
    docs_host = load_links().docs_host
    hwnd, _title, url = wait_for_docs_url_containing(
        _ABSOLUTE_DOCS_PATH,
        host=docs_host,
    )
    assert docs_host in url.lower(), f"文档域名不符：{url}"
    assert _ABSOLUTE_DOCS_PATH in url, f"文档路径不符：{url}"
    close_browser_window(hwnd)
    analysis_page.focus()
    assert analysis_page.is_visible(), "打开文档后误差分析消失"
    assert panel.is_open(), "打开文档后未回到当前检查页"
    return url


def test_VIS_013736(analysis_page: AccuracyErrorAnalysisPage) -> None:
    """机械臂绝对精度检查全部页面及跳转检查。"""
    robot = analysis_page.click_robot()
    zero = robot.click_absolute_accuracy_check()
    assert zero.is_open(), "未进入零点检查页"
    assert zero.title_label().window_text().strip() == "机器人绝对精度检查"
    _assert_text_complete(zero.instruction(), "零点页说明")
    assert zero.previous_button().is_visible(), "零点页上一步不可见"
    assert zero.next_button().is_visible(), "零点页下一步不可见"
    assert zero.detailed_document_label().is_visible(), "零点页详细文档不可见"
    analysis_page.save_screenshot(_SCREENSHOT_DIR / "vis_013736_zero_point.png")
    _open_absolute_docs_and_back(analysis_page, zero)

    move = zero.click_next()
    assert move.is_open(), "未进入平移检查页"
    _assert_text_complete(move.instruction(), "平移页说明")
    assert move.previous_button().is_visible(), "平移页上一步不可见"
    assert move.next_button().is_visible(), "平移页下一步不可见"
    assert move.detailed_document_label().is_visible(), "平移页详细文档不可见"
    analysis_page.save_screenshot(
        _SCREENSHOT_DIR / "vis_013736_move_distance.png"
    )
    _open_absolute_docs_and_back(analysis_page, move)

    rotate = move.click_next()
    assert rotate.is_open(), "未进入旋转检查页"
    assert rotate.check_method_label().is_visible()
    assert rotate.operation_method_label().is_visible()
    _assert_text_complete(rotate.operation_steps(), "旋转页操作方法")
    assert rotate.previous_button().is_visible(), "旋转页上一步不可见"
    assert rotate.next_button().is_visible(), "旋转页下一步不可见"
    assert rotate.detailed_document_label().is_visible(), (
        "旋转页详细文档不可见"
    )
    analysis_page.save_screenshot(
        _SCREENSHOT_DIR / "vis_013736_point_rotation.png"
    )
    _open_absolute_docs_and_back(analysis_page, rotate)

    recommend = rotate.click_next()
    assert recommend.is_open(), "未进入绝对精度建议页"
    assert (
        recommend.title_label().window_text().strip()
        == "机器人绝对精度检查"
    )
    texts = tuple(recommend.recommendation_texts())
    assert texts == (
        "机器人绝对精度是影响识别和抓取精度的主要因素。",
        "1. 当通过前序步骤检测到的机器人绝对精度无法满足需求时，请优先联系机器人厂家进行精度校正。\n"
        "2. 若机器人厂家无法进行精度校正或校正后精度仍然无法满足要求，可尝试在不同位置制作不同的点云模板，或示教不同的抓取点，来补偿机器人绝对精度。",
    ), f"建议页说明不符：{texts}"
    assert recommend.previous_button().is_visible(), "建议页上一步不可见"
    assert recommend.detailed_document_label().is_visible(), (
        "建议页详细文档不可见"
    )
    assert not recommend.has_next_button(), "建议页不应有下一步"
    analysis_page.save_screenshot(
        _SCREENSHOT_DIR / "vis_013736_recommendations.png"
    )
    _open_absolute_docs_and_back(analysis_page, recommend)

    rotate = recommend.click_previous()
    assert rotate.is_open(), "上一步后未回到旋转检查页"

    move = rotate.click_previous()
    assert move.is_open(), "上一步后未回到平移检查页"
    _open_absolute_docs_and_back(analysis_page, move)

    zero = move.click_previous()
    assert zero.is_open(), "上一步后未回到零点检查页"
    _open_absolute_docs_and_back(analysis_page, zero)

    robot = zero.click_previous()
    _assert_robot_home(robot)
 

def _assert_repeatability_home(home) -> None:
    assert home.is_open(), "未进入机器人重复精度检查首页"
    assert home.title_label().window_text().strip() == "机器人重复精度检查"
    assert home.eih_photo_position_label().is_visible()
    assert home.fixed_grasp_point_label().is_visible()
    assert home.eih_option_button().is_visible()
    assert home.fixed_grasp_option_button().is_visible()
    assert home.next_button().is_enabled(), (
        "默认应选中 EIH拍照点位置检测，下一步应可用"
    )
    descriptions = home.step_descriptions()
    assert descriptions, "重复精度首页引导卡片为空"
    for title, description in descriptions.items():
        _assert_text_complete(title, "引导卡片标题")
        _assert_text_complete(description, f"{title} 说明")
    if home.can_scroll_vertically():
        home.scroll_down()


def _assert_repeatability_operation(operation) -> None:
    assert operation.is_open(), "未进入 EIH 不同位姿拍照说明页"
    assert operation.method_title_label().is_visible(), (
        "未看到 EIH 不同位置拍摄说明"
    )
    assert operation.operation_method_label().is_visible()
    _assert_text_complete(operation.operation_steps(), "操作方法")
    assert operation.illustration().is_visible(), "EIH 安装示意图不可见"
    assert operation.previous_button().is_enabled(), "操作说明页上一步不可用"
    assert operation.next_button().is_enabled(), "操作说明页下一步不可用"
    if operation.can_scroll_vertically():
        operation.scroll_down()


def test_VIS_013737(analysis_page: AccuracyErrorAnalysisPage) -> None:
    """EIH安装方式机械臂重复精度页面及跳转检查。"""
    robot = analysis_page.click_robot()
    home = robot.click_repeatability_check()
    _assert_repeatability_home(home)
    analysis_page.save_screenshot(
        _SCREENSHOT_DIR / "vis_013737_repeat_home.png"
    )

    operation = home.click_next()
    _assert_repeatability_operation(operation)
    analysis_page.save_screenshot(
        _SCREENSHOT_DIR / "vis_013737_eih_operation.png"
    )

    evaluation = operation.click_next()
    assert evaluation.is_open(), "未进入位姿数据页"
    assert evaluation.pose_data_label().is_visible()
    assert evaluation.pose_table().is_visible()
    assert evaluation.pose_data_texts() == [], (
        f"默认位姿数据应为空：{evaluation.pose_data_texts()}"
    )
    assert evaluation.result_label().is_visible()
    assert evaluation.evaluation_result() == "", (
        f"默认评估结果应为空：{evaluation.evaluation_result()!r}"
    )
    assert not evaluation.is_evaluate_enabled(), "默认评估误差按钮应禁用"
    assert evaluation.previous_button().is_enabled(), "位姿页上一步不可用"
    analysis_page.save_screenshot(_SCREENSHOT_DIR / "vis_013737_eval.png")

    operation = evaluation.click_previous()
    _assert_repeatability_operation(operation)

    home = operation.click_previous()
    _assert_repeatability_home(home)


def _assert_extrinsic_home(home) -> None:
    assert home.is_open(), "未进入外参首页"
    titles = home.card_titles()
    assert titles in (
        ["EIH外参误差评估", "ETH外参误差评估"],
        ["EIH外参误差分析", "ETH外参误差分析"],
    ), f"外参首页卡片不符：{titles}"
    for title in titles:
        _assert_text_complete(title, "外参卡片标题")
        assert home.card_button(title).is_visible()
        assert home.card_button(title).is_enabled()
    assert home.eih_extrinsic_analysis_button().is_visible()
    assert home.eth_extrinsic_analysis_button().is_visible()


def _assert_eth_project(project) -> None:
    assert project.is_open(), "未进入 ETH 外参引导页"
    assert "ETH外参误差" in project.title_label().window_text()
    descriptions = project.step_descriptions()
    assert descriptions, "ETH 引导步骤为空"
    for title, description in descriptions.items():
        _assert_text_complete(title, "ETH 步骤标题")
        _assert_text_complete(description, f"{title} 说明")
    assert project.previous_button().is_visible()
    assert project.next_button().is_visible()
    if project.can_scroll_vertically():
        project.scroll_down()


def _assert_eth_operation(panel, expected_title: str) -> None:
    assert panel.is_open(), f"未进入：{expected_title}"
    assert panel.operation_title() == expected_title, (
        f"操作页标题不符：{panel.operation_title()!r}"
    )
    assert panel.operation_method_label().is_visible()
    _assert_text_complete(panel.operation_steps(), expected_title)
    assert panel.previous_button().is_visible()
    assert panel.next_button().is_visible()


def _assert_eth_recommendations(recommend) -> None:
    assert recommend.is_open(), "未进入 ETH 建议页"
    texts = recommend.recommendation_texts()
    assert texts, "ETH 建议页说明为空"
    for text in texts:
        _assert_text_complete(text, "ETH 建议页说明")
    joined = "\n".join(texts)
    assert "如果外参精度误差较大，请参考以下建议：" in joined, (
        f"建议页标题不符：{joined!r}"
    )
    assert recommend.previous_button().is_visible()
    assert not recommend.has_next_button(), "ETH 建议页不应有下一步"


def test_VIS_013740(analysis_page: AccuracyErrorAnalysisPage) -> None:
    """ETH 外参误差评估页面及跳转检查。"""
    home = analysis_page.click_extrinsic_parameters()
    _assert_extrinsic_home(home)

    project = home.click_eth_extrinsic_analysis()
    _assert_eth_project(project)

    point_cloud = project.click_next()
    _assert_eth_operation(
        point_cloud,
        "同步机器人位姿，获取包含标定板点云的场景点云",
    )

    virtual_tcp = point_cloud.click_next()
    _assert_eth_operation(virtual_tcp, "创建标定板的虚拟TCP")

    other_area = virtual_tcp.click_next()
    _assert_eth_operation(other_area, "工作区域内其他位置外参评估")

    recommend = other_area.click_next()
    _assert_eth_recommendations(recommend)

    other_area = recommend.click_previous()
    _assert_eth_operation(other_area, "工作区域内其他位置外参评估")

    virtual_tcp = other_area.click_previous()
    _assert_eth_operation(virtual_tcp, "创建标定板的虚拟TCP")

    point_cloud = virtual_tcp.click_previous()
    _assert_eth_operation(
        point_cloud,
        "同步机器人位姿，获取包含标定板点云的场景点云",
    )

    project = point_cloud.click_previous()
    _assert_eth_project(project)

    home = project.click_previous()
    _assert_extrinsic_home(home)
 

_POSE_COUNT_ERROR = "元素个数之和为7"
_POSE_ZERO_ERROR = "接近于空值"
_POSE_A = "10,20,30,1,0,0,0"
_POSE_B = "100,200,300,1,0,0,0"
_POSE_UNEVEN = "1.1,2.22,3.333,1,0,0,0"
_POSE_UNEVEN_STORED = (
    "1.100000, 2.220000, 3.333000, 1.000000, 0.000000, 0.000000, 0.000000"
)
_POSE_NORM = "100,200,300,0.99,0.1,0,0"
_VIZ_POSE = "[50.0, 60.0, 70.0, 1, 0, 0, 0]"


def _goto_repeatability_evaluation(analysis_page: AccuracyErrorAnalysisPage):
    """进入机器人重复精度检查的位姿数据页。"""
    return (
        analysis_page.click_robot()
        .click_repeatability_check()
        .click_next()
        .click_next()
    )


def _assert_eval_zero(result: str) -> None:
    assert "X: 0.0 mm" in result, f"单位姿评估应为 0：{result!r}"
    assert "Y: 0.0 mm" in result, f"单位姿评估应为 0：{result!r}"
    assert "Z: 0.0 mm" in result, f"单位姿评估应为 0：{result!r}"
    assert "改进提示" in result, f"评估结果缺少改进提示：{result!r}"


def _assert_eval_error(result: str) -> None:
    assert "X:" in result and "mm" in result, f"评估结果缺少误差：{result!r}"
    assert "改进提示" in result, f"评估结果缺少改进提示：{result!r}"
    all_zero = (
        "X: 0.0 mm" in result
        and "Y: 0.0 mm" in result
        and "Z: 0.0 mm" in result
    )
    assert not all_zero, f"多条位姿评估结果应为误差：{result!r}"


def _assert_pose_rejected(
    dialog: PoseInputDialog,
    text: str,
    *needles: str,
) -> None:
    dialog.set_text(text)
    assert dialog.is_confirm_enabled(), f"输入后确定应可用：{text}"
    message = dialog.confirm()
    assert message, f"输入应失败：{text}"
    assert any(needle in message for needle in needles), (
        f"提示不符：input={text!r} message={message!r} expected={needles!r}"
    )
    dialog.dismiss_nested_message()


def _quat_norm(pose_text: str) -> float:
    values = [float(part.strip()) for part in pose_text.split(",")]
    qw, qx, qy, qz = values[3:]
    return (qw * qw + qx * qx + qy * qy + qz * qz) ** 0.5


def test_VIS_013741(analysis_page: AccuracyErrorAnalysisPage) -> None:
    """精度检查中评估误差功能测试"""
    evaluation = _goto_repeatability_evaluation(analysis_page)
    assert evaluation.is_open(), "未进入位姿数据页"

    # 1. 默认页面检查
    assert evaluation.pose_values() == [], (
        f"默认标定板位姿应为空：{evaluation.pose_values()}"
    )
    assert not evaluation.is_evaluate_enabled(), "默认评估误差应禁用"
    assert evaluation.evaluation_result() == "", (
        f"默认评估结果应为空：{evaluation.evaluation_result()!r}"
    )
    assert not evaluation.is_minus_enabled(), "未选中位姿时“-”应禁用"
    assert evaluation.plus_button().is_enabled(), "默认“+”应可用"

    # 2. 位姿为空时点击评估误差
    evaluation.evaluate_error_button().click_input()
    assert not evaluation.is_evaluate_enabled(), "空表时评估误差应禁用"
    assert evaluation.evaluation_result() == "", (
        f"空表评估后结果应仍为空：{evaluation.evaluation_result()!r}"
    )

    # 3. 点击“+”添加位姿
    dialog = evaluation.click_plus()
    assert dialog.is_open(), "未弹出位姿四元数输入弹窗"
    assert not dialog.is_confirm_enabled(), "空输入时确定应禁用"
    dialog.set_text(_POSE_UNEVEN)
    assert dialog.is_confirm_enabled(), "输入后确定应可用"
    message = dialog.confirm()
    assert message is None, f"合法位姿添加失败：{message}"
    assert evaluation.pose_values() == [_POSE_UNEVEN_STORED], (
        f"小数位未对齐：{evaluation.pose_values()}"
    )
    assert not evaluation.is_minus_enabled(), "未选中位姿时“-”应禁用"

    # 4. 四元数输入检查
    dialog = evaluation.click_plus()
    _assert_pose_rejected(dialog, "1,2,3,4,5,6", _POSE_COUNT_ERROR)
    _assert_pose_rejected(dialog, "1,2,3,4,5,6,7,8", _POSE_COUNT_ERROR)
    _assert_pose_rejected(dialog, "1,2,3,4,5,6,a", _POSE_COUNT_ERROR)
    _assert_pose_rejected(dialog, "1,2,3,4,5,6,@", _POSE_COUNT_ERROR)
    _assert_pose_rejected(dialog, "1,2,3,4,5,6,中", _POSE_COUNT_ERROR)
    _assert_pose_rejected(
        dialog,
        "1,2,3,4,5,6,7mm",
        _POSE_COUNT_ERROR,
        "范数不接近1",
    )
    _assert_pose_rejected(
        dialog,
        "0,0,0,0,0,0,0",
        _POSE_ZERO_ERROR,
    )
    set_clipboard_text(_VIZ_POSE)
    dialog.paste()
    assert "50.0" in dialog.value() and "1, 0, 0, 0" in dialog.value(), (
        f"无法粘贴 Viz 四元数：{dialog.value()!r}"
    )
    dialog.cancel()
    assert not dialog.is_open(), "取消后位姿输入应关闭"

    copied = evaluation.copy_pose_value(0)
    copied_parts = [part.strip() for part in copied.split(",") if part.strip()]
    assert len(copied_parts) == 7, f"复制内容不是 7 元位姿：{copied!r}"
    assert abs(_quat_norm(copied) - 1.0) < 1e-3, f"复制四元数未归一化：{copied}"

    # 5. 单个位姿点击评估误差
    result = evaluation.click_evaluate()
    _assert_eval_zero(result)

    # 6. 再次“+”后评估
    stored = evaluation.add_pose(_POSE_NORM)
    assert abs(_quat_norm(stored) - 1.0) < 1e-3, f"四元数未归一化：{stored}"
    assert evaluation.pose_count() == 2
    result = evaluation.click_evaluate()
    _assert_eval_error(result)

    # 7. 选中一个位姿，点击“-”删除
    evaluation.select_pose_row(0)
    assert evaluation.is_minus_enabled(), "选中位姿后“-”应可用"
    evaluation.delete_selected_pose()
    assert evaluation.pose_count() == 1, (
        f"删除后应剩 1 条：{evaluation.pose_values()}"
    )

    # 8. 再次评估
    result = evaluation.click_evaluate()
    _assert_eval_zero(result)

    # 9. 删除全部位姿后评估
    evaluation.delete_all_poses()
    assert evaluation.pose_values() == []
    evaluation.evaluate_error_button().click_input()
    assert not evaluation.is_evaluate_enabled(), "清空后评估误差应禁用"

    # 10. 正常添加位姿并评估
    evaluation.add_pose(_POSE_A)
    evaluation.add_pose(_POSE_B)
    assert evaluation.pose_count() == 2
    result = evaluation.click_evaluate()
    _assert_eval_error(result)

    # 11. 重复清空后再添加并评估
    evaluation.delete_all_poses()
    evaluation.add_pose(_POSE_A)
    evaluation.add_pose(_POSE_B)
    result = evaluation.click_evaluate()
    _assert_eval_error(result)


