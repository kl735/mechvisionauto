# coding: utf-8
"""EIH/ETH 视觉系统漂移自校正面板实现。"""

from __future__ import annotations

import time

from core.ui_text import ui_label

from .base_panels import _AnalysisSubPanel


class _DriftDetailPanel(_AnalysisSubPanel):
    """EIH/ETH 视觉系统漂移自校正向导页面公共封装。"""

    PAGE_TITLE_KEY = ""

    @property
    def PAGE_TITLE(self) -> str:
        if not self.PAGE_TITLE_KEY:
            return ""
        return ui_label(self.PAGE_TITLE_KEY)

    def root(self):
        """等待页面标志类出现。"""
        self.page.wait_for_visible_class(self.ROOT_CLASS)
        return self.page.current_content_page()

    def is_open(self) -> bool:
        """判断当前是否位于该漂移自校正向导页面。"""
        try:
            self.page.wait_for_visible_class(self.ROOT_CLASS)
            return True
        except TimeoutError:
            return False

    def title_label(self):
        """定位介绍页标题。"""
        return self._configured_visible("page_title", title=self.PAGE_TITLE)

    def detailed_document_label(self):
        """定位“详细文档”文本。"""
        return self._visible_label(
            "detailed_document",
            "accuracy.detailed_document",
        )

    def start_making_button(self):
        """定位底部“开始制作”按钮。"""
        return self._visible_label(
            "start_making_button",
            "accuracy.start_making",
        )

    def click_start_making(self) -> None:
        """点击底部“开始制作”。"""
        self.page.focus()
        self.start_making_button().click_input()

    def back_button(self):
        """定位底部“返回”按钮。"""
        return self._visible_label("back_button", "accuracy.back_button")

    def previous_button(self):
        """定位底部返回入口页的按钮（介绍页为“返回”）。"""
        return self.back_button()

    def wizard_label(self):
        """定位“部署向导”文本。"""
        return self._visible_label("deploy_wizard", "accuracy.deploy_wizard")

    def compensation_label(self):
        """定位“系统漂移自动补偿”文本。"""
        return self._visible_label(
            "drift_compensation",
            "accuracy.drift_compensation",
        )

    def intro_description(self) -> str:
        """返回标题下方功能说明。"""
        excluded = {
            self.PAGE_TITLE,
            ui_label("accuracy.detailed_document"),
            ui_label("accuracy.deploy_wizard"),
            ui_label("accuracy.drift_compensation"),
            ui_label("accuracy.robot_model"),
            ui_label("accuracy.deploy_method"),
        }
        for control in self.root().descendants(control_type="Text"):
            if not control.is_visible():
                continue
            text = control.window_text().strip()
            if text and text not in excluded:
                return text
        raise RuntimeError(f"{self.PAGE_TITLE} 介绍页未找到功能说明")

    def step_index_icons(self) -> list:
        """返回各步骤卡片左侧序号图（01–04 为自绘 QLabel，无 Name）。"""
        icons: list = []
        for card in self.card_buttons():
            images = [
                control
                for control in card.descendants(control_type="Image")
                if control.is_visible()
            ]
            if not images:
                continue
            images.sort(key=lambda control: control.rectangle().left)
            icons.append(images[0])
        return icons

    def _is_class_visible(self, class_name: str) -> bool:
        """当前右侧是否仍能看到指定 Qt 类。"""
        try:
            page = self.page.current_content_page()
            controls = [page, *page.descendants()]
        except Exception:
            return False
        for control in controls:
            try:
                if (
                    control.element_info.class_name == class_name
                    and control.is_visible()
                ):
                    return True
            except Exception:
                continue
        return False

    def click_previous(self) -> "DriftCorrectionPanel":
        """点击“返回”，离开介绍页并回到漂移自校正首页。"""
        self.page.focus()
        self.back_button().click_input()
        deadline = time.monotonic() + self.page.timeout
        while time.monotonic() < deadline:
            if not self._is_class_visible(self.ROOT_CLASS):
                panel = DriftCorrectionPanel(self.page)
                panel.root()
                return panel
            time.sleep(0.1)
        raise TimeoutError(f"点击返回后仍停留在 {self.ROOT_CLASS}")


class EihDriftIntroductionPanel(_DriftDetailPanel):
    """封装 EIH 视觉系统漂移自校正介绍页。"""

    ROOT_CLASS = "mmind::EihDriftIntroductionPage"
    PAGE_TITLE_KEY = "accuracy.eih_drift_page_title"


class EthDriftIntroductionPanel(_DriftDetailPanel):
    """封装 ETH 视觉系统漂移自校正介绍页。"""

    ROOT_CLASS = "mmind::EthDriftIntroductionPage"
    PAGE_TITLE_KEY = "accuracy.eth_drift_page_title"

    def robot_model_label(self):
        """定位“机器人型号”文本。"""
        return self._visible_label("robot_model", "accuracy.robot_model")

    def deploy_method_label(self):
        """定位“部署方法和机器人控制方式”文本。"""
        return self._visible_label("deploy_method", "accuracy.deploy_method")


class DriftCorrectionPanel(_AnalysisSubPanel):
    """封装“视觉系统漂移自校正”右侧入口页面。"""

    ROOT_CLASS = "mmind::DriftCorrectionPage"
    NAV_TITLE_KEY = "accuracy.nav.drift"

    @property
    def NAV_TITLE(self) -> str:
        return ui_label(self.NAV_TITLE_KEY)

    def eih_drift_correction_button(self):
        """定位“EIH视觉系统漂移自校正”卡片按钮。"""
        return self.card_button(ui_label("accuracy.eih_drift_page_title"))

    def eth_drift_correction_button(self):
        """定位“ETH视觉系统漂移自校正”卡片按钮。"""
        return self.card_button(ui_label("accuracy.eth_drift_page_title"))

    def click_eih_drift_correction(self) -> EihDriftIntroductionPanel:
        """点击 EIH 卡片并进入介绍页。"""
        self.page.focus()
        self.eih_drift_correction_button().click_input()
        panel = EihDriftIntroductionPanel(self.page)
        panel.root()
        return panel

    def click_eth_drift_correction(self) -> EthDriftIntroductionPanel:
        """点击 ETH 卡片并进入介绍页。"""
        self.page.focus()
        self.eth_drift_correction_button().click_input()
        panel = EthDriftIntroductionPanel(self.page)
        panel.root()
        return panel
