# coding: utf-8
"""误差分析窗口打开、关闭与左侧导航可见性。"""

from pathlib import Path
import time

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
from core.settings_config import load_links, load_settings
from core.ui_text import ui_label, ui_text

_CHOICE_KEYS = {
    "是": "accuracy.choice.yes",
    "否": "accuracy.choice.no",
    "位置相近": "accuracy.choice.workpiece_near",
    "有明显的XYZ方向平移": "accuracy.choice.workpiece_shift",
    "有明显的旋转": "accuracy.choice.workpiece_rotate",
}


def _choice(token: str) -> str:
    return ui_label(_CHOICE_KEYS[token])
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


@pytest.mark.ui_smoke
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
        assert info.name == ui_text("accuracy.window_title")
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

@pytest.mark.ui_smoke
def test_navigation_panels_visible(
    analysis_page: AccuracyErrorAnalysisPage,
) -> None:
    """切换四个导航入口（视觉系统漂移自校正目前功能暂不支持），校验卡片标题与关键按钮可见。"""
    assert analysis_page.is_tool_introduction_open()
    intro_panel = analysis_page.click_tool_introduction()
    assert intro_panel.is_open()
    assert intro_panel.intro_banner_text()
    assert intro_panel.prompt_label().is_visible()
    assert intro_panel.evaluate_button().is_visible()
    assert intro_panel.suggested_check_label().is_visible()

    camera_panel = analysis_page.click_camera()
    assert camera_panel.is_open()
    assert camera_panel.card_titles() == ui_text("accuracy.camera_home_cards")
    assert camera_panel.intrinsic_check_button().is_visible()

    robot_panel = analysis_page.click_robot()
    assert robot_panel.is_open()
    assert robot_panel.card_titles() == ui_text("accuracy.robot_home_cards")
    assert robot_panel.dh_parameter_check_button().is_visible()
    assert robot_panel.absolute_accuracy_check_button().is_visible()
    assert robot_panel.repeatability_check_button().is_visible()

    extrinsic_panel = analysis_page.click_extrinsic_parameters()
    assert extrinsic_panel.is_open()
    assert extrinsic_panel.card_titles() in ui_text(
        "accuracy.extrinsic_home_cards"
    )
    assert extrinsic_panel.eih_extrinsic_analysis_button().is_visible()
    assert extrinsic_panel.eth_extrinsic_analysis_button().is_visible()

    # drift_panel = analysis_page.click_drift_correction()
    # assert drift_panel.is_open()
    # assert drift_panel.card_titles() == [
    #     card[0] for card in ui_text("accuracy.drift_home_cards")
    # ], f"误差分析-视觉系统漂移自校正首页卡片不符：{drift_panel.card_titles()}"

    # assert drift_panel.eih_drift_correction_button().is_visible()
    # assert drift_panel.eth_drift_correction_button().is_visible()


@pytest.mark.skip(reason="视觉系统漂移自校正页面功能暂不支持")
def test_drift_correction_home_from_tool_intro(
    analysis_page: AccuracyErrorAnalysisPage,
) -> None:
    """从工具介绍点击左侧视觉系统漂移自校正，进入首页并校验两张卡片。"""
    assert analysis_page.is_tool_introduction_open(), (
        "未停留在默认工具介绍页"
    )

    drift_panel = analysis_page.click_drift_correction()
    assert drift_panel.is_open(), "未进入视觉系统漂移自校正首页"
    assert analysis_page.is_navigation_open(ui_label("accuracy.nav.drift")), (
        "左侧导航未选中视觉系统漂移自校正"
    )

    expected_cards = ui_text("accuracy.drift_home_cards")
    titles = drift_panel.card_titles()
    assert titles == [card[0] for card in expected_cards], (
        f"首页卡片不符：{titles}"
    )
    for card in expected_cards:
        title = card[0]
        button = drift_panel.card_button(title)
        assert button.is_visible(), f"{title} 卡片不可见"
        assert button.is_enabled(), f"{title} 卡片不可点"
        texts = drift_panel.card_texts(title)
        assert texts == card, f"{title} 卡片文案不符：{texts}"


@pytest.mark.skip(reason="视觉系统漂移自校正页面功能暂不支持")
def test_eih_drift_introduction_from_home(
    analysis_page: AccuracyErrorAnalysisPage,
) -> None:
    """进入 EIH 介绍页，校验标题、详细文档、开始制作和步骤卡片后返回。"""
    drift_panel = analysis_page.click_drift_correction()
    intro = drift_panel.click_eih_drift_correction()
    assert intro.is_open(), "未进入 EIH 视觉系统漂移自校正介绍页"
    assert intro.title_label().window_text().strip() == ui_text(
        "accuracy.eih_drift_page_title"
    )
    assert intro.detailed_document_label().is_visible(), "详细文档不可见"
    assert intro.wizard_label().is_visible(), "部署向导不可见"
    assert intro.compensation_label().is_visible(), "系统漂移自动补偿不可见"
    assert intro.intro_description() == ui_text("accuracy.drift_home_cards")[0][1], (
        f"介绍页说明不符：{intro.intro_description()!r}"
    )

    start = intro.start_making_button()
    assert start.is_visible(), "开始制作按钮不可见"
    assert start.is_enabled(), "开始制作按钮不可点"
    back = intro.back_button()
    assert back.is_visible(), "返回按钮不可见"
    assert back.is_enabled(), "返回按钮不可点"

    expected_steps = ui_text("accuracy.eih_intro_steps")
    titles = intro.card_titles()
    assert titles == [step[0] for step in expected_steps], (
        f"介绍页步骤不符：{titles}"
    )
    icons = intro.step_index_icons()
    assert len(icons) == len(expected_steps), (
        f"步骤序号图数量不符：{len(icons)}"
    )
    for step in expected_steps:
        title = step[0]
        button = intro.card_button(title)
        assert button.is_visible(), f"{title} 步骤卡片不可见"
        texts = intro.card_texts(title)
        assert texts == step, f"{title} 步骤文案不符：{texts}"

    home = intro.click_previous()
    home_titles = [card[0] for card in ui_text("accuracy.drift_home_cards")]
    assert home.card_titles() == home_titles, (
        f"返回后未回到漂移首页：{home.card_titles()}"
    )


@pytest.mark.skip(reason="视觉系统漂移自校正页面功能暂不支持")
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
    assert ui_text("accuracy.unsaved_solution_title") in message, (
        f"未提示方案未保存：{message!r}"
    )
    assert ui_text("accuracy.unsaved_solution_body") in message, (
        f"提示正文不符：{message!r}"
    )
    assert ui_text("accuracy.confirm_button") in dialog.named_buttons(), (
        f"确定按钮缺失：{dialog.named_buttons()}"
    )
    dialog.confirm()

    assert intro.is_open(), "关闭提示后离开了 EIH 介绍页"
    assert intro.start_making_button().is_enabled(), "关闭提示后开始制作不可点"


