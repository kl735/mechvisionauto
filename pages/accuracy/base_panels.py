# coding: utf-8
"""误差分析公共、工具介绍和相机面板实现。"""

from __future__ import annotations

import re
import time
from typing import TYPE_CHECKING

from core.ui_text import ui_label, ui_text

if TYPE_CHECKING:
    from .accuracy_error_analysis_page import AccuracyErrorAnalysisPage


def _visible_images(container) -> list:
    """返回容器内可见图片，按从左到右排列。"""
    images = []
    for control in container.descendants(control_type="Image"):
        try:
            if control.is_visible():
                images.append(control)
        except Exception:
            continue
    images.sort(key=lambda control: control.rectangle().left)
    return images


class _AnalysisSubPanel:
    """误差分析右侧 QStackedWidget 子页面公共基类。"""

    ROOT_CLASS = ""

    def __init__(self, page: AccuracyErrorAnalysisPage) -> None:
        self.page = page

    def root(self):
        """等待并返回当前子页面根容器。"""
        return self.page.wait_for_visible_class(self.ROOT_CLASS)

    def is_open(self) -> bool:
        """判断右侧当前可见子页面是否为本页面。"""
        return self.page.current_page_class() == self.ROOT_CLASS

    def scroll_area(self):
        """返回当前子页面下的 QScrollArea，若无则返回根容器。"""
        page_root = self.root()
        scroll_class = self._panel_criteria("scroll_area")["class_name"]
        for control in page_root.descendants(control_type="Group"):
            if (
                control.element_info.class_name == scroll_class
                and control.is_visible()
            ):
                return control
        return page_root

    def vertical_scroll_bars(self) -> list:
        """返回当前页可见的竖直滚动条。"""
        bars: list = []
        for control in self.root().descendants(control_type="ScrollBar"):
            try:
                if not control.is_visible():
                    continue
                rect = control.rectangle()
            except Exception:
                continue
            if rect.height() > rect.width():
                bars.append(control)
        return bars

    def _scroll_area_for_control(self, control):
        """只查找祖先滚动区；DH 示意图与可滚动的说明文字是并列控件。"""
        scroll_classes = {
            self._panel_criteria(key)["class_name"]
            for key in ("scroll_area", "step_scroll_area")
        }
        current = control.parent()
        while current is not None:
            class_name = current.element_info.class_name
            if class_name in scroll_classes:
                return current
            if class_name == self.ROOT_CLASS:
                break
            current = current.parent()
        return None

    @staticmethod
    def _vertical_scroll_bar(container):
        """返回容器内占据最大高度的可见竖直滚动条。"""
        bars = []
        for control in container.descendants(control_type="ScrollBar"):
            try:
                rect = control.rectangle()
                if control.is_visible() and rect.height() > rect.width():
                    bars.append(control)
            except Exception:
                continue
        return max(bars, key=lambda control: control.rectangle().height(), default=None)

    @staticmethod
    def _is_fully_in_viewport(control, area, scrollbar) -> bool:
        """判断控件是否完全位于 QScrollArea 的实际内容视口内。"""
        control_rect = control.rectangle()
        area_rect = area.rectangle()
        if scrollbar is None:
            return (
                control_rect.left >= area_rect.left
                and control_rect.top >= area_rect.top
                and control_rect.right <= area_rect.right
                and control_rect.bottom <= area_rect.bottom
            )
        bar_rect = scrollbar.rectangle()
        return (
            control_rect.left >= area_rect.left
            and control_rect.top >= bar_rect.top
            and control_rect.right <= bar_rect.left
            and control_rect.bottom <= bar_rect.bottom
        )

    @staticmethod
    def _scroll_values(scrollbar) -> tuple[float, list[float]]:
        """返回原始滚动值与覆盖完整范围的细粒度滚动值。"""
        pattern = scrollbar.iface_range_value
        minimum = pattern.CurrentMinimum
        maximum = pattern.CurrentMaximum
        step = max(pattern.CurrentSmallChange, 1)
        values = list(range(int(minimum), int(maximum) + 1, int(step)))
        if values[-1] != maximum:
            values.append(maximum)
        return pattern.CurrentValue, values

    def capture_complete_control_image(self, control):
        """滚动至控件完全可见后截图，并恢复原滚动位置。

        Qt 的 ``is_visible`` 在控件被 QScrollArea 裁剪时仍可能为真，因此必须
        以最近滚动容器的内容视口判断控件矩形是否完整落入可见范围。
        """
        area = self._scroll_area_for_control(control)
        scrollbar = self._vertical_scroll_bar(area) if area is not None else None
        if scrollbar is None:
            viewport = area if area is not None else self.root()
            before = control.rectangle()
            time.sleep(0.1)
            if before != control.rectangle():
                return None
            if not control.is_visible() or not self._is_fully_in_viewport(
                control, viewport, None
            ):
                raise RuntimeError(
                    f"控件未完整显示：control_rect={before!r}, "
                    f"viewport={viewport.rectangle()!r}"
                )
            return control.capture_as_image()

        original_value, values = self._scroll_values(scrollbar)
        last_rect = None
        try:
            for value in values:
                scrollbar.iface_range_value.SetValue(value)
                deadline = time.monotonic() + self.page.timeout
                while time.monotonic() < deadline:
                    try:
                        current_value = scrollbar.iface_range_value.CurrentValue
                        before = control.rectangle()
                    except Exception:
                        break
                    if abs(current_value - value) > 0.01:
                        time.sleep(0.05)
                        continue
                    time.sleep(0.1)
                    try:
                        if before != control.rectangle():
                            continue
                        if self._is_fully_in_viewport(control, area, scrollbar):
                            image = control.capture_as_image()
                            if image is not None:
                                return image
                        last_rect = control.rectangle()
                        break
                    except Exception:
                        break
            raise RuntimeError(
                "控件无法完整进入滚动内容视口："
                f"control_rect={last_rect!r}"
            )
        finally:
            scrollbar.iface_range_value.SetValue(original_value)

    def can_scroll_vertically(self) -> bool:
        """当前页内容是否可竖直滚动。"""
        area = self.scroll_area()
        try:
            return bool(area.iface_scroll.CurrentVerticallyScrollable)
        except Exception:
            return bool(self.vertical_scroll_bars())

    def scroll_down(self) -> None:
        """尝试向下滚动当前页。"""
        self.page.focus()
        area = self.scroll_area()
        try:
            area.scroll("down", "large")
            return
        except Exception:
            pass
        try:
            area.wheel_mouse_input(wheel_dist=-3)
        except Exception:
            bars = self.vertical_scroll_bars()
            if not bars:
                raise RuntimeError("当前页没有可滚动区域")
            bars[0].wheel_mouse_input(wheel_dist=-3)

    def scroll_to_bottom(self) -> bool:
        """将当前页的竖直滚动条移至末端，并等待实际滚动完成。

        返回 ``False`` 表示页面没有可见竖直滚动条；返回 ``True`` 表示已确认
        滚动值到达最大值。调用方应在滚动后重新定位并断言末屏控件。
        """
        scrollbar = self._vertical_scroll_bar(self.scroll_area())
        if scrollbar is None:
            scrollbar = self._vertical_scroll_bar(self.root())
        if scrollbar is None:
            return False

        pattern = scrollbar.iface_range_value
        maximum = pattern.CurrentMaximum
        self.page.focus()
        pattern.SetValue(maximum)
        deadline = time.monotonic() + self.page.timeout
        while time.monotonic() < deadline:
            try:
                if abs(pattern.CurrentValue - maximum) <= 0.01:
                    time.sleep(0.1)
                    return True
            except Exception:
                break
            time.sleep(0.05)
        raise TimeoutError(f"滚动条未到达末端：maximum={maximum!r}")

    def _find_visible(
        self,
        control_type: str,
        title: str | None = None,
        titles: set[str] | None = None,
        title_re: str | None = None,
        class_name: str | None = None,
        found_index: int = 0,
        container=None,
    ):
        """在指定容器内按条件查找可见控件。"""
        scope = self.root() if container is None else container
        pattern = re.compile(title_re) if title_re is not None else None
        allowed = None
        if titles is not None:
            allowed = {item for item in titles if item}
        elif title is not None:
            allowed = {title}
        deadline = time.monotonic() + self.page.timeout
        while time.monotonic() < deadline:
            matches = []
            for control in scope.descendants(control_type=control_type):
                if not control.is_visible():
                    continue
                text = control.window_text().strip()
                if allowed is not None and text not in allowed:
                    continue
                if pattern is not None and not pattern.fullmatch(text):
                    continue
                if (
                    class_name is not None
                    and control.element_info.class_name != class_name
                ):
                    continue
                matches.append(control)
            if len(matches) > found_index:
                return matches[found_index]
            time.sleep(0.1)

        raise TimeoutError(
            f"{self.ROOT_CLASS} 中未找到控件："
            f"type={control_type!r}, title={title!r}, titles={titles!r}, "
            f"title_re={title_re!r}, class_name={class_name!r}, "
            f"found_index={found_index}"
        )

    def _visible_label(self, locator_id: str, key: str, **kwargs):
        """用文案键定位 YAML 中带 ``{title}`` 的控件。"""
        return self._configured_visible(
            locator_id,
            title=ui_label(key),
            **kwargs,
        )

    def _panel_criteria(self, locator_id: str, **values) -> dict[str, object]:
        return self.page._locators.criteria(
            "accuracy_panels",
            locator_id,
            **values,
        )[0]

    def _configured_visible(
        self,
        locator_id: str,
        *,
        found_index: int = 0,
        container=None,
        **values,
    ):
        """用 YAML 中的稳定条件，按原有可见性扫描定位。"""
        criteria = self._panel_criteria(locator_id, **values)
        return self._find_visible(
            str(criteria["control_type"]),
            title=criteria.get("title"),
            title_re=criteria.get("title_re"),
            class_name=criteria.get("class_name"),
            found_index=int(criteria.get("found_index", found_index)),
            container=container,
        )

    def text_label(self, title: str):
        """按文本内容定位子页面内可见的 Text 控件。"""
        return self._configured_visible("text_by_title", title=title)

    def card_buttons(self) -> list:
        """返回当前子页面内所有可见的检查项卡片按钮。"""
        return [
            control
            for control in self.root().descendants(control_type="Group")
            if control.element_info.class_name == self._panel_criteria("card_button")["class_name"]
            and control.is_visible()
        ]

    def card_titles(self) -> list[str]:
        """返回当前子页面中每个检查项卡片的主标题列表。"""
        titles: list[str] = []
        for card in self.card_buttons():
            texts = self._visible_texts(card)
            if texts:
                titles.append(texts[0])
        return titles

    def card_texts(self, title: str) -> list[str]:
        """返回指定卡片内全部可见 Text 文案，顺序与界面一致。"""
        return self._visible_texts(self.card_button(title))

    def _visible_texts(self, container) -> list[str]:
        """收集容器内可见、非空的 Text 文案。"""
        return [
            label.window_text().strip()
            for label in container.descendants(control_type="Text")
            if label.is_visible() and label.window_text().strip()
        ]

    def card_button(self, title: str):
        """按主标题定位对应的检查项卡片按钮。"""
        labels = [
            control
            for control in self.root().descendants(control_type="Text")
            if control.is_visible()
            and control.window_text().strip() == title
        ]
        for label in labels:
            current = label
            while current is not None:
                try:
                    current = current.parent()
                except Exception:
                    break
                if (
                    current is not None
                    and current.element_info.class_name
                    == self._panel_criteria("card_button")["class_name"]
                ):
                    return current
        raise RuntimeError(
            f"未找到标题为 {title!r} 的"
            f" {self._panel_criteria('card_button')['class_name']} 卡片"
        )


