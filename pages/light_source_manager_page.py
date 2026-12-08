# coding: utf-8
"""光源管理 Page Object。"""

from __future__ import annotations

import re
import time

from pywinauto import Application, keyboard
import pywinauto.uia_defines as uia_defines

from utils import ocr_service
from utils.window_helper import (
    is_window_alive,
    is_window_visible,
    process_id_from_window,
    visible_process_windows,
    wait_window_closed,
    wait_window_hidden,
)


class LightSourceManagerPage:
    """封装“光源管理”窗口。"""

    TITLE = "光源管理"
    CLASS_NAME = "mmind::LightSourceManagerDialog"
    AUTOMATION_ID = "mmind__Dialog"
    CONTROL_TYPE = "Window"
    _WIDGET_ID = (
        "mmind__Dialog.dialogFrame.contentWidget."
        "mmind__LightSourceManagerWidget"
    )
    ADD_BUTTON_ID = f"{_WIDGET_ID}.addButton"
    ADD_BUTTON_TITLE = "添加设备"
    LIST_ID = f"{_WIDGET_ID}.lightSourceListWidget"
    PROPERTY_ID = f"{_WIDGET_ID}.propertyWidget"
    TITLE_BAR_ID = "mmind__Dialog.dialogFrame.titleBarWidget"
    CLOSE_BUTTON_ID = f"{TITLE_BAR_ID}.closeBtn"
    EMPTY_DEVICE_TEXT = "暂无设备"
    EMPTY_PROPERTY_TEXT = "暂无内容"

    def __init__(self, window, timeout: float = 10) -> None:
        self.window = window
        self.timeout = timeout
        self._handle = window.handle
        self._validate_window()

    @classmethod
    def wait_for_open(
        cls,
        reference_hwnd: int,
        timeout: float = 10,
    ) -> "LightSourceManagerPage":
        """等待同一进程中的光源管理窗口出现。"""
        process_id = process_id_from_window(reference_hwnd)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            for hwnd in visible_process_windows(process_id):
                if hwnd == reference_hwnd:
                    continue
                try:
                    app = Application(backend="uia").connect(handle=hwnd)
                    window = app.window(handle=hwnd)
                    info = window.element_info
                    if (
                        info.name == cls.TITLE
                        and info.class_name == cls.CLASS_NAME
                        and info.automation_id == cls.AUTOMATION_ID
                        and info.control_type == cls.CONTROL_TYPE
                    ):
                        return cls(window, timeout)
                except Exception:
                    continue
            time.sleep(0.1)
        raise TimeoutError(f"未出现窗口：{cls.TITLE}")

    def _validate_window(self) -> None:
        """校验传入窗口是光源管理窗口。"""
        info = self.window.element_info
        actual = (
            info.name,
            info.class_name,
            info.automation_id,
            info.control_type,
        )
        expected = (
            self.TITLE,
            self.CLASS_NAME,
            self.AUTOMATION_ID,
            self.CONTROL_TYPE,
        )
        if actual != expected:
            raise ValueError(
                "传入窗口不是光源管理窗口："
                f"期望 {expected!r}，实际 {actual!r}"
            )

    @property
    def handle(self) -> int:
        """返回窗口原生句柄。"""
        return self._handle

    @property
    def element_info(self):
        """返回窗口 UIA 元素信息。"""
        return self.window.element_info

    def exists(self) -> bool:
        """窗口是否仍存在。"""
        return is_window_alive(self._handle)

    def is_visible(self) -> bool:
        """窗口是否可见。"""
        return is_window_visible(self._handle)

    def is_open(self) -> bool:
        """窗口存在且可见。"""
        return self.exists() and self.is_visible()

    def is_modal(self) -> bool:
        """窗口是否为模态。

        Qt 只在 WindowPattern 里暴露 IsModal，属性表
        GetCurrentPropertyValue(UIA_IsModalPropertyId) 恒为 0，
        必须通过 get_elem_interface 取 WindowPattern 读取。
        """
        try:
            pattern = uia_defines.get_elem_interface(
                self.window.element_info.element,
                "Window",
            )
            return bool(pattern.CurrentIsModal)
        except Exception:
            return False

    def print_control_identifiers(self) -> None:
        """打印光源管理窗口控件树。"""
        self.window.print_control_identifiers()

    def _control(self, auto_id: str, control_type: str, title: str | None = None):
        """按 AutomationId 定位控件，可选校验 title。"""
        spec = self.window.child_window(
            auto_id=auto_id,
            control_type=control_type,
            title=title,
        )
        return spec

    def add_device_button(self):
        """定位“添加设备”按钮。"""
        button = self._control(self.ADD_BUTTON_ID, "Button", self.ADD_BUTTON_TITLE)
        button.wait("exists visible", timeout=self.timeout)
        return button.wrapper_object()

    def click_add_device(self) -> "AddLightSourceDialog":
        """点击“添加设备”，返回弹出的“添加设备”弹窗。"""
        self.add_device_button().click_input()
        return AddLightSourceDialog.wait_for_open(
            self._handle,
            timeout=self.timeout,
        )

    def open_max_device_limit_dialog(self) -> "MaxDeviceLimitDialog":
        """点击“添加设备”，返回数量上限提示弹窗。"""
        self.add_device_button().click_input()
        return MaxDeviceLimitDialog.wait_for_open(
            self._handle,
            timeout=self.timeout,
        )

    def device_list(self):
        """定位左侧光源设备列表容器。"""
        group = self._control(self.LIST_ID, "Group")
        group.wait("exists visible", timeout=self.timeout)
        return group.wrapper_object()

    def device_count(self) -> int:
        """返回设备列表中的设备数量。

        列表为空时只显示空态文案“暂无设备”；有设备时空态文案消失，
        以 ListItem 数量为准。
        """
        list_group = self.device_list()
        if self.empty_device_text():
            return 0
        return len(list_group.descendants(control_type="ListItem"))

    def device_items(self):
        """返回设备列表中所有 ListItem（自绘，Name 为空，无法读取设备号）。"""
        return self.device_list().descendants(control_type="ListItem")

    def open_device_context_menu(
        self,
        index: int = 0,
    ) -> "LightSourceContextMenu":
        """右键点击指定设备并返回设备上下文菜单。"""
        items = self.device_items()
        if not 0 <= index < len(items):
            raise IndexError(
                f"设备索引越界：{index}，当前设备数：{len(items)}"
            )
        self.window.set_focus()
        items[index].click_input(button="right")
        return LightSourceContextMenu.wait_for_open(
            self._handle,
            timeout=self.timeout,
        )

    def open_delete_device_dialog(
        self,
        index: int = 0,
    ) -> "DeleteLightSourceDialog":
        """通过设备右键菜单打开删除确认弹窗。"""
        menu = self.open_device_context_menu(index)
        menu.click_delete()
        return DeleteLightSourceDialog.wait_for_open(
            self._handle,
            timeout=self.timeout,
        )

    def delete_selected_device(self, index: int = 0) -> None:
        """确认删除指定设备。"""
        self.open_delete_device_dialog(index).confirm()

    def device_latest_name(self) -> str:
        """返回设备列表中最新添加的设备的名称。"""
        items = self.device_items()
        if not items:
            raise LookupError("设备列表为空，无法读取最新设备名称")
        latest_item = items[-1]
        recognized_text = ocr_service.recognize(latest_item.capture_as_image())
        return re.sub(r"^\s*\d+\s*[.)、:：-]?\s*", "", recognized_text)

    def select_device(self, index: int) -> None:
        """点击设备列表中第 index 项，等待右侧参数树出现。"""
        self.device_items()[index].click_input()
        deadline = time.monotonic() + self.timeout
        while time.monotonic() < deadline:
            if self.property_tree_item_count() > 0:
                return
            time.sleep(0.1)
        raise TimeoutError("选中设备后右侧参数树未出现")

    def property_tree_item_count(self) -> int:
        """返回右侧参数树中 TreeItem 数量（自绘，Name 为空，无法读取参数名和值）。"""
        panel = self.property_panel()
        return len(panel.descendants(control_type="TreeItem"))

    def _empty_text_in(self, group, title: str) -> str:
        """在容器后代里找空态文案，找到返回文本，否则空串。"""
        try:
            for text in group.descendants(control_type="Text"):
                if text.window_text().strip() == title:
                    return title
        except Exception:
            pass
        return ""

    def empty_device_text(self) -> str:
        """返回设备列表空态文案，无空态时返回空串。"""
        return self._empty_text_in(self.device_list(), self.EMPTY_DEVICE_TEXT)

    def empty_property_text(self) -> str:
        """返回右侧属性区空态文案，无空态时返回空串。"""
        group = self._control(self.PROPERTY_ID, "Group")
        group.wait("exists visible", timeout=self.timeout)
        return self._empty_text_in(
            group.wrapper_object(),
            self.EMPTY_PROPERTY_TEXT,
        )

    def property_panel(self):
        """定位右侧参数调整区容器。"""
        group = self._control(self.PROPERTY_ID, "Group")
        group.wait("exists visible", timeout=self.timeout)
        return group.wrapper_object()

    def title_bar(self):
        """定位自绘标题栏 Group。"""
        group = self._control(self.TITLE_BAR_ID, "Group")
        group.wait("exists visible", timeout=self.timeout)
        return group.wrapper_object()

    def close_button(self):
        """定位标题栏右侧关闭按钮（无 Name，按 AutomationId）。"""
        button = self._control(self.CLOSE_BUTTON_ID, "Button")
        button.wait("exists visible enabled", timeout=self.timeout)
        return button.wrapper_object()
    
    def close_by_button(self) -> None:
        """点击标题栏关闭按钮，等待窗口关闭。"""
        self.close_button().click_input()
        wait_window_closed(self._handle, timeout=self.timeout)

    def close_by_escape(self) -> None:
        """按 ESC 关闭窗口，等待窗口关闭。"""
        self.window.set_focus()
        keyboard.send_keys("{ESC}")
        wait_window_closed(self._handle, timeout=self.timeout)

    def close(self) -> None:
        """关闭窗口。"""
        if not self.exists():
            return
        self.window.close()
        wait_window_hidden(self._handle, timeout=self.timeout)