@pytest.mark.skip(reason="视觉系统漂移自校正页面功能暂不支持")
def test_eth_drift_introduction_from_home(
    analysis_page: AccuracyErrorAnalysisPage,
) -> None:
    """进入 ETH 介绍页，校验标题、详细文档、开始制作和步骤卡片后返回。"""
    drift_panel = analysis_page.click_drift_correction()
    intro = drift_panel.click_eth_drift_correction()
    assert intro.is_open(), "未进入 ETH 视觉系统漂移自校正介绍页"
    assert intro.title_label().window_text().strip() == ui_text(
        "accuracy.eth_drift_page_title"
    )
    assert intro.detailed_document_label().is_visible(), "详细文档不可见"
    assert intro.wizard_label().is_visible(), "部署向导不可见"
    assert intro.compensation_label().is_visible(), "系统漂移自动补偿不可见"
    assert intro.robot_model_label().is_visible(), "机器人型号不可见"
    assert intro.deploy_method_label().is_visible(), (
        "部署方法和机器人控制方式不可见"
    )
    assert intro.intro_description() == ui_text("accuracy.drift_home_cards")[1][1], (
        f"介绍页说明不符：{intro.intro_description()!r}"
    )

    start = intro.start_making_button()
    assert start.is_visible(), "开始制作按钮不可见"
    assert start.is_enabled(), "开始制作按钮不可点"
    back = intro.back_button()
    assert back.is_visible(), "返回按钮不可见"
    assert back.is_enabled(), "返回按钮不可点"

    expected_steps = ui_text("accuracy.eth_intro_steps")
    titles = intro.card_titles()
    assert titles == [step[0] for step in expected_steps], (
        f"介绍页步骤不符：{titles}"
    )
    icons = intro.step_index_icons()
    assert len(icons) == len(expected_steps), (
        f"步骤序号图数量不符：{len(icons)}"
    )
    for step in expected_steps:
        title = step[0]
        button = intro.card_button(title)
        assert button.is_visible(), f"{title} 步骤卡片不可见"
        texts = intro.card_texts(title)
        assert texts == step, f"{title} 步骤文案不符：{texts}"

    home = intro.click_previous()
    home_titles = [card[0] for card in ui_text("accuracy.drift_home_cards")]
    assert home.card_titles() == home_titles, (
        f"返回后未回到漂移首页：{home.card_titles()}"
    )


@pytest.mark.skip(reason="视觉系统漂移自校正页面功能暂不支持")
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
    assert ui_text("accuracy.invalid_solution_title") in message, (
        f"未提示方案无效：{message!r}"
    )
    assert ui_text("accuracy.invalid_solution_body") in message, (
        f"提示正文不符：{message!r}"
    )
    assert ui_text("accuracy.confirm_button") in dialog.named_buttons(), (
        f"确定按钮缺失：{dialog.named_buttons()}"
    )
    dialog.confirm()

    assert intro.is_open(), "关闭提示后离开了 ETH 介绍页"
    assert intro.start_making_button().is_enabled(), "关闭提示后开始制作不可点"


@pytest.mark.skip(reason="视觉系统漂移自校正页面功能暂不支持")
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
    assert ui_text("accuracy.unsaved_solution_title") in eih_message, (
        f"EIH 未提示方案未保存：{eih_message!r}"
    )
    assert ui_text("accuracy.unsaved_solution_body") in eih_message, (
        f"EIH 提示正文不符：{eih_message!r}"
    )
    assert ui_text("accuracy.confirm_button") in eih_dialog.named_buttons(), (
        f"EIH 确定按钮缺失：{eih_dialog.named_buttons()}"
    )
    eih_dialog.confirm()
    assert eih.is_open(), "关闭提示后离开了 EIH 介绍页"
    assert eih.start_making_button().is_enabled(), "关闭提示后 EIH 开始制作不可点"

    home = eih.click_previous()
    home_titles = [card[0] for card in ui_text("accuracy.drift_home_cards")]
    assert home.card_titles() == home_titles, (
        f"返回后未回到漂移首页：{home.card_titles()}"
    )

    eth = home.click_eth_drift_correction()
    assert eth.is_open(), "未进入 ETH 介绍页"
    eth.click_start_making()
    # 同一条用例里方案仍是未保存临时方案，ETH 与 EIH 一样先拦截「未保存」。
    eth_dialog = UnsavedSolutionDialog.wait_for_open(analysis_page.handle)
    eth_message = eth_dialog.message_text()
    assert ui_text("accuracy.unsaved_solution_title") in eth_message, (
        f"ETH 未提示方案未保存：{eth_message!r}"
    )
    assert ui_text("accuracy.unsaved_solution_body") in eth_message, (
        f"ETH 提示正文不符：{eth_message!r}"
    )
    assert ui_text("accuracy.confirm_button") in eth_dialog.named_buttons(), (
        f"ETH 确定按钮缺失：{eth_dialog.named_buttons()}"
    )
    eth_dialog.confirm()
    assert eth.is_open(), "关闭提示后离开了 ETH 介绍页"
    assert eth.start_making_button().is_enabled(), "关闭提示后 ETH 开始制作不可点"


@pytest.mark.ui_regression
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


@pytest.mark.ui_regression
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


@pytest.mark.ui_regression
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


@pytest.mark.ui_regression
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



@pytest.mark.ui_regression
def test_tool_introduction_title_and_banner(
    analysis_page: AccuracyErrorAnalysisPage,
) -> None:
    """检查窗口标题，以及顶部提示默认折叠、展开后再收起。"""
    assert analysis_page.element_info.name == ui_text("accuracy.window_title")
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


@pytest.mark.ui_regression
def test_tool_introduction_questionnaire(
    analysis_page: AccuracyErrorAnalysisPage,
) -> None:
    """工具介绍问卷：默认态、互斥/多选、取消选中、评估按钮禁用与再评估。"""
    panel = analysis_page.click_tool_introduction()
    assert panel.is_open()

    eih_yes = panel.eih_same_position_option(_choice("是"))
    eih_no = panel.eih_same_position_option(_choice("否"))
    near = panel.workpiece_position_option(_choice("位置相近"))
    translate = panel.workpiece_position_option(_choice("有明显的XYZ方向平移"))
    rotate = panel.workpiece_position_option(_choice("有明显的旋转"))
    quality_yes = panel.point_cloud_quality_option(_choice("是"))
    quality_no = panel.point_cloud_quality_option(_choice("否"))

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

    panel.select_eih_same_position(_choice("是"))
    assert panel.option_toggle_state(eih_yes) == 1
    panel.select_eih_same_position(_choice("否"))
    assert panel.option_toggle_state(eih_no) == 1
    assert panel.option_toggle_state(eih_yes) == 0

    panel.select_workpiece_position(_choice("位置相近"))
    assert panel.option_toggle_state(near) == 1
    panel.select_workpiece_position(_choice("有明显的XYZ方向平移"))
    assert panel.option_toggle_state(translate) == 1
    assert panel.option_toggle_state(near) == 0
    panel.select_workpiece_position(_choice("有明显的旋转"))
    assert panel.option_toggle_state(translate) == 1
    assert panel.option_toggle_state(rotate) == 1
    assert panel.option_toggle_state(near) == 0
    panel.select_workpiece_position(_choice("位置相近"))
    assert panel.option_toggle_state(near) == 1
    assert panel.option_toggle_state(translate) == 0
    assert panel.option_toggle_state(rotate) == 0

    panel.select_point_cloud_quality(_choice("是"))
    assert panel.option_toggle_state(quality_yes) == 1
    panel.select_point_cloud_quality(_choice("否"))
    assert panel.option_toggle_state(quality_no) == 1
    assert panel.option_toggle_state(quality_yes) == 0

    panel.select_eih_same_position(_choice("是"))
    panel.deselect_eih_same_position(_choice("是"))
    assert panel.option_toggle_state(eih_yes) == 0, "再次点击未能取消选中"

    panel.clear_all_options()
    assert not panel.is_evaluate_enabled(), "取消全部选项后评估按钮应为禁用"
    panel.select_eih_same_position(_choice("是"))
    assert panel.is_evaluate_enabled(), "选中选项后评估按钮应变为可用"
    panel.deselect_eih_same_position(_choice("是"))
    assert not panel.is_evaluate_enabled(), "取消选中后评估按钮应再次禁用"

    panel.select_eih_same_position(_choice("否"))
    panel.select_workpiece_position(_choice("有明显的XYZ方向平移"))
    panel.select_point_cloud_quality(_choice("否"))
    panel.click_evaluate()
    first_items = panel.suggested_check_items()
    assert first_items, "评估后建议检查结果为空"
    assert ui_text("accuracy.evaluate_again_label") in panel.evaluate_button_text()

    panel.select_eih_same_position(_choice("是"))
    panel.select_workpiece_position(_choice("位置相近"))
    panel.select_point_cloud_quality(_choice("是"))
    panel.click_evaluate()
    second_items = panel.suggested_check_items()
    assert second_items, "重新评估后建议检查结果为空"


