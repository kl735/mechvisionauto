# coding: utf-8
"""文档 / 社区 URL 匹配，不启动 Mech-Vision。"""

from utils.browser_helper import urls_match


def test_community_topic_short_link_matches_slug_url() -> None:
    assert urls_match(
        "https://community.mech-mind.com.cn/t/教程概述-3d机器人制导/1587",
        "https://community.mech-mind.com.cn/t/topic/1587",
    )


def test_community_category_matches_latest_view() -> None:
    assert urls_match(
        "https://community.mech-mind.com.cn/c/e997aee7ad94e58cba/5/l/latest",
        "https://community.mech-mind.com.cn/c/e997aee7ad94e58cba/5",
    )


def test_community_category_matches_decoded_slug() -> None:
    assert urls_match(
        "https://community.mech-mind.com.cn/c/问答反馈/5",
        "https://community.mech-mind.com.cn/c/e997aee7ad94e58cba/5",
    )


def test_community_different_topic_does_not_match() -> None:
    assert not urls_match(
        "https://community.mech-mind.com.cn/t/other/1588",
        "https://community.mech-mind.com.cn/t/topic/1587",
    )


def test_english_community_topic_matches_slug_url() -> None:
    assert urls_match(
        "https://community.mech-mind.com/t/tutorial-overview/1002",
        "https://community.mech-mind.com/t/topic/1002",
    )


def test_english_community_category_matches_latest_view() -> None:
    assert urls_match(
        "https://community.mech-mind.com/c/support/8/l/latest",
        "https://community.mech-mind.com/c/support/8",
    )


def test_docs_language_segment_still_matches() -> None:
    assert urls_match(
        "https://docs.mech-mind.net/en/suite-tutorial/2.2.2/index.html",
        "https://docs.mech-mind.net/zh/suite-tutorial/2.2.2/index.html",
    )