class AddLightSourceDialog:
    """封装点击“添加设备”后弹出的“添加设备”窗口。"""

    TITLE = "添加设备"
    CLASS_NAME = "mmind::AddLightSourceDialog"
    AUTOMATION_ID = "mmind__Dialog"
    CONTROL_TYPE = "Window"
    _FRAME_ID = "mmind__Dialog.dialogFrame"
    TITLE_BAR_ID = f"{_FRAME_ID}.titleBarWidget"
    CLOSE_BUTTON_ID = f"{TITLE_BAR_ID}.closeBtn"
    _CONTENT_ID = f"{_FRAME_ID}.contentWidget"
    _WIDGET_ID = f"{_CONTENT_ID}.mmind__AddLightSourceWidget"
    BRAND_LABEL_ID = f"{_WIDGET_ID}.typesLabel"
    BRAND_COMBOBOX_ID = f"{_WIDGET_ID}.types"
    NAME_LABEL_ID = f"{_WIDGET_ID}.nameLabel"
    NAME_EDIT_ID = f"{_WIDGET_ID}.name"
    NAME_TIP_ID = f"{_WIDGET_ID}.nameTip"
    BUTTON_BOX_ID = f"{_CONTENT_ID}.buttonBox"
    CONFIRM_BUTTON_TITLE = "确认"
    CANCEL_BUTTON_TITLE = "取消"

    def __init__(self, window, timeout: float = 10) -> None:
        self.window = window
        self.timeout = timeout
        self._handle = window.handle
        self._validate_window()

    @classmethod
    def wait_for_open(cls, reference_hwnd: int, timeout: float = 10) -> "AddLightSourceDialog":
        """等待同一进程中的“添加设备”窗口出现。"""
        process_id = process_id_from_window(reference_hwnd)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            for hwnd in visible_process_windows(process_id):
                if hwnd == reference_hwnd:
                    continue
                try:
                    app = Application(backend="uia").connect(handle=hwnd)
                    window = app.window(handle=hwnd)
                    info = window.element_info
                    if (
                        info.name == cls.TITLE
                        and info.class_name == cls.CLASS_NAME
                        and info.automation_id == cls.AUTOMATION_ID
                        and info.control_type == cls.CONTROL_TYPE
                    ):
                        return cls(window, timeout)
                except Exception:
                    continue
            time.sleep(0.1)
        raise TimeoutError(f"未出现窗口：{cls.TITLE}")

    def _validate_window(self) -> None:
        """校验传入窗口是“添加设备”窗口。"""
        info = self.window.element_info
        actual = (
            info.name,
            info.class_name,
            info.automation_id,
            info.control_type,
        )
        expected = (
            self.TITLE,
            self.CLASS_NAME,
            self.AUTOMATION_ID,
            self.CONTROL_TYPE,
        )
        if actual != expected:
            raise ValueError(
                "传入窗口不是“添加设备”窗口："
                f"期望 {expected!r}，实际 {actual!r}"
            )

    @property
    def handle(self) -> int:
        """返回窗口原生句柄。"""
        return self._handle

    @property
    def element_info(self):
        """返回窗口 UIA 元素信息。"""
        return self.window.element_info

    def exists(self) -> bool:
        """窗口是否仍存在。"""
        return is_window_alive(self._handle)

    def is_visible(self) -> bool:
        """窗口是否可见。"""
        return is_window_visible(self._handle)

    def is_open(self) -> bool:
        """窗口存在且可见。"""
        return self.exists() and self.is_visible()

    def is_modal(self) -> bool:
        """窗口是否为模态（读取方式同 LightSourceManagerPage.is_modal）。"""
        try:
            pattern = uia_defines.get_elem_interface(
                self.window.element_info.element,
                "Window",
            )
            return bool(pattern.CurrentIsModal)
        except Exception:
            return False

    def print_control_identifiers(self) -> None:
        """打印“添加设备”窗口控件树。"""
        self.window.print_control_identifiers()

    def _control(self, auto_id: str | None, control_type: str, title: str | None = None):
        """按 AutomationId / title 定位控件。"""
        spec = self.window.child_window(
            auto_id=auto_id,
            control_type=control_type,
            title=title,
        )
        return spec

    def close_button(self):
        """定位标题栏右侧关闭按钮（无 Name，按 AutomationId）。"""
        button = self._control(self.CLOSE_BUTTON_ID, "Button")
        button.wait("exists visible enabled", timeout=self.timeout)
        return button.wrapper_object()

    def brand_combobox(self):
        """定位“设备品牌”下拉框。"""
        combo = self._control(self.BRAND_COMBOBOX_ID, "ComboBox")
        combo.wait("exists visible enabled", timeout=self.timeout)
        return combo.wrapper_object()

    def open_brand_dropdown(self) -> "BrandDropdown":
        """点击“设备品牌”下拉框，返回弹出的下拉弹窗。"""
        self.brand_combobox().click_input()
        return BrandDropdown.wait_for_open(self._handle, timeout=self.timeout)

    def select_brand(self, brand: str) -> None:
        """在“设备品牌”下拉中选择指定品牌。"""
        self.open_brand_dropdown().select(brand)

    def brand_label_text(self) -> str:
        """返回“设备品牌”标签文案。"""
        label = self._control(self.BRAND_LABEL_ID, "Text")
        label.wait("exists visible", timeout=self.timeout)
        return label.wrapper_object().window_text().strip()

    def name_label_text(self) -> str:
        """返回“设备名称”标签文案。"""
        label = self._control(self.NAME_LABEL_ID, "Text")
        label.wait("exists visible", timeout=self.timeout)
        return label.wrapper_object().window_text().strip()

    def name_edit(self):
        """定位“设备名称”输入框。

        该 Edit 的 Name 是当前文本（默认 Light - 1），会随输入变化，
        只能按 AutomationId 定位。
        """
        edit = self._control(self.NAME_EDIT_ID, "Edit")
        edit.wait("exists visible enabled", timeout=self.timeout)
        return edit.wrapper_object()
    
    def name_edit_text(self) -> str:
        """原样返回“设备名称”输入框当前文本。"""
        return self.name_edit().get_value()
    
    def name_tip_control(self):
        """按 AutomationId、ClassName 和 ControlType 定位名称提示控件。"""
        tip = self.window.child_window(
            auto_id=self.NAME_TIP_ID,
            class_name="QLabel",
            control_type="Text",
        )
        tip.wait("exists visible", timeout=self.timeout)
        return tip.wrapper_object()

    def name_tip(self) -> str:
        """返回设备名称下方提示文案。"""
        return self.name_tip_control().window_text().strip()

    def confirm_button(self):
        """定位“确认”按钮（无 AutomationId，按 title）。"""
        button = self._control(None, "Button", self.CONFIRM_BUTTON_TITLE)
        button.wait("exists visible enabled", timeout=self.timeout)
        return button.wrapper_object()

    def cancel_button(self):
        """定位“取消”按钮（无 AutomationId，按 title）。"""
        button = self._control(None, "Button", self.CANCEL_BUTTON_TITLE)
        button.wait("exists visible enabled", timeout=self.timeout)
        return button.wrapper_object()

    def confirm(self) -> None:
        """点击“确认”，等待弹窗关闭。"""
        self.confirm_button().click_input()
        wait_window_closed(self._handle, timeout=self.timeout)

    def cancel(self) -> None:
        """点击“取消”，等待弹窗关闭。"""
        self.cancel_button().click_input()
        wait_window_closed(self._handle, timeout=self.timeout)

    def close(self) -> None:
        """关闭弹窗（兜底：直接向窗口发送关闭，等待隐藏或销毁）。"""
        if not self.exists():
            return
        self.window.close()
        wait_window_closed(self._handle, timeout=self.timeout)

    def close_by_button(self) -> None:
        """点击标题栏关闭按钮，等待弹窗关闭。"""
        self.close_button().click_input()
        wait_window_closed(self._handle, timeout=self.timeout)


