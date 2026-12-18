# coding: utf-8
"""机器人精度分析面板实现。"""

from __future__ import annotations

import time

from comtypes import COMError
from pywinauto.keyboard import send_keys

from core.ui_text import ui_label, ui_text
from pages.pose_input_dialog import PoseInputDialog, clipboard_text
from utils.window_helper import activate_window, get_foreground_window_info

from .base_panels import _AnalysisSubPanel


class _RobotDetailPanel(_AnalysisSubPanel):
    """机器人检查入口打开后的二级页面公共封装。"""

    PAGE_TITLE_KEY = ""

    @property
    def PAGE_TITLE(self) -> str:
        if not self.PAGE_TITLE_KEY:
            return ""
        return ui_label(self.PAGE_TITLE_KEY)

    def root(self):
        """等待二级页面标志控件出现，并返回机器人右侧页面。"""
        self.page.wait_for_visible_class(self.ROOT_CLASS)
        return self.page.current_content_page()

    def is_open(self) -> bool:
        """判断当前是否已进入该机器人二级页面。"""
        try:
            self.page.wait_for_visible_class(self.ROOT_CLASS)
            return True
        except TimeoutError:
            return False

    def text_labels(self) -> list:
        """返回二级页面内所有非空、可见的文本控件。"""
        return [
            control
            for control in self.root().descendants(control_type="Text")
            if control.is_visible() and control.window_text().strip()
        ]

    def text_contents(self) -> list[str]:
        """返回二级页面内所有可见文本内容。"""
        return [
            control.window_text().strip()
            for control in self.text_labels()
        ]

    def title_label(self):
        """定位二级页面标题。"""
        return self._configured_visible("page_title", title=self.PAGE_TITLE)

    def detailed_document_label(self):
        """定位“详细文档”文本控件。"""
        return self._visible_label(
            "detailed_document",
            "accuracy.detailed_document",
        )

    def click_detailed_document(self) -> None:
        """点击“详细文档”。"""
        self.page.focus()
        label = self.detailed_document_label()
        try:
            label.click_input()
        except Exception:
            label.invoke()

    def previous_button(self):
        """定位“上一步”按钮。"""
        return self._visible_label(
            "previous_button",
            "accuracy.previous_button",
        )

    def next_button(self):
        """定位“下一步”按钮。"""
        return self._visible_label("next_button", "accuracy.next_button")

    def has_next_button(self) -> bool:
        """判断当前二级页面是否包含“下一步”按钮。"""
        next_title = ui_label("accuracy.next_button")
        return any(
            control.is_visible()
            and control.window_text().strip() == next_title
            for control in self.root().descendants(control_type="Button")
        )

    def description_texts(self) -> list[str]:
        """返回除页面标题和“详细文档”外的说明文本。"""
        excluded = {
            self.PAGE_TITLE,
            ui_label("accuracy.detailed_document"),
        }
        return [
            text
            for text in self.text_contents()
            if text not in excluded
        ]

    def page_elements(self) -> dict:
        """汇总当前二级页面中已定位的文本及按钮。"""
        elements = {
            "title": self.title_label(),
            "texts": self.text_contents(),
            "descriptions": self.description_texts(),
            "previous_button": self.previous_button(),
        }
        if self.has_next_button():
            elements["next_button"] = self.next_button()
        return elements

    def click_previous(self) -> "RobotAnalysisPanel":
        """点击“上一步”并返回机器人三个入口页面。"""
        # 向导按钮支持 Invoke，切页期间不再通过鼠标点击标题栏和返回按钮。
        self.previous_button().invoke()
        panel = self.page.robot
        panel.wait_for_home_ready()
        return panel


class DhParametersCheckPanel(_RobotDetailPanel):
    """封装“DH参数检查”二级页面。"""

    ROOT_CLASS = "mmind::DHParametersCheckPage"
    PAGE_TITLE_KEY = "accuracy.dh_page_title"

    def explanation(self) -> str:
        """返回 DH 参数检查页面的完整说明文字。"""
        descriptions = self.description_texts()
        if not descriptions:
            raise RuntimeError("DH参数检查页面未找到说明文字")
        return descriptions[0]

    def illustration(self):
        """定位 DH 参数检查页面的 QLabel 图像控件。"""
        return self._configured_visible("illustration_image")


