# coding: utf-8
"""Mech-Vision 欢迎首页 Page Object。"""

from __future__ import annotations

import ctypes
import time

from PIL import Image, ImageChops
from pywinauto import Application
from pywinauto.timings import wait_until

from pages.folder_dialog import FolderDialog
from pages.message_dialog import DownloadConfirmDialog
from core.locator_config import LocatorConfig
from core.mech_vision_app import wait_for_main_window
from core.ui_text import UiTextConfig, ui_label, ui_text
from utils.ui_wait import wait_until as wait_for_state
from utils.window_helper import (
    capture_window_region,
    click_window_point,
    is_window_alive,
    process_id_from_window,
    scroll_window_at,
    visible_process_windows,
    wait_window_hidden,
)

# 欢迎窗口可能在环境变量切换前已启动，因此需要兼容文案表中的全部语言标题。
WELCOME_TITLES = tuple(
    UiTextConfig.load()["welcome.window_title"].values()
)


def _click_screen(x: int, y: int) -> None:
    """在屏幕坐标点击。这个切换按钮的 UIA Invoke 不会真正换页。"""
    user32 = ctypes.windll.user32
    user32.SetCursorPos(int(x), int(y))
    user32.mouse_event(0x0002, 0, 0, 0, 0)
    user32.mouse_event(0x0004, 0, 0, 0, 0)

class RecentUsePanel:
    """封装首页“最近使用”区域的切换、定位和打开操作。"""

    def __init__(self, page: WelcomePage) -> None:
        self.page = page

    def solution_switch(self):
        """定位“方案”切换按钮。"""
        return self.page._locator("recent_solution_switch")

    def _select_switch(self, control, selected) -> None:
        """点击切换按钮，直到对应列表的表头出现。"""
        control.wait(
            "exists visible enabled ready",
            timeout=self.page.timeout,
        )
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            if selected():
                return
            self.page.main_window.set_focus()
            point = control.wrapper_object().rectangle().mid_point()
            _click_screen(point.x, point.y)
            time.sleep(0.3)
        raise TimeoutError("最近使用列表没有切换过去")

    def show_solutions(self) -> None:
        """切换到最近使用的方案列表。"""
        self._select_switch(self.solution_switch(), self.is_solutions_selected)

    def is_solutions_selected(self) -> bool:
        """“方案”列表当前是否处于选中状态。工程列表多一列版本。"""
        self.solution_switch().wait("exists visible", timeout=self.page.timeout)
        return not self.is_projects_selected()

    def project_switch(self):
        """定位“工程”切换按钮。"""
        return self.page._locator("recent_project_switch")

    def column_headers(self) -> list[str]:
        """返回最近使用表头文字。"""
        header = self.page._locator("recent_header_table")
        header.wait("exists", timeout=self.page.timeout)
        return [
            item.window_text().strip()
            for item in header.descendants(control_type="DataItem")
            if item.window_text().strip()
        ]

    def show_projects(self) -> None:
        """切换到最近使用的工程列表。"""
        self._select_switch(self.project_switch(), self.is_projects_selected)

    def is_projects_selected(self) -> bool:
        """“工程”列表当前是否处于选中状态。以版本列表头判断。"""
        self.project_switch().wait("exists visible", timeout=self.page.timeout)
        version = ui_text("welcome.headers.project")[1]
        return version in self.column_headers()

    def table(self):
        """定位最近使用列表下的方案/工程列表。"""
        return self.page._locator("recent_table")

    def table_items(self) -> list[str]:
        """返回最近使用列表下的方案/工程列表中的所有条目。"""
        table = self.table()
        table.wait("exists", timeout=self.page.timeout)
        return table.descendants(control_type="DataItem")

    def rows_items(self) -> list[list]:
        """按当前列表列数（方案 3 / 工程 4）分组封装最近使用条目。"""
        step = 4 if self.is_projects_selected() else 3
        items = self.table_items()
        grouped: list[list] = []
        for index in range(0, len(items), step):
            group = items[index:index + step]
            if len(group) != step:
                continue
            grouped.append(group)
        return grouped

    def name_items(self) -> list:
        """收集每行名称格控件。"""
        step = 4 if self.is_projects_selected() else 3
        items = self.table_items()
        names = []
        for index, item in enumerate(items):
            if index % step == 0:
                names.append(item)
        return names

    def select_item_by_name(self, name: str):
        """按名称定位最近使用列表中对应的名称格控件。"""
        for item in self.name_items():
            if item.window_text().strip() == name:
                return item
        return None

    def row_by_name(self, name: str):
        """只操作唯一匹配的记录，避免同名方案或工程选错行。"""
        rows = self.rows_items()
        names = [row[0].window_text().strip() for row in rows]
        if names.count(name) != 1:
            raise LookupError(f"最近使用中应有唯一的 {name!r}，当前记录：{names!r}")
        return rows[names.index(name)]

    def folder_items_by_name(self):
        """按名称收集其对应的文件夹控件。"""
        mapping = {}
        for group in self.rows_items():
            name = group[0].window_text().strip()
            if not name:
                continue
            mapping[name] = group[-1]
        return mapping

    def name_texts(self) -> list[str]:
        """返回最近使用列表中的文档标题。"""
        names = self.name_items()
        return [item.window_text().strip() for item in names]

    def titles(self) -> list[str]:
        """返回最近使用列表中的文档标题。"""
        table = self.table()
        table.wait("exists", timeout=self.page.timeout)
        items = table.descendants(control_type="DataItem")
        names = []
        for index, item in enumerate(items):
            if index % 3 != 0:
                continue
            text = item.window_text().strip()
            if text:
                names.append(text)
        return names

