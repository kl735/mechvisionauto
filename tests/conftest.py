"""为桌面 UI 用例注册独立进程硬超时；普通单元测试仍由 pytest 直接执行。"""

import pytest

from test_support.ui_timeout import pytest_addoption, pytest_configure, pytest_runtestloop

__all__ = ["pytest_addoption", "pytest_configure", "pytest_runtestloop"]


def pytest_itemcollected(item):
    """仅操作已保存相机方案的夹具需要快照；空白方案无需复制整个工程。"""
    if {"camera_solution", "camera_solution_main_page"}.intersection(getattr(item, "fixturenames", ())):
        item.add_marker(pytest.mark.backup_data("camera_solution"))
