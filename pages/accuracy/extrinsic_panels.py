# coding: utf-8
"""EIH/ETH 外参分析面板实现。"""

from __future__ import annotations

from core.ui_text import ui_label, ui_text
from utils.ui_wait import wait_until

from .base_panels import _AnalysisSubPanel


class _ExtrinsicDetailPanel(_AnalysisSubPanel):
    """EIH/ETH 外参误差分析向导页面公共封装。"""

    PAGE_TITLE_KEY = ""

    @property
    def PAGE_TITLE(self) -> str:
        if not self.PAGE_TITLE_KEY:
            return ""
        return ui_label(self.PAGE_TITLE_KEY)

    def _title_candidates(self) -> list[str]:
        titles: list[str] = []
        if self.PAGE_TITLE:
            titles.append(self.PAGE_TITLE)
        cards = ui_text("accuracy.extrinsic_home_cards")
        index = 0 if "eih" in self.PAGE_TITLE_KEY else 1
        for variant in cards:
            if isinstance(variant, list) and len(variant) > index:
                title = variant[index]
                if isinstance(title, str) and title not in titles:
                    titles.append(title)
        return titles

    def root(self):
        """等待页面标志类出现，并返回外参右侧页面。"""
        self.page.wait_for_visible_class(self.ROOT_CLASS)
        return self.page.current_content_page()

    def is_open(self) -> bool:
        """判断当前是否位于该外参向导页面。"""
        try:
            self.page.wait_for_visible_class(self.ROOT_CLASS)
            return True
        except TimeoutError:
            return False

    def text_contents(self) -> list[str]:
        """返回当前页面内全部非空可见文本。"""
        return [
            control.window_text().strip()
            for control in self.root().descendants(control_type="Text")
            if control.is_visible() and control.window_text().strip()
        ]

    def title_label(self):
        """定位 EIH 或 ETH 外参误差分析/评估标题。"""
        candidates = self._title_candidates()
        criteria = self._panel_criteria(
            "page_title",
            title=candidates[0] if candidates else "",
        )
        return self._find_visible(
            str(criteria["control_type"]),
            titles=set(candidates),
        )

    def detailed_document_label(self):
        """定位“详细文档”文本。"""
        return self._visible_label(
            "detailed_document",
            "accuracy.detailed_document",
        )

    def previous_button(self):
        """定位“上一步”按钮。"""
        return self._wait_navigation_button(
            "previous_button",
            "accuracy.previous_button",
        )

    def next_button(self):
        """定位“下一步”按钮。"""
        return self._wait_navigation_button("next_button", "accuracy.next_button")

    def _wait_navigation_button(self, locator_id: str, text_key: str):
        """等待导航按钮可见且启用；ButtonWrapper 不提供 ``wait`` 方法。"""
        button = self._visible_label(locator_id, text_key)

        def ready_button():
            try:
                if button.is_visible() and button.is_enabled():
                    return button
            except Exception:
                return None
            return None

        return wait_until(
            ready_button,
            timeout=self.page.timeout,
            description=(
                f"{self.ROOT_CLASS} 中导航按钮可见且启用："
                f"{ui_label(text_key)!r}"
            ),
        )

    def has_next_button(self) -> bool:
        """判断当前页面是否包含“下一步”按钮。"""
        next_title = ui_label("accuracy.next_button")
        return any(
            control.is_visible()
            and control.window_text().strip() == next_title
            for control in self.root().descendants(control_type="Button")
        )

    def description_texts(self) -> list[str]:
        """返回页面标题与“详细文档”之外的内容文本。"""
        excluded = {
            *self._title_candidates(),
            ui_label("accuracy.detailed_document"),
        }
        return [
            text
            for text in self.text_contents()
            if text not in excluded
        ]

    def card_step_texts(self, title: str) -> list[str]:
        """返回指定步骤卡片中的标题与说明。"""
        card = self.card_button(title)
        return [
            control.window_text().strip()
            for control in card.descendants(control_type="Text")
            if control.is_visible() and control.window_text().strip()
        ]

    def card_step_description(self, title: str) -> str:
        """返回指定步骤卡片中的说明文字。"""
        texts = self.card_step_texts(title)
        if len(texts) < 2:
            raise RuntimeError(f"{title!r} 卡片中未找到说明文字")
        return texts[1]

    def card_step_descriptions(self) -> dict[str, str]:
        """返回当前页面全部步骤卡片及说明。"""
        return {
            title: self.card_step_description(title)
            for title in self.card_titles()
        }

    def step_image_pairs(self) -> list[tuple]:
        """按从上到下返回每个工程搭建卡片的序号图和示意图。"""
        cards = self.card_buttons()
        cards.sort(key=lambda card: card.rectangle().top)
        pairs: list[tuple] = []
        for card in cards:
            images = list(card.descendants(control_type="Image"))
            images.sort(key=lambda image: image.rectangle().left)
            if len(images) < 2:
                raise RuntimeError("外参工程搭建步骤卡片中未找到两张图片")
            pairs.append((images[0], images[-1]))
        return pairs

    def page_elements(self) -> dict:
        """汇总当前页面的文本和导航按钮。"""
        elements = {
            "title": self.title_label(),
            "detailed_document": self.detailed_document_label(),
            "texts": self.text_contents(),
            "descriptions": self.description_texts(),
            "previous_button": self.previous_button(),
        }
        if self.has_next_button():
            elements["next_button"] = self.next_button()
        return elements