class RobotAbsoluteAccuracyCheckPanel(_RobotDetailPanel):
    """封装“机器人绝对精度检查”二级页面。"""

    ROOT_CLASS = "mmind::ZeroPointCheckPage"
    PAGE_TITLE_KEY = "accuracy.absolute_accuracy_page_title"

    def instruction(self) -> str:
        """返回机器人零点检查说明。"""
        descriptions = self.description_texts()
        if not descriptions:
            raise RuntimeError("机器人绝对精度检查页面未找到说明文字")
        return descriptions[0]

    def illustration(self):
        """定位零点检查页面的 QLabel 图像控件。"""
        return self._configured_visible("illustration_image")

    def click_next(self) -> "RobotMoveDistanceCheckPanel":
        """点击“下一步”进入移动距离检查页面。"""
        self.page.focus()
        self.next_button().click_input()
        panel = RobotMoveDistanceCheckPanel(self.page)
        panel.root()
        return panel


class RobotMoveDistanceCheckPanel(_RobotDetailPanel):
    """封装绝对精度检查的“移动距离检查”页面。"""

    ROOT_CLASS = "mmind::MoveDistanceCheckPage"
    PAGE_TITLE_KEY = "accuracy.absolute_accuracy_page_title"

    def instruction(self) -> str:
        """返回移动距离检查说明。"""
        descriptions = self.description_texts()
        if not descriptions:
            raise RuntimeError("移动距离检查页面未找到说明文字")
        return descriptions[0]

    def illustration(self):
        """定位移动距离检查页面的 QLabel 图像控件。"""
        return self._configured_visible("illustration_image")

    def click_previous(
        self,
    ) -> RobotAbsoluteAccuracyCheckPanel:
        """返回机器人零点检查页面。"""
        self.page.focus()
        self.previous_button().click_input()
        panel = RobotAbsoluteAccuracyCheckPanel(self.page)
        panel.root()
        return panel

    def click_next(self) -> "RobotPointRotationCheckPanel":
        """进入围绕尖点旋转检查页面。"""
        self.page.focus()
        self.next_button().click_input()
        panel = RobotPointRotationCheckPanel(self.page)
        panel.root()
        return panel


class RobotPointRotationCheckPanel(_RobotDetailPanel):
    """封装绝对精度检查的“围绕尖点旋转”页面。"""

    ROOT_CLASS = "mmind::PointRotationCheckPage"
    PAGE_TITLE_KEY = "accuracy.absolute_accuracy_page_title"

    def check_method_label(self):
        """定位“使用围绕尖点旋转法进行检测”文本。"""
        return self._visible_label(
            "point_rotation_method",
            "accuracy.point_rotation_method",
        )

    def operation_method_label(self):
        """定位“操作方法”文本。"""
        return self._visible_label(
            "operation_method",
            "accuracy.operation_method",
        )

    def operation_steps(self) -> str:
        """返回围绕尖点旋转法的完整操作步骤。"""
        excluded = {
            ui_label("accuracy.point_rotation_method"),
            ui_label("accuracy.operation_method"),
        }
        descriptions = [
            text
            for text in self.description_texts()
            if text not in excluded
        ]
        if not descriptions:
            raise RuntimeError("围绕尖点旋转页面未找到操作步骤")
        return descriptions[0]

    def illustration(self):
        """定位围绕尖点旋转检查页面的 QLabel 图像控件。"""
        return self._configured_visible("illustration_image")

    def click_previous(self) -> RobotMoveDistanceCheckPanel:
        """返回移动距离检查页面。"""
        self.page.focus()
        self.previous_button().click_input()
        panel = RobotMoveDistanceCheckPanel(self.page)
        panel.root()
        return panel

    def click_next(
        self,
    ) -> "RobotAbsoluteAccuracyRecommendationsPanel":
        """进入机器人绝对精度建议页面。"""
        self.page.focus()
        self.next_button().click_input()
        panel = RobotAbsoluteAccuracyRecommendationsPanel(self.page)
        panel.root()
        return panel


