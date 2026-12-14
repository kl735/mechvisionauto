# UI 定位配置规范

## 文件约定

全仓库只使用 `config/locators/ui_locators.yaml` 保存静态 UIA 定位属性。

- YAML 保存稳定的窗口和控件属性。
- Page Object 保存等待、点击、业务流程和动态控件处理。
- 测试只调用 Page Object，不直接读取 YAML。

## 结构

```yaml
schema_version: 1
vars:
  shared_prefix: example
pages:
  page_id:
    vars:
      control_prefix: ${vars.shared_prefix}.frame
    locators:
      locator_id:
        auto_id: ${page.vars.control_prefix}.button
        control_type: Button
        title: 确认
```

`page_id` 和 `locator_id` 使用 `snake_case`，应表达业务语义而不是控件实现细节。

## 支持的定位字段

每个定位器只能使用以下 pywinauto `child_window()` 字段：

- `auto_id`
- `control_type`
- `title`
- `title_re`
- `class_name`
- `found_index`

禁止保存坐标、鼠标动作、键盘动作、等待时间和断言。这些属于 Page Object 或测试逻辑。

## 变量

- `${vars.name}` 引用根级共享变量。
- `${page.vars.name}` 引用当前页面变量。
- `{name}` 是 Page 调用 `LocatorConfig` 时传入的运行时变量。

变量缺失、循环引用或运行时值缺失都会抛出 `LocatorConfigurationError`。

## 多候选回退

UI 文案因中英文或版本不同而变化时使用 `any_of`：

```yaml
confirm_button:
  any_of:
    - title: 确定
      control_type: Button
    - title: OK
      control_type: Button
```

`LocatorConfig` 按声明顺序探测候选定位。全部失败时抛出 `LocatorNotFoundError`，异常中包含页面、定位器 ID 与候选条件。

## 适用范围

适合配置：

- AutomationId、窗口标题、ClassName、ControlType 稳定的控件。
- Page 内固定入口按钮、标签和对话框根节点。

继续留在 Python 的场景：

- 表格按行列或名称动态查找。
- `descendants()` 后的过滤、排序与状态判断。
- 自绘控件的相对坐标热区。
- OCR、模板匹配和截图基线。

## 使用方式

```python
from core.locator_config import LocatorConfig

locators = LocatorConfig()
button = locators.resolve(window, "welcome", "open_solution")
button.wait("exists visible enabled", timeout=10)
button.invoke()
```