def _assert_robot_home(robot_panel) -> None:
    """机器人首页：三张卡片可见、标题完整。"""
    assert robot_panel.is_open(), "未回到机器人首页"
    titles = robot_panel.card_titles()
    assert titles == ui_text("accuracy.robot_home_cards"), (
        f"首页卡片不符：{titles}"
    )
    for title in titles:
        assert "…" not in title and "..." not in title, (
            f"卡片标题被折叠：{title!r}"
        )
        button = robot_panel.card_button(title)
        assert button.is_visible(), f"{title} 卡片不可见"
        assert button.is_enabled(), f"{title} 卡片不可点"


@pytest.mark.ui_smoke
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
# 选项文字用于点击，建议检查结果从 ui_texts 读取。
_VIS_013728_CASES = (
    ("eih", "是", "accuracy.vis_013728.eih_yes"),
    ("eih", "否", "accuracy.vis_013728.eih_no"),
    ("workpiece", "位置相近", "accuracy.vis_013728.workpiece_near"),
    ("workpiece", "有明显的XYZ方向平移", "accuracy.vis_013728.workpiece_shift"),
    ("workpiece", "有明显的旋转", "accuracy.vis_013728.workpiece_rotate"),
    ("quality", "是", "accuracy.vis_013728.quality_yes"),
    ("quality", "否", "accuracy.vis_013728.quality_no"),
)


@pytest.mark.ui_regression
def test_VIS_013728(
    analysis_page: AccuracyErrorAnalysisPage
) -> None:
    """只选一项再评估，查看对应建议检查文本。"""
    panel = analysis_page.click_tool_introduction()
    assert panel.is_open()

    actuals: list[tuple[str, str, tuple[str, ...]]] = []
    for kind, choice, expected_key in _VIS_013728_CASES:
        panel.clear_all_options()
        if kind == "eih":
            panel.select_eih_same_position(_choice(choice))
        elif kind == "workpiece":
            panel.select_workpiece_position(_choice(choice))
        else:
            panel.select_point_cloud_quality(_choice(choice))
        assert panel.is_evaluate_enabled(), f"只选{choice!r}后评估按钮仍禁用"
        panel.click_evaluate()
        items = tuple(panel.suggested_check_items())
        # print(f"只选{choice!r} → 建议检查：{'；'.join(items)}")
        actuals.append((kind, choice, items))

    expecteds = [
        (kind, choice, tuple(ui_text(expected_key)))
        for kind, choice, expected_key in _VIS_013728_CASES
    ]
    assert actuals == expecteds, (
        "建议检查与预期不一致：\n"
        f"实际={actuals}\n"
        f"期望={expecteds}"
    )



_VIS_013729_CASES = (
    (
        [("eih", "是"), ("quality", "是")],
        "accuracy.vis_013729.eih_yes_quality_yes",
    ),
    (
        [("eih", "是"), ("quality", "否")],
        "accuracy.vis_013729.eih_yes_quality_no",
    ),
    (
        [("eih", "否"), ("quality", "是")],
        "accuracy.vis_013729.eih_no_quality_yes",
    ),
    (
        [("eih", "否"), ("quality", "否")],
        "accuracy.vis_013729.eih_no_quality_no",
    ),
    (
        [("eih", "是"), ("workpiece", "位置相近")],
        "accuracy.vis_013729.eih_yes_workpiece_near",
    ),
    (
        [("eih", "是"), ("workpiece", "有明显的XYZ方向平移")],
        "accuracy.vis_013729.eih_yes_workpiece_shift",
    ),
    (
        [("eih", "是"), ("workpiece", "有明显的旋转")],
        "accuracy.vis_013729.eih_yes_workpiece_rotate",
    ),
    (
        [("eih", "否"), ("workpiece", "位置相近")],
        "accuracy.vis_013729.eih_no_workpiece_near",
    ),
    (
        [("eih", "否"), ("workpiece", "有明显的XYZ方向平移")],
        "accuracy.vis_013729.eih_no_workpiece_shift",
    ),
    (
        [("eih", "否"), ("workpiece", "有明显的旋转")],
        "accuracy.vis_013729.eih_no_workpiece_rotate",
    ),
    (
        [("workpiece", "位置相近"), ("quality", "是")],
        "accuracy.vis_013729.workpiece_near_quality_yes",
    ),
    (
        [("workpiece", "有明显的XYZ方向平移"), ("quality", "是")],
        "accuracy.vis_013729.workpiece_shift_quality_yes",
    ),
    (
        [("workpiece", "有明显的旋转"), ("quality", "是")],
        "accuracy.vis_013729.workpiece_rotate_quality_yes",
    ),
    (
        [("workpiece", "位置相近"), ("quality", "否")],
        "accuracy.vis_013729.workpiece_near_quality_no",
    ),
    (
        [("workpiece", "有明显的XYZ方向平移"), ("quality", "否")],
        "accuracy.vis_013729.workpiece_shift_quality_no",
    ),
    (
        [("workpiece", "有明显的旋转"), ("quality", "否")],
        "accuracy.vis_013729.workpiece_rotate_quality_no",
    ),
)


def _select_intro_choices(panel, selections: list[tuple[str, str]]) -> None:
    for kind, choice in selections:
        label = _choice(choice)
        if kind == "eih":
            panel.select_eih_same_position(label)
        elif kind == "workpiece":
            panel.select_workpiece_position(label)
        else:
            panel.select_point_cloud_quality(label)


@pytest.mark.ui_regression
def test_VIS_013729(analysis_page: AccuracyErrorAnalysisPage) -> None:
    """选择两项后检查评估结果。"""
    panel = analysis_page.click_tool_introduction()
    assert panel.is_open()

    actuals: list[tuple[str, ...]] = []
    for selections, expected_key in _VIS_013729_CASES:
        panel.clear_all_options()
        _select_intro_choices(panel, selections)
        labels = " + ".join(repr(choice) for _, choice in selections)
        assert panel.is_evaluate_enabled(), f"选{labels}后评估按钮仍禁用"
        panel.click_evaluate()
        items = tuple(panel.suggested_check_items())
        print(f"选{labels} → 建议检查：{'；'.join(items)}")
        actuals.append(items)

    expecteds = [
        tuple(ui_text(expected_key)) for _, expected_key in _VIS_013729_CASES
    ]
    assert actuals == expecteds, (
        "建议检查与预期不一致：\n"
        f"实际={actuals}\n"
        f"期望={expecteds}"
    )


