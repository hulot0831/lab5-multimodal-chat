# -*- coding: utf-8 -*-
"""视觉工具集：裁剪放大、网格定位、图像增强。坐标统一使用 0~1000 归一化。"""
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter


def _to_px(bbox, w, h):
    """归一化 bbox [x1, y1, x2, y2] -> 像素坐标，并做越界与最小尺寸保护。"""
    if not isinstance(bbox, (list, tuple)) or len(bbox) != 4:
        raise ValueError("bbox 必须是 [x1, y1, x2, y2] 四个数字")
    try:
        values = [float(v) for v in bbox]
    except (TypeError, ValueError):
        raise ValueError("bbox 坐标必须是数字")
    x1, y1, x2, y2 = [max(0, min(1000, v)) for v in values]
    if x2 <= x1 or y2 <= y1:
        raise ValueError("bbox 非法：x2 必须大于 x1，y2 必须大于 y1")
    px = [int(x1 / 1000 * w), int(y1 / 1000 * h), int(x2 / 1000 * w), int(y2 / 1000 * h)]
    if px[2] - px[0] < 8 or px[3] - px[1] < 8:
        raise ValueError("bbox 过小，无法裁剪")
    return px


def crop_zoom(img, bbox, scale=2.0, min_side=448, max_side=1280, context=1.0):
    """裁剪 bbox 区域并放大，保证短边不小于 min_side，同时限制长边避免超大图。

    小模型的 bbox 往往偏紧或略有偏移，因此默认向外扩展 context 倍 bbox 尺寸作为上下文，
    避免目标文字被裁掉。
    """
    if not isinstance(img, Image.Image):
        raise ValueError("输入不是 PIL 图像")
    px = _to_px(bbox, img.width, img.height)
    pad_x = int((px[2] - px[0]) * context)
    pad_y = int((px[3] - px[1]) * context)
    x1 = max(0, px[0] - pad_x)
    y1 = max(0, px[1] - pad_y)
    x2 = min(img.width, px[2] + pad_x)
    y2 = min(img.height, px[3] + pad_y)
    region = img.crop([x1, y1, x2, y2])
    ratio = max(float(scale), min_side / max(min(region.width, region.height), 1))
    # 极端宽高比时限制长边，避免 6000+ 像素图像拖慢推理
    if max(region.width, region.height) * ratio > max_side:
        ratio = max_side / max(region.width, region.height)
    ratio = max(ratio, 0.5)
    new_size = (max(1, int(region.width * ratio)), max(1, int(region.height * ratio)))
    return region.resize(new_size, Image.Resampling.LANCZOS)


def grid_overlay(img, step=10):
    """叠加 0~1000 归一化坐标网格，帮助模型给出更准的 bbox。"""
    if not isinstance(img, Image.Image):
        raise ValueError("输入不是 PIL 图像")
    try:
        step = int(step)
    except (TypeError, ValueError):
        raise ValueError("step 必须是整数")
    if step < 5 or step > 250:
        raise ValueError("step 需在 5~250 之间")
    canvas = img.copy()
    draw = ImageDraw.Draw(canvas)
    w, h = canvas.size
    for i in range(0, 1001, step):
        x = int(i / 1000 * w)
        y = int(i / 1000 * h)
        draw.line([(x, 0), (x, h)], fill=(255, 0, 0), width=1)
        draw.line([(0, y), (w, y)], fill=(0, 0, 255), width=1)
        if i % (step * 2) == 0:
            draw.text((x + 2, 2), str(i), fill=(255, 0, 0))
            draw.text((2, y + 2), str(i), fill=(0, 0, 255))
    return canvas


def enhance(img, sharpness=1.6, contrast=1.2):
    """锐化 + 对比度增强，提升文字与边缘清晰度。"""
    if not isinstance(img, Image.Image):
        raise ValueError("输入不是 PIL 图像")
    sharpness = max(0.5, min(3.0, float(sharpness)))
    contrast = max(0.5, min(3.0, float(contrast)))
    out = img.filter(ImageFilter.SHARPEN)
    out = ImageEnhance.Sharpness(out).enhance(sharpness)
    out = ImageEnhance.Contrast(out).enhance(contrast)
    return out


TOOLS = {
    "crop_zoom": crop_zoom,
    "grid_overlay": grid_overlay,
    "enhance": enhance,
}