class RenameLightSourceDialog(AddLightSourceDialog):
    """封装重命名光源设备窗口。"""

    TITLE = "重命名"
    BUTTON_CLASS = "mmind::PushButton"
    CLOSE_BUTTON_CLASS = "QPushButton"
    NAME_CLEAR_BUTTON_CLASS = "QLineEditIconButton"

    @classmethod
    def wait_for_open(
        cls,
        reference_hwnd: int,
        timeout: float = 10,
    ) -> "RenameLightSourceDialog":
        """等待重命名窗口出现。"""
        return super().wait_for_open(reference_hwnd, timeout)

    def confirm_button(self):
        """按名称和控件类型定位重命名窗口的“确认”按钮。"""
        button = self.window.child_window(
            title=self.CONFIRM_BUTTON_TITLE,
            class_name=self.BUTTON_CLASS,
            control_type="Button",
        )
        button.wait("exists visible", timeout=self.timeout)
        return button.wrapper_object()

    def confirm(self) -> None:
        """确认重命名；名称无效时明确报错，不尝试点击禁用按钮。"""
        button = self.confirm_button()
        if not button.is_enabled():
            raise RuntimeError("重命名确认按钮不可用，当前设备名称无效")
        button.click_input()
        wait_window_closed(self._handle, timeout=self.timeout)

    def cancel_button(self):
        """按名称和控件类型定位重命名窗口的“取消”按钮。"""
        button = self.window.child_window(
            title=self.CANCEL_BUTTON_TITLE,
            class_name=self.BUTTON_CLASS,
            control_type="Button",
        )
        button.wait("exists visible enabled", timeout=self.timeout)
        return button.wrapper_object()

    def close_button(self):
        """按 AutomationId 和 ClassName 定位重命名窗口的叉号按钮。"""
        button = self.window.child_window(
            auto_id=self.CLOSE_BUTTON_ID,
            class_name=self.CLOSE_BUTTON_CLASS,
            control_type="Button",
        )
        button.wait("exists visible enabled", timeout=self.timeout)
        return button.wrapper_object()

    def name_clear_button(self):
        """定位名称输入框内的清除按钮，与窗口标题栏关闭按钮区分。"""
        buttons = [
            button
            for button in self.name_edit().descendants(control_type="Button")
            if button.element_info.class_name == self.NAME_CLEAR_BUTTON_CLASS
        ]
        if len(buttons) != 1:
            raise LookupError(
                "名称输入框的清除按钮应唯一，"
                f"实际找到 {len(buttons)} 个"
            )
        button = buttons[0]
        if not button.is_visible() or not button.is_enabled():
            raise RuntimeError("名称输入框的清除按钮不可见或不可用")
        return button

    def clear_name(self) -> None:
        """点击名称输入框右侧的叉号，清空输入内容。"""
        self.name_clear_button().click_input()

    def close_by_button(self) -> None:
        """点击重命名窗口右上角叉号并等待窗口关闭。"""
        self.close_button().click_input()
        wait_window_closed(self._handle, timeout=self.timeout)

    def rename_to(self, name: str) -> None:
        """输入新设备名称并确认。"""
        self.name_edit().set_edit_text(name)
        self.confirm()