_VIS_013730_CASES = (
    (
        [("eih", "是"), ("workpiece", "位置相近"), ("quality", "是")],
        "accuracy.vis_013730.eih_yes_near_quality_yes",
    ),
    (
        [("eih", "是"), ("workpiece", "位置相近"), ("quality", "否")],
        "accuracy.vis_013730.eih_yes_near_quality_no",
    ),
    (
        [("eih", "否"), ("workpiece", "位置相近"), ("quality", "是")],
        "accuracy.vis_013730.eih_no_near_quality_yes",
    ),
    (
        [("eih", "否"), ("workpiece", "位置相近"), ("quality", "否")],
        "accuracy.vis_013730.eih_no_near_quality_no",
    ),
    (
        [("eih", "是"), ("workpiece", "有明显的XYZ方向平移"), ("quality", "是")],
        "accuracy.vis_013730.eih_yes_shift_quality_yes",
    ),
    (
        [("eih", "是"), ("workpiece", "有明显的XYZ方向平移"), ("quality", "否")],
        "accuracy.vis_013730.eih_yes_shift_quality_no",
    ),
    (
        [("eih", "否"), ("workpiece", "有明显的XYZ方向平移"), ("quality", "是")],
        "accuracy.vis_013730.eih_no_shift_quality_yes",
    ),
    (
        [("eih", "否"), ("workpiece", "有明显的XYZ方向平移"), ("quality", "否")],
        "accuracy.vis_013730.eih_no_shift_quality_no",
    ),
    (
        [("eih", "是"), ("workpiece", "有明显的旋转"), ("quality", "是")],
        "accuracy.vis_013730.eih_yes_rotate_quality_yes",
    ),
    (
        [("eih", "是"), ("workpiece", "有明显的旋转"), ("quality", "否")],
        "accuracy.vis_013730.eih_yes_rotate_quality_no",
    ),
    (
        [("eih", "否"), ("workpiece", "有明显的旋转"), ("quality", "是")],
        "accuracy.vis_013730.eih_no_rotate_quality_yes",
    ),
    (
        [("eih", "否"), ("workpiece", "有明显的旋转"), ("quality", "否")],
        "accuracy.vis_013730.eih_no_rotate_quality_no",
    ),
    (
        [
            ("eih", "是"),
            ("workpiece", "有明显的XYZ方向平移"),
            ("workpiece", "有明显的旋转"),
        ],
        "accuracy.vis_013730.eih_yes_shift_rotate",
    ),
    (
        [
            ("eih", "否"),
            ("workpiece", "有明显的XYZ方向平移"),
            ("workpiece", "有明显的旋转"),
        ],
        "accuracy.vis_013730.eih_no_shift_rotate",
    ),
    (
        [
            ("quality", "是"),
            ("workpiece", "有明显的XYZ方向平移"),
            ("workpiece", "有明显的旋转"),
        ],
        "accuracy.vis_013730.quality_yes_shift_rotate",
    ),
    (
        [
            ("quality", "否"),
            ("workpiece", "有明显的XYZ方向平移"),
            ("workpiece", "有明显的旋转"),
        ],
        "accuracy.vis_013730.quality_no_shift_rotate",
    ),
)


@pytest.mark.ui_regression
def test_VIS_013730(analysis_page: AccuracyErrorAnalysisPage) -> None:
    """选择三项后检查评估结果。"""
    panel = analysis_page.click_tool_introduction()
    assert panel.is_open()

    actuals: list[tuple[str, ...]] = []
    for selections, expected_key in _VIS_013730_CASES:
        panel.clear_all_options()
        _select_intro_choices(panel, selections)
        labels = " + ".join(repr(choice) for _, choice in selections)
        assert panel.is_evaluate_enabled(), f"选{labels}后评估按钮仍禁用"
        panel.click_evaluate()
        items = tuple(panel.suggested_check_items())
        actuals.append(items)

    expecteds = [
        tuple(ui_text(expected_key)) for _, expected_key in _VIS_013730_CASES
    ]
    assert actuals == expecteds, (
        "建议检查与预期不一致：\n"
        f"实际={actuals}\n"
        f"期望={expecteds}"
    )


_VIS_013731_CASES = (
    (
        [
            ("eih", "是"),
            ("quality", "是"),
            ("workpiece", "有明显的XYZ方向平移"),
            ("workpiece", "有明显的旋转"),
        ],
        "accuracy.vis_013731.eih_yes_quality_yes_shift_rotate",
    ),
    (
        [
            ("eih", "是"),
            ("quality", "否"),
            ("workpiece", "有明显的XYZ方向平移"),
            ("workpiece", "有明显的旋转"),
        ],
        "accuracy.vis_013731.eih_yes_quality_no_shift_rotate",
    ),
    (
        [
            ("eih", "否"),
            ("quality", "是"),
            ("workpiece", "有明显的XYZ方向平移"),
            ("workpiece", "有明显的旋转"),
        ],
        "accuracy.vis_013731.eih_no_quality_yes_shift_rotate",
    ),
    (
        [
            ("eih", "否"),
            ("quality", "否"),
            ("workpiece", "有明显的XYZ方向平移"),
            ("workpiece", "有明显的旋转"),
        ],
        "accuracy.vis_013731.eih_no_quality_no_shift_rotate",
    ),
)


@pytest.mark.ui_regression
def test_VIS_013731(analysis_page: AccuracyErrorAnalysisPage) -> None:
    """选择四项后检查评估结果。"""
    panel = analysis_page.click_tool_introduction()
    assert panel.is_open()

    actuals: list[tuple[str, ...]] = []
    for selections, expected_key in _VIS_013731_CASES:
        panel.clear_all_options()
        _select_intro_choices(panel, selections)
        labels = " + ".join(repr(choice) for _, choice in selections)
        assert panel.is_evaluate_enabled(), f"选{labels}后评估按钮仍禁用"
        panel.click_evaluate()
        items = tuple(panel.suggested_check_items())
        # print(f"选{labels} → 建议检查：{'；'.join(items)}")
        actuals.append(items)

    expecteds = [
        tuple(ui_text(expected_key)) for _, expected_key in _VIS_013731_CASES
    ]
    assert actuals == expecteds, (
        "建议检查与预期不一致：\n"
        f"实际={actuals}\n"
        f"期望={expecteds}"
    )


@pytest.mark.ui_smoke
def test_VIS_013733(analysis_page: AccuracyErrorAnalysisPage) -> None:
    """连接相机卡片、Viewer 图标及打开按钮状态。"""
    camera = analysis_page.click_camera()
    assert camera.is_open(), "未进入相机首页"

    intrinsic = camera.click_intrinsic_check()
    assert intrinsic.is_open(), "未进入相机内参引导页"
    assert intrinsic.card_button(ui_text("accuracy.intrinsic_steps")[0]).is_visible(), (
        "连接相机卡片不可见"
    )

    description = intrinsic.connect_camera_description()
    assert description, "连接相机说明为空"
    assert "…" not in description and "..." not in description, (
        f"连接相机说明被折叠：{description!r}"
    )
    assert (
        "Viewer" in description
        or ui_text("accuracy.intrinsic_camera_word") in description
    ), f"连接相机说明不符：{description!r}"
    assert intrinsic.viewer_icon().is_visible(), "Viewer 图标不可见"

    open_button = intrinsic.open_viewer_button()
    assert open_button.is_visible(), "打开按钮不可见"
    assert intrinsic.is_open_viewer_enabled(), "打开按钮不可点击"


