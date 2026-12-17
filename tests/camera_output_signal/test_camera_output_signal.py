# coding: utf-8
"""2D 相机输出信号配置窗口界面测试。"""

import uuid
from urllib.parse import parse_qs, urlparse

import pytest

from pages.camera.dialogs import DeleteCameraConfirmDialog
from pages.camera.output_signal_config_page import (
    CameraOutputSignalConfigPage,
)
from pages.main_window_page import MainWindowPage
from pywinauto import Application
from pywinauto.timings import wait_until_passes
from utils.browser_helper import close_browser_window, wait_for_docs_url_containing
from utils.image_locator import visible_tooltip_handles
from core.settings_config import load_links

_SUPPORTED_CAMERA_MODELS_URL = load_links().camera_materials


@pytest.mark.ui_smoke
def test_open_camera_output_signal_config(
    main_page: MainWindowPage,
) -> None:
    """未添加相机时，从相机助手打开 2D 相机输出信号配置。"""
    page = main_page.title_bar.open_camera_output_signal_config()
    try:
        info = page.element_info
        assert info.name == page.TITLE, (
            f"窗口标题应为 {page.TITLE!r}，实际 {info.name!r}"
        )
        assert info.class_name == page.CLASS_NAME, (
            f"ClassName 应为 {page.CLASS_NAME!r}，实际 {info.class_name!r}"
        )
        assert info.automation_id == page.AUTOMATION_ID, (
            f"AutomationId 应为 {page.AUTOMATION_ID!r}，实际 {info.automation_id!r}"
        )
        assert info.control_type == page.CONTROL_TYPE, (
            f"ControlType 应为 {page.CONTROL_TYPE!r}，实际 {info.control_type!r}"
        )
        assert page.is_open(), "应从相机助手弹出 2D 相机输出信号配置窗口"
    finally:
        if page.exists():
            page.close()


@pytest.mark.ui_smoke
def test_empty_content_text_without_project(
    main_page: MainWindowPage,
) -> None:
    """未添加工程时，2D 相机输出信号配置显示空态文案。"""
    page = main_page.title_bar.open_camera_output_signal_config()
    try:
        assert page.empty_content_text() == page.EMPTY_CONTENT_TEXT, (
            "未添加工程时应显示 "
            f"{page.EMPTY_CONTENT_TEXT!r}，实际 {page.empty_content_text()!r}"
        )
    finally:
        if page.exists():
            page.close()


@pytest.mark.ui_smoke
def test_camera_combobox_empty_by_default(
    main_page: MainWindowPage,
) -> None:
    """未添加相机时，选择相机栏默认选择为空。"""
    page = main_page.title_bar.open_camera_output_signal_config()
    try:
        combo = page.camera_combobox()
        assert combo.item_count() == 0, (
            f"选择相机栏默认应为空，实际 {combo.item_count()}"
        )
    finally:
        if page.exists():
            page.close()


@pytest.mark.ui_smoke
def test_camera_help_tooltip_text(
    main_page: MainWindowPage,
) -> None:
    """悬停选择相机帮助图标后，显示未连接相机提示。"""
    page = main_page.title_bar.open_camera_output_signal_config()
    try:
        existing_tooltips = visible_tooltip_handles(page.handle)
        page.hover_camera_help_icon(seconds=1.5)
        tooltip_handles = visible_tooltip_handles(page.handle) - existing_tooltips
        assert tooltip_handles, "悬停问号后未出现新的 Qt Tooltip 窗口"

        tooltip_hwnd = next(iter(tooltip_handles))
        tooltip = Application(backend="uia").connect(handle=tooltip_hwnd).window(
            handle=tooltip_hwnd,
        )
        info = tooltip.element_info
        assert info.name == page.CAMERA_HELP_TOOLTIP_TEXT, (
            f"Tooltip 文案应为 {page.CAMERA_HELP_TOOLTIP_TEXT!r}，"
            f"实际 {info.name!r}"
        )

    finally:
        if page.exists():
            page.close()


@pytest.mark.ui_smoke
def test_output_channel_hint_text(
    main_page: MainWindowPage,
) -> None:
    """切换到输出通道配置后，比对说明文案。"""
    page = main_page.title_bar.open_camera_output_signal_config()
    try:
        page.output_channel_tab().click_input()
        actual = page.output_channel_hint_label().window_text()
        assert actual == page.OUTPUT_CHANNEL_HINT_TEXT, (
            "输出通道说明文案不符："
            f"期望 {page.OUTPUT_CHANNEL_HINT_TEXT!r}，实际 {actual!r}"
        )
    finally:
        if page.exists():
            page.close()