class LightSourceContextMenu:
    """封装光源设备列表项的右键菜单。"""

    CLASS_NAME = "QMenu"
    ITEM_CLASS_NAME = "QAction"
    ITEM_CONTROL_TYPE = "MenuItem"
    RENAME_ITEM = "重命名"
    DELETE_ITEM = "删除"
    EXPECTED_ITEMS = (RENAME_ITEM, DELETE_ITEM)

    def __init__(self, window, timeout: float = 5) -> None:
        self.window = window
        self.timeout = timeout
        self._handle = window.handle

    @classmethod
    def wait_for_open(
        cls,
        reference_hwnd: int,
        timeout: float = 5,
    ) -> "LightSourceContextMenu":
        """等待同时包含“重命名”和“删除”的设备右键菜单出现。"""
        process_id = process_id_from_window(reference_hwnd)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            for hwnd in visible_process_windows(process_id):
                if hwnd == reference_hwnd:
                    continue
                try:
                    app = Application(backend="uia").connect(handle=hwnd)
                    window = app.window(handle=hwnd)
                    if (
                        window.exists(timeout=0.2)
                        and window.element_info.class_name == cls.CLASS_NAME
                    ):
                        menu = cls(window, timeout)
                        rename_item = window.child_window(
                            title=cls.RENAME_ITEM,
                            class_name=cls.ITEM_CLASS_NAME,
                            control_type=cls.ITEM_CONTROL_TYPE,
                        )
                        delete_item = window.child_window(
                            title=cls.DELETE_ITEM,
                            class_name=cls.ITEM_CLASS_NAME,
                            control_type=cls.ITEM_CONTROL_TYPE,
                        )
                        if (
                            rename_item.exists(timeout=0.2)
                            and delete_item.exists(timeout=0.2)
                        ):
                            return menu
                except Exception:
                    continue
            time.sleep(0.1)
        raise TimeoutError("未出现包含“重命名”和“删除”的设备右键菜单")

    @property
    def handle(self) -> int:
        """返回右键菜单的原生窗口句柄。"""
        return self._handle

    def rename_item(self):
        """按 Name=“重命名”、ClassName=QAction、ControlType=MenuItem 定位菜单项。"""
        item = self.window.child_window(
            title=self.RENAME_ITEM,
            class_name=self.ITEM_CLASS_NAME,
            control_type=self.ITEM_CONTROL_TYPE,
        )
        item.wait("exists visible enabled", timeout=self.timeout)
        return item.wrapper_object()

    def delete_item(self):
        """按 Name=“删除”、ClassName=QAction、ControlType=MenuItem 定位菜单项。"""
        item = self.window.child_window(
            title=self.DELETE_ITEM,
            class_name=self.ITEM_CLASS_NAME,
            control_type=self.ITEM_CONTROL_TYPE,
        )
        item.wait("exists visible enabled", timeout=self.timeout)
        return item.wrapper_object()

    def click_rename(self) -> None:
        """点击“重命名”并等待菜单隐藏。"""
        self.rename_item().click_input()
        wait_window_hidden(self._handle, timeout=self.timeout)

    def click_delete(self) -> None:
        """点击“删除”并等待菜单隐藏。"""
        self.delete_item().click_input()
        wait_window_hidden(self._handle, timeout=self.timeout)

    def close(self) -> None:
        """按 ESC 关闭右键菜单并等待隐藏。"""
        if not is_window_alive(self._handle) or not is_window_visible(self._handle):
            return
        keyboard.send_keys("{ESC}")
        wait_window_hidden(self._handle, timeout=self.timeout)


