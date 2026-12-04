"""把生成好的 26 张拼图切回单帧：抠白底 -> 按 alpha 裁剪 -> 按原角色宽度归一 -> 写 art/<skin>/。

用法：
    python tools/new-skin/make_skin_art.py --skin rabbit \
        --gen .workbuddy/newskin/generated --width-ratio 0.72

    # 只重做某几组；AI 排版不对时覆盖网格并跳过空数组
    python tools/new-skin/make_skin_art.py --skin pig \
        --gen .workbuddy/newskin/generated/pig --width-ratio 0.72 \
        --groups jump --grid jump=3x4 --cellmap jump=0,1,2,3,4,6,7

要求：generated/ 下每张拼图的名字与 GROUPS 的 key 一致（wall 用 wall1.png / wall2.png）。
只依赖同目录的 pngutil.py（纯标准库）。
"""
import argparse
import os

from pngutil import read_png, write_png, crop_to_alpha, alpha_bbox

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# name -> (原角色素材目录, 实际帧数, 列数, 行数)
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
    'wall':    ('art/moves/climb', 12, 3, 2),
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

SHEETS = {'wall1': 'wall', 'wall2': 'wall'}
GRID = {k: (v[2], v[3]) for k, v in GROUPS.items()}


def remove_white(w, h, rows):
    """清除白色背景，保留角色内部的浅色区域。

    注意：生成图里经常是"一整块不透明白底方块"贴在透明画布中间，
    白底并不与格子边缘相连。只从格子四边泛洪会漏掉这种白底
    （兔/牛/猴/猪的 crawl 四帧都中招）。所以从**所有透明像素**
    以及格子四边一起泛洪：凡是和透明区域连通的白像素都算背景。
    角色内部的白色（牛脸/兔肚皮）被深色描边围住，不会被吃掉。
    """
    seen = bytearray(w * h)
    stack = []
    # 种子：整个透明画布 + 格子四边（防止整张图不透明时没有入口）
    for y in range(h):
        row = rows[y]
        for x in range(w):
            if row[4 * x + 3] == 0:
                stack.append((x, y))
    for x in range(w):
        stack.append((x, 0))
        stack.append((x, h - 1))
    for y in range(h):
        stack.append((0, y))
        stack.append((w - 1, y))
    while stack:
        x, y = stack.pop()
        if x < 0 or y < 0 or x >= w or y >= h:
            continue
        k = y * w + x
        if seen[k]:
            continue
        seen[k] = 1
        px = rows[y][4 * x:4 * x + 4]
        # 透明像素本身继续往外扩；白底、黑底都算背景（小兔 leap/tend 是黑底生成的）
        if px[3] != 0 and not (min(px[0], px[1], px[2]) >= 243 or max(px[0], px[1], px[2]) <= 40):
            continue
        stack += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
    for y in range(h):
        row = rows[y]
        for x in range(w):
            if seen[y * w + x]:
                row[4 * x:4 * x + 4] = b'\x00\x00\x00\x00'
    return rows


def resize(w, h, rows, nw, nh):
    out = []
    for y in range(nh):
        sy = min(h - 1, int((y + 0.5) * h / nh))
        line = bytearray()
        for x in range(nw):
            sx = min(w - 1, int((x + 0.5) * w / nw))
            line += rows[sy][4 * sx:4 * sx + 4]
        out.append(line)
    return out


def process(gen_dir, name, sheet_key, idx, cat_path, out_path, width_ratio=1.0,
            grid=None, cell_map=None):
    cols, rows_n = grid or GRID[name]
    cw, ch = 1024 // cols, 1024 // rows_n
    w, h, im = read_png(os.path.join(gen_dir, sheet_key + '.png'))
    if cell_map:
        idx = cell_map[idx]
    fx, fy = idx % cols, idx // cols
    x0, y0 = fx * cw, fy * ch
    crop = [bytearray(im[y0 + y][4 * x0:4 * (x0 + cw)]) for y in range(ch)]
    crop = remove_white(cw, ch, crop)
    dw, dh, crop = crop_to_alpha(cw, ch, crop, pad=2)
    cw0, ch0, catim = read_png(cat_path)
    bx0, by0, bx1, by1 = alpha_bbox(cw0, ch0, catim)
    target_w = bx1 - bx0
    if dw == 0 or target_w == 0:
        print('EMPTY', name, idx)
        return None
    # width_ratio<1 用于无帽形象：猫的 alpha 宽度是帽檐宽，无帽角色按此归一会偏大
    nw = max(1, round(target_w * width_ratio))
    nh = max(1, round(dh * nw / dw))
    crop = resize(dw, dh, crop, nw, nh)
    write_png(out_path, nw, nh, crop)
    return nw, nh


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--skin', required=True, help='新形象名，如 rabbit / panda')
    ap.add_argument('--gen', required=True, help='生成好的拼图目录')
    ap.add_argument('--root', default=ROOT, help='仓库根目录（默认由脚本位置推断）')
    ap.add_argument('--out', default=None, help='输出目录，默认 <root>/art/<skin>')
    ap.add_argument('--width-ratio', type=float, default=1.0,
                    help='按猫帧宽度归一的比例；无帽形象建议 0.7~0.75')
    ap.add_argument('--groups', default=None,
                    help='只重做指定动作组，逗号分隔（如 crawl,pet1）；默认全部')
    ap.add_argument('--grid', default=None,
                    help='覆盖某组的切格行列，如 jump=3x4（AI 有时不按约定排版）')
    ap.add_argument('--cellmap', default=None,
                    help='指定某组每帧对应的源格编号，如 jump=0,1,2,3,4,6,7（跳过空格）')
    args = ap.parse_args()

    def parse_kv(s):
        out = {}
        for item in (s or '').split(','):
            if not item.strip():
                continue
            k, v = item.split('=')
            out[k.strip()] = v.strip()
        return out
    grids = {k: tuple(int(n) for n in v.lower().split('x'))
             for k, v in parse_kv(args.grid).items()}
    cellmaps = {}
    if args.cellmap:
        k, v = args.cellmap.split('=', 1)
        cellmaps[k.strip()] = [int(n) for n in v.split(',')]

    gen_dir = os.path.abspath(args.gen)
    out_root = os.path.abspath(args.out) if args.out else os.path.join(args.root, 'art', args.skin)

    only = set(g.strip() for g in args.groups.split(',')) if args.groups else None
    for name, (rel, count, cols, rows_n) in GROUPS.items():
        if only is not None and name not in only:
            continue
        src = os.path.join(args.root, rel)
        cats = sorted(f for f in os.listdir(src) if f.lower().endswith('.png'))
        if name == 'wall':
            sheets = [('wall1', list(range(6))), ('wall2', list(range(6)))]
        else:
            sheets = [(name, list(range(count)))]
        for sheet_key, indices in sheets:
            for j, i in enumerate(indices):
                if i >= count:
                    break
                out_dir = os.path.join(out_root, name)
                global_i = i + 6 if name == 'wall' and sheet_key == 'wall2' else i
                out = os.path.join(out_dir, 'f%02d.png' % (global_i + 1))
                r = process(gen_dir, name, sheet_key, j,
                            os.path.join(src, cats[global_i]), out, args.width_ratio,
                            grids.get(name), cellmaps.get(name))
                print(name, global_i + 1, r)


if __name__ == '__main__':
    main()