class ToolIntroductionPanel(_AnalysisSubPanel):
    """封装“工具介绍”右侧子页面。"""

    ROOT_CLASS = "mmind::ToolIntroductionPage"
    # FoldableLabel：折叠约 45px，展开约 82px，取中间作临界。
    BANNER_EXPAND_THRESHOLD = 60

    def intro_banner(self):
        """定位顶部可折叠提示容器 mmind::FoldableLabel。"""
        return self._configured_visible("intro_banner")

    def intro_banner_label(self):
        """定位顶部蓝色说明横幅文本。"""
        banner = self.intro_banner()
        for control in banner.descendants(control_type="Text"):
            if control.is_visible() and control.window_text().strip():
                return control
        return self._configured_visible("intro_banner_label")

    def intro_banner_text(self) -> str:
        """读取顶部蓝色说明横幅文本。"""
        return self.intro_banner_label().window_text().strip()

    def intro_banner_height(self) -> int:
        """返回 FoldableLabel 高度：折叠约单行，展开后明显增高。"""
        return self.intro_banner().rectangle().height()

    def is_intro_banner_expanded(self) -> bool:
        """高度达到临界值则视为已展开。"""
        return self.intro_banner_height() >= self.BANNER_EXPAND_THRESHOLD

    def intro_banner_toggle_button(self):
        """箭头没有名称，展开后移到横幅底部，按容器和控件类型重新定位。"""
        return self._configured_visible(
            "intro_banner_toggle", container=self.intro_banner()
        )

    def _click_intro_banner_toggle(self) -> None:
        """触发横幅箭头，由调用方验证高度变化。"""
        self.intro_banner_toggle_button().invoke()

    def expand_intro_banner(self) -> None:
        """展开顶部提示，直到高度达到展开临界值。"""
        self._click_intro_banner_toggle()
        deadline = time.monotonic() + self.page.timeout
        while time.monotonic() < deadline:
            if self.is_intro_banner_expanded():
                return
            time.sleep(0.1)
        raise TimeoutError(
            f"点击展开后高度未达到 {self.BANNER_EXPAND_THRESHOLD}："
            f"{self.intro_banner_height()}"
        )

    def collapse_intro_banner(self) -> None:
        """收起顶部提示，直到高度回到折叠临界以下。"""
        self._click_intro_banner_toggle()
        deadline = time.monotonic() + self.page.timeout
        while time.monotonic() < deadline:
            if not self.is_intro_banner_expanded():
                return
            time.sleep(0.1)
        raise TimeoutError(
            f"点击收起后高度仍不低于 {self.BANNER_EXPAND_THRESHOLD}："
            f"{self.intro_banner_height()}"
        )

    def prompt_label(self):
        """定位现场情况选择提示文本。"""
        return self._visible_label(
            "scene_prompt",
            "accuracy.scene_prompt",
            container=self.scroll_area(),
        )

    def _yes_no_choices(self) -> tuple[str, str]:
        return (
            ui_label("accuracy.choice.yes"),
            ui_label("accuracy.choice.no"),
        )

    def _workpiece_choices(self) -> tuple[str, str, str]:
        return (
            ui_label("accuracy.choice.workpiece_near"),
            ui_label("accuracy.choice.workpiece_shift"),
            ui_label("accuracy.choice.workpiece_rotate"),
        )

    def eih_same_position_option(self, choice: str):
        """定位第 1 题的“是”或“否”选项。"""
        valid = self._yes_no_choices()
        if choice not in valid:
            raise ValueError(f"不支持的选项：{choice!r}，可选 {valid!r}")
        return self._configured_visible(
            "checkbox",
            title=choice,
            found_index=0,
            container=self.scroll_area(),
        )

    def workpiece_position_option(self, choice: str):
        """定位第 2 题的工件位置关系选项。"""
        valid = self._workpiece_choices()
        if choice not in valid:
            raise ValueError(f"不支持的选项：{choice!r}，可选 {valid!r}")
        return self._configured_visible(
            "checkbox",
            title=choice,
            container=self.scroll_area(),
        )

    def point_cloud_quality_option(self, choice: str):
        """定位第 3 题的“是”或“否”选项。"""
        valid = self._yes_no_choices()
        if choice not in valid:
            raise ValueError(f"不支持的选项：{choice!r}，可选 {valid!r}")
        return self._configured_visible(
            "checkbox",
            title=choice,
            found_index=1,
            container=self.scroll_area(),
        )

    def point_cloud_quality_label(self):
        """定位第 3 题“点云质量是否正常?”标题。"""
        label = ui_label("accuracy.point_cloud_quality")
        pattern = re.escape(label.rstrip("?？")) + r"[?？]?"
        return self._configured_visible(
            "point_cloud_quality",
            title_re=pattern,
            container=self.scroll_area(),
        )

    def evaluate_button(self):
        """定位“评估影响因素”或“重新评估影响因素”按钮。"""
        titles = ui_text("accuracy.evaluate_factors")
        if isinstance(titles, str):
            titles = [titles]
        allowed = {item for item in titles if item}
        criteria = self._panel_criteria("evaluate_factors", title=titles[0])
        control_type = str(criteria["control_type"])
        deadline = time.monotonic() + self.page.timeout
        while time.monotonic() < deadline:
            for container in (self.scroll_area(), self.root()):
                for control in container.descendants(control_type=control_type):
                    try:
                        if control.window_text().strip() not in allowed:
                            continue
                    except Exception:
                        continue
                    if control.is_visible():
                        return control
                    try:
                        control.iface_scroll_item.ScrollIntoView()
                    except Exception:
                        try:
                            self.scroll_down()
                        except Exception:
                            pass
                    if control.is_visible():
                        return control
            time.sleep(0.1)
        raise TimeoutError(
            f"{self.ROOT_CLASS} 中未找到控件："
            f"type={control_type!r}, title=None, titles={allowed!r}, "
            f"title_re=None, class_name=None, found_index=0"
        )

    def suggested_check_label(self):
        """定位底部“建议检查”标题文本。"""
        return self._visible_label(
            "suggested_check",
            "accuracy.suggested_check",
            container=self.scroll_area(),
        )

    @staticmethod
    def option_toggle_state(option) -> int:
        """读取选项按钮的 Toggle 状态：0=Off，1=On。"""
        wrapper = (
            option.wrapper_object()
            if hasattr(option, "wrapper_object")
            else option
        )
        try:
            return int(wrapper.get_toggle_state())
        except Exception:
            return int(wrapper.iface_toggle.CurrentToggleState)

    def select_option(self, option) -> None:
        """勾选指定选项；已选中时不重复点击。"""
        self.page.focus()
        if self.option_toggle_state(option) == 1:
            return
        option.invoke()
        deadline = time.monotonic() + self.page.timeout
        while time.monotonic() < deadline:
            if self.option_toggle_state(option) == 1:
                return
            time.sleep(0.1)
        raise TimeoutError(
            f"选项未勾选成功：{option.window_text().strip()!r}"
        )

    def deselect_option(self, option) -> None:
        """取消勾选指定选项；未选中时不重复点击。"""
        self.page.focus()
        if self.option_toggle_state(option) == 0:
            return
        try:
            option.invoke()
        except Exception:
            option.click_input()
        deadline = time.monotonic() + self.page.timeout
        while time.monotonic() < deadline:
            if self.option_toggle_state(option) == 0:
                return
            time.sleep(0.1)
        raise TimeoutError(
            f"选项未取消勾选：{option.window_text().strip()!r}"
        )

    def select_eih_same_position(self, choice: str) -> None:
        """选择第 1 题：相机是否在同一拍照位置。"""
        self.select_option(self.eih_same_position_option(choice))

    def select_workpiece_position(self, choice: str) -> None:
        """选择第 2 题：工件位置关系。"""
        self.select_option(self.workpiece_position_option(choice))

    def select_point_cloud_quality(self, choice: str) -> None:
        """选择第 3 题：点云质量是否满足要求。"""
        self.select_option(self.point_cloud_quality_option(choice))

    def deselect_eih_same_position(self, choice: str) -> None:
        """取消第 1 题选项。"""
        self.deselect_option(self.eih_same_position_option(choice))

    def deselect_workpiece_position(self, choice: str) -> None:
        """取消第 2 题选项。"""
        self.deselect_option(self.workpiece_position_option(choice))

    def deselect_point_cloud_quality(self, choice: str) -> None:
        """取消第 3 题选项。"""
        self.deselect_option(self.point_cloud_quality_option(choice))

    def clear_all_options(self) -> None:
        """取消问卷中全部已选项。"""
        for choice in self._yes_no_choices():
            self.deselect_eih_same_position(choice)
            self.deselect_point_cloud_quality(choice)
        for choice in self._workpiece_choices():
            self.deselect_workpiece_position(choice)

    def is_evaluate_enabled(self) -> bool:
        """评估影响因素按钮当前是否可用。"""
        return bool(self.evaluate_button().is_enabled())

    def evaluate_button_text(self) -> str:
        """读取评估按钮当前文案。"""
        return self.evaluate_button().window_text().strip()

    def click_evaluate(self) -> None:
        """点击“评估影响因素”或“重新评估影响因素”，并等到建议检查出现。"""
        self.page.focus()
        button = self.evaluate_button()
        try:
            button.click_input()
        except Exception:
            button.invoke()
        deadline = time.monotonic() + self.page.timeout
        while time.monotonic() < deadline:
            if self.suggested_check_items():
                return
            time.sleep(0.1)
        raise TimeoutError("评估后未出现建议检查结果")

    def _static_intro_texts(self) -> set[str]:
        labels = {
            ui_label("accuracy.suggested_check"),
            ui_label("accuracy.scene_prompt"),
            *self._yes_no_choices(),
            *self._workpiece_choices(),
        }
        factors = ui_text("accuracy.evaluate_factors")
        if isinstance(factors, str):
            labels.add(factors)
        else:
            labels.update(str(item) for item in factors)
        return labels

    def suggested_check_items(self) -> list[str]:
        """读取“建议检查”标题同一行及下方的 QLabel 结果文案。"""
        label = self.suggested_check_label()
        label_rect = label.rectangle()
        items: list[str] = []
        quality = ui_label("accuracy.point_cloud_quality")
        quality_pattern = re.compile(
            re.escape(quality.rstrip("?？")) + r"[?？]?"
        )
        excluded = self._static_intro_texts()
        for control in self.root().descendants(control_type="Text"):
            try:
                if control.element_info.class_name != "QLabel":
                    continue
                text = control.window_text().strip()
                rect = control.rectangle()
            except Exception:
                continue
            if not text or text in excluded:
                continue
            if quality_pattern.fullmatch(text):
                continue
            if rect.bottom <= label_rect.top:
                continue
            if text not in items:
                items.append(text)
        return items


