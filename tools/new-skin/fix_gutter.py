"""剪掉拼图里骑在格线上的像素（角色越界残影），让切帧不串格。

原理：
  骑线像素必然属于某一个角色 —— 比较它在格线两侧的连续深度，
  深的一侧是本体，浅的一侧是越界出来的残影，把浅的那侧剪掉。
  剪完复查，仍有骑线就再剪一轮（残影中间可能有白缝，一轮剪不净）。

用法：
    python tools/new-skin/fix_gutter.py --gen .workbuddy/newskin/generated/dragon [--rounds 4]
    原地覆盖；建议先备份或用 --out 输出到别的目录。
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from build_sheets import GROUPS          # noqa: E402
from pngutil import read_png, write_png  # noqa: E402

MAX_DEPTH = 80          # 单侧搜索上限（px）


def dark(p):
    r, g, b, a = p
    return a > 8 and min(r, g, b) < 243


def px(rows, x, y):
    return tuple(rows[y][4 * x:4 * x + 4])


def clear(rows, x, y):
    rows[y][4 * x:4 * x + 4] = b'\x00\x00\x00\x00'


def fix_horizontal(rows, w, h, y):
    """处理 y 处的水平格线，返回本轮剪掉的像素数。"""
    removed = 0
    skipped = 0
    for x in range(w):
        if not (dark(px(rows, x, y - 1)) and dark(px(rows, x, y))):
            continue
        up = 0
        while up < MAX_DEPTH and y - 1 - up >= 0 and dark(px(rows, x, y - 1 - up)):
            up += 1
        dn = 0
        while dn < MAX_DEPTH and y + dn < h and dark(px(rows, x, y + dn)):
            dn += 1
        if up >= dn:            # 本体在线上方：剪下方的残影
            if dn > 24:         # 两侧都深 = 两个角色真叠在一起，剪不动，报告出来
                skipped += 1
                continue
            for k in range(dn):
                clear(rows, x, y + k)
                removed += 1
        else:                   # 本体在线下方：剪上方的残影
            if up > 24:
                skipped += 1
                continue
            for k in range(up):
                clear(rows, x, y - 1 - k)
                removed += 1
    if skipped:
        print("      水平线 y=%d 有 %d 列两侧都深，跳过（角色叠在一起）" % (y, skipped))
    return removed


def fix_vertical(rows, w, h, x):
    removed = 0
    skipped = 0
    for y in range(h):
        if not (dark(px(rows, x - 1, y)) and dark(px(rows, x, y))):
            continue
        lf = 0
        while lf < MAX_DEPTH and x - 1 - lf >= 0 and dark(px(rows, x - 1 - lf, y)):
            lf += 1
        rt = 0
        while rt < MAX_DEPTH and x + rt < w and dark(px(rows, x + rt, y)):
            rt += 1
        if rt >= lf:
            if lf > 24:
                skipped += 1
                continue
            for k in range(lf):
                clear(rows, x - 1 - k, y)
                removed += 1
        else:
            if rt > 24:
                skipped += 1
                continue
            for k in range(rt):
                clear(rows, x + k, y)
                removed += 1
    if skipped:
        print("      垂直线 x=%d 有 %d 行两侧都深，跳过（角色叠在一起）" % (x, skipped))
    return removed


def fix_file(path, cols, rows_n, rounds):
    w, h, rows = read_png(path)
    cw, ch = w // cols, h // rows_n
    total = 0
    for _ in range(rounds):
        round_removed = 0
        for r in range(1, rows_n):
            round_removed += fix_horizontal(rows, w, h, r * ch)
        for c in range(1, cols):
            round_removed += fix_vertical(rows, w, h, c * cw)
        total += round_removed
        if round_removed == 0:
            break
    if total:
        write_png(path, w, h, rows)
    return total


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--gen", required=True, help="拼图目录（原地覆盖）")
    ap.add_argument("--rounds", type=int, default=4)
    args = ap.parse_args()

    for name, (_rel, _cnt, cols, rows_n) in GROUPS.items():
        p = os.path.join(args.gen, name + ".png")
        if not os.path.exists(p):
            print("MISSING", name)
            continue
        n = fix_file(p, cols, rows_n, args.rounds)
        print("%-8s 剪掉 %d px" % (name, n))


if __name__ == "__main__":
    main()