class DeleteLightSourceDialog:
    """封装删除光源设备的确认弹窗。"""

    TITLE = "Mech-Vision"
    CLASS_NAME = "mmind::StyledMessageBox"
    EXPECTED_MESSAGE = "确定要删除所选设备吗？"
    BUTTON_CLASS_NAME = "QPushButton"
    CONTROL_TYPE = "Button"
    CONFIRM_TITLE = "是(Y)"
    CANCEL_TITLE = "否(N)"

    def __init__(self, window, timeout: float = 10) -> None:
        self.window = window
        self.timeout = timeout
        self._handle = window.handle

    @classmethod
    def wait_for_open(
        cls,
        reference_hwnd: int,
        timeout: float = 10,
    ) -> "DeleteLightSourceDialog":
        """等待删除设备确认弹窗出现。"""
        process_id = process_id_from_window(reference_hwnd)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            for hwnd in visible_process_windows(process_id):
                if hwnd == reference_hwnd:
                    continue
                try:
                    app = Application(backend="uia").connect(handle=hwnd)
                    window = app.window(handle=hwnd)
                    if (
                        window.exists(timeout=0.2)
                        and window.element_info.class_name == cls.CLASS_NAME
                        and window.element_info.name == cls.TITLE
                    ):
                        dialog = cls(window, timeout)
                        if cls.EXPECTED_MESSAGE in dialog.message_text():
                            return dialog
                except Exception:
                    continue
            time.sleep(0.1)
        raise TimeoutError("未出现删除光源设备确认弹窗")

    @property
    def handle(self) -> int:
        """返回确认弹窗的原生窗口句柄。"""
        return self._handle

    def is_open(self) -> bool:
        """判断确认弹窗是否仍可见。"""
        return is_window_alive(self._handle) and is_window_visible(self._handle)

    def message_text(self) -> str:
        """读取确认弹窗中的可见提示文字。"""
        texts = [
            item.window_text().strip()
            for item in self.window.wrapper_object().descendants(
                control_type="Text",
            )
            if item.is_visible() and item.window_text().strip()
        ]
        return "\n".join(dict.fromkeys(texts))

    def _named_button(self, title: str):
        """按按钮名称和类型定位确认弹窗按钮。"""
        button = self.window.child_window(
            title=title,
            class_name=self.BUTTON_CLASS_NAME,
            control_type=self.CONTROL_TYPE,
        )
        button.wait("exists visible enabled", timeout=self.timeout)
        return button.wrapper_object()

    def confirm_button(self):
        """定位“是(Y)”确认按钮。"""
        return self._named_button(self.CONFIRM_TITLE)

    def cancel_button(self):
        """定位“否(N)”取消按钮。"""
        return self._named_button(self.CANCEL_TITLE)

    def close_button(self):
        """定位确认弹窗中唯一的无名称叉号按钮。"""
        buttons = [
            button
            for button in self.window.wrapper_object().descendants(
                control_type=self.CONTROL_TYPE,
            )
            if (
                button.element_info.class_name == self.BUTTON_CLASS_NAME
                and not (button.element_info.name or "").strip()
            )
        ]
        if len(buttons) != 1:
            raise LookupError(
                f"确认弹窗中应有一个无名称叉号按钮，实际找到 {len(buttons)} 个"
            )
        button = buttons[0]
        if not button.is_visible() or not button.is_enabled():
            raise LookupError("删除确认弹窗的叉号按钮不可见或不可用")
        return button

    def confirm(self) -> None:
        """点击“是(Y)”并等待弹窗关闭。"""
        self.confirm_button().click_input()
        wait_window_hidden(self._handle, timeout=self.timeout)

    def cancel(self) -> None:
        """点击“否(N)”并等待弹窗关闭。"""
        self.cancel_button().click_input()
        wait_window_hidden(self._handle, timeout=self.timeout)

    def close_by_button(self) -> None:
        """点击叉号并等待弹窗关闭。"""
        self.close_button().click_input()
        wait_window_hidden(self._handle, timeout=self.timeout)