class RobotAbsoluteAccuracyRecommendationsPanel(_RobotDetailPanel):
    """封装机器人绝对精度检查的最终建议页面。"""

    ROOT_CLASS = "mmind::RecommendationsPage"
    PAGE_TITLE_KEY = "accuracy.absolute_accuracy_page_title"

    def recommendation_texts(self) -> list[str]:
        """返回最终页面的影响说明与处理建议。"""
        return self.description_texts()

    def click_previous(self) -> RobotPointRotationCheckPanel:
        """返回围绕尖点旋转检查页面。"""
        self.page.focus()
        self.previous_button().click_input()
        panel = RobotPointRotationCheckPanel(self.page)
        panel.root()
        return panel


class RobotRepeatabilityCheckPanel(_RobotDetailPanel):
    """封装“机器人重复精度检查”二级页面。"""

    ROOT_CLASS = "mmind::RobotPrecisionWizard"
    PAGE_TITLE_KEY = "accuracy.repeatability_page_title"

    def step_texts(self, title: str) -> list[str]:
        """返回指定工程搭建步骤的标题和说明文字。"""
        card = self.card_button(title)
        return [
            control.window_text().strip()
            for control in card.descendants(control_type="Text")
            if control.is_visible() and control.window_text().strip()
        ]

    def step_description(self, title: str) -> str:
        """返回指定工程搭建步骤的说明文字。"""
        texts = self.step_texts(title)
        if len(texts) < 2:
            raise RuntimeError(f"{title!r} 卡片中未找到说明文字")
        return texts[1]

    def step_descriptions(self) -> dict[str, str]:
        """返回工程搭建页面的全部步骤及说明。"""
        return {
            title: self.step_description(title)
            for title in self.card_titles()
        }

    def step_image_pairs(self) -> list[tuple]:
        """按从上到下返回每个工程搭建卡片的序号图和示意图。"""
        cards = self.card_buttons()
        cards.sort(key=lambda card: card.rectangle().top)
        pairs: list[tuple] = []
        for card in cards:
            images = [
                control
                for control in card.descendants(control_type="Image")
            ]
            images.sort(key=lambda image: image.rectangle().left)
            if len(images) < 2:
                raise RuntimeError("机器人重复精度步骤卡片中未找到两张图片")
            pairs.append((images[0], images[-1]))
        return pairs

    def eih_photo_position_label(self):
        """定位“EIH拍照点位置检测”选项。"""
        return self._visible_label(
            "eih_photo_position",
            "accuracy.eih_photo_position",
        )

    def fixed_grasp_point_label(self):
        """定位“固定抓取点检测”选项。"""
        return self._visible_label(
            "fixed_grasp_point",
            "accuracy.fixed_grasp_point",
        )

    def option_button(self, title: str):
        """定位重复精度检测方式选项按钮。"""
        label = self._configured_visible("text_by_title", title=title)
        current = label
        while current is not None:
            try:
                current = current.parent()
            except Exception:
                break
            if current is None:
                break
            info = current.element_info
            if info.class_name in (
                "mmind::TipButton",
                "mmind::CustomizedButton",
            ) or info.control_type in (
                "TabItem",
                "RadioButton",
                "CheckBox",
                "Button",
            ):
                return current
        raise RuntimeError(f"未找到选项按钮：{title!r}")

    def eih_option_button(self):
        """定位“EIH拍照点位置检测”选项按钮。"""
        return self.option_button(ui_label("accuracy.eih_photo_position"))

    def fixed_grasp_option_button(self):
        """定位“固定抓取点检测”选项按钮。"""
        return self.option_button(ui_label("accuracy.fixed_grasp_point"))

    def page_elements(self) -> dict:
        """汇总重复精度检查页面中的文本、步骤及控件。"""
        elements = super().page_elements()
        elements.update(
            {
                "card_titles": self.card_titles(),
                "step_descriptions": self.step_descriptions(),
                "eih_photo_position": self.eih_photo_position_label(),
                "fixed_grasp_point": self.fixed_grasp_point_label(),
            }
        )
        return elements

    def click_next(
        self,
    ) -> "RobotRepeatabilityOperationStepsPanel":
        """进入机器人移动与拍照操作步骤页面。"""
        self.page.focus()
        self.next_button().click_input()
        panel = RobotRepeatabilityOperationStepsPanel(self.page)
        panel.root()
        return panel

    def click_fixed_grasp_next(
        self,
    ) -> "RobotRepeatabilityOperationStepsPanel":
        """进入固定抓取点检测的操作说明页面。"""
        self.page.focus()
        self.next_button().click_input()
        panel = RobotRepeatabilityOperationStepsPanel(self.page)
        panel.root()
        return panel