@pytest.mark.ui_regression
def test_open_camera_manager_keeps_config_open(
    main_page: MainWindowPage,
) -> None:
    """未添加相机时打开 2D相机管理，检查空态文案，且配置窗口保持打开。"""
    page = main_page.title_bar.open_camera_output_signal_config()
    manager = None
    try:
        manager = page.open_camera_manager()
        info = manager.element_info
        assert info.name == manager.TITLE, (
            f"窗口标题应为 {manager.TITLE!r}，实际 {info.name!r}"
        )
        assert info.class_name == manager.CLASS_NAME, (
            f"ClassName 应为 {manager.CLASS_NAME!r}，实际 {info.class_name!r}"
        )
        assert info.automation_id == manager.AUTOMATION_ID, (
            f"AutomationId 应为 {manager.AUTOMATION_ID!r}，实际 {info.automation_id!r}"
        )
        assert info.control_type == manager.CONTROL_TYPE, (
            f"ControlType 应为 {manager.CONTROL_TYPE!r}，实际 {info.control_type!r}"
        )
        assert manager.is_open(), "应弹出 2D 相机管理窗口"
        assert page.is_open(), (
            "打开相机管理后，2D相机输出信号配置窗口应保持打开"
        )

        list_texts = manager.camera_list_texts()
        assert list_texts == [manager.EMPTY_CAMERA_LIST_TEXT], (
            f"相机列表应显示 {manager.EMPTY_CAMERA_LIST_TEXT!r}，"
            f"实际 {list_texts!r}"
        )
        info_texts = manager.camera_info_texts()
        assert info_texts == manager.EMPTY_CAMERA_INFO_TEXTS, (
            f"相机信息文案不符：期望 {manager.EMPTY_CAMERA_INFO_TEXTS!r}，"
            f"实际 {info_texts!r}"
        )
        preview_texts = manager.image_preview_texts()
        assert preview_texts == [manager.NO_IMAGE_TEXT], (
            f"实时图像预览应显示 {manager.NO_IMAGE_TEXT!r}，"
            f"实际 {preview_texts!r}"
        )
        parameter_texts = manager.property_panel_texts()
        assert parameter_texts == [manager.NO_CAMERA_TEXT], (
            f"相机参数应显示 {manager.NO_CAMERA_TEXT!r}，"
            f"实际 {parameter_texts!r}"
        )
    finally:
        if manager is not None and manager.exists():
            manager.close_by_button()
        if page.exists():
            page.close()


@pytest.mark.ui_regression
def test_open_add_camera_keeps_all_windows_open(
    main_page: MainWindowPage,
) -> None:
    """在 2D 相机管理中点击添加后，添加相机窗口出现且三个窗口都存在。
    点击添加相机之后，没有正确添加相机情况下"""
    page = main_page.title_bar.open_camera_output_signal_config()
    manager = None
    add_camera = None
    try:
        manager = page.open_camera_manager()
        add_camera = manager.open_add_camera()
        info = add_camera.element_info
        assert info.name == add_camera.TITLE, (
            f"窗口标题应为 {add_camera.TITLE!r}，实际 {info.name!r}"
        )
        assert info.class_name == add_camera.CLASS_NAME, (
            f"ClassName 应为 {add_camera.CLASS_NAME!r}，实际 {info.class_name!r}"
        )
        assert info.automation_id == add_camera.AUTOMATION_ID, (
            f"AutomationId 应为 {add_camera.AUTOMATION_ID!r}，实际 {info.automation_id!r}"
        )
        assert info.control_type == add_camera.CONTROL_TYPE, (
            f"ControlType 应为 {add_camera.CONTROL_TYPE!r}，实际 {info.control_type!r}"
        )
        assert add_camera.is_open(), "应弹出添加相机窗口"
        assert manager.is_open(), "打开添加相机后，2D相机管理窗口应保持打开"
        assert page.is_open(), (
            "打开添加相机后，2D相机输出信号配置窗口应保持打开"
        )
    finally:
        if add_camera is not None and add_camera.exists():
            add_camera.close_by_button()
        if manager is not None and manager.exists():
            manager.close_by_button()
        if page.exists():
            page.close()