class _WizardPanel(_AnalysisSubPanel):
    """相机、机器人和外参向导共用的导航栏。"""

    PREVIOUS_ONLY = False
    WAIT_FOR_ENABLED = False

    def _navigation_buttons(self, *, target: str | None = None) -> list:
        # 按钮组可能是步骤页的兄弟节点，先确认当前步骤，再从右侧内容页查找。
        self.page.wait_for_visible_class(self.ROOT_CLASS)
        group_query = self._panel_criteria("wizard_button_group")
        button_query = self._panel_criteria("wizard_button")
        deadline = time.monotonic() + self.page.timeout
        state = "未找到向导按钮组"
        while time.monotonic() < deadline:
            content = self.page.current_content_page()
            groups = [
                group for group in content.descendants(**group_query)
                if group.is_visible()
            ]
            state = f"可见按钮组数量={len(groups)}"
            if len(groups) == 1:
                buttons = [
                    button for button in groups[0].children(**button_query)
                    if button.is_visible()
                ]
                # 两个按钮同类且无 AutomationId，按实际左右关系区分，不依赖枚举顺序。
                buttons.sort(key=lambda button: button.rectangle().left)
                rects = [button.rectangle() for button in buttons]
                state += f"，按钮范围={rects}"
                pair = (
                    len(rects) == 2
                    and rects[0].right <= rects[1].left
                    and max(rects[0].top, rects[1].top) < min(rects[0].bottom, rects[1].bottom)
                )
                # 双按钮页短暂缺一项时，不能把唯一可见的“下一步”当作“上一步”点击。
                single = len(rects) == 1 and (
                    target is None or (target == "previous" and self.PREVIOUS_ONLY)
                )
                if pair or single:
                    if target is None or not self.WAIT_FOR_ENABLED:
                        return buttons
                    if buttons[0 if target == "previous" else 1].is_enabled():
                        return buttons
                    state += "，目标按钮未启用"
            time.sleep(0.1)
        raise TimeoutError(
            f"{self.ROOT_CLASS} 无法确定向导导航按钮 {target or '布局'}：{state}"
        )

    def previous_button(self):
        """定位向导的上一步按钮。"""
        return self._navigation_buttons(target="previous")[0]

    def next_button(self):
        """定位向导的下一步按钮。"""
        return self._navigation_buttons(target="next")[1]

    def has_next_button(self) -> bool:
        """按实际可见按钮判断，不将禁用的下一步误判为不存在。"""
        return len(self._navigation_buttons()) == 2