class RobotFixedGraspProjectBuildingPanel(_RobotDetailPanel):
    """封装固定抓取点检测的“搭建工程获取标定板位姿”页面。"""

    ROOT_CLASS = "mmind::ProjectBuildingPage"
    PAGE_TITLE_KEY = "accuracy.repeatability_page_title"
    # IMAGE_SIZE_FILTER：实机当前序号图约 50×50、示意图约 142×131；
    # UI 改版导致图片尺寸变化时，调整以下边界值。
    STEP_INDEX_ICON_MAX_SIZE = 60
    STEP_ILLUSTRATION_MIN_SIZE = 100

    def project_setup_label(self):
        """定位“搭建工程获取标定板位姿”标题。"""
        return self._visible_label("build_project", "accuracy.build_project")

    def step_descriptions(self) -> dict[str, str]:
        """返回固定抓取点工程搭建页的全部步骤及说明。"""
        descriptions: dict[str, str] = {}
        for title in self.card_titles():
            texts = self.card_texts(title)
            if len(texts) < 2:
                raise RuntimeError(
                    f"固定抓取点工程搭建卡片未找到说明文字：{title!r}"
                )
            descriptions[title] = texts[1]
        return descriptions

    def step_image_pairs(self) -> list[tuple]:
        """按页面步骤顺序返回序号图和示意图。"""
        images = [
            control
            for control in self.root().descendants(control_type="Image")
            if control.is_visible()
        ]
        index_icons = sorted(
            (
                image
                for image in images
                if image.rectangle().width() <= self.STEP_INDEX_ICON_MAX_SIZE
                and image.rectangle().height() <= self.STEP_INDEX_ICON_MAX_SIZE
            ),
            key=lambda image: image.rectangle().top,
        )
        illustrations = sorted(
            (
                image
                for image in images
                if image.rectangle().width() > self.STEP_ILLUSTRATION_MIN_SIZE
                and image.rectangle().height() > self.STEP_ILLUSTRATION_MIN_SIZE
            ),
            key=lambda image: image.rectangle().top,
        )
        if len(index_icons) != len(illustrations):
            raise RuntimeError(
                "固定抓取点工程搭建页步骤图数量不匹配："
                f"序号图={len(index_icons)}，示意图={len(illustrations)}"
            )
        return list(zip(index_icons, illustrations, strict=True))

    def click_next(self) -> "RobotRepeatabilityOperationStepsPanel":
        """进入固定抓取点检测的操作说明页面。"""
        self.page.focus()
        self.next_button().click_input()
        panel = RobotRepeatabilityOperationStepsPanel(self.page)
        panel.root()
        return panel


