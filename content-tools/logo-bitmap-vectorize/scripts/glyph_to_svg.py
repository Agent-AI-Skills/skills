"""中文字形 → SVG path（不依赖系统字体的字标基础）。

用法：
  from glyph_to_svg import char_to_paths, glyph_d
  d, w, h = char_to_paths('示例项目', r'C:\Windows\Fonts\STXINWEI.TTF')
  placed = glyph_d('知', font, target_h=44, ox=10, oy=20)  # 逐字放置

坐标 y 向下（SVG 同向）。path 命令字母与坐标间留空格——
粘连接格式（"M807 584L806"）无法按 token 解析，会 float 失败。
"""
from __future__ import annotations

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont


def char_to_paths(text: str, font_path: str, canvas: int = 1024, font_size: int = 780):
    img = Image.new("L", (canvas, canvas), color=255)
    draw = ImageDraw.Draw(img)
    font = ImageFont.truetype(font_path, font_size)
    draw.text((canvas // 2, canvas // 2), text, font=font, fill=0, anchor="mm")
    arr = np.array(img)

    ys, xs = np.where(arr < 128)
    if len(xs) == 0:
        raise ValueError("未渲染出字形")
    x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
    crop = arr[y0 : y1 + 1, x0 : x1 + 1]

    binary = (crop < 128).astype(np.uint8) * 255
    contours, _ = cv2.findContours(binary, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)

    parts = []
    for c in contours:
        if len(c) < 3:
            continue
        pts = c.reshape(-1, 2)
        d = f"M {pts[0][0]} {pts[0][1]}"
        for px, py in pts[1:]:
            d += f" L {px} {py}"
        d += " Z"
        parts.append(d)
    return " ".join(parts), float(x1 - x0 + 1), float(y1 - y0 + 1)


def glyph_width(text: str, font_path: str, target_h: float) -> float:
    _, w, h = char_to_paths(text, font_path)
    return w * (target_h / h)


def glyph_d(text: str, font_path: str, target_h: float, ox: float, oy: float) -> str:
    """渲染字形并放置：包围盒左上角对齐 (ox, oy)，高度缩放到 target_h。"""
    d, w, h = char_to_paths(text, font_path)
    tokens = d.split()
    out = []
    i = 0
    scale = target_h / h
    while i < len(tokens):
        t = tokens[i]
        if t in ("M", "L"):
            x, y = float(tokens[i + 1]), float(tokens[i + 2])
            out.append(f"{t} {ox + x * scale:.2f} {oy + y * scale:.2f}")
            i += 3
        elif t == "Z":
            out.append("Z")
            i += 1
        else:
            out.append(t)
            i += 1
    return " ".join(out)