class EihProjectPanel(_ExtrinsicDetailPanel):
    """封装 EIH 外参分析的工程搭建页面。"""

    ROOT_CLASS = "mmind::EihProjectPage"
    PAGE_TITLE_KEY = "accuracy.eih_extrinsic_page_title"

    def project_setup_label(self):
        """定位“搭建工程获取标定板位姿”标题。"""
        return self._visible_label("build_project", "accuracy.build_project")

    def step_indexes(self) -> list[str]:
        """返回工程搭建页可见的步骤序号，期望为 01–05。"""
        contents = self.text_contents()
        return [
            index
            for index in ("01", "02", "03", "04", "05")
            if index in contents
        ]

    def step_descriptions(self) -> dict[str, str]:
        """返回 EIH 工程搭建步骤及说明。"""
        return self.card_step_descriptions()

    def click_previous(self) -> "ExtrinsicParametersPanel":
        """返回外参分析入口页面。"""
        self.page.focus()
        self.previous_button().click_input()
        panel = ExtrinsicParametersPanel(self.page)
        panel.root()
        return panel

    def click_next(self) -> "EihOperationPanel":
        """进入 EIH 标定板位姿采集页面。"""
        self.page.focus()
        self.next_button().click_input()
        panel = EihOperationPanel(self.page)
        panel.root()
        return panel


class EihOperationPanel(_ExtrinsicDetailPanel):
    """封装 EIH 外参分析的位姿采集操作页面。"""

    ROOT_CLASS = "mmind::EihOperationPage"
    PAGE_TITLE_KEY = "accuracy.eih_extrinsic_page_title"

    def instruction(self) -> str:
        """返回 EIH 位姿采集操作说明。"""
        descriptions = self.description_texts()
        if not descriptions:
            raise RuntimeError("EIH操作页面未找到说明文字")
        hint = ui_label("accuracy.eih_operation_area_hint").replace(" ", "")
        for text in descriptions:
            if hint in text.replace(" ", ""):
                return text
        return descriptions[-1]

    def illustration(self):
        """定位 EIH 位姿采集操作页的 QLabel 图像控件。"""
        return self._configured_visible("illustration_image")

    def click_previous(self) -> EihProjectPanel:
        """返回 EIH 工程搭建页面。"""
        self.page.focus()
        self.previous_button().click_input()
        panel = EihProjectPanel(self.page)
        panel.root()
        return panel

    def click_next(self) -> "EihEvaluationPanel":
        """进入 EIH 外参误差评估页面。"""
        self.page.focus()
        self.next_button().click_input()
        panel = EihEvaluationPanel(self.page)
        panel.root()
        return panel


