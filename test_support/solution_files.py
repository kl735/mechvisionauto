"""从磁盘读取方案的工程和顶层步骤，独立于 UI 和运行中的 SDK。"""

import json
from pathlib import Path

import cbor2


def read_vis_step_names(vis_file: Path) -> list[str]:
    """读取 CBOR 工程中的步骤实例名，保留空工程和重复名称。"""
    if not vis_file.is_file():
        raise FileNotFoundError(f"测试工程文件不存在：{vis_file}")
    try:
        with vis_file.open("rb") as stream:
            data = cbor2.load(stream)
    except (cbor2.CBORDecodeError, EOFError) as exc:
        raise ValueError(f"无法解析 CBOR 工程文件：{vis_file}") from exc

    steps = data.get("steps") if isinstance(data, dict) else None
    if not isinstance(steps, list):
        raise ValueError(f"工程文件缺少有效的 steps 列表：{vis_file}")
    names = []
    for index, step in enumerate(steps):
        name = step.get("objectName") if isinstance(step, dict) else None
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"{vis_file} 中 steps[{index}].objectName 无效")
        names.append(name)
    return names


def read_solution_steps(solution_dir: Path) -> dict[str, list[str]]:
    """按 .msoln 声明读取各工程，忽略方案目录中未被引用的文件夹。"""
    if not solution_dir.is_dir():
        raise FileNotFoundError(f"测试方案目录不存在：{solution_dir}")
    manifest = solution_dir / ".msoln"
    if not manifest.is_file():
        raise FileNotFoundError(f"测试方案文件不存在：{manifest}")
    try:
        data = json.loads(manifest.read_text(encoding="utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"无法解析测试方案文件：{manifest}") from exc

    projects = data.get("vis_projects") if isinstance(data, dict) else None
    if not isinstance(projects, (dict, list)) or not projects:
        raise ValueError(f"方案中没有有效的 vis_projects：{manifest}")
    result = {}
    for project in projects:
        name = project.get("name") if isinstance(project, dict) else project
        if not isinstance(name, str) or not name.strip() or name in result:
            raise ValueError(f"{manifest} 中的工程名无效或重复：{name!r}")
        result[name] = read_vis_step_names(solution_dir / name / f"{name}.vis")
    return result
