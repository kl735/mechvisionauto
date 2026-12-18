"""图片控件截图只允许补偿横纵各一像素的整体偏移。"""

import pytest
from PIL import Image, ImageDraw

from utils.image_similarity import structural_similarity


def _icon(dx=0, dy=0):
    image = Image.new("RGB", (50, 50), "black")
    draw = ImageDraw.Draw(image)
    draw.rectangle((9 + dx, 9 + dy, 40 + dx, 40 + dy), outline="white", width=2)
    return image


@pytest.mark.parametrize("dx,dy", [(0, -1), (0, 1), (-1, 0), (1, 0), (1, -1)])
def test_pixel_alignment_is_opt_in(dx, dy):
    base, actual = _icon(), _icon(dx, dy)
    assert structural_similarity(actual, base)[0] < 0.95
    score, diff = structural_similarity(actual, base, align_one_pixel=True)
    assert score == pytest.approx(1)
    assert diff.size == base.size
    assert diff.getbbox() is None


@pytest.mark.parametrize("dx,dy", [(2, 0), (-2, 0), (0, 2), (0, -2)])
def test_alignment_rejects_other_shifts(dx, dy):
    score, diff = structural_similarity(_icon(dx, dy), _icon(), align_one_pixel=True)
    assert score < 0.95
    assert diff.getbbox() is not None


def test_alignment_keeps_content_changes_visible():
    actual = _icon(dy=1)
    ImageDraw.Draw(actual).rectangle((18, 18, 32, 32), fill="white")
    score, diff = structural_similarity(actual, _icon(), align_one_pixel=True)
    assert score < 0.95
    assert diff.getpixel((25, 25)) == 255