_BASELINE_DIR = Path(__file__).parent / "baselines"
_INTRINSIC_STEP_BASELINES = (
    ("camera_intrinsic_step_01.png", "camera_intrinsic_viewer.png"),
    ("camera_intrinsic_step_02.png", "camera_intrinsic_open_tool.png"),
    ("camera_intrinsic_step_03.png", "camera_intrinsic_check_steps.png"),
    ("camera_intrinsic_step_04.png", "camera_intrinsic_check_result.png"),
)
_ROBOT_REPEATABILITY_STEP_BASELINES = (
    ("robot_repeatability_image_01.png", "robot_repeatability_image_02.png"),
    ("robot_repeatability_image_03.png", "robot_repeatability_image_04.png"),
    ("robot_repeatability_image_05.png", "robot_repeatability_image_06.png"),
    ("robot_repeatability_image_07.png", "robot_repeatability_image_08.png"),
)
_ROBOT_FIXED_GRASP_OPERATION_BASELINE = "robot_fixed_grasp_operation.png"
_ROBOT_HOME_IMAGE_BASELINES = (
    "robot_home_image_01.png",
    "robot_home_image_02.png",
    "robot_home_image_03.png",
)
_EXTRINSIC_HOME_IMAGE_BASELINES = (
    "extrinsic_home_image_01.png",
    "extrinsic_home_image_02.png",
)
_EIH_EXTRINSIC_STEP_BASELINES = tuple(
    (
        f"eih_extrinsic_image_{index:02d}.png",
        f"eih_extrinsic_image_{index + 1:02d}.png",
    )
    for index in range(1, 11, 2)
)
_ETH_EXTRINSIC_STEP_BASELINES = tuple(
    (
        f"eth_extrinsic_image_{index:02d}.png",
        f"eth_extrinsic_image_{index + 1:02d}.png",
    )
    for index in range(1, 9, 2)
)
_SSIM_ARTIFACT_DIR = Path("artifacts") / "ssim-mismatches"
_SSIM_THRESHOLD = 0.95


def _baseline_path(filename: str) -> Path:
    """即使图片内容相同，也只使用当前语言的独立基线。"""
    return _BASELINE_DIR / load_settings().ui_language / filename


def _capture_control_image(panel, control):
    """截取完整渲染控件；滚动页面会先将控件完整移入内容视口。"""
    for _ in range(3):
        image = panel.capture_complete_control_image(control)
        if image is not None:
            return image
        time.sleep(0.2)
    raise RuntimeError("控件截图失败：连续 3 次未返回图片")


def _assert_image_matches_baseline(
    live, filename: str, *, align_one_pixel: bool = False
) -> None:
    """实机截图应与基线图片具有足够高的 SSIM 相似度。"""
    from PIL import Image

    from utils.image_similarity import (
        save_mismatch_artifacts,
        structural_similarity,
    )

    baseline_path = _baseline_path(filename)
    if not baseline_path.is_file():
        raise FileNotFoundError(f"缺少图片基线，请在对应语言界面采集：{baseline_path}")
    with Image.open(baseline_path) as baseline:
        score, difference = structural_similarity(
            live, baseline, align_one_pixel=align_one_pixel
        )
    if score >= _SSIM_THRESHOLD:
        return
    actual_path, difference_path = save_mismatch_artifacts(
        live,
        difference,
        _SSIM_ARTIFACT_DIR / load_settings().ui_language,
        filename,
    )
    raise AssertionError(
        f"{filename} 与实机控件截图 SSIM={score:.4f}，"
        f"阈值={_SSIM_THRESHOLD:.2f}；"
        f"实机截图={actual_path}，差异图={difference_path}"
    )


def _assert_control_matches_baseline(panel, control, filename: str) -> None:
    """完整截取实机控件并与基线图片进行 SSIM 比对。"""
    _assert_image_matches_baseline(
        _capture_control_image(panel, control),
        filename,
        align_one_pixel=control.element_info.control_type == "Image",
    )


def _capture_table_body_image(panel, table):
    """截取位姿表除表头外的内容区域。"""
    image = _capture_control_image(panel, table)
    table_rect = table.rectangle()
    header_bottoms = [
        header.rectangle().bottom
        for header in table.descendants(control_type="Header")
        if header.is_visible()
    ]
    if not header_bottoms:
        raise RuntimeError("位姿表未找到可见表头")
    body_top = max(header_bottoms) - table_rect.top
    if not 0 < body_top < image.height:
        raise RuntimeError(
            f"位姿表内容区域高度异常：body_top={body_top}, image={image.size}"
        )
    return image.crop((0, body_top, image.width, image.height))


@pytest.mark.ui_regression
def test_camera_intrinsic_control_texts(
    analysis_page: AccuracyErrorAnalysisPage,
) -> None:
    """校验相机内参首页及引导页的控件标题和说明文字。"""
    camera = analysis_page.click_camera()
    assert camera.is_open(), "未进入相机首页"
    home_title = ui_text("accuracy.camera_home_cards")[0]
    home_texts = camera.card_texts(home_title)
    assert home_texts[0] == home_title, f"首页卡片标题不符：{home_texts!r}"
    assert home_texts[1] == ui_text("accuracy.camera_home_card_description"), (
        f"首页卡片说明不符：{home_texts!r}"
    )

    intrinsic = camera.click_intrinsic_check()
    assert intrinsic.is_open(), "未进入相机内参引导页"
    assert intrinsic.title_label().window_text().strip() == home_title, (
        "相机内参引导页顶部标题不符"
    )
    steps = ui_text("accuracy.intrinsic_steps")
    descriptions = ui_text("accuracy.intrinsic_step_descriptions")
    for title, description in zip(steps, descriptions, strict=True):
        texts = intrinsic.step_texts(title)
        assert texts[0] == title, f"步骤标题不符：{texts!r}"
        assert texts[1] == description, f"{title} 说明不符：{texts[1]!r}"


@pytest.mark.ui_regression
@pytest.mark.image_template
def test_camera_intrinsic_images_match_baselines(
    analysis_page: AccuracyErrorAnalysisPage,
) -> None:
    """以 SSIM 比对相机内参页面的实机控件截图与基线图片比对。"""
    camera = analysis_page.click_camera()
    assert camera.is_open(), "未进入相机首页"
    _assert_control_matches_baseline(
        camera,
        camera.intrinsic_check_icon(),
        "camera_intrinsic_check.png",
    )

    intrinsic = camera.click_intrinsic_check()
    assert intrinsic.is_open(), "未进入相机内参引导页"
    pairs = intrinsic.step_image_pairs()
    assert len(pairs) == len(_INTRINSIC_STEP_BASELINES), (
        f"内参步骤图片数量不符：{len(pairs)}"
    )
    for (index_icon, illustration), (index_name, illustration_name) in zip(
        pairs,
        _INTRINSIC_STEP_BASELINES,
        strict=True,
    ):
        _assert_control_matches_baseline(intrinsic, index_icon, index_name)
        _assert_control_matches_baseline(
            intrinsic,
            illustration,
            illustration_name,
        )


@pytest.mark.ui_regression
@pytest.mark.image_template
def test_robot_repeatability_images_match_baselines(
    analysis_page: AccuracyErrorAnalysisPage,
) -> None:
    """以 SSIM 比对机器人重复精度流程中的完整图片与基线图片比对。"""
    repeatability = analysis_page.click_robot().click_repeatability_check()
    pairs = repeatability.step_image_pairs()
    assert len(pairs) == len(_ROBOT_REPEATABILITY_STEP_BASELINES), (
        f"机器人重复精度步骤图片数量不符：{len(pairs)}"
    )
    for (index_icon, illustration), (index_name, illustration_name) in zip(
        pairs,
        _ROBOT_REPEATABILITY_STEP_BASELINES,
        strict=True,
    ):
        _assert_control_matches_baseline(
            repeatability,
            index_icon,
            index_name,
        )
        _assert_control_matches_baseline(
            repeatability,
            illustration,
            illustration_name,
        )

    repeatability.eih_option_button().click_input()
    operation = repeatability.click_next()
    _assert_control_matches_baseline(
        operation,
        operation.illustration(),
        "robot_repeat_operation.png",
    )

    fixed_grasp_home = operation.click_previous()
    fixed_grasp_home.fixed_grasp_option_button().click_input()
    fixed_grasp_operation = fixed_grasp_home.click_fixed_grasp_next()
    _assert_control_matches_baseline(
        fixed_grasp_operation,
        fixed_grasp_operation.illustration(),
        _ROBOT_FIXED_GRASP_OPERATION_BASELINE,
    )

    fixed_grasp_evaluation = fixed_grasp_operation.click_next()
    large_images = fixed_grasp_evaluation.unconfigured_main_images()
    assert not large_images, "固定抓取点检测评估页出现未配置基线的主图片"