class EihEvaluationPanel(_ExtrinsicDetailPanel):
    """封装 EIH 外参误差的位姿数据评估页面。"""

    ROOT_CLASS = "mmind::EihEvaluationPage"
    PAGE_TITLE_KEY = "accuracy.eih_extrinsic_page_title"

    def pose_data_label(self):
        """定位“位姿数据”文本。"""
        return self._visible_label("pose_data", "accuracy.pose_data")

    def pose_table(self):
        """定位 EIH 标定板位姿数据表格。"""
        return self._configured_visible("data_table")

    def result_label(self):
        """定位“评估结果：”文本。"""
        return self._visible_label(
            "evaluation_result",
            "accuracy.evaluation_result",
        )

    def evaluate_error_button(self):
        """定位“评估误差”按钮。"""
        return self._visible_label(
            "evaluate_error_button",
            "accuracy.evaluate_error",
        )

    def table_header_names(self) -> list[str]:
        """返回 EIH 位姿表格列标题。"""
        return [
            control.window_text().strip()
            for control in self.root().descendants(control_type="Header")
            if control.is_visible() and control.window_text().strip()
        ]

    def page_elements(self) -> dict:
        """汇总误差计算页的标题、表格和评估控件。"""
        elements = super().page_elements()
        elements.update(
            {
                "pose_data": self.pose_data_label(),
                "pose_table": self.pose_table(),
                "result_label": self.result_label(),
                "evaluate_error_button": self.evaluate_error_button(),
                "table_headers": self.table_header_names(),
            }
        )
        return elements

    def click_previous(self) -> EihOperationPanel:
        """返回 EIH 位姿采集操作页面。"""
        self.page.focus()
        self.previous_button().click_input()
        panel = EihOperationPanel(self.page)
        panel.root()
        return panel


class EthProjectPanel(_ExtrinsicDetailPanel):
    """封装 ETH 外参分析的工程搭建页面。"""

    ROOT_CLASS = "mmind::EthProjectPage"
    PAGE_TITLE_KEY = "accuracy.eth_extrinsic_page_title"

    def step_descriptions(self) -> dict[str, str]:
        """返回 ETH 工程搭建步骤及说明。"""
        return self.card_step_descriptions()

    def click_previous(self) -> "ExtrinsicParametersPanel":
        """返回外参分析入口页面。"""
        self.page.focus()
        self.previous_button().click_input()
        panel = ExtrinsicParametersPanel(self.page)
        panel.root()
        return panel

    def click_next(self) -> "EthPointCloudPanel":
        """进入 ETH 场景点云获取页面。"""
        self.page.focus()
        self.next_button().click_input()
        panel = EthPointCloudPanel(self.page)
        panel.root()
        return panel


class _EthOperationPanel(_ExtrinsicDetailPanel):
    """ETH 外参分析操作步骤页面公共封装。"""

    def operation_title(self) -> str:
        """返回当前操作页面的操作主题。"""
        descriptions = self.description_texts()
        if not descriptions:
            raise RuntimeError("ETH操作页面未找到操作主题")
        return descriptions[0]

    def operation_method_label(self):
        """定位“操作方法”文本。"""
        return self._visible_label(
            "operation_method",
            "accuracy.operation_method",
        )

    def illustration(self):
        """定位 ETH 操作页面的 QLabel 图像控件。"""
        return self._configured_visible("illustration_image")

    def operation_steps(self) -> str:
        """返回当前页面的完整操作步骤。"""
        descriptions = [
            text
            for text in self.description_texts()
            if text not in {
                self.operation_title(),
                ui_label("accuracy.operation_method"),
            }
        ]
        if not descriptions:
            raise RuntimeError("ETH操作页面未找到操作步骤")
        return descriptions[0]


class EthPointCloudPanel(_EthOperationPanel):
    """封装 ETH 获取标定板场景点云页面。"""

    ROOT_CLASS = "mmind::PointCloudPage"
    PAGE_TITLE_KEY = "accuracy.eth_extrinsic_page_title"

    def click_previous(self) -> EthProjectPanel:
        """返回 ETH 工程搭建页面。"""
        self.page.focus()
        self.previous_button().click_input()
        panel = EthProjectPanel(self.page)
        panel.root()
        return panel

    def click_next(self) -> "EthVirtualTcpPanel":
        """进入创建标定板虚拟 TCP 页面。"""
        self.page.focus()
        self.next_button().click_input()
        panel = EthVirtualTcpPanel(self.page)
        panel.root()
        return panel


