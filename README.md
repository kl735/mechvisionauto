# MechvisionAuto

在 Windows 上用 **pytest + pywinauto** 操作 Mech-Vision 桌面界面，结合 Python SDK 校验方案、工程和步骤。部分用例通过 OCR 识别自绘文字，或用 SSIM 比对界面截图和基线图。

[快速开始](#快速开始) · [选择测试范围](#选择测试范围) · [生成测试报告](#生成测试报告) · [准备测试数据](#准备测试数据) · [排查失败](#排查失败)

## 快速开始

### 1. 安装 Python 依赖

准备 Git、Python 3.12 和 Mech-Vision。以下命令使用 Windows PowerShell，已有仓库可跳过前两行。后续命令均在仓库根目录执行。

```powershell
git clone https://github.com/kl735/mechvisionauto.git
cd mechvisionauto
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

先检查基础环境。这组测试不启动 Mech-Vision，也不会清空已有的 Allure 结果：

```powershell
python -m pytest -o addopts= -q tests/test_ui_text.py tests/test_image_similarity.py
```

欢迎页等模块在收集用例时就会导入 `mmind_vision`。它不在 `requirements.txt` 中，请在**当前虚拟环境**安装与 Mech-Vision 版本匹配的 Python SDK，然后用 `python -c "import mmind_vision"` 验证。

### 2. 配置本机路径与语言

确认能手动启动 Mech-Vision 并新建空白方案。在 [config/paths.yaml](config/paths.yaml) 中填写本机路径，在 [config/settings.yaml](config/settings.yaml) 中设置界面语言。切换版本只需修改 `paths.mech_vision_exe`，或用优先级更高的环境变量临时覆盖：

```powershell
$env:MECH_VISION_EXE = "D:\Mech-Vision\mmind_vision.exe"
$env:MECH_UI_LANGUAGE = "zh"
```

语言可选中文 `zh`、英文 `en`、日文 `ja`、韩文 `ko`、德文 `de`、西班牙文 `es`、法文 `fr`、意大利文 `it`、葡萄牙文 `pt`、越南文 `vi`。**先在软件中切换语言，再设置相同的语言代码。** 例如越南语界面使用 `$env:MECH_UI_LANGUAGE = "vi"`。环境变量优先于 YAML，只影响当前 PowerShell 会话及其子进程，不会切换软件语言。

### 3. 运行第一条桌面用例

以下用例打开光源管理的“添加设备”窗口，检查窗口结构与空态文案，不需要连接真实光源。运行时请保持桌面解锁，不操作鼠标和键盘，不在同一桌面并行运行 UI 用例。

```powershell
python -m pytest tests/light_source/test_light_source.py::test_add_light_source_dialog_structure
```

执行结束后，终端会显示结果摘要，原始报告数据写入 `allure-results/`。已有结果可直接跳到[生成测试报告](#生成测试报告)，无需重跑。

## 选择测试范围

不带路径的 `pytest` 只运行 [pytest.ini](pytest.ini) 中 `testpaths` 指定的范围，**不等于全量测试**。建议显式指定路径。下面每条命令独立执行，按需选择。

```powershell
# 只列出用例，不启动应用，也不清空默认报告目录
python -m pytest -o addopts= --collect-only -q tests/accuracy

# 单条用例：打开方案，核对工程和步骤（需先配置欢迎页测试数据）
python -m pytest tests/welcome/test_welcome_page.py::test_VIS_018783

# 按模块和标记筛选
python -m pytest tests/global_variables -m ui_smoke
python -m pytest tests/accuracy -m image_template

# 按名称排除指定用例，并在结束时列出跳过原因
python -m pytest tests/accuracy -rs -k "not (test_VIS_013728 or test_VIS_013729 or test_VIS_013730 or test_VIS_013731)"

# 排除整个欢迎页目录，运行 tests 下其余模块（可能需要设备和测试方案）
python -m pytest tests --ignore=tests/welcome
```

`-m` 按标记筛选，`-k` 按名称关键字筛选。常用标记有 `ui_smoke`（冒烟）、`ui_regression`（回归）、`image_template`（图片比对）、`ocr`（文字识别）和 `device_e2e`（真实设备）。全量运行前先按下文准备数据，再执行 `python -m pytest tests`。

## 生成测试报告

默认参数 `--alluredir=allure-results --clean-alluredir` 会在每次运行前清空 `allure-results/`。这里存放的是 **JSON 和附件，不是网页**。要保留多次运行结果，请使用下方的按批次留档命令。

### Allure：查看步骤、异常和附件

`requirements.txt` 中的 `allure-pytest` 负责采集结果。生成网页还需要 [Allure 2 命令行工具](https://allurereport.org/docs/install-for-windows/) 和 Java。可使用 JDK 17，设置 `JAVA_HOME`，将 Java 和 Allure 的 `bin` 目录加入 `Path`，重新打开 PowerShell 后检查：

```powershell
java -version
allure --version
```

**临时查看**：用已有结果生成报告并打开浏览器。查看完毕后在终端按 `Ctrl+C` 停止服务。

```powershell
allure serve allure-results
```

**保存网页报告**：生成到 `allure-report/`，以后可直接用 `allure open` 再次打开。`--clean` 只清空指定的报告输出目录，不删除原始结果。普通多文件报告不建议直接双击 `index.html`。

```powershell
allure generate allure-results -o allure-report --clean
allure open allure-report
```

**发给同事**：使用支持 `--single-file` 的 Allure 2（本项目验证版本为 2.34.1），生成后只需发送 `artifacts/allure-single/index.html`。分享前请检查截图、工程路径和设备信息。

```powershell
allure generate allure-results --single-file -o artifacts/allure-single --clean
```

<details>
<summary>按时间留档：每次运行保存独立的原始结果和网页报告</summary>

```powershell
$run = "artifacts/runs/$(Get-Date -Format 'yyyyMMdd-HHmmss')"
python -m pytest -o addopts= -v -s -rs tests/accuracy --alluredir="$run/results"
allure generate "$run/results" -o "$run/report"
allure open "$run/report"
```

`-o addopts=` 仅对本次命令取消 `pytest.ini` 的默认附加参数，因此这里显式指定了输出目录。即使用例失败，只要有原始结果，也可以生成报告。

</details>

<details>
<summary>不安装 Java：生成独立 HTML 文件或供 CI 读取的 JUnit XML</summary>

```powershell
python -m pytest -o addopts= -v tests/accuracy --html=artifacts/report.html --self-contained-html --junitxml=artifacts/junit.xml
```

双击 `artifacts/report.html` 即可查看。`pytest-html` 与 Allure 是两套报告，这条命令不会采集 Allure 结果，也不会清空之前的 `allure-results/`。

</details>

## 准备测试数据

只需准备所运行模块的数据。路径配置中相对路径按仓库根目录解析；涉及修改、删除或恢复文件的用例请使用专用测试数据。

<details>
<summary>欢迎页：打开方案、打开工程和最近使用</summary>

在 [config/paths.yaml](config/paths.yaml) 的 `paths.welcome` 下修改这五项。下面是示例，保留文件中的其他字段：

```yaml
  welcome:
    test_vis_file: "D:/测试方案/工程1/工程1.vis"
    test_solution_dir: "D:/测试方案"
    test_solution_path: "."
    not_solution_dir: "D:/普通文件夹"
    open_project_folder: "D:/测试方案/工程1"
```

- `test_vis_file` 是可独立打开的 `.vis` 文件。`test_solution_dir` 是方案根目录，需包含 `.msoln` 和其中声明的各个 `工程名/工程名.vis`。工程名和步骤从文件读取，无需与示例相同。
- `test_solution_path` 是 `test_VIS_018783` 预期的“打开方案”对话框**初始目录**，`.` 表示当前仓库根目录，不会设置对话框路径。若软件记住了上次位置，请核对实际初始目录。
- 应用模板按当前语言的案例资源验证教程入口：`docs_url` 为 `null` 时验证入口不显示；有链接时仍点击并对照 `config/links.yaml` 校验浏览器地址。
- `not_solution_dir` 是存在但不含方案的普通目录。`open_project_folder` 是包含 `.vis`、但本身不是方案的工程目录。

</details>

<details>
<summary>案例库：版本目录、下载和数据恢复</summary>

切换 `paths.mech_vision_exe`（或 `MECH_VISION_EXE`）后重新运行 pytest。测试读取 EXE 文件版本的前三段，统一用于 `/card_info` 的 `version`、快照缓存和卡片版本筛选。`language` 来自 `ui_language` 或 `MECH_UI_LANGUAGE`，应与客户端界面语言一致。

备份、清空、下载校验和恢复使用同一个案例库，按 `library_group.json` 识别，不能仅凭空目录或 `online` 是否存在判断。只检查以下两处：

- `<EXE 所在目录>/resource/vision/solution_library`（实测 2.1.2）。
- `<Windows 公共文档>/Mech-Mind/Mech-Vision-<版本>/resource/solution_library`（实测 2.2.2、2.2.3）。

首次使用请先启动对应版本并初始化案例库。版本无法读取、两处均未初始化或两处都有分组文件、目录与 `SOLUTION_LIBRARY_DIR` 不一致时停止操作，不搜索其他版本。若曾设置旧变量，在 PowerShell 中执行 `Remove-Item Env:SOLUTION_LIBRARY_DIR -ErrorAction SilentlyContinue`。

分组用例需要 `library_group.json`，卡片用例需要 `online/` 中有对应资源。下载和教程跳转需要联网。部分用例会修改分组、删除卡片或清空缓存，首次执行前请备份重要数据。

开启进程隔离时，带 `backup_data` 标记的用例由父进程保护指定资源：分组文件恢复原状，`online` 成功时保留下载结果，失败或超时时回滚。恢复失败会跳过依赖该资源的后续用例。父进程被强制结束或电脑重启后不会自动恢复。

</details>

<details>
<summary>相机、光源、深度学习和误差分析</summary>

- **相机管理与输出信号**：真实设备用例需连接设备，用 `CAMERA_SN` 指定序列号。使用已有方案时，按需设置 `CAMERA_SOLUTION_DIR` 和 `CAMERA_SOLUTION_BACKUP_DIR`，恢复操作可能覆盖测试方案。
- **光源管理**：仅检查窗口结构的用例不需要真实光源，设备交互用例需准备对应设备。
- **深度学习模型包**：`DL_SOLUTION_DIR` 指向包含 `.msoln` 的方案目录。导入用例还需在该目录放置与 `deep_learning.model_package_file` 同名的 `.dlkpack` 文件。
- **误差分析**：图片基线按语言存放在 `tests/accuracy/baselines/<语言代码>/`。比对前确认软件语言、显示缩放和主题与基线环境一致。

</details>

## 排查失败

先看终端或 Allure 中首个失败阶段，再打开 `artifacts/pytest-failures/` 中对应的用例目录。`failure.txt` 记录异常堆栈，`summary.txt` 记录窗口采集情况。窗口仍可访问时，还会尝试保存截图和 UIA 控件树，并附加到 Allure。

- `ERROR at setup`：先检查软件语言、方案路径和设备等前置条件。
- `FAILED`：核对断言和实际界面。误差分析图片比对失败时，查看 `artifacts/ssim-mismatches/` 中的实测图和差异图。
- `ERROR at teardown`：检查是否有弹窗阻止清理，或测试文件仍被占用。
- `SKIPPED`：用 `-rs` 查看跳过原因，区分用例主动跳过和依赖数据未恢复。

**硬超时**：默认每条隔离 UI 用例有 360 秒，包含启动、前置、执行和清理。超时后父进程终止本条用例的进程组，记录失败并继续调度。强制终止时可能没有现场截图。可用 `--ui-timeout=600` 调整默认值，单独标记的 `hard_timeout` 优先。`--ui-timeout=0` 会同时关闭进程隔离和父进程数据保护，仅建议在使用专用数据调试时使用。

## 维护与扩展

- [tests/](tests/)：按功能模块组织测试用例和夹具。
- [pages/](pages/)：通过 Page Object 封装窗口、菜单、弹窗与控件操作。
- [控件定位](config/locators/ui_locators.yaml) · [多语言文案](config/expectations/ui_texts.yaml) · [文档与下载链接](config/links.yaml)。
- [core/](core/)、[test_support/](test_support/)、[services/](services/)、[utils/](utils/)：分别负责应用与配置、测试流程、SDK 调用和通用工具。

进一步阅读：[项目结构](docs/项目结构.md) · [UI 定位配置规范](docs/UI定位配置规范.md)