@pytest.mark.ui_regression
@pytest.mark.image_template
def test_robot_home_images_match_baselines(
    analysis_page: AccuracyErrorAnalysisPage,
) -> None:
    """以 SSIM 比对机器人一级检查页的全部图片与基线。"""
    robot = analysis_page.click_robot()
    images = robot.home_images()
    assert len(images) == len(_ROBOT_HOME_IMAGE_BASELINES), (
        f"机器人一级页面图片数量不符：{len(images)}"
    )
    for image, filename in zip(
        images,
        _ROBOT_HOME_IMAGE_BASELINES,
        strict=True,
    ):
        _assert_control_matches_baseline(robot, image, filename)


@pytest.mark.ui_regression
@pytest.mark.image_template
def test_extrinsic_home_images_match_baselines(
    analysis_page: AccuracyErrorAnalysisPage,
) -> None:
    """以 SSIM 比对外参一级检查页的全部图片与基线。"""
    extrinsic = analysis_page.click_extrinsic_parameters()
    images = extrinsic.home_images()
    assert len(images) == len(_EXTRINSIC_HOME_IMAGE_BASELINES), (
        f"外参一级页面图片数量不符：{len(images)}"
    )
    for image, filename in zip(
        images,
        _EXTRINSIC_HOME_IMAGE_BASELINES,
        strict=True,
    ):
        _assert_control_matches_baseline(extrinsic, image, filename)


@pytest.mark.ui_regression
@pytest.mark.image_template
def test_dh_parameter_image_matches_baseline(
    analysis_page: AccuracyErrorAnalysisPage,
) -> None:
    """以 SSIM 比对 DH 参数检查页的机器人示意图。"""
    dh = analysis_page.click_robot().click_dh_parameter_check()
    _assert_control_matches_baseline(
        dh,
        dh.illustration(),
        "dh_parameters.png",
    )


@pytest.mark.ui_regression
@pytest.mark.image_template
def test_robot_absolute_accuracy_images_match_baselines(
    analysis_page: AccuracyErrorAnalysisPage,
) -> None:
    """以 SSIM 比对机器人绝对精度检查流程中的全部图片与基线。"""
    robot = analysis_page.click_robot()
    zero = robot.click_absolute_accuracy_check()
    _assert_control_matches_baseline(
        zero,
        zero.illustration(),
        "robot_zero_point.png",
    )

    move = zero.click_next()
    _assert_control_matches_baseline(
        move,
        move.illustration(),
        "robot_move_distance.png",
    )

    rotate = move.click_next()
    _assert_control_matches_baseline(
        rotate,
        rotate.illustration(),
        "robot_point_rotation.png",
    )

    recommend = rotate.click_next()
    images = [
        control
        for control in recommend.root().descendants(control_type="Image")
        if control.is_visible()
    ]
    assert not images, "绝对精度建议页出现未配置基线的图片"


@pytest.mark.ui_regression
@pytest.mark.image_template
def test_extrinsic_images_match_baselines(
    analysis_page: AccuracyErrorAnalysisPage,
) -> None:
    """以 SSIM 比对 EIH、ETH 外参分析流程中的全部图片和位姿表区域。"""
    home = analysis_page.click_extrinsic_parameters()

    eih_project = home.click_eih_extrinsic_analysis()
    eih_pairs = eih_project.step_image_pairs()
    assert len(eih_pairs) == len(_EIH_EXTRINSIC_STEP_BASELINES), (
        f"EIH 工程搭建图片数量不符：{len(eih_pairs)}"
    )
    for (index_icon, illustration), (index_name, illustration_name) in zip(
        eih_pairs,
        _EIH_EXTRINSIC_STEP_BASELINES,
        strict=True,
    ):
        _assert_control_matches_baseline(eih_project, index_icon, index_name)
        _assert_control_matches_baseline(
            eih_project,
            illustration,
            illustration_name,
        )

    eih_operation = eih_project.click_next()
    _assert_control_matches_baseline(
        eih_operation,
        eih_operation.illustration(),
        "eih_operation.png",
    )

    eih_evaluation = eih_operation.click_next()
    pose_table = eih_evaluation.pose_table()
    _assert_control_matches_baseline(
        eih_evaluation,
        pose_table,
        "eih_pose_table_empty_full.png",
    )
    _assert_image_matches_baseline(
        _capture_table_body_image(eih_evaluation, pose_table),
        "eih_pose_table_empty.png",
    )

    home = (
        eih_evaluation.click_previous()
        .click_previous()
        .click_previous()
    )
    eth_project = home.click_eth_extrinsic_analysis()
    eth_pairs = eth_project.step_image_pairs()
    assert len(eth_pairs) == len(_ETH_EXTRINSIC_STEP_BASELINES), (
        f"ETH 工程搭建图片数量不符：{len(eth_pairs)}"
    )
    for (index_icon, illustration), (index_name, illustration_name) in zip(
        eth_pairs,
        _ETH_EXTRINSIC_STEP_BASELINES,
        strict=True,
    ):
        _assert_control_matches_baseline(eth_project, index_icon, index_name)
        _assert_control_matches_baseline(
            eth_project,
            illustration,
            illustration_name,
        )

    point_cloud = eth_project.click_next()
    _assert_control_matches_baseline(
        point_cloud,
        point_cloud.illustration(),
        "eth_point_cloud.png",
    )

    virtual_tcp = point_cloud.click_next()
    _assert_control_matches_baseline(
        virtual_tcp,
        virtual_tcp.illustration(),
        "eth_virtual_tcp.png",
    )

    other_area = virtual_tcp.click_next()
    _assert_control_matches_baseline(
        other_area,
        other_area.illustration(),
        "eth_other_area.png",
    )

    recommend = other_area.click_next()
    images = [
        control
        for control in recommend.root().descendants(control_type="Image")
        if control.is_visible()
    ]
    assert not images, "ETH 建议页出现未配置基线的图片"


