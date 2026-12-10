# coding: utf-8
"""2D 相机管理测试的 pytest fixture。"""

from __future__ import annotations

import pytest

from pages.camera.manager_page import CameraManagerPage
from pages.main_window_page import MainWindowPage
from test_support.application import open_main_page, start_mech_vision

from .support import (
    BlankCameraSolution,
    close_opened_camera_manager,
    create_blank_solution,
    discard_current_solution,
    ensure_no_camera,
    open_camera_solution,
    restore_camera_solution,
)


@pytest.fixture
def mech_app():
    """为每条相机管理用例独立启动并清理 Mech-Vision。"""
    app = start_mech_vision()
    try:
        yield app
    finally:
        app.close()


@pytest.fixture
def main_page(mech_app) -> MainWindowPage:
    """新建空白方案并返回本用例所属的主窗口。"""
    return open_main_page(mech_app)


@pytest.fixture
def blank_camera_solution(
    main_page: MainWindowPage,
) -> BlankCameraSolution:
    """提供无相机的临时方案及已打开的相机管理窗口。"""
    close_opened_camera_manager(main_page)
    discard_current_solution(main_page)
    create_blank_solution(main_page)
    main_page.focus()
    page = main_page.title_bar.open_camera_manager()
    try:
        ensure_no_camera(page)
        yield BlankCameraSolution(main_page, page)
    finally:
        close_opened_camera_manager(main_page)
        discard_current_solution(main_page)


@pytest.fixture
def camera_solution(
    main_page: MainWindowPage,
) -> BlankCameraSolution:
    """提供已打开已有方案的相机管理窗口。"""
    close_opened_camera_manager(main_page)
    discard_current_solution(main_page)
    restore_camera_solution()
    open_camera_solution(main_page)
    main_page.focus()
    page = main_page.title_bar.open_camera_manager()
    try:
        yield BlankCameraSolution(main_page, page)
    finally:
        close_opened_camera_manager(main_page)
        discard_current_solution(main_page)


@pytest.fixture
def camera_solution_main_page(
    main_page: MainWindowPage,
) -> MainWindowPage:
    """提供已加载已有方案的主窗口。"""
    close_opened_camera_manager(main_page)
    discard_current_solution(main_page)
    open_camera_solution(main_page)
    main_page.focus()
    try:
        yield main_page
    finally:
        main_page.stop_project()
        discard_current_solution(main_page)


@pytest.fixture
def camera_page(main_page: MainWindowPage) -> CameraManagerPage:
    """在新建空白方案中打开 2D 相机管理窗口。"""
    close_opened_camera_manager(main_page)
    discard_current_solution(main_page)
    create_blank_solution(main_page)
    main_page.focus()
    page = main_page.title_bar.open_camera_manager()
    try:
        yield page
    finally:
        close_opened_camera_manager(main_page)
        discard_current_solution(main_page)
