# coding: utf-8
"""全局变量管理器界面测试。"""

import uuid

import pytest

from pages.global_variables_page import (
    GlobalVariablesPage,
    SelectStepAndParameterDialog,
)
from pages.main_window_page import MainWindowPage


@pytest.mark.ui_smoke
def test_global_variables_empty_page_structure(
    global_variables_page: GlobalVariablesPage,
) -> None:
    """新建空白方案后，检查全局变量管理器结构且默认无变量。"""
    page = global_variables_page

    assert page.title_label().window_text().strip() == page.TITLE
    assert page.reset_number_button().is_visible(), (
        "重置变量编号按钮不可见"
    )
    assert page.add_variable_button().is_visible(), "添加变量按钮不可见"
    assert page.header_names() == page.HEADERS, (
        f"全局变量表头不符：{page.header_names()}"
    )
    assert page.variable_count() == 0, (
        f"新建空白方案默认应无变量，实际变量数：{page.variable_count()}"
    )


def _assert_rows_numbered_and_named_uniquely(
    rows: list[list[str]],
) -> None:
    numbers = [row[GlobalVariablesPage.COL_NUMBER] for row in rows]
    names = [row[GlobalVariablesPage.COL_NAME] for row in rows]
    assert numbers == [str(index) for index in range(1, len(rows) + 1)], (
        f"变量编号不连续：{numbers}"
    )
    assert all(names) and len(set(names)) == len(names), (
        f"变量名称重复或为空：{names}"
    )


@pytest.mark.ui_smoke
def test_add_variable_default_values(
    global_variables_page: GlobalVariablesPage,
) -> None:
    """空白方案中连续添加变量，检查数量、编号、默认模式、数据类型和通信。"""
    page = global_variables_page
    before = page.variable_count()

    first = page.add_variable()
    first_rows = page.rows()
    assert len(first_rows) == before + 1, (
        f"第一次添加后变量数量应为 {before + 1}，实际 {len(first_rows)}"
    )
    assert first[page.COL_NUMBER] == str(before + 1), (
        f"新增变量编号应为 {before + 1}，实际 {first[page.COL_NUMBER]!r}"
    )
    assert first[page.COL_NAME] == f"var_{before}", (
        f"新增变量名称应为 var_{before}，实际 {first[page.COL_NAME]!r}"
    )
    assert first[page.COL_MODE] == page.DEFAULT_MODE, (
        f"新增变量模式默认应为 {page.DEFAULT_MODE!r}，"
        f"实际 {first[page.COL_MODE]!r}"
    )
    assert page.type_name(first[page.COL_TYPE]) == page.DEFAULT_TYPE, (
        f"新增变量数据类型默认应为 {page.DEFAULT_TYPE!r}，"
        f"实际 {first[page.COL_TYPE]!r}"
    )
    assert first[page.COL_COMM].lower() == page.COMM_OFF, (
        f"新增变量通信默认应关闭，实际 {first[page.COL_COMM]!r}"
    )
    _assert_rows_numbered_and_named_uniquely(first_rows)

    second = page.add_variable()
    second_rows = page.rows()
    assert len(second_rows) == before + 2, (
        f"第二次添加后变量数量应为 {before + 2}，实际 {len(second_rows)}"
    )
    assert second[page.COL_NUMBER] == str(before + 2), (
        f"第二条新增变量编号应为 {before + 2}，实际 {second[page.COL_NUMBER]!r}"
    )
    assert second[page.COL_NAME] == f"var_{before + 1}", (
        f"第二条新增变量名称应为 var_{before + 1}，"
        f"实际 {second[page.COL_NAME]!r}"
    )
    assert second[page.COL_MODE] == page.DEFAULT_MODE, (
        f"第二条新增变量模式默认应为 {page.DEFAULT_MODE!r}，"
        f"实际 {second[page.COL_MODE]!r}"
    )
    assert page.type_name(second[page.COL_TYPE]) == page.DEFAULT_TYPE, (
        f"第二条新增变量数据类型默认应为 {page.DEFAULT_TYPE!r}，"
        f"实际 {second[page.COL_TYPE]!r}"
    )
    assert second[page.COL_COMM].lower() == page.COMM_OFF, (
        f"第二条新增变量通信默认应关闭，实际 {second[page.COL_COMM]!r}"
    )
    _assert_rows_numbered_and_named_uniquely(second_rows)