@pytest.mark.ui_regression
def test_extrinsic_control_texts(
    analysis_page: AccuracyErrorAnalysisPage,
) -> None:
    """逐字校验外参下的 EIH、ETH 外参分析流程的实机文案。"""
    home = analysis_page.click_extrinsic_parameters()
    expected_home_sets = ui_text("accuracy.extrinsic_home_cards")
    assert home.card_titles() in expected_home_sets, (
        f"外参首页卡片文案不符：{home.card_titles()!r}"
    )

    eih_project = home.click_eih_extrinsic_analysis()
    assert eih_project.title_label().window_text().strip() == ui_label(
        "accuracy.eih_extrinsic_page_title"
    )
    assert eih_project.project_setup_label().window_text().strip() == ui_label(
        "accuracy.build_project"
    )
    eih_project.scroll_to_bottom()
    assert tuple(eih_project.step_descriptions().items()) == tuple(
        tuple(item) for item in ui_text("accuracy.eih_project_steps")
    )

    eih_operation = eih_project.click_next()
    assert eih_operation.title_label().window_text().strip() == ui_label(
        "accuracy.eih_extrinsic_page_title"
    )
    eih_operation.scroll_to_bottom()
    assert eih_operation.instruction() == ui_text(
        "accuracy.eih_operation_steps"
    )

    eih_evaluation = eih_operation.click_next()
    assert eih_evaluation.title_label().window_text().strip() == ui_label(
        "accuracy.eih_extrinsic_page_title"
    )
    assert eih_evaluation.pose_data_label().window_text().strip() == ui_label(
        "accuracy.pose_data"
    )
    assert eih_evaluation.result_label().window_text().strip() == ui_label(
        "accuracy.evaluation_result"
    )
    assert (
        eih_evaluation.evaluate_error_button().window_text().strip()
        == ui_label("accuracy.evaluate_error")
    )
    eih_evaluation.scroll_to_bottom()
    assert eih_evaluation.table_header_names() == ui_text(
        "accuracy.eih_table_headers"
    )

    home = (
        eih_evaluation.click_previous()
        .click_previous()
        .click_previous()
    )
    eth_project = home.click_eth_extrinsic_analysis()
    assert eth_project.title_label().window_text().strip() == ui_label(
        "accuracy.eth_extrinsic_page_title"
    )
    assert eth_project.text_label(
        ui_label("accuracy.build_project")
    ).window_text().strip() == ui_label("accuracy.build_project")
    eth_project.scroll_to_bottom()
    assert tuple(eth_project.step_descriptions().items()) == tuple(
        tuple(item) for item in ui_text("accuracy.eth_project_steps")
    )

    def assert_eth_operation_texts(panel, index: int, title_key: str) -> None:
        assert panel.title_label().window_text().strip() == ui_label(
            "accuracy.eth_extrinsic_page_title"
        )
        assert panel.operation_title() == ui_label(title_key)
        assert panel.operation_method_label().window_text().strip() == ui_label(
            "accuracy.operation_method"
        )
        panel.scroll_to_bottom()
        assert panel.operation_steps() == ui_text("accuracy.eth_operation_steps")[
            index
        ]

    point_cloud = eth_project.click_next()
    assert_eth_operation_texts(
        point_cloud,
        0,
        "accuracy.eth_operation_point_cloud",
    )
    virtual_tcp = point_cloud.click_next()
    assert_eth_operation_texts(
        virtual_tcp,
        1,
        "accuracy.eth_operation_virtual_tcp",
    )
    other_area = virtual_tcp.click_next()
    assert_eth_operation_texts(
        other_area,
        2,
        "accuracy.eth_operation_other_area",
    )

    recommendations = other_area.click_next()
    assert recommendations.title_label().window_text().strip() == ui_label(
        "accuracy.eth_extrinsic_page_title"
    )
    recommendations.scroll_to_bottom()
    assert recommendations.recommendation_texts() == ui_text(
        "accuracy.eth_recommendations"
    )


@pytest.mark.ui_smoke
def test_VIS_013735(analysis_page: AccuracyErrorAnalysisPage) -> None:
    """机器人精度首页卡片进入与上一步返回。"""
    robot = analysis_page.click_robot()
    _assert_robot_home(robot)

    dh = robot.click_dh_parameter_check()
    assert dh.is_open(), "未进入 DH 参数检查页"
    assert dh.title_label().window_text().strip() == ui_text(
        "accuracy.dh_page_title"
    )
    assert dh.previous_button().is_visible(), "DH 页上一步按钮不可见"

    robot = dh.click_previous()
    _assert_robot_home(robot)

    absolute = robot.click_absolute_accuracy_check()
    assert absolute.is_open(), "未进入机器人绝对精度检查页"
    assert absolute.title_label().window_text().strip() == ui_text(
        "accuracy.absolute_accuracy_page_title"
    )
    assert absolute.previous_button().is_visible(), (
        "绝对精度页上一步按钮不可见"
    )

    robot = absolute.click_previous()
    _assert_robot_home(robot)

    repeat = robot.click_repeatability_check()
    assert repeat.is_open(), "未进入机器人重复精度检查页"
    assert repeat.title_label().window_text().strip() == ui_text(
        "accuracy.repeatability_page_title"
    )
    assert repeat.previous_button().is_visible(), (
        "重复精度页上一步按钮不可见"
    )
 

_ABSOLUTE_DOCS_PATH = "accuracy-error-analysis-tool-robot-absolute"
_SCREENSHOT_DIR = Path(__file__).parent / "screenshots"


def _screenshot_path(filename: str) -> Path:
    """按当前界面语言保存整窗截图，避免不同语言的同名文件互相覆盖。"""
    return _SCREENSHOT_DIR / load_settings().ui_language / filename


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