class MaxDeviceLimitDialog:
    """封装光源设备数量上限提示弹窗。"""

    TITLE = "Mech-Vision"
    CLASS_NAME = "mmind::TimedMessageBox"
    EXPECTED_MESSAGE = "支持添加最多16个光源设备。"
    BUTTON_CLASS_NAME = "QPushButton"
    CONTROL_TYPE = "Button"
    CONFIRM_TITLE_PREFIX = "确定"

    def __init__(self, window, timeout: float = 10) -> None:
        self.window = window
        self.timeout = timeout
        self._handle = window.handle

    @classmethod
    def wait_for_open(
        cls,
        reference_hwnd: int,
        timeout: float = 10,
    ) -> "MaxDeviceLimitDialog":
        """等待数量上限提示弹窗出现。"""
        process_id = process_id_from_window(reference_hwnd)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            for hwnd in visible_process_windows(process_id):
                if hwnd == reference_hwnd:
                    continue
                try:
                    app = Application(backend="uia").connect(handle=hwnd)
                    window = app.window(handle=hwnd)
                    if (
                        window.exists(timeout=0.2)
                        and window.element_info.class_name == cls.CLASS_NAME
                        and window.element_info.name == cls.TITLE
                    ):
                        dialog = cls(window, timeout)
                        if cls.EXPECTED_MESSAGE in dialog.message_text():
                            return dialog
                except Exception:
                    continue
            time.sleep(0.1)
        raise TimeoutError("未出现光源设备数量上限提示弹窗")

    @property
    def handle(self) -> int:
        """返回提示弹窗的原生窗口句柄。"""
        return self._handle

    def is_open(self) -> bool:
        """判断提示弹窗是否仍可见。"""
        return is_window_alive(self._handle) and is_window_visible(self._handle)

    def message_text(self) -> str:
        """读取提示弹窗中的可见文字。"""
        texts = [
            item.window_text().strip()
            for item in self.window.wrapper_object().descendants(
                control_type="Text",
            )
            if item.is_visible() and item.window_text().strip()
        ]
        return "\n".join(dict.fromkeys(texts))

    def confirm_button(self):
        """定位“确定”按钮。

        倒计时期间按钮 Name 为“确定(5s)”这类文案，不能按完整 title 定位。
        """
        buttons = [
            button
            for button in self.window.wrapper_object().descendants(
                control_type=self.CONTROL_TYPE,
            )
            if (
                button.element_info.class_name == self.BUTTON_CLASS_NAME
                and (button.window_text() or "").strip().startswith(
                    self.CONFIRM_TITLE_PREFIX
                )
            )
        ]
        if not buttons:
            raise LookupError("上限提示弹窗中未找到“确定”按钮")
        button = buttons[0]
        if not button.is_visible() or not button.is_enabled():
            raise LookupError("上限提示弹窗的“确定”按钮不可见或不可用")
        return button

    def confirm(self) -> None:
        """点击“确定”并等待弹窗关闭。"""
        self.confirm_button().click_input()
        wait_window_hidden(self._handle, timeout=self.timeout)