class SolutionLibraryPanel:
    """封装点击“从案例库新建”后切换到的案例库（mmind__TemplateProjectWidget）页面。"""

    def __init__(self, page: WelcomePage) -> None:
        self.page = page
    @classmethod
    def wait_for_open(cls, reference_hwnd: int, timeout: float = 10) -> "SolutionLibraryPanel":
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
                        info.class_name != "mmind::TypicalProjectDlg"
                        or info.automation_id != "mmind__TypicalProjectDlg"
                        or info.name not in WELCOME_TITLES
                    ):
                        continue
                    library = cls(WelcomePage(window, timeout))
                    if library.is_open():
                        return library
                except Exception:
                    continue
            time.sleep(0.1)
        raise TimeoutError("未出现案例库页面")

    def root(self):
        """定位案例库页面根容器。"""
        panel = self.page._locator("library_root")
        panel.wait("exists visible", timeout=self.page.timeout)
        return panel

    def is_open(self) -> bool:
        """判断当前是否已切换到案例库页面。"""
        hwnd = getattr(self.page, "_handle", None)
        if hwnd is not None and not is_window_alive(hwnd):
            return False
        try:
            title = self.title_label()
            return title.exists(timeout=1) and title.is_visible()
        except Exception:
            return False

    def title_label(self):
        """定位左上角“案例库”标题文本。"""
        return self.page._locator("library_title")

    def back_button(self):
        """定位左上角返回欢迎首页按钮。"""
        return self.page._locator("library_back")

    def back_to_welcome(self) -> None:
        """点击返回按钮回到欢迎首页。"""
        button = self.back_button()
        button.wait(
            "exists visible enabled ready",
            timeout=self.page.timeout,
        )
        button.invoke()
        self.page.create_empty_solution_button().wait(
            "exists visible",
            timeout=self.page.timeout,
        )

    def search_edit(self):
        """定位案例库顶部搜索输入框。"""
        return self.page._locator("library_search")

    def search(self, keyword: str) -> None:
        """在案例库搜索框中输入关键字。"""
        edit = self.search_edit()
        edit.wait(
            "exists visible enabled ready",
            timeout=self.page.timeout,
        )
        self.page.main_window.set_focus()
        edit.set_edit_text(keyword)

    def search_named_card_in_categories(
        self,
        name: str,
        categories: tuple[str, ...] | None = None,
    ) -> str:
        """依次切换一级分类并搜索，选中同名卡片后返回方案名。"""
        if categories is None:
            categories = (
                ui_label("welcome.category.application"),
                ui_label("welcome.category.hands_on"),
                ui_label("welcome.category.typical"),
            )
        missed: list[str] = []
        for category in categories:
            self.select_category(category)
            self._wait_category_selected(category)
            self.clear_search()
            self._wait_cards_present(timeout=5)
            before_count = len(self.card_items())
            self.search(name)
            self._wait_card_count_changed(before_count, timeout=5)
            if not self.card_items():
                missed.append(category)
                continue
            selected = self.select_card(0)
            if selected == name:
                return selected
            try:
                return self.select_card_by_name(name)
            except LookupError:
                missed.append(category)
        raise LookupError(
            f"在{'、'.join(categories)}中未搜到同名卡片“{name}”，"
            f"已查：{'、'.join(missed)}"
        )

    def _wait_category_selected(self, title: str, timeout: float = 5) -> None:
        """等待一级分类标签变为选中。控件不支持选中状态时直接返回。"""
        parent = self.category_tab(title).wrapper_object().parent()
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                if parent.is_selected():
                    return
            except Exception:
                return
            time.sleep(0.1)

    def _wait_cards_present(self, timeout: float = 5) -> None:
        """等待当前分类出现卡片。超时后仍可能是空分类。"""
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.card_items():
                return
            time.sleep(0.2)

    def _wait_card_count_changed(
        self,
        previous_count: int,
        timeout: float = 5,
    ) -> None:
        """等待搜索后卡片数量变化。数量不变时也结束等待。"""
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if len(self.card_items()) != previous_count:
                return
            time.sleep(0.2)

    def clear_search(self) -> None:
        """清空案例库搜索框。"""
        self.search("")

    def download_button(self):
        """定位右上角下载案例按钮。"""
        return self.page._locator("library_download")

    def click_download(self) -> None:
        """点击右上角下载按钮，不处理随后弹出的确认框。"""
        button = self.download_button()
        button.wait(
            "exists visible enabled ready",
            timeout=self.page.timeout,
        )
        self.page.main_window.set_focus()
        button.invoke()

    def visible_status_texts(self) -> list[str]:
        """返回案例库窗口中当前可见的非空文本。"""
        texts: list[str] = []
        try:
            controls = self.page.main_window.descendants(control_type="Text")
        except Exception:
            return texts
        for control in controls:
            try:
                if not control.is_visible():
                    continue
                text = control.window_text().strip()
            except Exception:
                continue
            if text:
                texts.append(text)
        return texts

    def download_overlay_visible(self) -> bool:
        """下载蒙层“正在下载资源”是否可见。"""
        return any("正在下载资源" in text for text in self.visible_status_texts())

    def download_progress_bars(self) -> list:
        """返回当前可见的下载进度条。"""
        bars: list = []
        try:
            controls = self.page.main_window.descendants(
                control_type="ProgressBar",
            )
        except Exception:
            return bars
        for control in controls:
            try:
                if control.is_visible():
                    bars.append(control)
            except Exception:
                continue
        return bars

    def download_percent_texts(self) -> list[str]:
        """返回带百分比的下载进度文案。"""
        found: list[str] = []
        for text in self.visible_status_texts():
            if "%" in text and any(ch.isdigit() for ch in text):
                found.append(text)
        return found

    def resource_updated_toast(self) -> str:
        """读取“已更新xx个案例资源” toast，没有则返回空串。"""
        for text in self.visible_status_texts():
            if text.startswith("已更新") and "案例资源" in text:
                return text
        return ""

    def _message_boxes(self) -> list:
        """返回同一进程中可见的 StyledMessageBox。"""
        process_id = process_id_from_window(self.page.main_window.handle)
        boxes = []
        for hwnd in visible_process_windows(process_id):
            if hwnd == self.page.main_window.handle:
                continue
            try:
                app = Application(backend="uia").connect(handle=hwnd)
                window = app.window(handle=hwnd)
                class_name = window.element_info.class_name or ""
            except Exception:
                continue
            if (
                class_name == "mmind::StyledMessageBox"
                or "MessageBox" in class_name
            ):
                boxes.append(window)
        return boxes

    def _dismiss_message_boxes(self) -> None:
        """关闭挡住案例库的提示框。确认按钮沿用下载确认框已见过的标题。"""
        for window in self._message_boxes():
            dialog = DownloadConfirmDialog(window, timeout=5)
            button = dialog.yes_button_control()
            if button is None:
                continue
            hwnd = window.handle
            try:
                button.invoke()
                wait_window_hidden(hwnd, timeout=5)
            except Exception:
                continue

    def _download_busy(self) -> bool:
        """下载提示框、进度条或百分比文案还在时，卡片数量不能当成下载结束。"""
        if self._message_boxes():
            return True
        if self.download_progress_bars():
            return True
        if self.download_percent_texts():
            return True
        return self.download_overlay_visible()

    def wait_until_download_complete(self, timeout: float = 180) -> None:
        """等待案例库卡片出现且数量稳定，不读取本地测试资源目录。"""
        deadline = time.monotonic() + timeout
        last_card_count = -1
        stable_since: float | None = None
        while time.monotonic() < deadline:
            self._dismiss_message_boxes()
            if self._download_busy():
                stable_since = None
                last_card_count = -1
                time.sleep(0.5)
                continue
            try:
                card_count = len(self.card_items())
            except Exception:
                card_count = 0
            if card_count > 0:
                if card_count == last_card_count:
                    if stable_since is None:
                        stable_since = time.monotonic()
                    elif time.monotonic() - stable_since >= 2:
                        return
                else:
                    stable_since = None
                last_card_count = card_count
            else:
                last_card_count = card_count
                stable_since = None
            time.sleep(0.5)
        raise TimeoutError(
            f"{timeout} 秒内案例库卡片未加载完成："
            f"卡片={len(self.card_items()) if self.card_list().exists(timeout=1) else 0}"
        )

    def download_online_resources(self, timeout: float = 180) -> None:
        """点击下载、确认提示，并等待资源落地且界面刷新。"""
        button = self.download_button()
        button.wait(
            "exists visible enabled ready",
            timeout=self.page.timeout,
        )
        self.page.main_window.set_focus()
        button.invoke()
        DownloadConfirmDialog.wait_for_open(
            self.page.main_window.handle,
        ).confirm()

        self.wait_until_download_complete(timeout=timeout)
    
    def tab_titles(self) -> list[str]:
        """当前分类栏中可见的一级，按界面顺序去重。"""
        titles: list[str] = []
        seen: set[str] = set()
        for control in self.category_group().wrapper_object().descendants(
            control_type="Text",
        ):
            try:
                if not control.is_visible():
                    continue
            except Exception:
                continue
            text = (control.window_text() or "").strip()
            if not text or text in seen:
                continue
            seen.add(text)
            titles.append(text)
        return titles

    def category_group(self):
        """定位分类标签区域（包含一级分类与动态出现的二级分类）。"""
        group = self.page._locator("library_category_group")
        group.wait("exists visible", timeout=self.page.timeout)
        return group

    def category_tab(self, title: str):
        """按名称定位一级分类标签（如“应用模板”、“教学示例”、“典型案例”）。"""
        tab = self.category_group().child_window(
            title=title,
            control_type="Text",
        )
        tab.wait("exists visible", timeout=self.page.timeout)
        return tab

    def has_subcategory(self, title: str) -> bool:
        """当前分类区域是否出现指定二级分类。"""
        return self.category_group().child_window(
            title=title,
            control_type="Text",
        ).exists(timeout=1)

    def is_application_templates_selected(self) -> bool:
        """当前是否停留在“应用模板”一级分类。"""
        tab = self.category_tab(ui_label("welcome.category.application"))
        wrapper = tab.wrapper_object()
        parent = wrapper.parent()
        try:
            if bool(parent.is_selected()):
                return True
        except Exception:
            pass
        return (
            tab.is_visible()
            and not self.has_subcategory(ui_label("welcome.sub.preprocessing"))
            and not self.has_subcategory(ui_label("welcome.sub.ordered_pick"))
        )

    def _subcategory_visible(self, title: str) -> bool:
        """二级分类文本是否已经显示。"""
        tab = self.category_group().child_window(
            title=title,
            control_type="Text",
        )
        if not tab.exists(timeout=0.2):
            return False
        try:
            return bool(tab.wrapper_object().is_visible())
        except Exception:
            return False

    def select_category(
        self,
        title: str,
        expected_subcategory: str | None = None,
    ) -> None:
        """点击切换一级分类标签，可选等待切换后出现的二级分类标签。"""
        deadline = time.monotonic() + self.page.timeout
        while True:
            self._dismiss_message_boxes()
            tab = self.category_tab(title)
            tab.wrapper_object().click_input()
            if expected_subcategory is None:
                return
            if self._subcategory_visible(expected_subcategory):
                return
            if time.monotonic() >= deadline:
                raise TimeoutError(
                    f"切换到“{title}”后未出现二级分类“{expected_subcategory}”；"
                    f"当前分类文本={self.tab_titles()}"
                )
            time.sleep(0.3)

    def subcategory_tab(self, title: str):
        """按名称定位二级分类标签（如“预处理”、“3D定位”、“2D定位”等）。"""
        tab = self.category_group().child_window(
            title=title,
            control_type="Text",
        )
        tab.wait("exists visible", timeout=self.page.timeout)
        return tab

    def select_subcategory(self, title: str) -> None:
        """Qt 对被裁剪的标签仍报告可见，先滚动到标签中心可点击。"""
        # 2.2.3 的 SelectableLabel 响应 Invoke 但不切换分类，定向点击而不抢前台焦点。
        hwnd = self.page._handle
        (area_query,) = self.page._locators.criteria("welcome", "library_category_viewport")
        (button_query,) = self.page._locators.criteria("welcome", "library_category_scroll_button")
        deadline = time.monotonic() + self.page.timeout
        while True:
            tab = self.subcategory_tab(title).wrapper_object()
            point = tab.rectangle().mid_point()
            # 一级和二级分类分别有一个 QScrollArea，只操作目标标签所在行。
            areas = [
                area for area in self.category_group().wrapper_object().descendants(**area_query)
                if area.is_visible() and area.rectangle().top <= point.y < area.rectangle().bottom
            ]
            if len(areas) != 1:
                raise RuntimeError(f"二级分类“{title}”匹配到 {len(areas)} 个滚动区域")
            area = areas[0]
            view = area.rectangle()
            if view.left <= point.x < view.right:
                click_window_point(hwnd, point)
                return

            right = point.x >= view.right
            direction = "右" if right else "左"
            buttons = [
                button for button in area.parent().descendants(**button_query)
                if button.is_visible() and button.is_enabled()
                and (button.rectangle().left >= view.right if right
                     else button.rectangle().right <= view.left)
            ]
            if len(buttons) != 1 or time.monotonic() >= deadline:
                raise RuntimeError(
                    f"无法向{direction}滚动到“{title}”：按钮数={len(buttons)}，"
                    f"标签={tab.rectangle()}，可视区={view}"
                )
            click_window_point(hwnd, buttons[0].rectangle().mid_point())
            # 重新定位并等待动画停止，避免连续点击越过目标或点击旧坐标。
            previous_x = point.x
            while time.monotonic() < deadline:
                x = self.subcategory_tab(title).rectangle().mid_point().x
                if x != point.x and x == previous_x:
                    break
                previous_x = x
                time.sleep(0.08)
            else:
                raise TimeoutError(f"向{direction}滚动后二级分类“{title}”位置未稳定")

    def card_list(self):
        """定位中间案例卡片 List 容器。"""
        list_view = self.page._locator("library_card_list")
        list_view.wait("exists visible", timeout=self.page.timeout)
        return list_view

    def card_items(self) -> list:
        """返回当前分类下的所有案例卡片 ListItem 列表。"""
        items = []
        for child in self.card_list().wrapper_object().children():
            if child.element_info.control_type == "ListItem":
                items.append(child)
        if items:
            return items

        return self.card_list().wrapper_object().descendants(
            control_type="ListItem",
        )

    def card_names(self) -> list[str]:
        """按 UIA 行标识遍历，不依赖全局 Home/End 按键，也不按名称去重。"""
        def read_name(row):
            return wait_for_state(
                lambda: self.selected_solution_name() if row.is_selected() else None,
                timeout=3, description=f"选中卡片且底部方案名称 CurrentValue 非空：{row.rectangle()}",
            )

        return self._read_card_rows(read_name)

    def _capture_selected_card(self, row) -> Image.Image:
        """等待完整行选中且连续三帧一致，不要求工程卡回填底部方案名称。"""
        hwnd = self.page.main_window.handle
        rect = row.rectangle()
        previous = None
        stable_frames = 0

        def stable_frame():
            nonlocal previous, stable_frames
            if row.rectangle() != rect:
                raise RuntimeError(f"截图时卡片位置发生变化：{rect} -> {row.rectangle()}")
            if not row.is_selected():
                previous, stable_frames = None, 0
                return None
            image = capture_window_region(hwnd, rect)
            if previous is not None and ImageChops.difference(previous, image).getbbox() is None:
                stable_frames += 1
            else:
                stable_frames = 0
            previous = image
            return image if stable_frames >= 2 else None

        return wait_for_state(stable_frame, timeout=5, description=f"卡片选中且画面稳定：{rect}")

    def capture_card_images(self, expected_count: int) -> list[Image.Image]:
        """按列表展示顺序采集完整卡片，不读取底部方案名称。"""
        wait_for_state(
            lambda: bool(self.card_items()) == bool(expected_count),
            timeout=5, description=f"分类列表刷新，预期 {expected_count} 张卡片",
        )
        return self._read_card_rows(self._capture_selected_card)

    def _read_card_rows(self, read_row) -> list:
        """逐屏选中完整行；末屏可能与上一屏重叠，按运行时 ID 去重。"""
        hwnd = self.page.main_window.handle
        bounds = self.card_list().rectangle()
        point = bounds.mid_point()
        seen = set()
        results = []

        def visible_ids():
            return [tuple(item.element_info.runtime_id) for item in self.card_items()]

        def at_first_screen():
            # “已是最新”弹窗关闭后 Qt 会把上次选中的末行滚回视口，不能假定已在首屏。
            before = visible_ids()
            if not before:
                return True
            scroll_window_at(hwnd, point, 1)
            return visible_ids() == before

        wait_for_state(at_first_screen, timeout=5, description="案例列表滚回首屏")
        try:
            while True:
                rows = self.card_items()
                ids = [tuple(row.element_info.runtime_id) for row in rows]
                previous_count = len(results)
                for row, identity in zip(rows, ids):
                    rect = row.rectangle()
                    if identity in seen or not (
                        bounds.left <= rect.left < rect.right <= bounds.right
                        and bounds.top <= rect.top < rect.bottom <= bounds.bottom
                    ):
                        continue
                    if not row.is_selected():
                        click_window_point(hwnd, rect.mid_point())
                    results.append(read_row(row))
                    seen.add(identity)
                if not rows or rows[-1].rectangle().bottom <= bounds.bottom:
                    break
                if len(results) == previous_count:
                    raise RuntimeError(f"案例列表未到末屏且没有新完整行，已读取 {len(results)} 张，视口={bounds}")
                scroll_window_at(hwnd, point, -1)
                wait_for_state(
                    lambda: visible_ids() != ids,
                    timeout=3, description=f"案例列表向下滚动，已读取 {len(results)} 张",
                )
            return results
        finally:
            wait_for_state(at_first_screen, timeout=5, description="遍历后恢复案例列表首屏")

    @staticmethod
    def locate_card_cover(
        card: Image.Image, source: Image.Image,
    ) -> tuple[Image.Image, Image.Image]:
        """从完整 ListItem 的实际像素提取封面，服务器图片只作为比对基线。"""
        import cv2
        import numpy as np

        card = card.convert("RGB")
        background = max(card.getcolors(card.width * card.height))[1]
        # 2.2.3 选中行底色统一，外框与行边缘相连；内部最大的独立非底色区域为封面。
        foreground = np.any(np.asarray(card) != background, axis=2).astype(np.uint8)
        _, _, stats, _ = cv2.connectedComponentsWithStats(foreground)
        regions = [
            (area, x, y, w, h)
            for x, y, w, h, area in stats[1:].tolist()
            if 0 < x and 0 < y and x + w < card.width and y + h < card.height
        ]
        if not regions:
            raise ValueError(f"卡片内没有独立的封面区域：{card.size}")
        area, x, y, width, height = max(regions)
        if sum(size == area for size, *_ in regions) != 1:
            raise ValueError(f"卡片内存在多个同样大的候选封面，无法唯一定位：{card.size}")
        actual = card.crop((x, y, x + width, y + height))

        # 仅在确定实际边界后，按同一底色合成并缩放服务端 PNG。
        rendered = Image.new("RGB", source.size, background)
        rgba = source.convert("RGBA")
        rendered.paste(rgba, mask=rgba.getchannel("A"))
        expected = cv2.resize(np.asarray(rendered), (width, height), interpolation=cv2.INTER_AREA)
        return actual, Image.fromarray(expected)

    def card_item(self, index: int = 0):
        """按索引获取指定的案例卡片 ListItem。"""
        items = self.card_items()
        try:
            return items[index]
        except IndexError as error:
            raise IndexError(
                f"案例卡片索引超出范围：{index}，当前卡片数量：{len(items)}"
            ) from error

    def select_card(self, index: int = 0) -> str:
        """点击选中指定索引的案例卡片，并返回底部详情区回显的方案名称。"""
        previous = ""
        try:
            previous = self.selected_solution_name()
        except Exception:
            pass
        card = self.card_item(index)
        self.page.main_window.set_focus()
        card.click_input()
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            current = self.selected_solution_name()
            if current and (index == 0 or current != previous):
                return current
            time.sleep(0.2)
        return self.selected_solution_name()

    def select_card_by_name(self, name: str) -> str:
        """按方案名称选中案例卡片，并确认底部详情区回显一致。"""
        # bring_window_to_front(self.page.main_window.handle)
        self.page.main_window.set_focus()
        count = len(self.card_items())
        seen_names: list[str] = []
        for index in range(count):
            current = self.select_card(index)
            if current and current not in seen_names:
                seen_names.append(current)
            if current == name:
                return current

        raise LookupError(
            f"案例库中未找到方案“{name}”，"
            f"卡片数量：{count}，底部方案名：{seen_names}"
        )

    def open_docs(self) -> None:
        """点击右下角“教程”按钮，不负责等待外部浏览器。"""
        button = self.docs_button()
        button.wait(
            "exists visible enabled ready",
            timeout=self.page.timeout,
        )
        self.page.main_window.set_focus()
        button.click_input()

    def solution_name_edit(self):
        """定位底部详情区的“方案名称”输入框。"""
        edit = self.page._locator("library_solution_name")
        edit.wait("exists visible", timeout=self.page.timeout)
        return edit

    def selected_solution_name(self) -> str:
        """读取当前选中案例卡片对应的方案名称。"""
        edit = self.solution_name_edit().wrapper_object()
        return edit.iface_value.CurrentValue.strip()

    def set_solution_name(self, name: str) -> None:
        """在“方案名称”编辑框中输入文本。"""
        edit = self.solution_name_edit()
        edit.wait(
            "exists visible enabled ready",
            timeout=self.page.timeout,
        )
        self.page.main_window.set_focus()
        edit.set_edit_text(name)

    def path_edit(self):
        """定位底部详情区的“路径”输入框。"""
        edit = self.page._locator("library_path")
        edit.wait("exists visible", timeout=self.page.timeout)
        return edit

    def selected_path(self) -> str:
        """读取底部详情区“保存至”文本框中的路径。"""
        edit = self.path_edit().wrapper_object()
        return edit.iface_value.CurrentValue.strip()

    def select_dir_button(self):
        """定位路径输入框右侧的选择目录按钮。"""
        return self.page._locator("library_select_dir")

    def open_save_dir_dialog(self) -> FolderDialog:
        """点击“保存至”右侧文件夹图标并返回文件夹选择框。"""
        button = self.select_dir_button()
        button.wait(
            "exists visible enabled ready",
            timeout=self.page.timeout,
        )
        self.page.main_window.set_focus()
        button.click_input()
        return FolderDialog.wait_for_open(
            self.page.main_window.handle,
            ui_label("welcome.save_to_dialog"),
            timeout=self.page.timeout,
        )

    def docs_button(self):
        """定位右下角“教程”按钮。"""
        return self.page._locator("library_docs")

    def create_button(self):
        """定位右下角“创建”按钮。"""
        return self.page._locator("library_create")

    def close(self):
        """点击 closeWidgetBtn 关闭当前窗口。"""
        button = self.page._locator("library_close")
        button.wait(
            "exists visible enabled ready",
        )
        button.invoke()

