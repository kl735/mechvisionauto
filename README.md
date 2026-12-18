# MechvisionAuto

Mech-Vision 桌面端自动化测试框架。在 Windows 上用 **pytest + pywinauto** 操作真实的 Qt 界面，结合 Mech-Vision Python SDK 验证方案、工程和步骤。支持中文、英文、日文和韩文界面。

测试覆盖欢迎页与案例库、2D 相机管理与输出信号、光源管理、全局变量、深度学习模型包管理和精度误差分析。除控件状态和文案外，部分用例还会通过 OCR 读取自绘文本，或用结构相似性（SSIM）比对截图。

## 快速开始

### 1. 安装依赖

在 Windows 上安装 Python 3.12，然后在 PowerShell 中执行：

```powershell
git clone https://github.com/kl735/mechvisionauto.git
cd mechvisionauto
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

先运行不启动 Mech-Vision 的配置和图像比对测试，检查基础环境：

```powershell
python -m pytest -o addopts= -q tests/test_ui_text.py tests/test_image_similarity.py
```

### 2. 配置 Mech-Vision

安装 Mech-Vision，并确认能手动打开和新建空白方案。将下方示例路径替换为本机的实际路径：

```powershell
$env:MECH_VISION_EXE = "D:\Mech-Vision\mmind_vision.exe"
$env:MECH_UI_LANGUAGE = "zh"
```

`MECH_UI_LANGUAGE` 可选 `zh`、`en`、`ja`、`ko`。它只决定测试读取哪种语言的控件名和预期文案，**不会切换软件界面语言**。两者必须一致。

环境变量优先于 [路径配置](config/paths.yaml) 和 [运行设置](config/settings.yaml)。以上设置仅在当前 PowerShell 会话中生效。

### 3. 运行第一条桌面用例

下面的用例打开光源管理中的“添加设备”窗口，检查窗口结构与空态文案，不需要连接真实光源。

```powershell
python -m pytest tests/light_source/test_light_source.py::test_add_light_source_dialog_structure
```

运行期间保持桌面解锁，避免操作鼠标和键盘。不要在同一桌面并行运行多条 UI 用例。

## 选择测试范围

直接执行 `pytest` 时，只会收集 [pytest.ini](pytest.ini) 中 `testpaths` 指定的模块。建议显式指定目录或用例名：

```powershell
# 查看光源管理模块有哪些用例，不启动应用
python -m pytest -o addopts= --collect-only -q tests/light_source

# 运行全局变量模块的冒烟测试
python -m pytest tests/global_variables -m ui_smoke

# 运行误差分析模块的图片比对测试
python -m pytest tests/accuracy -m image_template
```

常用标记还有 `ui_regression`（回归流程）、`device_e2e`（真实设备）和 `ocr`（文字识别）。完整列表见 [pytest.ini](pytest.ini)。

### 按需准备测试数据

- **SDK**：相机管理、深度学习模型包管理等模块会导入 `mmind_vision`。它不在 `requirements.txt` 中，需要单独安装与 Mech-Vision 版本匹配的 Python SDK。可执行 `python -c "import mmind_vision"` 检查。
- **相机**：真实设备用例通过 `CAMERA_SN` 指定序列号。已有方案相关用例还需要 `CAMERA_SOLUTION_DIR` 和 `CAMERA_SOLUTION_BACKUP_DIR`。恢复备份会覆盖测试方案目录，请使用专用副本。
- **深度学习**：`DL_SOLUTION_DIR` 指向包含 `.msoln` 的方案目录。导入用例还要求该目录下有与 `deep_learning.model_package_file` 同名的 `.dlkpack` 文件。
- **案例库**：`SOLUTION_LIBRARY_DIR` 指定案例库路径。带 `solution_library_download` 标记的用例会清空 `online` 目录再下载，请先备份。

## 查看结果与排查失败

默认运行会在写入 `allure-results/` 前清空该目录。需要保留上次结果时，先备份或通过 `-o addopts=` 暂停默认报告参数。安装 Allure CLI 后，可在本地查看报告：

```powershell
allure serve allure-results
```

失败时优先查看 `artifacts/pytest-failures/` 下对应的用例目录。`failure.txt` 记录调用栈，`summary.txt` 记录窗口采集情况；若窗口仍可访问，还会保存截图和 UIA 控件树。

- `ERROR at setup`：先检查软件语言、方案路径和设备等前置条件。
- `FAILED`：查看测试步骤的首个异常，核对预期值与实机控件属性。
- `ERROR at teardown`：检查是否有模态弹窗阻止窗口关闭。同一用例也出现 `FAILED` 时，先排查测试步骤的失败。

## 维护与扩展

- [tests/](tests/)：按功能模块组织测试用例和夹具。
- [pages/](pages/)：通过 Page Object 封装窗口、菜单、弹窗与控件操作。
- [config/locators/ui_locators.yaml](config/locators/ui_locators.yaml)：维护控件定位条件。
- [config/expectations/ui_texts.yaml](config/expectations/ui_texts.yaml)：维护四种语言的控件名称和断言文案。
- [core/](core/)、[test_support/](test_support/)、[services/](services/)、[utils/](utils/)：分别负责应用与配置、测试流程、SDK 调用和通用工具。

进一步阅读：[项目结构](docs/项目结构.md) · [UI 定位配置规范](docs/UI定位配置规范.md)