@pytest.mark.ui_regression
def test_VIS_013736(analysis_page: AccuracyErrorAnalysisPage) -> None:
    """机械臂绝对精度检查全部页面及跳转检查。"""
    robot = analysis_page.click_robot()
    zero = robot.click_absolute_accuracy_check()
    assert zero.is_open(), "未进入零点检查页"
    assert zero.title_label().window_text().strip() == ui_text(
        "accuracy.absolute_accuracy_page_title"
    )
    _assert_text_complete(zero.instruction(), "零点页说明")
    assert zero.previous_button().is_visible(), "零点页上一步不可见"
    assert zero.next_button().is_visible(), "零点页下一步不可见"
    assert zero.detailed_document_label().is_visible(), "零点页详细文档不可见"
    analysis_page.save_screenshot(_screenshot_path("vis_013736_zero_point.png"))
    _open_absolute_docs_and_back(analysis_page, zero)

    move = zero.click_next()
    assert move.is_open(), "未进入平移检查页"
    _assert_text_complete(move.instruction(), "平移页说明")
    assert move.previous_button().is_visible(), "平移页上一步不可见"
    assert move.next_button().is_visible(), "平移页下一步不可见"
    assert move.detailed_document_label().is_visible(), "平移页详细文档不可见"
    analysis_page.save_screenshot(
        _screenshot_path("vis_013736_move_distance.png")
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
        _screenshot_path("vis_013736_point_rotation.png")
    )
    _open_absolute_docs_and_back(analysis_page, rotate)

    recommend = rotate.click_next()
    assert recommend.is_open(), "未进入绝对精度建议页"
    assert recommend.title_label().window_text().strip() == ui_text(
        "accuracy.absolute_accuracy_page_title"
    )
    texts = tuple(recommend.recommendation_texts())
    assert texts == tuple(ui_text("accuracy.absolute_recommendations")), (
        f"建议页说明不符：{texts}"
    )
    assert recommend.previous_button().is_visible(), "建议页上一步不可见"
    assert recommend.detailed_document_label().is_visible(), (
        "建议页详细文档不可见"
    )
    assert not recommend.has_next_button(), "建议页不应有下一步"
    analysis_page.save_screenshot(
        _screenshot_path("vis_013736_recommendations.png")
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
    assert home.title_label().window_text().strip() == ui_text(
        "accuracy.repeatability_page_title"
    )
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


@pytest.mark.ui_regression
def test_robot_control_texts(
    analysis_page: AccuracyErrorAnalysisPage,
) -> None:
    """逐字校验当前语言下机器人页面的实机文案。"""
    robot = analysis_page.click_robot()
    assert robot.card_titles() == ui_text("accuracy.robot_home_cards")

    dh = robot.click_dh_parameter_check()
    assert dh.title_label().window_text().strip() == ui_label(
        "accuracy.dh_page_title"
    )
    assert dh.explanation() == ui_text("accuracy.dh_explanation")

    robot = dh.click_previous()
    zero = robot.click_absolute_accuracy_check()
    assert zero.title_label().window_text().strip() == ui_label(
        "accuracy.absolute_accuracy_page_title"
    )
    assert zero.instruction() == ui_text("accuracy.absolute_zero_instruction")

    move = zero.click_next()
    assert move.title_label().window_text().strip() == ui_label(
        "accuracy.absolute_accuracy_page_title"
    )
    assert move.instruction() == ui_text("accuracy.absolute_move_instruction")

    rotate = move.click_next()
    assert rotate.title_label().window_text().strip() == ui_label(
        "accuracy.absolute_accuracy_page_title"
    )
    assert rotate.check_method_label().window_text().strip() == ui_label(
        "accuracy.point_rotation_method"
    )
    assert rotate.operation_method_label().window_text().strip() == ui_label(
        "accuracy.operation_method"
    )
    assert rotate.operation_steps() == ui_text("accuracy.absolute_rotate_steps")

    recommend = rotate.click_next()
    assert recommend.title_label().window_text().strip() == ui_label(
        "accuracy.absolute_accuracy_page_title"
    )
    assert recommend.recommendation_texts() == ui_text(
        "accuracy.absolute_recommendations"
    )

    robot = (
        recommend.click_previous()
        .click_previous()
        .click_previous()
        .click_previous()
    )
    repeatability = robot.click_repeatability_check()
    assert repeatability.title_label().window_text().strip() == ui_label(
        "accuracy.repeatability_page_title"
    )
    assert tuple(repeatability.step_descriptions().items()) == tuple(
        tuple(item) for item in ui_text("accuracy.repeatability_home_steps")
    )
    assert repeatability.eih_photo_position_label().window_text().strip() == ui_label(
        "accuracy.eih_photo_position"
    )
    assert (
        repeatability.fixed_grasp_point_label().window_text().strip()
        == ui_label("accuracy.fixed_grasp_point")
    )

    operation = repeatability.click_next()
    assert operation.title_label().window_text().strip() == ui_label(
        "accuracy.repeatability_page_title"
    )
    assert operation.method_title_label().window_text().strip() == ui_label(
        "accuracy.repeatability_method"
    )
    assert operation.operation_method_label().window_text().strip() == ui_label(
        "accuracy.operation_method"
    )
    assert operation.operation_steps() == ui_text(
        "accuracy.repeatability_operation_steps"
    )

    evaluation = operation.click_next()
    assert evaluation.title_label().window_text().strip() == ui_label(
        "accuracy.repeatability_page_title"
    )
    assert evaluation.pose_data_label().window_text().strip() == ui_label(
        "accuracy.pose_data"
    )
    assert evaluation.result_label().window_text().strip() == ui_label(
        "accuracy.evaluation_result"
    )
    assert evaluation.evaluate_error_button().window_text().strip() == ui_label(
        "accuracy.evaluate_error"
    )
    assert evaluation.table_header_names() == ui_text(
        "accuracy.repeatability_table_headers"
    )

    fixed_grasp_home = evaluation.click_previous().click_previous()
    fixed_grasp_home.fixed_grasp_option_button().click_input()
    fixed_grasp_operation = fixed_grasp_home.click_fixed_grasp_next()
    assert fixed_grasp_operation.title_label().window_text().strip() == ui_label(
        "accuracy.repeatability_page_title"
    )
    assert (
        fixed_grasp_operation.fixed_grasp_method_title_label()
        .window_text()
        .strip()
        == ui_label("accuracy.fixed_grasp_repeatability_method")
    )
    assert (
        fixed_grasp_operation.operation_method_label().window_text().strip()
        == ui_label("accuracy.operation_method")
    )
    assert fixed_grasp_operation.operation_steps() == ui_text(
        "accuracy.fixed_grasp_repeatability_operation_steps"
    )


@pytest.mark.ui_regression
def test_VIS_013737(analysis_page: AccuracyErrorAnalysisPage) -> None:
    """EIH安装方式机械臂重复精度页面及跳转检查。"""
    robot = analysis_page.click_robot()
    home = robot.click_repeatability_check()
    _assert_repeatability_home(home)
    analysis_page.save_screenshot(
        _screenshot_path("vis_013737_repeat_home.png")
    )

    operation = home.click_next()
    _assert_repeatability_operation(operation)
    analysis_page.save_screenshot(
        _screenshot_path("vis_013737_eih_operation.png")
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
    analysis_page.save_screenshot(_screenshot_path("vis_013737_eval.png"))

    operation = evaluation.click_previous()
    _assert_repeatability_operation(operation)

    home = operation.click_previous()
    _assert_repeatability_home(home)


def _assert_extrinsic_home(home) -> None:
    assert home.is_open(), "未进入外参首页"
    assert home.eih_extrinsic_analysis_button().is_visible()
    assert home.eth_extrinsic_analysis_button().is_visible()


def _assert_eth_project(project) -> None:
    assert project.is_open(), "未进入 ETH 外参引导页"
    assert project.previous_button().is_visible()
    assert project.next_button().is_visible()


def _assert_eth_operation(panel) -> None:
    """只校验 ETH 操作页的流程结构；文案由专用文案用例覆盖。"""
    assert panel.is_open(), "未进入 ETH 操作页"
    assert panel.previous_button().is_visible()
    assert panel.next_button().is_visible()


def _assert_eth_recommendations(recommend) -> None:
    assert recommend.is_open(), "未进入 ETH 建议页"
    assert recommend.previous_button().is_visible()
    assert not recommend.has_next_button(), "ETH 建议页不应有下一步"


@pytest.mark.ui_smoke
def test_VIS_013740(analysis_page: AccuracyErrorAnalysisPage) -> None:
    """ETH 外参误差评估页面及跳转检查。"""
    home = analysis_page.click_extrinsic_parameters()
    _assert_extrinsic_home(home)

    project = home.click_eth_extrinsic_analysis()
    _assert_eth_project(project)

    point_cloud = project.click_next()
    _assert_eth_operation(point_cloud)

    virtual_tcp = point_cloud.click_next()
    _assert_eth_operation(virtual_tcp)

    other_area = virtual_tcp.click_next()
    _assert_eth_operation(other_area)

    recommend = other_area.click_next()
    _assert_eth_recommendations(recommend)

    other_area = recommend.click_previous()
    _assert_eth_operation(other_area)

    virtual_tcp = other_area.click_previous()
    _assert_eth_operation(virtual_tcp)

    point_cloud = virtual_tcp.click_previous()
    _assert_eth_operation(point_cloud)

    project = point_cloud.click_previous()
    _assert_eth_project(project)

    home = project.click_previous()
    _assert_extrinsic_home(home)
 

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
    assert ui_text("accuracy.improvement_hint") in result, (
        f"评估结果缺少改进提示：{result!r}"
    )


def _assert_eval_error(result: str) -> None:
    assert "X:" in result and "mm" in result, f"评估结果缺少误差：{result!r}"
    assert ui_text("accuracy.improvement_hint") in result, (
        f"评估结果缺少改进提示：{result!r}"
    )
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
    if message:
        dialog.dismiss_nested_message()
    assert message, f"输入应失败：{text}"
    assert any(needle in message for needle in needles), (
        f"提示不符：input={text!r} message={message!r} expected={needles!r}"
    )


def _quat_norm(pose_text: str) -> float:
    values = [float(part.strip()) for part in pose_text.split(",")]
    qw, qx, qy, qz = values[3:]
    return (qw * qw + qx * qx + qy * qy + qz * qz) ** 0.5


@pytest.mark.ui_regression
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
    count_error = ui_text("accuracy.pose_count_error")
    _assert_pose_rejected(dialog, "1,2,3,4,5,6", count_error)
    _assert_pose_rejected(dialog, "1,2,3,4,5,6,7,8", count_error)
    _assert_pose_rejected(dialog, "1,2,3,4,5,6,a", count_error)
    _assert_pose_rejected(dialog, "1,2,3,4,5,6,@", count_error)
    _assert_pose_rejected(dialog, "1,2,3,4,5,6,中", count_error)
    _assert_pose_rejected(
        dialog,
        "1,2,3,4,5,6,7mm",
        count_error,
        ui_text("accuracy.pose_norm_error"),
    )
    _assert_pose_rejected(
        dialog,
        "0,0,0,0,0,0,0",
        ui_text("accuracy.pose_zero_error"),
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


