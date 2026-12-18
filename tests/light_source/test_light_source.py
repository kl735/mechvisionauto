# coding: utf-8
"""光源管理窗口界面测试。"""

import pytest

from pages.light_source_manager_page import (
    DeleteLightSourceDialog,
    LightSourceManagerPage,
    RenameLightSourceDialog,
)
from pages.main_window_page import MainWindowPage
from core.ui_text import ui_label
from utils.window_helper import wait_window_hidden


@pytest.mark.ui_smoke
def test_add_light_source_dialog_structure(
    light_source_page: LightSourceManagerPage,
) -> None:
    """点击“添加设备”，检查弹出窗口标识、模态、内部控件，再关闭。"""
    page = light_source_page
    dialog = page.click_add_device()
    try:
        info = dialog.element_info
        assert info.name == dialog.window_title(), (
            f"弹窗标题应为 {dialog.window_title()!r}，实际 {info.name!r}"
        )
        assert info.class_name == dialog.CLASS_NAME, (
            f"ClassName 应为 {dialog.CLASS_NAME!r}，实际 {info.class_name!r}"
        )
        assert info.automation_id == dialog.AUTOMATION_ID, (
            f"AutomationId 应为 {dialog.AUTOMATION_ID!r}，实际 {info.automation_id!r}"
        )
        assert info.control_type == dialog.CONTROL_TYPE, (
            f"ControlType 应为 {dialog.CONTROL_TYPE!r}，实际 {info.control_type!r}"
        )
        assert dialog.is_modal(), "“添加设备”弹窗应为模态窗口"
        assert page.empty_device_text() == ui_label("light_source.empty_device"), (
            f"设备栏应显示 {ui_label('light_source.empty_device')!r}，"
            f"实际 {page.empty_device_text()!r}"
        )
        assert page.empty_property_text() == ui_label(
            "light_source.empty_property"
        ), (
            f"参数栏应显示 {ui_label('light_source.empty_property')!r}，"
            f"实际 {page.empty_property_text()!r}"
        )

    finally:
        if dialog.exists():
            dialog.close()


@pytest.mark.ui_smoke
def test_add_light_source_dialog_shows_brand_and_name(
    light_source_page: LightSourceManagerPage,
) -> None:
    """点击“添加设备”弹出添加设备界面，显示“设备品牌”和“设备名称”两项。"""
    page = light_source_page
    dialog = page.click_add_device()
    try:
        assert dialog.is_open(), "应正常弹出添加设备界面"
        assert dialog.brand_label_text() == ui_label("light_source.brand_label"), (
            f"应显示“设备品牌”，实际 {dialog.brand_label_text()!r}"
        )
        assert dialog.brand_combobox().is_visible(), "“设备品牌”下拉框应可见"
        assert dialog.name_label_text() == ui_label("light_source.name_label"), (
            f"应显示“设备名称”，实际 {dialog.name_label_text()!r}"
        )
        assert dialog.name_edit().is_visible(), "“设备名称”输入框应可见"
    finally:
        if dialog.exists():
            dialog.close()


@pytest.mark.ui_smoke
@pytest.mark.parametrize(
    ("close_method", "action"),
    [
        ("close_by_button", "点叉"),
        ("close_by_escape", "按 ESC"),
    ],
)
def test_light_source_close_window(
    main_page: MainWindowPage,
    light_source_page: LightSourceManagerPage,
    close_method: str,
    action: str,
) -> None:
    """打开光源管理，用不同方式关闭，窗口关闭并回到主界面。"""
    page = light_source_page
    assert page.is_open(), "光源管理界面应正常打开"

    getattr(page, close_method)()
    assert not page.exists(), f"{action}后光源管理界面应关闭"
    assert main_page.exists(), "关闭后应回到主界面"


@pytest.mark.ui_regression
@pytest.mark.ocr
def test_light_source_add_device(
    light_source_page: LightSourceManagerPage,
) -> None:
    """点击“添加设备”，选择品牌后确认，设备显示在光源管理列表中。"""
    page = light_source_page
    dialog = page.click_add_device()
    dialog.select_brand("JlLightSource")
    device_name = dialog.name_edit_text()
    dialog.confirm()

    try:
        assert page.device_count() == 1, (
            f"应显示 1 台已添加的设备，实际 {page.device_count()}"
        )
        assert _ocr_name(page.device_latest_name()) == _ocr_name(device_name), (
            "最新设备名称应与添加的设备名称一致"
        )

        page.select_device(0)
        assert page.property_tree_item_count() > 0, (
            "选中设备后右侧应显示参数树"
        )
    finally:
        page.close()