class EthVirtualTcpPanel(_EthOperationPanel):
    """封装 ETH 创建标定板虚拟 TCP 页面。"""

    ROOT_CLASS = "mmind::VirtualTcpPage"
    PAGE_TITLE_KEY = "accuracy.eth_extrinsic_page_title"

    def click_previous(self) -> EthPointCloudPanel:
        """返回 ETH 场景点云获取页面。"""
        self.page.focus()
        self.previous_button().click_input()
        panel = EthPointCloudPanel(self.page)
        panel.root()
        return panel

    def click_next(self) -> "EthOtherAreaPanel":
        """进入工作区域内其他位置外参评估页面。"""
        self.page.focus()
        self.next_button().click_input()
        panel = EthOtherAreaPanel(self.page)
        panel.root()
        return panel


class EthOtherAreaPanel(_EthOperationPanel):
    """封装 ETH 工作区域其他位置外参评估页面。"""

    ROOT_CLASS = "mmind::OtherAreaPage"
    PAGE_TITLE_KEY = "accuracy.eth_extrinsic_page_title"

    def click_previous(self) -> EthVirtualTcpPanel:
        """返回创建标定板虚拟 TCP 页面。"""
        self.page.focus()
        self.previous_button().click_input()
        panel = EthVirtualTcpPanel(self.page)
        panel.root()
        return panel

    def click_next(self) -> "EthRecommendationsPanel":
        """进入 ETH 外参误差处理建议页面。"""
        self.page.focus()
        self.next_button().click_input()
        panel = EthRecommendationsPanel(self.page)
        panel.root()
        return panel


class EthRecommendationsPanel(_ExtrinsicDetailPanel):
    """封装 ETH 外参误差分析最终建议页面。"""

    ROOT_CLASS = "mmind::EthRecommendationsPage"
    PAGE_TITLE_KEY = "accuracy.eth_extrinsic_page_title"

    def recommendation_texts(self) -> list[str]:
        """返回 ETH 外参误差处理建议。"""
        return self.description_texts()

    def click_previous(self) -> EthOtherAreaPanel:
        """返回工作区域内其他位置外参评估页面。"""
        self.page.focus()
        self.previous_button().click_input()
        panel = EthOtherAreaPanel(self.page)
        panel.root()
        return panel


class ExtrinsicParametersPanel(_AnalysisSubPanel):
    """封装“外参”右侧入口页面。"""

    ROOT_CLASS = "mmind::ExtriPage"
    CHECK_TYPE_CLASS = "mmind::ExtriCheckTypePage"

    def home_images(self) -> list:
        """返回外参一级检查页从上到下排列的图片控件。"""
        root = self.page.wait_for_visible_class(self.CHECK_TYPE_CLASS)
        images = [
            control
            for control in root.descendants(control_type="Image")
            if control.is_visible()
        ]
        images.sort(key=lambda image: image.rectangle().top)
        return images

    def _card_button_named(self, *titles: str):
        """按候选标题定位入口卡片，兼容“分析/评估”两种文案。"""
        last_error: RuntimeError | None = None
        for title in titles:
            try:
                return self.card_button(title)
            except RuntimeError as exc:
                last_error = exc
        raise last_error or RuntimeError(f"未找到卡片：{titles!r}")

    def eih_extrinsic_analysis_button(self):
        """定位“EIH外参误差评估/分析”卡片按钮。"""
        cards = ui_text("accuracy.extrinsic_home_cards")
        return self._card_button_named(
            *(variant[0] for variant in cards if isinstance(variant, list)),
        )

    def eth_extrinsic_analysis_button(self):
        """定位“ETH外参误差评估/分析”卡片按钮。"""
        cards = ui_text("accuracy.extrinsic_home_cards")
        return self._card_button_named(
            *(variant[1] for variant in cards if isinstance(variant, list)),
        )

    def click_eih_extrinsic_analysis(self) -> EihProjectPanel:
        """点击“EIH外参误差分析”并返回工程搭建页面。"""
        self.page.focus()
        self.eih_extrinsic_analysis_button().click_input()
        panel = EihProjectPanel(self.page)
        panel.root()
        return panel

    def click_eth_extrinsic_analysis(self) -> EthProjectPanel:
        """点击“ETH外参误差分析”并返回工程搭建页面。"""
        self.page.focus()
        self.eth_extrinsic_analysis_button().click_input()
        panel = EthProjectPanel(self.page)
        panel.root()
        return panel
