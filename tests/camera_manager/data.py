# coding: utf-8
"""2D 相机管理测试使用的固定资源与环境配置。"""

from __future__ import annotations

from core.path_config import load_paths
from core.settings_config import load_settings


_CAMERA_PATHS = load_paths().camera
SOLUTION_DIR = _CAMERA_PATHS.solution_dir
SOLUTION_BACKUP_DIR = _CAMERA_PATHS.solution_backup_dir
PROJECT_NAME = "工程1"
CAMERA_SN = load_settings().camera.serial_number
CONNECT_TIMEOUT = 30
EMPTY_CAMERA_LIST_TEXT = "暂无相机，请添加"
