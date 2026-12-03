"""量眼睛坐标：给帧生成带坐标网格的放大图，并自动检测深色瞳孔簇/亮色眼白簇。

用法：
  python measure_eyes.py grid <png> <out> [scale=4]
  python measure_eyes.py detect <png>
"""
import os
import sys
sys.path.insert(0, os.path.dirname(__file__))
from pngutil import read_png, write_png, composite

# 5x7 点阵数字
FONT = {
    '0': ["01110","10001","10011","10101","11001","10001","01110"],
    '1': ["00100","01100","00100","00100","00100","00100","01110"],
    '2': ["01110","10001","00001","00010","00100","01000","11111"],
    '3': ["11110","00001","00001","01110","00001","00001","11110"],
    '4': ["00010","00110","01010","10010","11111","00010","00010"],
    '5': ["11111","10000","11110","00001","00001","10001","01110"],
    '6': ["00110","01000","10000","11110","10001","10001","01110"],
    '7': ["11111","00001","00010","00100","01000","01000","01000"],
    '8': ["01110","10001","10001","01110","10001","10001","01110"],
    '9': ["01110","10001","10001","01111","00001","00010","01100"],
    '-': ["00000","00000","00000","11111","00000","00000","00000"],
}


def draw_digit(rows, W, H, ch, px, py, sc, color):
    for gy, line in enumerate(FONT[ch]):
        for gx, bit in enumerate(line):
            if bit != '1':
                continue
            for sy in range(sc):
                for sx in range(sc):
                    x, y = px + gx * sc + sx, py + gy * sc + sy
                    if 0 <= x < W and 0 <= y < H:
                        rows[y][4*x:4*x+4] = bytes(color)


def draw_label(rows, W, H, text, px, py, sc, color):
    for i, c in enumerate(text):
        draw_digit(rows, W, H, c, px + i * 6 * sc, py, sc, color)


def grid(png, out, scale=4):
    w, h, im = read_png(png)
    im = composite(w, h, im)
    W, H = w * scale, h * scale
    outrows = []
    for y in range(h):
        line = bytearray()
        for x in range(w):
            p = im[y][4*x:4*x+4]
            line += bytes(p) * scale
        outrows.extend([bytearray(line) for _ in range(scale)])
    # 网格线：细线每10px(浅灰)，粗线每50px(红)
    for x in range(0, w + 1, 10):
        X = x * scale
        if X >= W: continue
        col = (230, 60, 60, 255) if x % 50 == 0 else (205, 205, 205, 255)
        for y in range(H):
            outrows[y][4*X:4*X+4] = bytes(col)
    for y in range(0, h + 1, 10):
        Y = y * scale
        if Y >= H: continue
        col = (230, 60, 60, 255) if y % 50 == 0 else (205, 205, 205, 255)
        for x in range(W):
            outrows[Y][4*x:4*x+4] = bytes(col)
    # 刻度数字：每10px在顶部和左侧标，字号 scale/2
    fs = max(1, scale // 2)
    for x in range(0, w + 1, 10):
        draw_label(outrows, W, H, str(x), x * scale, 0, fs, (200, 0, 0, 255))
    for y in range(10, h + 1, 10):
        draw_label(outrows, W, H, str(y), 0, y * scale, fs, (200, 0, 0, 255))
    write_png(out, W, H, outrows)
    print('grid', w, h, '->', W, H, out)


def detect(png):
    w, h, im = read_png(png)
    # 深色簇（瞳孔/黑线）：alpha>128 且 rgb<90
    dark = [[False]*w for _ in range(h)]
    for y in range(h):
        for x in range(w):
            r, g, b, a = im[y][4*x:4*x+4]
            dark[y][x] = a > 128 and r < 90 and g < 90 and b < 90
    # 连通域
    seen = [[False]*w for _ in range(h)]
    comps = []
    for y in range(h):
        for x in range(w):
            if dark[y][x] and not seen[y][x]:
                stack = [(x, y)]; seen[y][x] = True
                pts = []
                while stack:
                    cx, cy = stack.pop(); pts.append((cx, cy))
                    for dx, dy in ((1,0),(-1,0),(0,1),(0,-1)):
                        nx, ny = cx+dx, cy+dy
                        if 0<=nx<w and 0<=ny<h and dark[ny][nx] and not seen[ny][nx]:
                            seen[ny][nx] = True; stack.append((nx, ny))
                if len(pts) >= 8:
                    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
                    comps.append((len(pts), min(xs), min(ys), max(xs), max(ys)))
    comps.sort(reverse=True)
    print(os.path.basename(png), w, 'x', h)
    for n, x0, y0, x1, y1 in comps[:12]:
        print('  dark n=%4d bbox=(%d,%d)-(%d,%d) center=(%.1f,%.1f) size=%dx%d'
              % (n, x0, y0, x1, y1, (x0+x1)/2, (y0+y1)/2, x1-x0+1, y1-y0+1))


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'grid':
        grid(sys.argv[2], sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 4)
    elif cmd == 'detect':
        detect(sys.argv[2])