@pytest.mark.device_e2e
def test_select_camera_enables_select_project(
    added_camera,
) -> None:
    """选择相机后，选择工程按钮可用，空态文案消失。"""
    page: CameraOutputSignalConfigPage = added_camera.main_page.title_bar.open_camera_output_signal_config()
    try:
        items = page.camera_combobox_items()
        target = next(
            (
                item
                for item in items
                if added_camera.camera_name
                in item.split(page.CAMERA_COMBOBOX_STATUS_SEPARATOR)[-1]
                or added_camera.serial_number
                in item.split(page.CAMERA_COMBOBOX_STATUS_SEPARATOR)[-1]
            ),
            None,
        )
        assert target is not None, (
            f"下拉中未找到已添加相机 {added_camera.camera_name!r}"
            f"（序列号 {added_camera.serial_number!r}），"
            f"实际 {items!r}"
        )
        page.select_camera(target)
        assert page.select_project_button().is_enabled(), (
            "选择相机后「选择工程」按钮应可用"
        )
        assert page.empty_content_text() == "", (
            "选择相机后不应再显示 "
            f"{page.EMPTY_CONTENT_TEXT!r}，实际 {page.empty_content_text()!r}"
        )
    finally:
        if page.exists():
            page.close()


@pytest.mark.device_e2e
def test_camera_combobox_shows_added_cameras(
    added_camera,
) -> None:
    """已添加相机时，选择相机下拉显示已添加相机及其状态。"""
    page: CameraOutputSignalConfigPage = added_camera.main_page.title_bar.open_camera_output_signal_config()
    try:
        popup = page.open_camera_combobox()
        list_items = page.camera_combobox_list_items(popup)
        assert list_items, "已添加相机后选择相机下拉应显示 ListItem"

        for item in list_items:
            assert item.element_info.control_type == "ListItem", (
                f"下拉子控件应为 ListItem，实际 {item.element_info.control_type!r}"
            )
            text = item.window_text().strip()
            assert page.CAMERA_COMBOBOX_STATUS_SEPARATOR in text, (
                f"下拉项应显示相机状态，实际 {text!r}"
            )
            status, name = text.split(page.CAMERA_COMBOBOX_STATUS_SEPARATOR, 1)
            assert status in {
                page.CONNECTED_STATUS_TEXT,
                page.NOT_CONNECTED_STATUS_TEXT,
            }, (
                f"下拉项状态应为 {page.CONNECTED_STATUS_TEXT!r} 或 "
                f"{page.NOT_CONNECTED_STATUS_TEXT!r}，实际 {text!r}"
            )
            assert name, f"下拉项应包含相机名称，实际 {text!r}"

        list_items[0].click_input()
    finally:
        if page.exists():
            page.close()


@pytest.mark.device_e2e
def test_open_camera_output_signal_config_after_adding_camera(
    main_page_with_added_camera: MainWindowPage,
) -> None:
    """已添加相机时，从相机助手打开 2D 相机输出信号配置。"""
    page: CameraOutputSignalConfigPage = main_page_with_added_camera.title_bar.open_camera_output_signal_config()
    try:
        assert page.is_open(), "已添加相机时应弹出 2D 相机输出信号配置窗口"
        info = page.element_info
        assert info.name == page.TITLE, (
            f"窗口标题应为 {page.TITLE!r}，实际 {info.name!r}"
        )
        assert info.class_name == page.CLASS_NAME, (
            f"ClassName 应为 {page.CLASS_NAME!r}，实际 {info.class_name!r}"
        )
        assert info.automation_id == page.AUTOMATION_ID, (
            f"AutomationId 应为 {page.AUTOMATION_ID!r}，实际 {info.automation_id!r}"
        )
        assert info.control_type == page.CONTROL_TYPE, (
            f"ControlType 应为 {page.CONTROL_TYPE!r}，实际 {info.control_type!r}"
        )
    finally:
        if page.exists():
            page.close()