class RobotRepeatabilityOperationStepsPanel(_RobotDetailPanel):
    """封装重复精度检查的拍照操作步骤页面。"""

    ROOT_CLASS = "mmind::OperationStepsPage"
    PAGE_TITLE_KEY = "accuracy.repeatability_page_title"
    # IMAGE_SIZE_FILTER：用于排除当前页面约 20×20 的小图标。
    # UI 改版导致主示意图尺寸变化时，调整此边界值。
    MAIN_ILLUSTRATION_MIN_SIZE = 100

    def method_title_label(self):
        """定位“机器人携带相机从不同位置拍摄标定板”。"""
        return self._visible_label(
            "repeatability_method",
            "accuracy.repeatability_method",
        )

    def fixed_grasp_method_title_label(self):
        """定位固定抓取点检测的操作方法标题。"""
        return self._visible_label(
            "repeatability_method",
            "accuracy.fixed_grasp_repeatability_method",
        )

    def operation_method_label(self):
        """定位“操作方法”文本。"""
        return self._visible_label(
            "operation_method",
            "accuracy.operation_method",
        )

    def illustration(self):
        """定位操作说明页的 QLabel 图像控件。"""
        images = [
            control
            for control in self.root().descendants(control_type="Image")
            if (
                control.is_visible()
                and control.rectangle().width()
                > self.MAIN_ILLUSTRATION_MIN_SIZE
                and control.rectangle().height()
                > self.MAIN_ILLUSTRATION_MIN_SIZE
            )
        ]
        if len(images) != 1:
            raise RuntimeError(
                f"操作说明页主示意图数量异常：{len(images)}"
            )
        return images[0]

    def operation_steps(self) -> str:
        """返回当前重复精度检测分支的完整操作步骤。"""
        excluded = {
            ui_label("accuracy.repeatability_method"),
            ui_label("accuracy.fixed_grasp_repeatability_method"),
            ui_label("accuracy.operation_method"),
            ui_label("accuracy.eih_photo_position"),
            ui_label("accuracy.fixed_grasp_point"),
        }
        descriptions = [
            text
            for text in self.description_texts()
            if text not in excluded
        ]
        if not descriptions:
            raise RuntimeError("重复精度操作页面未找到操作步骤")
        return descriptions[0]

    def click_previous(self) -> RobotRepeatabilityCheckPanel:
        """返回搭建工程获取标定板位姿页面。"""
        self.page.focus()
        self.previous_button().click_input()
        panel = RobotRepeatabilityCheckPanel(self.page)
        panel.root()
        return panel

    def click_next(self) -> "RobotRepeatabilityEvaluationPanel":
        """进入机器人重复精度评估页面。"""
        self.page.focus()
        self.next_button().click_input()
        panel = RobotRepeatabilityEvaluationPanel(self.page)
        panel.root()
        return panel


