"""OCR 文字识别服务（基于 RapidOCR）。

RapidOCR 首次推理需加载模型（约 2 秒），因此引擎在进程内惰性创建并复用。
"""

from __future__ import annotations

import logging
import os

_ENGINE = None


def get_engine():
    """返回进程内复用的 RapidOCR 引擎；缺少推理后端时抛出带说明的 ImportError。"""
    global _ENGINE
    if _ENGINE is None:
        logging.getLogger("RapidOCR").setLevel(logging.WARNING)
        from rapidocr import RapidOCR

        try:
            _ENGINE = RapidOCR()
        except ImportError as exc:
            raise ImportError(
                "OCR 引擎不可用，请先安装推理后端：pip install -r requirements.txt"
            ) from exc
    return _ENGINE


def normalize_text(text: str) -> str:
    """原样返回识别文本，不修改空白或标点。"""
    return text


def reading_order(boxes, line_gap_ratio: float = 0.6) -> list[list[int]]:
    """把检测框按阅读顺序分组：纵向聚成行（行间有序），行内按横向排序。

    ``line_gap_ratio`` 为判定"同一行"所需的纵向重叠比例（相对于较矮的框）。
    """
    rects = [
        (float(b[:, 1].min()), float(b[:, 1].max()), float(b[:, 0].min()), i)
        for i, b in enumerate(boxes)
    ]
    rects.sort(key=lambda r: r[0])
    lines: list[list[float | list[tuple[float, int]]]] = []
    for top, bottom, left, idx in rects:
        height = max(bottom - top, 1.0)
        for line in lines:
            overlap = min(bottom, line[1]) - max(top, line[0])
            if overlap > line_gap_ratio * min(height, line[1] - line[0]):
                line[0] = min(line[0], top)
                line[1] = max(line[1], bottom)
                line[2].append((left, idx))
                break
        else:
            lines.append([top, bottom, [(left, idx)]])
    lines.sort(key=lambda line: line[0])
    return [[idx for _, idx in sorted(members, key=lambda m: m[0])] for _, _, members in lines]


def upscale(image, factor: float):
    """把小字号截图放大以提高识别率；``factor`` 为 1 时原样返回。"""
    if factor == 1.0:
        return image
    import numpy as np
    from PIL import Image

    if isinstance(image, Image.Image):
        source = image
    elif isinstance(image, (str, bytes, os.PathLike)):
        with Image.open(image) as opened:
            source = opened.convert("RGB")
    else:
        source = Image.fromarray(np.asarray(image))
    return source.resize(
        (round(source.width * factor), round(source.height * factor)), Image.LANCZOS
    )


def _run(image, upscale_factor: float):
    engine = get_engine()
    prepared = upscale(image, upscale_factor)
    try:
        result = engine(prepared)
    except ImportError as exc:
        raise ImportError(
            "OCR 推理后端缺失，请先安装：pip install -r requirements.txt"
        ) from exc
    if result.txts is None or result.boxes is None:
        return []
    lines = reading_order(result.boxes)
    return [
        (normalize_text("".join(result.txts[i] for i in line)), float(min(result.scores[i] for i in line)))
        for line in lines
    ]


def recognize(image, upscale_factor: float = 1.0) -> str:
    """识别图片中的文字，返回归一化后的文本；多行以 ``\\n`` 分隔，无文字返回空串。"""
    return "\n".join(text for text, _ in _run(image, upscale_factor))


def recognize_lines(image, upscale_factor: float = 1.0) -> list[tuple[str, float]]:
    """识别图片中的文字，按阅读顺序返回 ``(行文本, 置信度)``；无文字返回空列表。"""
    return _run(image, upscale_factor)


__all__ = ["get_engine", "normalize_text", "reading_order", "recognize", "recognize_lines", "upscale"]
