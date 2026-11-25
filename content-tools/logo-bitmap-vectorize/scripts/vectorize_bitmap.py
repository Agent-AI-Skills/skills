"""把用户选定的 Logo 位图（印章/手绘双色稿）矢量化为 SVG。

用法：
  python vectorize_bitmap.py --src IMG.png --out OUT.svg [--up 6] [--eps 0.4] \
      [--min-area 90] [--red "#E02020"] [--black "#1a1a1a"]

双层分色模板（红层=印章体/主色块，黑层=墨字/文字行；白文为红层 evenodd 镂空）。
其它配色改 colorize() 的两个掩码阈值。参数依据见 SKILL.md 第 3 节。
"""
from __future__ import annotations

import argparse

import cv2
import numpy as np


def trace_points(mask: np.ndarray, min_area: int, eps: float):
    contours, _ = cv2.findContours(mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    kept = []
    for c in contours:
        if cv2.contourArea(c) < min_area:
            continue
        ap = cv2.approxPolyDP(c, eps, True)
        pts = ap.reshape(-1, 2)
        if len(pts) >= 3:
            kept.append(pts)
    return kept


def build_path(contours, ox: int, oy: int, up: int) -> str:
    parts = []
    for pts in contours:
        s = (pts - np.array([ox, oy])) / up
        d = f"M {s[0][0]:.2f} {s[0][1]:.2f}"
        for px, py in s[1:]:
            d += f" L {px:.2f} {py:.2f}"
        d += " Z"
        parts.append(d)
    return " ".join(parts)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--up", type=int, default=6)
    ap.add_argument("--eps", type=float, default=0.4)
    ap.add_argument("--min-area", type=int, default=90)
    ap.add_argument("--red", default="#E02020")
    ap.add_argument("--black", default="#1a1a1a")
    a = ap.parse_args()

    src = cv2.imread(a.src, cv2.IMREAD_COLOR)
    assert src is not None, f"源图读取失败: {a.src}"
    h, w = src.shape[:2]
    img = cv2.resize(src, (w * a.up, h * a.up), interpolation=cv2.INTER_CUBIC)
    img = cv2.GaussianBlur(img, (5, 5), 0)

    b = img[..., 0].astype(int)
    g = img[..., 1].astype(int)
    r = img[..., 2].astype(int)
    mx = np.maximum(np.maximum(b, g), r)

    red = ((r > 110) & (r - np.maximum(g, b) > 45)).astype(np.uint8) * 255
    black = (mx < 115).astype(np.uint8) * 255
    k = np.ones((3, 3), np.uint8)
    red = cv2.morphologyEx(red, cv2.MORPH_OPEN, k)
    black = cv2.morphologyEx(black, cv2.MORPH_OPEN, k)

    red_cs = trace_points(red, a.min_area, a.eps)
    blk_cs = trace_points(black, a.min_area, a.eps)
    assert red_cs and blk_cs, "分色失败：某层无轮廓，调阈值"

    all_pts = np.vstack(red_cs + blk_cs)
    px0, py0 = all_pts.min(axis=0)
    px1, py1 = all_pts.max(axis=0)
    pad = 6 * a.up
    px0, py0 = max(0, px0 - pad), max(0, py0 - pad)

    red_d = build_path(red_cs, px0, py0, a.up)
    blk_d = build_path(blk_cs, px0, py0, a.up)
    vw, vh = (px1 - px0) / a.up, (py1 - py0) / a.up

    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {vw:.0f} {vh:.0f}">\n'
        f'  <path d="{red_d}" fill="{a.red}" fill-rule="evenodd"/>\n'
        f'  <path d="{blk_d}" fill="{a.black}" fill-rule="evenodd"/>\n'
        f'</svg>\n'
    )
    with open(a.out, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"SVG: {a.out}  viewBox=0 0 {vw:.0f} {vh:.0f}")


if __name__ == "__main__":
    main()