@pytest.mark.ui_regression
def test_drag_variable_changes_row_order(
    global_variables_page: GlobalVariablesPage,
) -> None:
    """选中全局变量并拖动，检查行位置能够改变。"""
    page = global_variables_page
    while page.variable_count() < 2:
        page.add_variable()

    before_names = page.variable_names()
    dragged = before_names[0]
    page.drag_row(0, 1)
    after_names = page.variable_names()

    assert after_names != before_names, (
        f"拖动后变量顺序未变化：{after_names}"
    )
    assert after_names.count(dragged) == 1, (
        f"拖动后变量 {dragged!r} 数量异常：{after_names}"
    )
    assert after_names.index(dragged) != 0, (
        f"拖动后 {dragged!r} 仍在第一行：{after_names}"
    )
    assert sorted(after_names) == sorted(before_names), (
        f"拖动后变量集合变化：{before_names} -> {after_names}"
    )


@pytest.mark.ui_smoke
def test_open_global_variables_from_toolbox(
    main_page: MainWindowPage,
) -> None:
    """临时方案下从工具箱打开全局变量管理器，检查能正常打开。"""
    page = main_page.title_bar.open_global_variables()
    try:
        info = page.window.element_info
        assert page.exists(), "全局变量管理器未打开"
        assert info.name == page.TITLE
        assert info.class_name == page.CLASS_NAME
        assert info.automation_id == page.AUTOMATION_ID
        assert page.title_label().window_text().strip() == page.TITLE
    finally:
        page.close()


@pytest.mark.ui_regression
def test_reset_variable_numbers_after_delete_middle(
    global_variables_page: GlobalVariablesPage,
) -> None:
    """删除中间变量后点击重置变量编号，检查 id 重新连续排序。"""
    page = global_variables_page
    while page.variable_count() < 3:
        page.add_variable()

    names_before = page.variable_names()
    middle_name = names_before[1]
    page.delete_variable(1)

    remaining_names = page.variable_names()
    assert middle_name not in remaining_names, (
        f"中间变量 {middle_name!r} 删除后仍存在：{remaining_names}"
    )
    assert page.variable_count() == 2, (
        f"删除中间变量后应剩 2 行，实际 {page.variable_count()}"
    )
    numbers_after_delete = page.variable_numbers()
    assert numbers_after_delete != ["1", "2"], (
        f"删除中间变量后编号应出现空缺，实际 {numbers_after_delete}"
    )

    page.reset_numbers()
    assert page.variable_numbers() == ["1", "2"], (
        f"重置后编号应为 ['1', '2']，实际 {page.variable_numbers()}"
    )
    assert page.variable_names() == remaining_names, (
        f"重置编号不应改变变量顺序：{page.variable_names()}"
    )


@pytest.mark.ui_smoke
def test_click_add_variable_adds_one_row(
    global_variables_page: GlobalVariablesPage,
) -> None:
    """点击添加变量按钮，检查管理界面新增一条全局变量。"""
    page = global_variables_page
    before = page.variable_count()

    page.add_variable()

    after = page.variable_count()
    assert after == before + 1, (
        f"添加后变量数量应为 {before + 1}，实际 {after}"
    )


@pytest.mark.ui_regression
def test_add_one_hundred_variables(
    global_variables_page: GlobalVariablesPage,
) -> None:
    """连续添加 100 个全局变量，检查能正常添加 100 个 key。"""
    page = global_variables_page
    target = 100
    for _ in range(target):
        page.add_variable()

    names = page.all_variable_names()
    assert len(names) == target, (
        f"应收集到 {target} 个 key，实际 {len(names)}：{names}"
    )
    assert all(names) and len(set(names)) == target, (
        f"{target} 个 key 存在重复或为空：{names}"
    )


@pytest.mark.ui_regression
def test_cannot_add_more_than_one_hundred_variables(
    global_variables_page: GlobalVariablesPage,
) -> None:
    """添加超过 100 个全局变量，检查最多 100 个且添加按钮置灰（通过enable判断）。"""
    page = global_variables_page
    limit = page.MAX_VARIABLES
    for _ in range(limit):
        page.add_variable()

    names = page.all_variable_names()
    assert len(names) == limit, (
        f"最多应有 {limit} 个变量，实际 {len(names)}"
    )
    page.wait_add_variable_disabled()
    enabled = page.add_variable_button().element_info.enabled
    assert enabled is False, (
        f"满 {limit} 个后添加变量按钮 IsEnabled 应为 False，实际 {enabled!r}"
    )