def _ocr_name(text: str) -> str:
    """比较设备名时去掉空白和连字符。

    设备列表是自绘的，英文默认名 “Light - 1” 的分隔符会被 OCR 读掉。
    """
    return "".join(
        character
        for character in text
        if not character.isspace() and character not in "-–—"
    )


def _add_test_device(page: LightSourceManagerPage) -> None:
    """为删除流程测试添加一台光源设备。"""
    expected_count = page.device_count() + 1
    dialog = page.click_add_device()
    try:
        dialog.select_brand("JlLightSource")
        dialog.confirm()
    finally:
        if dialog.exists():
            dialog.close()
    assert page.device_count() == expected_count, (
        f"前置设备未成功添加，预期设备数 {expected_count}"
    )


@pytest.mark.ui_regression
def test_delete_light_source(
    light_source_page: LightSourceManagerPage,
) -> None:
    """单条用例覆盖删除确认、取消/叉号关闭和右键菜单外点击。"""
    page = light_source_page
    _add_test_device(page)

    menu = page.open_device_context_menu()
    try:
        rename_item = menu.rename_item()
        delete_item = menu.delete_item()
        assert rename_item.window_text() == menu.rename_item_title()
        assert delete_item.window_text() == menu.delete_item_title()
        assert rename_item.is_enabled() and delete_item.is_enabled()
        menu.click_delete()
    finally:
        menu.close()

    dialog = DeleteLightSourceDialog.wait_for_open(
        page.handle,
        timeout=page.timeout,
    )
    try:
        assert dialog.expected_message() in dialog.message_text(), (
            f"删除确认框提示不正确：{dialog.message_text()!r}"
        )
        assert dialog.confirm_button().is_enabled(), "确认按钮应可用"
        assert dialog.cancel_button().is_enabled(), "取消按钮应可用"
        assert dialog.close_button().is_enabled(), "叉号按钮应可用"

        dialog.confirm()
        assert not dialog.is_open(), "确认后删除弹窗应关闭"
        assert page.device_count() == 0, "确认删除后设备应从列表移除"
    finally:
        if dialog.is_open():
            dialog.close_by_button()

    _add_test_device(page)
    cancel_dialog = page.open_delete_device_dialog()
    try:
        assert cancel_dialog.cancel_button().is_enabled(), "取消按钮应可用"
        cancel_dialog.cancel()
        assert not cancel_dialog.is_open(), "点击取消后弹窗应关闭"
        assert page.device_count() == 1, "点击取消后设备应保留"
    finally:
        if cancel_dialog.is_open():
            cancel_dialog.close_by_button()

    close_dialog = page.open_delete_device_dialog()
    try:
        close_dialog.close_by_button()
        assert not close_dialog.is_open(), "点击叉号后弹窗应关闭"
        assert page.device_count() == 1, "点击叉号后设备应保留"
    finally:
        if close_dialog.is_open():
            close_dialog.close_by_button()

    menu = page.open_device_context_menu()
    try:
        menu_handle = menu.handle
        page.property_panel().click_input()
        assert wait_window_hidden(menu_handle, timeout=page.timeout), (
            "点击右键菜单外空白区域后菜单应关闭"
        )
        assert page.device_count() == 1, "点击菜单外区域不应删除设备"
    finally:
        menu.close()


def _open_rename_dialog(
    page: LightSourceManagerPage,
    index: int = 0,
) -> RenameLightSourceDialog:
    """从设备右键菜单打开重命名弹窗。"""
    menu = page.open_device_context_menu(index=index)
    try:
        menu.click_rename()
    finally:
        menu.close()
    return RenameLightSourceDialog.wait_for_open(
        page.handle,
        timeout=page.timeout,
    )