class BrandDropdown:
    """封装“设备品牌”下拉弹窗 QComboBoxPrivateContainer。"""

    TITLE = "Mech-Vision"
    CLASS_NAME = "QComboBoxPrivateContainer"
    ITEM_CONTROL_TYPE = "ListItem"
    BRANDS = ["CSTLightSource", "JlLightSource", "PPXLightSource"]

    def __init__(self, window, timeout: float = 10) -> None:
        self.window = window
        self.timeout = timeout
        self._handle = window.handle
        self._validate_window()

    @classmethod
    def wait_for_open(cls, reference_hwnd: int, timeout: float = 10) -> "BrandDropdown":
        """等待同一进程中出现品牌下拉弹窗。"""
        process_id = process_id_from_window(reference_hwnd)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            for hwnd in visible_process_windows(process_id):
                if hwnd == reference_hwnd:
                    continue
                try:
                    app = Application(backend="uia").connect(handle=hwnd)
                    window = app.window(handle=hwnd)
                    if window.element_info.class_name != cls.CLASS_NAME:
                        continue
                    dropdown = cls(window, timeout)
                    if len(dropdown.item_names()) >= 2:
                        return dropdown
                except Exception:
                    continue
            time.sleep(0.1)
        raise TimeoutError("未出现设备品牌下拉弹窗")

    def _validate_window(self) -> None:
        """校验传入窗口是品牌下拉弹窗。"""
        actual = self.window.element_info.class_name
        if actual != self.CLASS_NAME:
            raise ValueError(
                "传入窗口不是品牌下拉弹窗："
                f"期望 ClassName {self.CLASS_NAME!r}，实际 {actual!r}"
            )

    @property
    def handle(self) -> int:
        """返回窗口句柄。"""
        return self._handle

    def exists(self) -> bool:
        """窗口是否仍存在。"""
        return is_window_alive(self._handle)

    def items(self) -> list:
        """返回下拉中的 ListItem。"""
        try:
            return self.window.wrapper_object().descendants(
                control_type=self.ITEM_CONTROL_TYPE,
            )
        except Exception:
            return []

    def item_names(self) -> list[str]:
        """返回下拉选项名称。"""
        names: list[str] = []
        for item in self.items():
            text = (item.window_text() or "").strip()
            if text:
                names.append(text)
        return names

    def item(self, title: str):
        """按 title 定位 ListItem。"""
        spec = self.window.child_window(
            title=title,
            control_type=self.ITEM_CONTROL_TYPE,
        )
        if spec.exists(timeout=0.3):
            return spec
        raise TimeoutError(
            f"下拉中未找到品牌：{title!r}，当前选项：{self.item_names()}"
        )

    def select(self, title: str) -> None:
        """点击指定选项并等待下拉关闭。"""
        item = self.item(title)
        try:
            item.click_input()
        except Exception:
            item.wrapper_object().invoke()
        wait_window_hidden(self._handle, self.timeout)