class WelcomePage:
    """封装欢迎首页上的入口、最近使用列表和帮助链接。"""

    def __init__(self, main_window, timeout: float = 60) -> None:
        self.main_window = main_window
        self.timeout = timeout
        self._handle = main_window.handle
        self._locators = LocatorConfig()
        self.recent = RecentUsePanel(self)
        self.solution_library = SolutionLibraryPanel(self)
    @classmethod
    def attach(cls, app, timeout: float = 30) -> "WelcomePage":
        """用 Win32 定位欢迎窗口，再通过句柄连接 UIA。"""
        if app is None:
            raise RuntimeError("Mech-Vision 尚未启动")

        native_window = None
        deadline = time.monotonic() + timeout
        while native_window is None and time.monotonic() < deadline:
            for title in WELCOME_TITLES:
                candidate = app.window(title=title)
                # 逐个标题短超时探测，避免某个标题不存在时等满整个 timeout
                if candidate.exists(timeout=0.5):
                    native_window = candidate
                    break
            if native_window is None:
                time.sleep(0.2)
        if native_window is None:
            raise TimeoutError(
                f"未出现欢迎窗口（标题应为 {WELCOME_TITLES} 之一）"
            )
        native_window.wait(
            "exists visible",
            timeout=timeout,
            retry_interval=0.1,
        )
        uia_app = Application(backend="uia").connect(handle=native_window.handle)
        return cls(uia_app.window(handle=native_window.handle), timeout=timeout)

    def exists(self, timeout: float = 5) -> bool:
        """欢迎首页是否存在。"""
        return self.create_empty_solution_button().exists(timeout=timeout)

    def _locator(self, locator_id: str):
        """使用 YAML 中 welcome 页面定义定位稳定的首页控件。"""
        return self._locators.resolve(
            self.main_window,
            "welcome",
            locator_id,
        )

    def _click(self, control) -> None:
        """等待控件存在后点击。"""
        control.wait(
            "exists visible enabled ready",
            timeout=self.timeout,
        )
        self.main_window.set_focus()
        control.click_input()

    def user_manual_button(self):
        """定位“用户手册”入口。"""
        return self._locator("user_manual")

    def open_user_manual(self) -> None:
        """点击“用户手册”。"""
        self._click(self.user_manual_button())

    def community_button(self):
        """定位“在线社区”入口。"""
        return self._locator("community")

    def open_community(self) -> None:
        """点击“在线社区”。"""
        self._click(self.community_button())

    def versionTip_text(self) -> str:
        """读取版本号，只保留三段数字（如 2.2.2）。"""
        text = self.version_text().strip()
        if not text:
            return ""
        return text.split("-", 1)[0].strip()


    def close_button(self):
        """定位首页右上角关闭按钮。"""
        return self._locator("close")

    def close(self) -> None:
        """关闭欢迎首页。"""
        button = self.close_button()
        button.wait(
            "exists visible enabled ready",
            timeout=self.timeout,
        )
        button.invoke()

    def version_text(self) -> str:
        """读取 Mech-Vision 版本号。"""
        control = self._locator("version")
        control.wait("exists", timeout=self.timeout)
        return control.window_text()

    def version_date(self) -> str:
        """读取版本发布日期。"""
        control = self._locator("version_date")
        control.wait("exists", timeout=self.timeout)
        return control.window_text()

    def open_solution_button(self):
        """定位“打开方案”按钮。"""
        return self._locator("open_solution")

    def open_solution(self) -> None:
        """点击“打开方案”，不处理后续文件选择框。"""
        self._click(self.open_solution_button())

    def open_solution_dialog(self) -> FolderDialog:
        """打开并返回“打开方案”文件夹选择框。"""
        button = self.open_solution_button()
        button.wait(
            "exists visible enabled ready",
            timeout=self.timeout,
        )
        button.invoke()
        return FolderDialog.wait_for_open(
            self.main_window.handle,
            ui_label("welcome.open_solution_dialog"),
            timeout=self.timeout,
        )

    def open_project_button(self):
        """定位“打开工程”按钮。"""
        return self._locator("open_project")

    def open_project(self) -> None:
        """点击“打开工程”，不处理后续文件选择框。"""
        self._click(self.open_project_button())

    def open_project_dialog(self) -> FolderDialog:
        """打开并返回“打开工程”文件夹选择框。"""
        button = self.open_project_button()
        button.wait(
            "exists visible enabled ready",
            timeout=self.timeout,
        )
        button.invoke()
        return FolderDialog.wait_for_open(
            self.main_window.handle,
            ui_label("welcome.open_project_dialog"),
            timeout=self.timeout,
        )

    def wait_for_project_main_window(self, process_id: int, timeout: float = 60) -> int:
        """独立工程加载时可能先出现版本警告，只确认明确表示加载成功的弹窗。"""
        # 先按进程和原生标题查找，再按句柄连接 UIA，避免 UIA 枚举整个桌面。
        app = Application(backend="win32").connect(process=process_id)
        (criteria,) = self._locators.criteria(
            "welcome", "project_version_warning",
            title=ui_label("welcome.project_version_warning"),
        )
        native = app.window(title=criteria["title"])
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if native.exists(timeout=0.2) and native.is_visible():
                handle = native.handle
                warning = Application(backend="uia").connect(handle=handle).window(handle=handle)
                if warning.element_info.class_name != criteria["class_name"]:
                    raise RuntimeError(f"版本弹窗类型不符：{warning.element_info.class_name}")
                loaded = ui_label("welcome.project_loaded_warning")
                messages = [
                    item.window_text() for item in warning.descendants(control_type="Text")
                    if item.is_visible()
                ]
                if not any(text.partition("\n")[0].strip() == loaded for text in messages):
                    raise RuntimeError(f"未识别的工程版本提示：{messages!r}")
                group = self._locators.resolve(warning, "welcome", "project_warning_buttons")
                button = self._locators.resolve(group, "welcome", "project_warning_confirm")
                button.wait("exists visible enabled", timeout=5)
                button.invoke()
                wait_window_hidden(handle, timeout=5)
                return wait_for_main_window(
                    process_id=process_id, timeout=max(0, deadline - time.monotonic())
                )
            try:
                return wait_for_main_window(process_id=process_id, timeout=0.5)
            except TimeoutError:
                continue
        raise TimeoutError(f"打开独立工程后未进入主窗口：进程={process_id}")

    def create_from_library_button(self):
        """定位“从案例库新建”按钮。"""
        return self._locator("create_from_library")

    def create_from_library(self) -> SolutionLibraryPanel:
        """点击“从案例库新建”并返回案例库页面对象。"""
        button = self.create_from_library_button()
        button.wait(
            "exists visible enabled ready",
            timeout=self.timeout,
        )
        self.main_window.set_focus()
        button.invoke()
        self.solution_library.root()
        return self.solution_library

    def create_empty_solution_button(self):
        """定位“新建空白方案”按钮。"""
        return self._locator("create_empty_solution")

    def create_empty_solution(self) -> None:
        """点击“新建空白方案”。"""
        button = self.create_empty_solution_button()
        button.wait(
            "exists visible enabled ready",
            timeout=self.timeout,
        )
        button.invoke()

    def _side_button(self, locator_id: str):
        """按 YAML 中的逻辑定位 ID 返回左侧帮助按钮。"""
        return self._locator(locator_id)

    def whats_new_button(self):
        """定位“有什么新功能？”入口。"""
        return self._side_button("whats_new")

    def open_whats_new(self) -> None:
        """点击“有什么新功能？”。"""
        self._click(self.whats_new_button())

    def introduction_button(self):
        """定位“Mech-Vision简介”入口。"""
        return self._side_button("introduction")

    def open_introduction(self) -> None:
        """点击“Mech-Vision简介”。"""
        self._click(self.introduction_button())

    def getting_started_button(self):
        """定位“快速入门”入口。"""
        return self._side_button("getting_started")

    def open_getting_started(self) -> None:
        """点击“快速入门”。"""
        self._click(self.getting_started_button())

    def step_guide_button(self):
        """定位“步骤参考指南”入口。"""
        return self._side_button("step_guide")

    def open_step_guide(self) -> None:
        """点击“步骤参考指南”。"""
        self._click(self.step_guide_button())

    def video_tutorials_button(self):
        """定位“视频教程”入口。"""
        return self._side_button("video_tutorials")

    def open_video_tutorials(self) -> None:
        """点击“视频教程”。"""
        self._click(self.video_tutorials_button())

    def qa_feedback_button(self):
        """定位“问答反馈”入口。"""
        return self._side_button("qa_feedback")

    def open_qa_feedback(self) -> None:
        """点击“问答反馈”。"""
        self._click(self.qa_feedback_button())