@pytest.mark.device_e2e
def test_camera_manager_texts_after_adding_camera(
    added_camera,
) -> None:
    """已添加相机时，检查页面文本并比对添加前记录的序列号、IP。"""
    page: CameraOutputSignalConfigPage = added_camera.main_page.title_bar.open_camera_output_signal_config()
    manager = None
    try:
        manager = page.open_camera_manager()
        assert manager.is_open(), "已添加相机时应弹出 2D 相机管理窗口"

        list_texts = manager.camera_list_texts()
        assert manager.EMPTY_CAMERA_LIST_TEXT not in list_texts, (
            f"已添加相机后相机列表不应显示 {manager.EMPTY_CAMERA_LIST_TEXT!r}，"
            f"实际 {list_texts!r}"
        )

        actual_serial = manager.camera_info_serial_number()
        actual_ip = manager.camera_info_ip_address()
        assert actual_serial == added_camera.serial_number, (
            "相机信息序列号应与添加前记录一致："
            f"期望 {added_camera.serial_number!r}，实际 {actual_serial!r}"
        )
        assert actual_ip == added_camera.ip_address, (
            "相机信息 IP 地址应与添加前记录一致："
            f"期望 {added_camera.ip_address!r}，实际 {actual_ip!r}"
        )

        preview_texts = manager.image_preview_texts()
        assert manager.NO_IMAGE_TEXT in preview_texts, (
            f"未采集时实时图像预览应包含 {manager.NO_IMAGE_TEXT!r}，"
            f"实际 {preview_texts!r}"
        )
        resolution_text = manager.image_preview_resolution_text()
        assert resolution_text.startswith(manager.RESOLUTION_TEXT_PREFIX), (
            f"已添加相机后预览区应显示 {manager.RESOLUTION_TEXT_PREFIX!r}，"
            f"实际 {preview_texts!r}"
        )

        assert (
            manager.camera_parameter_label().window_text()
            == manager.CAMERA_PARAMETER_LABEL_TITLE
        ), (
            f"右侧应显示 {manager.CAMERA_PARAMETER_LABEL_TITLE!r}，"
            f"实际 {manager.camera_parameter_label().window_text()!r}"
        )
        combo = manager.parameters_combobox()
        assert combo.selected_text() == manager.COMMON_PARAMETERS_TEXT, (
            f"相机参数下拉默认应为 {manager.COMMON_PARAMETERS_TEXT!r}，"
            f"实际 {combo.selected_text()!r}"
        )
        assert combo.texts() == [
            manager.COMMON_PARAMETERS_TEXT,
            manager.ALL_PARAMETERS_TEXT,
        ], (
            "相机参数下拉选项不符："
            f"期望 {[manager.COMMON_PARAMETERS_TEXT, manager.ALL_PARAMETERS_TEXT]!r}，"
            f"实际 {combo.texts()!r}"
        )
        parameter_texts = manager.property_panel_texts()
        assert manager.NO_CAMERA_TEXT not in parameter_texts, (
            f"已添加相机后相机参数不应显示 {manager.NO_CAMERA_TEXT!r}，"
            f"实际 {parameter_texts!r}"
        )
        item_count = manager.property_tree_item_count()
        assert item_count > 0, (
            f"已添加相机后右侧参数树应有参数项，实际 {item_count}"
        )
    finally:
        if manager is not None and manager.exists():
            manager.close_by_button()
        if page.exists():
            page.close()


@pytest.mark.ui_regression
def test_supported_camera_models_opens_download_page(
    main_page: MainWindowPage,
) -> None:
    """点击“支持的相机型号”后，浏览器打开下载页，相机管理窗口保持打开。"""
    page = main_page.title_bar.open_camera_output_signal_config()
    manager = None
    browser_hwnd = None
    try:
        manager = page.open_camera_manager()
        manager.supported_model_label().click_input()
        expected = urlparse(_SUPPORTED_CAMERA_MODELS_URL)
        # downloads.mech-mind.com 同时匹配国际站和 .com.cn。
        materials_host = "downloads.mech-mind.com"
        browser_hwnd, _, actual_url = wait_for_docs_url_containing(
            "tab=tab-aic-materials",
            host=materials_host,
            timeout=30,
        )
        actual = urlparse(actual_url)
        assert actual.netloc.lower() in {
            expected.netloc.lower(),
            materials_host,
        }, (
            f"下载页域名不符：期望 {expected.netloc!r}，实际 {actual_url!r}"
        )
        assert actual.path.rstrip("/") == expected.path.rstrip("/"), (
            f"下载页路径不符：期望 {expected.path or '/'!r}，实际 {actual_url!r}"
        )
        assert parse_qs(actual.query).get("tab") == parse_qs(expected.query).get(
            "tab"
        ), (
            "下载页 tab 参数不符："
            f"期望 {_SUPPORTED_CAMERA_MODELS_URL!r}，实际 {actual_url!r}"
        )
        assert manager.is_open(), (
            "打开支持的相机型号后，2D相机管理窗口应保持打开"
        )
    finally:
        if browser_hwnd is not None:
            close_browser_window(browser_hwnd)
        if manager is not None and manager.exists():
            manager.close_by_button()
        if page.exists():
            page.close()


