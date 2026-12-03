# 生成 assets.rc：把 PNG 以 RCDATA 内嵌。路径用相对路径，避免非 ASCII 路径问题
import os
import sys

BASE = sys.argv[1] if len(sys.argv) > 1 else "assets"      # 相对当前目录
OUT = sys.argv[2] if len(sys.argv) > 2 else "assets.rc"

BASES = {
    "idle": 1000, "crawl": 1100, "climb": 1200, "tend": 1300,
    "water": 1400, "drop": 1500, "dangle": 1600, "hold": 1700,
    "fall": 1800, "rest": 1900,
    "plants": 2000,   # 窗台植物：p1..p9（薄荷/雏菊/多肉 各 3 阶段）
    "wall": 2100,     # 贴墙攀爬（4 帧，可镜像）
    "sleep": 2200,    # 趴着睡（4 帧呼吸）
    "pet1": 2300,     # 被摸：坐着蹭头（3 帧）
    "pet2": 2400,     # 被摸：站着眯眼（3 帧）
    "ledge": 2500,    # 翻上窗沿：挂住 → 撑肘 → 勾腿 → 翻上去（6 帧）
    "leap": 2600,     # 起跳：蹲伏 → 蹬出 → 抓住窗下角（3 帧）
    "swat": 2700,     # 抓蝴蝶：挥爪（4 帧）
    "pounce": 2800,   # 抓蝴蝶：双爪前扑+抱（5 帧）
    "reach": 2900,    # 抓蝴蝶：立起双爪上抓（5 帧）
    "jump": 3000,     # 抓蝴蝶：跳起来抓（6 帧，播放时按抛物线抬升）
    "stalk": 3100,    # 抓蝴蝶：压低身子盯住飞虫（4 帧循环）
    "tailcan": 3400,  # 浇水2：尾巴卷着水壶倒水（5 帧）
    "pee": 3500,      # 浇水3：侧面抬后腿（4 帧）
    "swing": 3600,    # 被拎着甩：悬垂→轻荡→偏出→四肢甩平（4 帧，按角速度选帧）
    "flung": 3700,    # 甩出去：离手→张开→蜷身→下坠（4 帧循环）
    "bfly": 3300,     # 真蝴蝶：帝王橘/奶黄/天蓝/珊瑚粉（4 种花纹，各 1 张）
    # 柴犬皮肤（4000 段），动作、帧数、节奏和小猫完全一致，只是图片不同
    "dog_idle": 4000, "dog_crawl": 4100, "dog_climb": 4200, "dog_tend": 4300,
    "dog_water": 4400, "dog_drop": 4500, "dog_dangle": 4600, "dog_hold": 4700,
    "dog_fall": 4800, "dog_rest": 4900, "dog_wall": 5000, "dog_sleep": 5100,
    "dog_pet1": 5200, "dog_pet2": 5300, "dog_ledge": 5400, "dog_leap": 5500,
    "dog_swat": 5600, "dog_pounce": 5700, "dog_reach": 5800, "dog_jump": 5900,
    "dog_stalk": 6000, "dog_tailcan": 6400, "dog_pee": 6500,
    "dog_swing": 6600, "dog_flung": 6700,
    # 浣熊皮肤（7000 段），同样 25 组动作；无草帽，帧宽按猫头宽归一
    "raccoon_idle": 7000, "raccoon_crawl": 7100, "raccoon_climb": 7200, "raccoon_tend": 7300,
    "raccoon_water": 7400, "raccoon_drop": 7500, "raccoon_dangle": 7600, "raccoon_hold": 7700,
    "raccoon_fall": 7800, "raccoon_rest": 7900, "raccoon_wall": 8000, "raccoon_sleep": 8100,
    "raccoon_pet1": 8200, "raccoon_pet2": 8300, "raccoon_ledge": 8400, "raccoon_leap": 8500,
    "raccoon_swat": 8600, "raccoon_pounce": 8700, "raccoon_reach": 8800, "raccoon_jump": 8900,
    "raccoon_stalk": 9000, "raccoon_tailcan": 9400, "raccoon_pee": 9500,
    "raccoon_swing": 9600, "raccoon_flung": 9700,
    # 小老虎皮肤（11000 段），无草帽无毛衣，帧宽按猫头宽归一
    "tiger_idle": 11000, "tiger_crawl": 11100, "tiger_climb": 11200, "tiger_tend": 11300,
    "tiger_water": 11400, "tiger_drop": 11500, "tiger_dangle": 11600, "tiger_hold": 11700,
    "tiger_fall": 11800, "tiger_rest": 11900, "tiger_wall": 12000, "tiger_sleep": 12100,
    "tiger_pet1": 12200, "tiger_pet2": 12300, "tiger_ledge": 12400, "tiger_leap": 12500,
    "tiger_swat": 12600, "tiger_pounce": 12700, "tiger_reach": 12800, "tiger_jump": 12900,
    "tiger_stalk": 13000, "tiger_tailcan": 13400, "tiger_pee": 13500,
    "tiger_swing": 13600, "tiger_flung": 13700,
}

def natural(fn):
    import re
    m = re.search(r'(\d+)', fn)
    return (int(m.group(1)) if m else 0, fn)

lines = ['#include <windows.h>', '',
         '1 ICON "app.ico"', '']
count = 0
for act, base in BASES.items():
    d = os.path.join(BASE, act)
    if not os.path.isdir(d):
        continue
    files = sorted((f for f in os.listdir(d) if f.lower().endswith(".png")), key=natural)
    for i, fn in enumerate(files):
        rel = (BASE + "/" + act + "/" + fn).replace("\\", "/")
        lines.append('%d RCDATA "%s"' % (base + i + 1, rel))
        count += 1

open(OUT, "w", encoding="utf-8").write("\n".join(lines) + "\n")
print("wrote", OUT, count, "resources")