class RobotRepeatabilityEvaluationPanel(_RobotDetailPanel):
    """封装机器人重复精度的位姿数据评估页面。"""

    ROOT_CLASS = "mmind::EvaluationErrorPage"
    PAGE_TITLE_KEY = "accuracy.repeatability_page_title"
    # IMAGE_SIZE_FILTER：评估页如出现该尺寸以上图片，需补充对应基线。
    UNCONFIGURED_IMAGE_MIN_SIZE = 100

    def unconfigured_main_images(self) -> list:
        """返回评估页中需要配置基线的大尺寸图片。"""
        return [
            control
            for control in self.root().descendants(control_type="Image")
            if (
                control.is_visible()
                and control.rectangle().width()
                > self.UNCONFIGURED_IMAGE_MIN_SIZE
                and control.rectangle().height()
                > self.UNCONFIGURED_IMAGE_MIN_SIZE
            )
        ]

    def pose_data_label(self):
        """定位“位姿数据”文本。"""
        return self._visible_label("pose_data", "accuracy.pose_data")

    def pose_table(self):
        """定位标定板位姿数据表格。"""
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

    def is_evaluate_enabled(self) -> bool:
        """评估误差按钮当前是否可用。"""
        return bool(self.evaluate_error_button().is_enabled())

    def plus_minus_buttons(self) -> tuple:
        """返回位姿表上方无名的“+”“-”按钮，按从左到右排序。"""
        buttons = [
            control
            for control in self.root().descendants(control_type="Button")
            if control.is_visible() and not control.window_text().strip()
        ]
        buttons.sort(key=lambda control: control.rectangle().left)
        if len(buttons) < 2:
            raise RuntimeError("未找到位姿表的“+”“-”按钮")
        return buttons[0], buttons[1]

    def plus_button(self):
        """定位添加位姿的“+”按钮。"""
        return self.plus_minus_buttons()[0]

    def minus_button(self):
        """定位删除位姿的“-”按钮。"""
        return self.plus_minus_buttons()[1]

    def is_minus_enabled(self) -> bool:
        """未选中行时“-”按钮应不可用。"""
        return bool(self.minus_button().is_enabled())

    def click_plus(self) -> PoseInputDialog:
        """点击“+”并等待位姿输入弹窗。"""
        self.page.focus()
        self.plus_button().click_input()
        return PoseInputDialog.wait_for_open(
            self.page.handle,
            timeout=self.page.timeout,
        )

    def click_minus(self) -> None:
        """点击“-”删除当前选中的位姿。"""
        self.page.focus()
        self.minus_button().click_input()

    def pose_data_texts(self) -> list[str]:
        """返回位姿表格中的非空数据单元格。"""
        texts: list[str] = []
        table = self.pose_table()
        headers = set(self.table_header_names())
        for control_type in ("DataItem", "Text"):
            for control in table.descendants(control_type=control_type):
                try:
                    if not control.is_visible():
                        continue
                    text = control.window_text().strip()
                except Exception:
                    continue
                if text and text not in headers and text not in texts:
                    texts.append(text)
        return texts

    def pose_values(self) -> list[str]:
        """返回表格中的标定板位姿字符串。"""
        return [text for text in self.pose_data_texts() if "," in text]

    def pose_count(self) -> int:
        """当前表格中的位姿条数。"""
        return len(self.pose_values())

    def select_pose_row(self, index: int = 0) -> None:
        """选中指定序号的位姿行，使“-”按钮可用。"""
        table = self.pose_table()
        items = [
            control
            for control in table.descendants(control_type="DataItem")
            if control.is_visible() and "," in control.window_text()
        ]
        if index >= len(items):
            raise RuntimeError(f"位姿行不存在：index={index}")
        self.page.focus()
        items[index].click_input()
        deadline = time.monotonic() + self.page.timeout
        while time.monotonic() < deadline:
            if self.is_minus_enabled():
                return
            time.sleep(0.1)
        raise TimeoutError("选中位姿后“-”按钮仍不可用")

    def add_pose(self, text: str) -> str:
        """通过“+”弹窗添加一条位姿，返回表格中规范化后的字符串。"""
        before = self.pose_count()
        dialog = self.click_plus()
        dialog.set_text(text)
        message = dialog.confirm()
        if message:
            raise RuntimeError(f"添加位姿失败：{message}")
        deadline = time.monotonic() + self.page.timeout
        while time.monotonic() < deadline:
            values = self.pose_values()
            if len(values) == before + 1:
                return values[-1]
            time.sleep(0.1)
        raise TimeoutError(f"添加位姿后表格未更新：{text}")

    def delete_selected_pose(self) -> None:
        """删除当前选中的位姿并等待表格更新。"""
        before = self.pose_count()
        self.click_minus()
        deadline = time.monotonic() + self.page.timeout
        while time.monotonic() < deadline:
            if self.pose_count() == before - 1:
                return
            time.sleep(0.1)
        raise TimeoutError("删除位姿后表格未更新")

    def delete_all_poses(self) -> None:
        """逐行选中并删除全部位姿。"""
        while self.pose_count():
            self.select_pose_row(0)
            self.delete_selected_pose()

    def click_evaluate(self) -> str:
        """点击“评估误差”并返回评估结果文案。"""
        before = self.evaluation_result()
        self.page.focus()
        self.evaluate_error_button().click_input()
        deadline = time.monotonic() + min(self.page.timeout, 3)
        latest = before
        while time.monotonic() < deadline:
            latest = self.evaluation_result()
            if "X:" in latest and latest != before:
                return latest
            time.sleep(0.1)
        return latest

    def copy_pose_value(self, index: int = 0) -> str:
        """将表格中指定位姿复制到剪贴板并返回。"""
        self.select_pose_row(index)
        send_keys("^c")
        time.sleep(0.2)
        return clipboard_text()

    def evaluation_result(self) -> str:
        """读取“评估结果：”右侧的结果文案。"""
        label = self.result_label()
        label_rect = label.rectangle()
        extras: list[str] = []
        excluded = {
            self.PAGE_TITLE,
            ui_label("accuracy.detailed_document"),
            ui_label("accuracy.pose_data"),
            ui_label("accuracy.evaluation_result"),
            ui_label("accuracy.evaluate_error"),
        }
        for control in self.root().descendants(control_type="Text"):
            try:
                if not control.is_visible():
                    continue
                text = control.window_text().strip()
                rect = control.rectangle()
            except Exception:
                continue
            if not text or text in excluded:
                continue
            if rect.top >= label_rect.top - 8 and rect.left >= label_rect.left:
                extras.append(text)
        return " ".join(extras).strip()

    def table_header_names(self) -> list[str]:
        """返回位姿数据表格的列标题。"""
        return [
            control.window_text().strip()
            for control in self.root().descendants(control_type="Header")
            if control.is_visible() and control.window_text().strip()
        ]

    def page_elements(self) -> dict:
        """汇总位姿数据评估页面中的关键控件。"""
        elements = super().page_elements()
        elements.update(
            {
                "pose_data": self.pose_data_label(),
                "pose_table": self.pose_table(),
                "table_headers": self.table_header_names(),
                "result": self.result_label(),
                "evaluate_error_button": self.evaluate_error_button(),
            }
        )
        return elements

    def click_previous(
        self,
    ) -> RobotRepeatabilityOperationStepsPanel:
        """返回机器人移动与拍照操作步骤页面。"""
        self.page.focus()
        self.previous_button().click_input()
        panel = RobotRepeatabilityOperationStepsPanel(self.page)
        panel.root()
        return panel


