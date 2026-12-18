# coding: utf-8
"""外部浏览器窗口查询与文档 URL 等待。"""

from __future__ import annotations

import time
from urllib.parse import urlparse, urlunparse

import win32con  # pyright: ignore[reportMissingModuleSource]
import win32gui  # pyright: ignore[reportMissingModuleSource]
from pywinauto import Application

from utils.window_helper import wait_window_hidden



BROWSER_WINDOW_CLASSES = {
    "Chrome_WidgetWin_1",  # Chrome、Edge
    "MozillaWindowClass",  # Firefox
}


def visible_browser_windows() -> list[int]:
    """返回当前可见的浏览器顶层窗口句柄。"""
    handles: list[int] = []

    def collect(hwnd: int, _: object) -> bool:
        if (
            win32gui.IsWindowVisible(hwnd)
            and win32gui.GetClassName(hwnd) in BROWSER_WINDOW_CLASSES
        ):
            handles.append(hwnd)
        return True

    win32gui.EnumWindows(collect, None)
    return handles


def browser_url(hwnd: int, host: str) -> str:
    """通过 UIA 读取浏览器地址栏中匹配指定站点的 URL。"""
    expected_host = host.lower()
    try:
        browser = Application(backend="uia").connect(handle=hwnd)
        window = browser.window(handle=hwnd)
        for edit in window.descendants(control_type="Edit"):
            try:
                value = (edit.get_value() or "").strip()
            except Exception:
                continue
            if expected_host not in value.lower():
                continue
            if not value.startswith(("http://", "https://")):
                value = f"https://{value}"
            return value
    except Exception:
        return ""
    return ""


def normalize_docs_url(url: str) -> str:
    """去掉 query、fragment 和末尾斜杠，统一为 https host+path。"""
    text = (url or "").strip()
    if not text:
        return ""
    if not text.startswith(("http://", "https://")):
        text = f"https://{text}"
    parsed = urlparse(text)
    path = parsed.path.rstrip("/")
    return urlunparse(("https", parsed.netloc.lower(), path, "", "", ""))


_DOC_LANGS = {"zh", "en", "ja", "ko", "de", "fr", "es", "it", "pt", "vi"}


def _canonical_community_parts(parts: list[str]) -> list[str]:
    """Discourse 主题/分类短链与重定向后的 slug 路径视为同一页。"""
    if len(parts) >= 2 and parts[0] == "t":
        topic_id = next((part for part in parts[1:] if part.isdigit()), "")
        if topic_id:
            return ["t", topic_id]
    if len(parts) >= 3 and parts[0] == "c" and parts[2].isdigit():
        return ["c", parts[2]]
    return parts


def _canonical_doc(url: str) -> tuple[str, str]:
    """忽略文档语言段，并把梅卡曼德国际站和中国站看成同一站点。"""
    parsed = urlparse(normalize_docs_url(url))
    host = parsed.netloc.lower().removesuffix(".cn")
    if host.startswith("docs.mech-mind."):
        host = "docs.mech-mind"
    elif host.startswith("community.mech-mind."):
        host = "community.mech-mind"
    parts = [part for part in parsed.path.split("/") if part]
    if parts and parts[0] in _DOC_LANGS:
        parts = parts[1:]
    if host == "community.mech-mind":
        parts = _canonical_community_parts(parts)
    return host, "/".join(parts)


def urls_match(actual: str, expected: str) -> bool:
    """判断实际 URL 是否与期望文档地址指向同一页面。"""
    actual_norm = normalize_docs_url(actual)
    expected_norm = normalize_docs_url(expected)
    if not actual_norm or not expected_norm:
        return False
    if actual_norm == expected_norm:
        return True
    if _canonical_doc(actual_norm) == _canonical_doc(expected_norm):
        return True
    if not urlparse(expected_norm).path:
        return False
    return actual_norm.endswith(expected_norm) or expected_norm.endswith(
        actual_norm
    )


def wait_for_docs_url(
    expected_url: str,
    timeout: float = 20,
) -> tuple[int, str, str]:
    """等待任一浏览器打开期望的文档 URL。"""
    expected_host = "mech-mind"
    deadline = time.monotonic() + timeout
    last_titles: list[str] = []
    last_urls: list[str] = []
    while time.monotonic() < deadline:
        last_titles = []
        last_urls = []
        for hwnd in visible_browser_windows():
            title = win32gui.GetWindowText(hwnd)
            last_titles.append(title)
            url = browser_url(hwnd, host=expected_host)
            last_urls.append(url)
            if urls_match(url, expected_url):
                return hwnd, title, url
        time.sleep(0.2)
    raise TimeoutError(
        f"{timeout} 秒内未打开期望文档：{expected_url}；"
        f"当前浏览器标题：{last_titles}；"
        f"当前浏览器 URL：{last_urls}"
    )


def wait_for_docs_url_containing(
    path_part: str,
    timeout: float = 20,
    *,
    host: str,
) -> tuple[int, str, str]:
    """等待任一浏览器打开 host 匹配且路径包含指定片段的文档。"""
    deadline = time.monotonic() + timeout
    last_urls: list[str] = []
    while time.monotonic() < deadline:
        last_urls = []
        for hwnd in visible_browser_windows():
            title = win32gui.GetWindowText(hwnd)
            url = browser_url(hwnd, host=host)
            last_urls.append(url or title)
            if host.lower() in url.lower() and path_part in url:
                return hwnd, title, url
        time.sleep(0.2)
    raise TimeoutError(
        f"{timeout} 秒内未打开包含 {path_part!r} 的文档；"
        f"当前浏览器：{last_urls}"
    )


def close_browser_window(hwnd: int, timeout: float = 10) -> None:
    """关闭指定浏览器窗口。"""
    try:
        Application(backend="uia").connect(handle=hwnd).window(
            handle=hwnd
        ).close()
    except Exception:
        win32gui.PostMessage(hwnd, win32con.WM_CLOSE, 0, 0)
    wait_window_hidden(hwnd, timeout=timeout)