@pytest.mark.ui_regression
def test_lowercase_name_allowed_when_uppercase_exists(
    global_variables_page: GlobalVariablesPage,
) -> None:
    """已有大写名称时，添加字母相同的小写 key，检查能正常命名。"""
    page = global_variables_page
    upper_name = "ABC"
    lower_name = "abc"

    page.add_variable()
    page.rename_variable(0, upper_name)
    page.add_variable()
    page.rename_variable(1, lower_name)

    names = page.variable_names()
    assert upper_name in names, (
        f"大写名称 {upper_name!r} 不存在：{names}"
    )
    assert lower_name in names, (
        f"小写名称 {lower_name!r} 未能命名：{names}"
    )
    assert names.count(upper_name) == 1, (
        f"大写名称数量异常：{names}"
    )
    assert names.count(lower_name) == 1, (
        f"小写名称数量异常：{names}"
    )


@pytest.mark.ui_regression
def test_remark_mixed_chars_and_name_length_128(
    global_variables_page: GlobalVariablesPage,
) -> None:
    """设置中英文加特殊字符备注，以及 128 长度变量名，检查能正常显示。"""
    page = global_variables_page
    unique = uuid.uuid4().hex
    remark = f"备注Remark_{unique[:8]}!@#_中文"
    name = (f"N{unique}" * 8)[: page.MAX_NAME_LENGTH]

    page.add_variable()
    page.set_remark(0, remark)
    page.set_cell_text(0, page.COL_NAME, name)

    rows = page.rows()
    assert rows[0][page.COL_REMARK] == remark, (
        f"备注栏未显示 {remark!r}，实际 {rows[0][page.COL_REMARK]!r}"
    )
    assert rows[0][page.COL_NAME] == name, (
        f"变量名称未设为 128 位，实际 {rows[0][page.COL_NAME]!r}"
    )
    assert len(rows[0][page.COL_NAME]) == page.MAX_NAME_LENGTH, (
        f"变量名称长度应为 {page.MAX_NAME_LENGTH}，"
        f"实际 {len(rows[0][page.COL_NAME])}"
    )


@pytest.mark.ui_regression
@pytest.mark.ocr
def test_follow_data_flow_blocks_initial_value_and_binding(
    global_variables_page: GlobalVariablesPage,
) -> None:
    """跟随数据流时，初始值应显示当前语言的不可用标记，且不可输入或绑定。"""
    page = global_variables_page
    page.add_variable()

    page.select_data_type(0, page.DEFAULT_TYPE)
    current_type = page.type_name(page.rows()[0][page.COL_TYPE])
    assert current_type == page.DEFAULT_TYPE, (
        f"数据类型应能选为 {page.DEFAULT_TYPE!r}，实际 {current_type!r}"
    )

    recognized_initial_value = page.initial_value_by_ocr(0)
    assert recognized_initial_value == page.INITIAL_NA.replace(" ", ""), (
        f"跟随数据流时初始值应显示 {page.INITIAL_NA!r}，"
        f"实际 OCR 识别为 {recognized_initial_value!r}"
    )
    assert not page.can_edit_initial_value(0), (
        "跟随数据流时初始值应无法输入"
    )

    page.click_bind_parameter(0)
    try:
        dialog = SelectStepAndParameterDialog.wait_for_open(
            page.handle,
            timeout=1.5,
        )
    except TimeoutError:
        return
    dialog.close()
    raise AssertionError(
        "跟随数据流时不应弹出窗口："
        f"{SelectStepAndParameterDialog.TITLE}"
    )


@pytest.mark.ui_smoke
def test_number_type_allows_initial_value_input(
    global_variables_page: GlobalVariablesPage,
) -> None:
    """数据类型选 Number 后，检查能选中且初始值可输入。"""
    page = global_variables_page
    page.add_variable()
    dropdown = page.open_data_type_dropdown(0)
    dropdown.select("Number")

    current_type = page.type_name(page.rows()[0][page.COL_TYPE])
    assert current_type == "Number", (
        f"数据类型应能选为 Number，实际 {current_type!r}"
    )
    value = str(int(uuid.uuid4().hex[:8], 16))
    page.set_initial_value(0, value)
    assert page.initial_value(0) == value, (
        f"数据类型为 Number 时初始值应可输入，实际 {page.initial_value(0)!r}"
    )


@pytest.mark.ui_smoke
def test_string_type_allows_initial_value_input(
    global_variables_page: GlobalVariablesPage,
) -> None:
    """数据类型选 String 后，检查能选中且初始值可输入。"""
    page = global_variables_page
    page.add_variable()
    dropdown = page.open_data_type_dropdown(0)
    dropdown.select("String")

    current_type = page.type_name(page.rows()[0][page.COL_TYPE])
    assert current_type == "String", (
        f"数据类型应能选为 String，实际 {current_type!r}"
    )
    value = f"s_{uuid.uuid4().hex[:8]}"
    page.set_initial_value(0, value)
    assert page.initial_value(0) == value, (
        f"数据类型为 String 时初始值应可输入，实际 {page.initial_value(0)!r}"
    )