class CameraIntrinsicCheckPanel(_WizardPanel):
    """封装点击“检查相机内参”后显示的检查步骤页面。"""

    ROOT_CLASS = "mmind::IntriCheckPage"
    PREVIOUS_ONLY = True

    def is_open(self) -> bool:
        """判断内参引导页或其嵌套页面是否可见。"""
        try:
            self.page.wait_for_visible_class(self.ROOT_CLASS)
            return True
        except (RuntimeError, TimeoutError):
            return False

    def text_labels(self) -> list:
        """返回新页面内所有非空、可见的文本控件。"""
        return [
            control
            for control in self.root().descendants(control_type="Text")
            if control.is_visible() and control.window_text().strip()
        ]

    def text_contents(self) -> list[str]:
        """返回新页面内所有可见文本内容。"""
        return [
            control.window_text().strip()
            for control in self.text_labels()
        ]

    def title_label(self):
        """返回内参引导页顶部的“检查相机内参”标题 QLabel。"""
        title = ui_text("accuracy.camera_home_cards")[0]
        candidates = [
            control
            for control in self.root().descendants(control_type="Text")
            if (
                control.is_visible()
                and control.element_info.class_name == "QLabel"
                and control.window_text().strip() == title
            )
        ]
        if not candidates:
            raise RuntimeError(f"内参引导页未找到顶部标题：{title!r}")
        return min(candidates, key=lambda control: control.rectangle().top)

    def step_texts(self, title: str) -> list[str]:
        """返回指定步骤卡片内的标题和说明文字。"""
        card = self.card_button(title)
        return [
            control.window_text().strip()
            for control in card.descendants(control_type="Text")
            if control.is_visible() and control.window_text().strip()
        ]

    def step_description(self, title: str) -> str:
        """返回指定步骤卡片标题下方的说明文字。"""
        texts = self.step_texts(title)
        if len(texts) < 2:
            raise RuntimeError(f"{title!r} 卡片中未找到说明文字")
        return texts[1]

    def connect_camera_description(self) -> str:
        """返回“连接相机”步骤下方的说明文字。"""
        return self.step_description(ui_text("accuracy.intrinsic_steps")[0])

    def open_intrinsic_tool_description(self) -> str:
        """返回“打开‘内参工具’”步骤下方的说明文字。"""
        return self.step_description(ui_text("accuracy.intrinsic_steps")[1])

    def check_intrinsic_description(self) -> str:
        """返回“检查相机内参”步骤下方的说明文字。"""
        return self.step_description(ui_text("accuracy.intrinsic_steps")[2])

    def view_result_description(self) -> str:
        """返回“查看检查结果”步骤下方的说明文字。"""
        return self.step_description(ui_text("accuracy.intrinsic_steps")[3])

    def step_descriptions(self) -> dict[str, str]:
        """返回四个检查步骤及其说明文字。"""
        return {
            title: self.step_description(title)
            for title in self.card_titles()
        }

    def detailed_document_label(self):
        """定位“详细文档”文本控件。"""
        return self._visible_label(
            "detailed_document",
            "accuracy.detailed_document",
        )

    def open_viewer_button(self):
        """定位“打开”按钮。"""
        return self._visible_label("open_button", "accuracy.open_button")

    def step_image_pairs(self) -> list[tuple]:
        """按从上到下返回每个步骤卡片的左侧序号图和右侧示意图。"""
        cards = self.card_buttons()
        cards.sort(key=lambda card: card.rectangle().top)
        pairs: list[tuple] = []
        for card in cards:
            images = _visible_images(card)
            if len(images) < 2:
                raise RuntimeError("内参步骤卡片中未找到序号图和示意图")
            pairs.append((images[0], images[-1]))
        return pairs

    def viewer_icon(self):
        """定位“连接相机”卡片中 Viewer 对应的图标控件。"""
        card = self.card_button(ui_text("accuracy.intrinsic_steps")[0])
        for control in card.descendants():
            try:
                if (
                    control.is_visible()
                    and control.element_info.control_type == "Image"
                ):
                    return control
            except Exception:
                continue
        raise RuntimeError("连接相机卡片中未找到 Viewer 图标")

    def is_open_viewer_enabled(self) -> bool:
        """返回 Viewer“打开”按钮是否可用。"""
        return bool(self.open_viewer_button().is_enabled())

    def page_elements(self) -> dict:
        """汇总新页面中已封装的文本和可交互元素。"""
        return {
            "texts": self.text_contents(),
            "card_titles": self.card_titles(),
            "step_descriptions": self.step_descriptions(),
            "detailed_document": self.detailed_document_label(),
            "open_button": self.open_viewer_button(),
            "previous_button": self.previous_button(),
        }

    def click_previous(self) -> "CameraAnalysisPanel":
        """点击“上一步”并返回相机入口页面。"""
        self.page.focus()
        self.previous_button().click_input()
        panel = CameraAnalysisPanel(self.page)
        panel.root()
        return panel


class CameraAnalysisPanel(_AnalysisSubPanel):
    """封装“相机”右侧子页面。"""

    ROOT_CLASS = "mmind::CameraPage"

    def intrinsic_check_label(self):
        """定位“检查相机内参”文本控件。"""
        return self.text_label(ui_text("accuracy.camera_home_cards")[0])

    def intrinsic_check_button(self):
        """定位“检查相机内参”卡片按钮。"""
        return self.card_button(ui_text("accuracy.camera_home_cards")[0])

    def intrinsic_check_icon(self):
        """定位“检查相机内参”卡片左侧的图标。"""
        images = _visible_images(self.intrinsic_check_button())
        if not images:
            raise RuntimeError("检查相机内参卡片中未找到图标")
        return images[0]

    def click_intrinsic_check(self) -> CameraIntrinsicCheckPanel:
        """点击“检查相机内参”并返回检查步骤页面。"""
        self.page.focus()
        self.intrinsic_check_button().click_input()
        panel = CameraIntrinsicCheckPanel(self.page)
        panel.root()
        return panel