def _read_device_name_in_rename_dialog(
    page: LightSourceManagerPage,
    index: int = 0,
) -> str:
    """从指定设备的重命名弹窗读取名称，并取消退出。"""
    dialog = _open_rename_dialog(page, index=index)
    try:
        return dialog.name_edit_text()
    finally:
        if dialog.is_open():
            dialog.cancel()


@pytest.mark.ui_regression
@pytest.mark.ocr
def test_rename_light_source(
    light_source_page: LightSourceManagerPage,
) -> None:
    """验证重命名确认、输入框清空、取消和关闭均不产生意外改名。"""
    page = light_source_page
    assert page.device_count() == 0, "测试开始时设备列表应为空"
    _add_test_device(page)

    menu = page.open_device_context_menu()
    try:
        rename_item = menu.rename_item()
        delete_item = menu.delete_item()
        assert rename_item.window_text() == menu.rename_item_title()
        assert delete_item.window_text() == menu.delete_item_title()
        assert rename_item.is_enabled() and delete_item.is_enabled()
        menu.click_rename()
    finally:
        menu.close()

    dialog = RenameLightSourceDialog.wait_for_open(
        page.handle,
        timeout=page.timeout,
    )
    original_name = dialog.name_edit_text()
    assert original_name, "重命名弹窗应默认显示当前设备名称"
    renamed_name = "RenamedDevice"
    dialog.name_edit().set_edit_text(renamed_name)
    dialog.confirm()
    assert not dialog.is_open(), "确认重命名后弹窗应关闭"
    assert page.is_open(), "确认重命名后应回到光源管理窗口"
    assert page.device_count() == 1, "重命名不应改变设备数量"
    displayed_name = page.device_latest_name()
    assert displayed_name == renamed_name, (
        f"设备列表应显示新名称 {renamed_name!r}，实际 OCR 为 {displayed_name!r}"
    )

    dialog = _open_rename_dialog(page)
    try:
        assert dialog.name_edit_text() == renamed_name
        dialog.name_edit().set_edit_text("ClearThisName")
        dialog.clear_name()
        assert dialog.name_edit_text() == "", "点击输入框右侧叉号后名称应清空"
        dialog.cancel()
        assert not dialog.is_open(), "取消清空操作后重命名弹窗应关闭"
    finally:
        if dialog.is_open():
            dialog.cancel()
    assert _read_device_name_in_rename_dialog(page) == renamed_name

    for close_method in ("cancel", "close_by_button"):
        dialog = _open_rename_dialog(page)
        try:
            assert dialog.name_edit_text() == renamed_name
            dialog.name_edit().set_edit_text("UncommittedName")
            getattr(dialog, close_method)()
            assert not dialog.is_open(), (
                f"编辑后使用 {close_method} 关闭，重命名弹窗应消失"
            )
        finally:
            if dialog.is_open():
                dialog.cancel()
        assert _read_device_name_in_rename_dialog(page) == renamed_name

    for close_method in ("cancel", "close_by_button"):
        dialog = _open_rename_dialog(page)
        try:
            assert dialog.name_edit_text() == renamed_name
            getattr(dialog, close_method)()
            assert not dialog.is_open(), (
                f"未编辑时使用 {close_method} 关闭，重命名弹窗应消失"
            )
        finally:
            if dialog.is_open():
                dialog.cancel()
        assert _read_device_name_in_rename_dialog(page) == renamed_name


def _assert_invalid_rename(
    page: LightSourceManagerPage,
    proposed_name: str,
    current_name: str,
    expected_tip: str,
) -> None:
    """校验无效名称提示文案、禁用确认按钮且不能覆盖当前名称。"""
    dialog = _open_rename_dialog(page)
    try:
        assert dialog.name_edit_text() == current_name
        dialog.name_edit().set_edit_text(proposed_name)
        assert dialog.name_edit_text() == proposed_name, (
            "输入框应保留待验证名称原文"
        )
        assert not dialog.confirm_button().is_enabled(), (
            f"无效名称 {proposed_name!r} 不应允许确认"
        )
        actual_tip = dialog.name_tip()
        assert actual_tip == expected_tip, (
            f"名称 {proposed_name!r} 的提示应为 {expected_tip!r}，"
            f"实际为 {actual_tip!r}"
        )
        with pytest.raises(RuntimeError, match="名称无效"):
            dialog.confirm()
    finally:
        if dialog.is_open():
            dialog.cancel()