@pytest.mark.device_e2e
def test_delete_added_camera(
    added_camera,
) -> None:
    """删除已添加相机后，该相机从列表消失并回到空列表。"""
    page: CameraOutputSignalConfigPage = (
        added_camera.main_page.title_bar.open_camera_output_signal_config()
    )
    manager = None
    dialog = None
    try:
        manager = page.open_camera_manager()
        names = manager.camera_names()
        assert len(names) == 1, (
            f"应只有刚添加的一台相机，实际 {names!r}"
        )
        camera_name = names[0]
        menu = manager.open_more_menu(camera_name)
        item_names = menu.item_names()
        assert menu.ITEM_RENAME in item_names, (
            f"更多菜单应包含 {menu.ITEM_RENAME!r}，实际 {item_names!r}"
        )
        assert menu.ITEM_DELETE in item_names, (
            f"更多菜单应包含 {menu.ITEM_DELETE!r}，实际 {item_names!r}"
        )
        menu.click_item(menu.ITEM_DELETE)
        try:
            dialog = DeleteCameraConfirmDialog.wait_for_open(
                manager.handle,
                camera_name,
                timeout=2,
            )
        except TimeoutError:
            dialog = None
        if dialog is not None:
            message = dialog.message_text()
            assert dialog.EXPECTED_PREFIX in message, (
                f"确认框应包含 {dialog.EXPECTED_PREFIX!r}，实际 {message!r}"
            )
            dialog.confirm()
            dialog = None

        def camera_removed() -> bool:
            current_names = manager.camera_names()
            texts = manager.camera_list_texts()
            if (
                camera_name in current_names
                or texts != [manager.EMPTY_CAMERA_LIST_TEXT]
            ):
                raise RuntimeError(
                    f"相机 {camera_name!r} 未删除："
                    f"names={current_names!r}，texts={texts!r}"
                )
            return True

        wait_until_passes(10, 0.2, camera_removed)
    finally:
        if dialog is not None and dialog.is_open():
            dialog.cancel()
        if manager is not None and manager.exists():
            manager.close_by_button()
        if page.exists():
            page.close()


@pytest.mark.device_e2e
def test_rename_added_camera(
    added_camera,
) -> None:
    """重命名（输入有效的名称）已添加相机后，列表显示新名称且原名称消失。"""
    page: CameraOutputSignalConfigPage = (
        added_camera.main_page.title_bar.open_camera_output_signal_config()
    )
    manager = None
    try:
        manager = page.open_camera_manager()
        names = manager.camera_names()
        assert len(names) == 1, (
            f"应只有刚添加的一台相机，实际 {names!r}"
        )
        camera_name = names[0]
        new_name = f"r{uuid.uuid4().hex[:4]}"
        menu = manager.open_more_menu(camera_name)
        item_names = menu.item_names()
        assert menu.ITEM_RENAME in item_names, (
            f"更多菜单应包含 {menu.ITEM_RENAME!r}，实际 {item_names!r}"
        )
        assert menu.ITEM_DELETE in item_names, (
            f"更多菜单应包含 {menu.ITEM_DELETE!r}，实际 {item_names!r}"
        )
        menu.click_item(menu.ITEM_RENAME)
        manager.confirm_inline_rename(new_name)

        def camera_renamed() -> bool:
            current_names = manager.camera_names()
            if new_name not in current_names or camera_name in current_names:
                raise RuntimeError(
                    f"相机未重命名为 {new_name!r}："
                    f"原名 {camera_name!r}，实际 {current_names!r}"
                )
            return True

        wait_until_passes(10, 0.2, camera_renamed)
    finally:
        if manager is not None and manager.exists():
            manager.close_by_button()
        if page.exists():
            page.close()


@pytest.mark.device_e2e
def test_rename_added_camera_rejects_too_long_name(
    added_camera,
) -> None:
    """输入过长名称后，相机列表仍显示原名称。"""
    page: CameraOutputSignalConfigPage = (
        added_camera.main_page.title_bar.open_camera_output_signal_config()
    )
    manager = None
    try:
        manager = page.open_camera_manager()
        names = manager.camera_names()
        assert len(names) == 1, (
            f"应只有刚添加的一台相机，实际 {names!r}"
        )
        camera_name = names[0]
        too_long_name = "A" * 36
        menu = manager.open_more_menu(camera_name)
        item_names = menu.item_names()
        assert menu.ITEM_RENAME in item_names, (
            f"更多菜单应包含 {menu.ITEM_RENAME!r}，实际 {item_names!r}"
        )
        menu.click_item(menu.ITEM_RENAME)
        manager.confirm_inline_rename(too_long_name)

        def name_unchanged() -> bool:
            current_names = manager.camera_names()
            if current_names != [camera_name] or too_long_name in current_names:
                raise RuntimeError(
                    f"过长名称应被拒绝并保留原名 {camera_name!r}，"
                    f"实际 {current_names!r}"
                )
            return True

        wait_until_passes(10, 0.2, name_unchanged)
    finally:
        if manager is not None and manager.exists():
            manager.close_by_button()
        if page.exists():
            page.close()



