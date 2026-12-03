"""极简 PNG 读写工具（仅标准库），用于制作/切割动作帧拼图。"""
import os
import struct
import zlib


def _paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def read_png(path):
    with open(path, 'rb') as f:
        data = f.read()
    assert data[:8] == b'\x89PNG\r\n\x1a\n', 'not png'
    pos = 8
    w = h = depth = ctype = None
    idat = bytearray()
    while pos < len(data):
        ln = struct.unpack('>I', data[pos:pos + 4])[0]
        typ = data[pos + 4:pos + 8]
        chunk = data[pos + 8:pos + 8 + ln]
        pos += 12 + ln
        if typ == b'IHDR':
            w, h, depth, ctype, comp, filt, inter = struct.unpack('>IIBBBBB', chunk)
            assert depth == 8 and inter == 0, (depth, inter)
            assert ctype in (2, 6), ctype
        elif typ == b'IDAT':
            idat += chunk
        elif typ == b'IEND':
            break
    bpp = 4 if ctype == 6 else 3
    raw = zlib.decompress(bytes(idat))
    stride = w * bpp
    rows = []
    prev = bytearray(stride)
    i = 0
    for _ in range(h):
        ft = raw[i]
        i += 1
        cur = bytearray(raw[i:i + stride])
        i += stride
        if ft == 1:
            for x in range(bpp, stride):
                cur[x] = (cur[x] + cur[x - bpp]) & 255
        elif ft == 2:
            for x in range(stride):
                cur[x] = (cur[x] + prev[x]) & 255
        elif ft == 3:
            for x in range(stride):
                a = cur[x - bpp] if x >= bpp else 0
                cur[x] = (cur[x] + ((a + prev[x]) >> 1)) & 255
        elif ft == 4:
            for x in range(stride):
                a = cur[x - bpp] if x >= bpp else 0
                c = prev[x - bpp] if x >= bpp else 0
                cur[x] = (cur[x] + _paeth(a, prev[x], c)) & 255
        elif ft != 0:
            raise ValueError('filter %d' % ft)
        if bpp == 3:
            line = bytearray()
            for x in range(0, stride, 3):
                line += cur[x:x + 3] + b'\xff'
        else:
            line = cur
        rows.append(line)
        prev = cur
    return w, h, rows


def write_png(path, w, h, rows):
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    raw = bytearray()
    for row in rows:
        raw.append(0)
        raw += row
    def chunk(typ, payload):
        c = struct.pack('>I', len(payload)) + typ + payload
        return c + struct.pack('>I', zlib.crc32(typ + payload) & 0xffffffff)
    out = b'\x89PNG\r\n\x1a\n'
    out += chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0))
    out += chunk(b'IDAT', zlib.compress(bytes(raw), 9))
    out += chunk(b'IEND', b'')
    with open(path, 'wb') as f:
        f.write(out)


def alpha_bbox(w, h, rows):
    x0, y0, x1, y1 = w, h, -1, -1
    for y, row in enumerate(rows):
        for x in range(w):
            if row[4 * x + 3] > 8:
                x0 = min(x0, x); y0 = min(y0, y)
                x1 = max(x1, x); y1 = max(y1, y)
    if x1 < 0:
        return 0, 0, w, h
    return x0, y0, x1 + 1, y1 + 1


def crop_to_alpha(w, h, rows, pad=0):
    x0, y0, x1, y1 = alpha_bbox(w, h, rows)
    x0 = max(0, x0 - pad); y0 = max(0, y0 - pad)
    x1 = min(w, x1 + pad); y1 = min(h, y1 + pad)
    out = [bytearray(row[4 * x0:4 * x1]) for row in rows[y0:y1]]
    return x1 - x0, y1 - y0, out


def composite(w, h, rows, bg=(255, 255, 255, 255)):
    out = []
    for row in rows:
        line = bytearray(w * 4)
        for x in range(w):
            a = row[4 * x + 3] / 255.0
            for c in range(3):
                line[4 * x + c] = int(row[4 * x + c] * a + bg[c] * (1 - a))
            line[4 * x + 3] = 255
        out.append(line)
    return out


def make_sheet(inputs, out, cols, cell_w, cell_h, bg=(255, 255, 255, 255)):
    n = len(inputs)
    rows_n = (n + cols - 1) // cols
    W, H = cols * cell_w, rows_n * cell_h
    canvas = []
    for _ in range(H):
        canvas.append(bytearray(b''.join(bytes(bg) for _ in range(W))))
    for idx, p in enumerate(inputs):
        w, h, im = read_png(p)
        scale = min(cell_w / w, cell_h / h)
        nw, nh = max(1, int(w * scale)), max(1, int(h * scale))
        scaled = []
        for y in range(nh):
            sy = min(h - 1, int((y + 0.5) * h / nh))
            line = bytearray()
            for x in range(nw):
                sx = min(w - 1, int((x + 0.5) * w / nw))
                line += im[sy][4 * sx:4 * sx + 4]
            scaled.append(line)
        ox = (idx % cols) * cell_w + (cell_w - nw) // 2
        oy = (idx // cols) * cell_h + (cell_h - nh) // 2
        for y in range(nh):
            for x in range(nw):
                s = scaled[y][4 * x:4 * x + 4]
                sa = s[3] / 255.0
                d = canvas[oy + y][4 * (ox + x):4 * (ox + x) + 4]
                da = d[3] / 255.0
                oa = sa + da * (1 - sa)
                if oa <= 0:
                    continue
                for c in range(3):
                    d[c] = int((s[c] * sa + d[c] * da * (1 - sa)) / oa)
                d[3] = int(oa * 255)
                canvas[oy + y][4 * (ox + x):4 * (ox + x) + 4] = d
    write_png(out, W, H, canvas)
    return W, H


def slice_sheet(src, out_dir, cols, rows_n, cell_w, cell_h, count, name='f', trim=0):
    w, h, im = read_png(src)
    os.makedirs(out_dir, exist_ok=True)
    made = []
    for i in range(count):
        fx, fy = i % cols, i // cols
        x0 = fx * cell_w + trim
        y0 = fy * cell_h + trim
        cw = min(cell_w - 2 * trim, w - x0)
        ch = min(cell_h - 2 * trim, h - y0)
        if cw <= 0 or ch <= 0:
            break
        crop = [bytearray(im[y0 + y][4 * x0:4 * (x0 + cw)]) for y in range(ch)]
        p = os.path.join(out_dir, '%s%02d.png' % (name, i + 1))
        write_png(p, cw, ch, crop)
        made.append(p)
    return made


if __name__ == '__main__':
    import sys
    cmd = sys.argv[1]
    if cmd == 'sheet':
        src_dir, out, cols, cw, ch = sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5]), int(sys.argv[6])
        files = sorted(f for f in os.listdir(src_dir) if f.lower().endswith('.png'))
        print(make_sheet([os.path.join(src_dir, f) for f in files], out, cols, cw, ch), files)
    elif cmd == 'slice':
        src, out, cols, rows_n, cw, ch, count = sys.argv[2:9]
        print(slice_sheet(src, out, int(cols), int(rows_n), int(cw), int(ch), int(count)))
    elif cmd == 'crop':
        src, out = sys.argv[2], sys.argv[3]
        w, h, im = read_png(src)
        nw, nh, im2 = crop_to_alpha(w, h, im)
        write_png(out, nw, nh, im2)
        print(nw, nh)