def _assert_valid_rename(
    page: LightSourceManagerPage,
    current_name: str,
    proposed_name: str,
) -> str:
    """确认有效名称，并返回下一次断言应读取到的名称。"""
    dialog = _open_rename_dialog(page)
    try:
        assert dialog.name_edit_text() == current_name
        dialog.name_edit().set_edit_text(proposed_name)
        assert dialog.name_edit_text() == proposed_name, (
            "输入框应保留待验证名称原文"
        )
        assert dialog.confirm_button().is_enabled(), (
            f"有效名称 {proposed_name!r} 应允许确认"
        )
        dialog.confirm()
        assert not dialog.is_open(), "确认后重命名弹窗应消失"
        assert page.is_open(), "确认后应回到光源管理窗口"
    finally:
        if dialog.is_open():
            dialog.cancel()

    assert page.device_count() == 1, "重命名不应改变设备数量"
    return proposed_name


@pytest.mark.ui_regression
def test_rename_light_source_name_validation(
    light_source_page: LightSourceManagerPage,
) -> None:
    """验证重命名的重复名、空白、字符集和长度边界。"""
    page = light_source_page
    assert page.device_count() == 0, "测试开始时设备列表应为空"
    _add_test_device(page)
    _add_test_device(page)

    original_name = _read_device_name_in_rename_dialog(page, index=0)
    existing_name = _read_device_name_in_rename_dialog(page, index=1)
    assert original_name and existing_name and original_name != existing_name, (
        "重复名称测试需要两台名称不同的设备"
    )

    _assert_invalid_rename(
        page,
        existing_name,
        original_name,
        ui_label("light_source.name_exists"),
    )
    assert page.device_count() == 2, "重复名称不应改变设备数量"

    delete_dialog = page.open_delete_device_dialog(index=1)
    try:
        delete_dialog.confirm()
    finally:
        if delete_dialog.is_open():
            delete_dialog.close_by_button()
    assert page.device_count() == 1, "清理重复名称用的辅助设备后应只剩目标设备"

    valid_names = (
        " LeadingSpace",
        "光源设备",
        "照明装置",
        "조명장치",
        "Light_@#$%+-().",
        "NewLight",
        "Light2026",
        "A" * 30,
    )
    current_name = original_name
    for proposed_name in valid_names:
        current_name = _assert_valid_rename(
            page,
            current_name,
            proposed_name,
        )

    _assert_invalid_rename(
        page,
        "   ",
        current_name,
        ui_label("light_source.name_empty"),
    )
    _assert_invalid_rename(
        page,
        "B" * 31,
        current_name,
        ui_label("light_source.name_too_long"),
    )
    assert _read_device_name_in_rename_dialog(page) == current_name, (
        "拒绝 31 字符名称后应保留最近一次有效名称"
    )


@pytest.mark.ui_regression
def test_light_source_max_device_limit(
    light_source_page: LightSourceManagerPage,
) -> None:
    """添加 16 台设备后再点添加设备，弹出上限提示，点确定后提示关闭。"""
    page = light_source_page
    for index in range(16):
        dialog = page.click_add_device()
        try:
            dialog.confirm()
        finally:
            if dialog.exists():
                dialog.close()
        assert not dialog.exists(), f"第 {index + 1} 次添加后添加窗口应关闭"

    count_after_16 = page.device_count()
    assert count_after_16 > 0, "16 次添加后设备列表不应为空"

    limit_dialog = page.open_max_device_limit_dialog()
    try:
        assert limit_dialog.expected_message() in limit_dialog.message_text(), (
            f"上限提示不正确：{limit_dialog.message_text()!r}"
        )
        limit_dialog.confirm()
        assert not limit_dialog.is_open(), "点击确定后上限提示应消失"
        assert page.is_open(), "关闭上限提示后应回到光源管理窗口"
        assert page.device_count() == count_after_16, (
            "第 17 次点击添加设备不应再新增设备"
        )
    finally:
        if limit_dialog.is_open():
            limit_dialog.confirm()


