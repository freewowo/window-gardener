"""把原角色的动作帧拼成 26 张参考大图，交给图片生成模型做风格转换。

用法：
    python tools/new-skin/build_sheets.py --out .workbuddy/newskin/sheets

输出：1024x1024 的白底拼图，每组一个 PNG，格子数见 GROUPS。
只依赖同目录的 pngutil.py（纯标准库）。
"""
import argparse
import os

from pngutil import make_sheet

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# group -> (原角色素材目录, 实际帧数, 列数, 行数)
# 空格子用最后一帧补齐；wall 的 12 帧拆成 wall1(1-6) / wall2(7-12) 两张。
GROUPS = {
    'idle':    ('art/sprites/idle', 4, 2, 2),
    'crawl':   ('art/sprites/crawl', 4, 2, 2),
    'climb':   ('art/sprites/climb', 4, 2, 2),
    'tend':    ('art/sprites/tend', 4, 2, 2),
    'water':   ('art/sprites/water', 6, 3, 2),
    'drop':    ('art/sprites/drop', 4, 2, 2),
    'dangle':  ('art/sprites/dangle', 4, 2, 2),
    'hold':    ('art/sprites/hold', 4, 2, 2),
    'fall':    ('art/moves/fall', 3, 2, 2),
    'rest':    ('art/moves/rest', 2, 2, 2),
    'wall1':   ('art/moves/climb', 6, 3, 2),
    'wall2':   ('art/moves/climb', 12, 3, 2),
    'sleep':   ('art/moves/sleep', 4, 2, 2),
    'pet1':    ('art/moves/pet1', 3, 2, 2),
    'pet2':    ('art/moves/pet2', 3, 2, 2),
    'ledge':   ('art/moves/ledge', 6, 3, 2),
    'leap':    ('art/moves/leap', 3, 2, 2),
    'swat':    ('art/moves/swat', 4, 2, 2),
    'pounce':  ('art/moves/pounce', 5, 3, 2),
    'reach':   ('art/moves/reach', 5, 3, 2),
    'jump':    ('art/moves/jump', 7, 4, 2),
    'stalk':   ('art/moves/stalk', 4, 2, 2),
    'tailcan': ('art/moves/tailcan', 5, 3, 2),
    'pee':     ('art/moves/pee', 4, 2, 2),
    'swing':   ('art/moves/swing', 4, 2, 2),
    'flung':   ('art/moves/flung', 4, 2, 2),
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default=ROOT, help='仓库根目录（默认由脚本位置推断）')
    ap.add_argument('--out', default=os.path.join(ROOT, '.workbuddy', 'newskin', 'sheets'),
                    help='拼图输出目录')
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    for name, (rel, count, cols, rows) in GROUPS.items():
        src = os.path.join(args.root, rel)
        files = sorted(f for f in os.listdir(src) if f.lower().endswith('.png'))
        if name == 'wall1':
            files = files[:6]
        elif name == 'wall2':
            files = files[6:12]
        else:
            files = files[:count]
        while len(files) < cols * rows:
            files.append(files[-1])
        cw, ch = 1024 // cols, 1024 // rows
        out = os.path.join(args.out, name + '.png')
        make_sheet([os.path.join(src, f) for f in files], out, cols, cw, ch)
        print(name, len(files), '%dx%d' % (cols, rows), out)


if __name__ == '__main__':
    main()