class RobotAnalysisPanel(_AnalysisSubPanel):
    """封装“机器人”右侧子页面。"""

    ROOT_CLASS = "mmind::RobotPage"
    CHECK_TYPE_CLASS = "mmind::RobotCheckTypePage"

    def wait_for_home_ready(self) -> None:
        """RobotPage 在详情页也存在，须等首页的三个入口都可操作。"""
        expected = set(ui_text("accuracy.robot_home_cards"))
        card = self._panel_criteria("card_button")
        deadline = time.monotonic() + self.page.timeout
        current = None
        ready = set()
        last_error = None
        while time.monotonic() < deadline:
            ready.clear()
            try:
                root = self.page.current_content_page()
                current = root.element_info.class_name
                if current == self.ROOT_CLASS:
                    for home in root.descendants(class_name=self.CHECK_TYPE_CLASS):
                        if not home.is_visible():
                            continue
                        for button in home.descendants(**card):
                            if button.is_visible() and button.is_enabled():
                                ready.update(self._visible_texts(button))
                        if expected <= ready:
                            return
            except (COMError, RuntimeError) as error:
                # 切页时旧 UIA 元素可能失效，下一轮从当前页面重新获取。
                last_error = error
            time.sleep(0.1)
        raise TimeoutError(
            f"返回机器人首页超时：目标={self.CHECK_TYPE_CLASS!r}，"
            f"当前页面={current!r}，未就绪卡片={sorted(expected - ready)!r}，"
            f"前台窗口={get_foreground_window_info()!r}"
        ) from last_error

    def home_images(self) -> list:
        """返回机器人一级检查页从上到下排列的图片控件。"""
        root = self.page.wait_for_visible_class(self.CHECK_TYPE_CLASS)
        images = [
            control
            for control in root.descendants(control_type="Image")
            if control.is_visible()
        ]
        images.sort(key=lambda image: image.rectangle().top)
        return images

    def dh_parameter_check_button(self):
        """定位“DH参数检查”卡片按钮。"""
        return self.card_button(ui_text("accuracy.robot_home_cards")[0])

    def absolute_accuracy_check_button(self):
        """定位“机器人绝对精度检查”卡片按钮。"""
        return self.card_button(ui_text("accuracy.robot_home_cards")[1])

    def repeatability_check_button(self):
        """定位“机器人重复精度检查”卡片按钮。"""
        return self.card_button(ui_text("accuracy.robot_home_cards")[2])

    def click_dh_parameter_check(self) -> DhParametersCheckPanel:
        """点击“DH参数检查”并返回二级页面。"""
        activate_window(self.page.handle)
        self.dh_parameter_check_button().click_input()
        panel = DhParametersCheckPanel(self.page)
        panel.root()
        return panel

    def click_absolute_accuracy_check(
        self,
    ) -> RobotAbsoluteAccuracyCheckPanel:
        """点击“机器人绝对精度检查”并返回二级页面。"""
        activate_window(self.page.handle)
        self.absolute_accuracy_check_button().click_input()
        panel = RobotAbsoluteAccuracyCheckPanel(self.page)
        panel.root()
        return panel

    def click_repeatability_check(
        self,
    ) -> RobotRepeatabilityCheckPanel:
        """点击“机器人重复精度检查”并返回二级页面。"""
        activate_window(self.page.handle)
        self.repeatability_check_button().click_input()
        panel = RobotRepeatabilityCheckPanel(self.page)
        panel.root()
        return panel
