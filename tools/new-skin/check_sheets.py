"""体检生成拼图：背景污染（非白底）与格子数不符。

原理：
  1. 格间空白带（列/行之间的 gutter）必须几乎全白 —— 模型若画成 2x2 而不是 3x2，
     本该是空白的位置会出现角色像素，直接命中；
  2. 每格四周 4px 边框必须几乎全白 —— 窗框 / 蓝天 / 地面这类背景会贴到格子边缘。

用法：
    python tools/new-skin/check_sheets.py [生成目录]
    默认查 .workbuddy/newskin/generated/<skin>/，用 --skin 指定形象。
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from build_sheets import GROUPS          # noqa: E402  组名 -> (素材目录, 帧数, 列, 行)
from pngutil import read_png             # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def white_frac(pixels):
    """给定 [(r,g,b,a), ...]，返回接近白的像素比例（含透明）。"""
    if not pixels:
        return 1.0
    ok = sum(1 for r, g, b, a in pixels if a == 0 or min(r, g, b) >= 243)
    return ok / len(pixels)


def check(path, cols, rows):
    w, h, im = read_png(path)
    cw, ch = w // cols, h // rows
    problems = []

    # 列间空白带
    for c in range(1, cols):
        x = c * cw
        band = [im[y][4 * (x + dx):4 * (x + dx) + 4] for y in range(0, h, 3)
                for dx in (-3, -2, -1, 0, 1, 2, 3)]
        f = white_frac([tuple(p) for p in band])
        if f < 0.98:
            problems.append("列 gutter x=%d 白率 %.1f%%（画出格了 / 格子数不对）" % (x, f * 100))
    # 行间空白带
    for r in range(1, rows):
        y = r * ch
        band = [im[y + dy][4 * x:4 * x + 4] for x in range(0, w, 3)
                for dy in (-3, -2, -1, 0, 1, 2, 3)]
        f = white_frac([tuple(p) for p in band])
        if f < 0.98:
            problems.append("行 gutter y=%d 白率 %.1f%%（画出格了 / 格子数不对）" % (y, f * 100))

    # 每格四周边框
    for r in range(rows):
        for c in range(cols):
            x0, y0 = c * cw, r * ch
            ring = []
            for x in range(x0, x0 + cw):
                for dy in (0, 1, 2, 3, ch - 4, ch - 3, ch - 2, ch - 1):
                    ring.append(tuple(im[y0 + dy][4 * x:4 * x + 4]))
            for y in range(y0, y0 + ch):
                for dx in (0, 1, 2, 3, cw - 4, cw - 3, cw - 2, cw - 1):
                    ring.append(tuple(im[y][4 * (x0 + dx):4 * (x0 + dx) + 4]))
            f = white_frac(ring)
            if f < 0.90:
                problems.append("第 %d 行第 %d 列边框白率 %.1f%%（背景污染）" % (r + 1, c + 1, f * 100))
    return problems


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("gen", nargs="?", help="生成目录（默认 .workbuddy/newskin/generated/<skin>）")
    ap.add_argument("--skin", default="dragon")
    args = ap.parse_args()

    gen = args.gen or os.path.join(ROOT, ".workbuddy", "newskin", "generated", args.skin)
    bad = []
    for name, (_rel, _cnt, cols, rows) in GROUPS.items():
        p = os.path.join(gen, name + ".png")
        if not os.path.exists(p):
            print("MISSING", name)
            bad.append(name)
            continue
        problems = check(p, cols, rows)
        if problems:
            bad.append(name)
            print("BAD ", name)
            for s in problems:
                print("      ", s)
        else:
            print("ok  ", name)
    print("\n需要重生成：%s" % (", ".join(bad) if bad else "无"))
    if bad:
        sys.exit(1)


if __name__ == "__main__":
    main()
