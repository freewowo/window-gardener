"""用商汤日日新把「原角色动作拼图」批量转换成新形象的拼图。

用法：
    # 阶段 0：概念图（1~3 张，供挑选；不进 exe）
    python tools/new-skin/gen_skin.py concept --skin dragon \
        --char "a cute cartoon baby dragon, mint-green body, ..." --n 3

    # 阶段 2：26 组逐组换角色（可 --only 指定组名，断点续跑：已存在的跳过）
    python tools/new-skin/gen_skin.py convert --skin dragon \
        --concept docs/dragon-concepts/dragon-01.png \
        --char-file docs/dragon-concepts/char.txt

前置：先跑 build_sheets.py 出参考拼图。
产物：.workbuddy/newskin/generated/<skin>/<组名>.png，交给 make_skin_art.py 切帧。
"""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from build_sheets import GROUPS          # noqa: E402  组名 -> (素材目录, 帧数, 列, 行)
import sensenova                          # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WS = os.path.join(ROOT, ".workbuddy", "newskin")

# 26 组的动作描述（与 docs/新增形象制作指南.md 的表逐字一致；<角色描述> 由 --char 提供）
ACTIONS = {
    "idle":    "Front-facing standing poses, slight breathing, one frame with eyes closed.",
    "crawl":   "Side-view four-legged walking cycle facing right, feet on the same ground line.",
    "climb":   "Upward-climbing poses with front paws raised, three-quarter view facing right.",
    "tend":    "Side-view gardening poses facing right, one front paw reaching down toward a flower.",
    "water":   "IMPORTANT: keep the white watering can exactly as drawn, including its spout angle "
               "and position, it is tilted progressively to pour.",
    "drop":    "Being-lowered and falling poses with limbs dangling or squashed.",
    "dangle":  "Hanging by front paws from a top edge, body dangling below, paws at the TOP of each cell.",
    "hold":    "Held-up swaying poses, all four limbs hanging below the top of the cell.",
    "fall":    "Airborne falling poses with limbs splayed, body tilted.",
    "rest":    "Sitting-dozing poses, eyes open then eyes closed, body breathing.",
    "wall1":   "Climbing a vertical window edge facing right, frames 1-6: the gripping paws MUST be "
               "on the RIGHT side of the body and near the right side of each cell, body tilted, legs alternating.",
    "wall2":   "Same as wall1, frames 7-12, gripping paws on the RIGHT side.",
    "sleep":   "Lying-asleep-on-a-ledge poses, head resting on front paws, body gently rising and falling.",
    "pet1":    "Sitting poses with eyes closed and head tilting happily.",
    "pet2":    "Standing poses with eyes closed, enjoying being petted.",
    "ledge":   "6-step flip-onto-a-ledge sequence facing right: hanging below the edge, pulling up, "
               "chest on the ledge, hind legs hooking up, belly onto the ledge, finally crouching on top. "
               "The gripping paws must be on the RIGHT side.",
    "leap":    "3-step leap facing right: crouching, pushing off, then reaching forward with paws to grab a corner.",
    "swat":    "Standing-on-hind-legs swatting poses, one front paw raised then swung forward then lowered.",
    "pounce":  "5-step pounce facing right: crouch and coil, launch forward with both front paws wide, "
               "paws together, then stand back up.",
    "reach":   "5-step reach-up sequence: looking up, rising on hind legs, both front paws stretched high, "
               "then falling back down.",
    "jump":    "7-step jump sequence facing right: crouch, launch, leap upward, stand up, reach highest "
               "with both paws up, paws together, land.",
    "stalk":   "Low crouching stalking poses facing right, staring intently at a butterfly, tail swishing.",
    "tailcan": "IMPORTANT: keep the white watering can exactly as drawn, held by the tail, spout pointing "
               "right and progressively tipping down.",
    "pee":     "Side-view poses facing right lifting one hind leg to water a flower, leg raised progressively.",
    "swing":   "Four swinging poses while held up by the scruff: hanging straight, swinging slightly, "
               "swinging out about 35 degrees, limbs flying outward. All four poses must use exactly the "
               "same canvas size and character scale, centered in each cell.",
    "flung":   "Being-flung-through-the-air poses: stretched straight out, limbs spread, body curling over, "
               "then falling with legs extended.",
}

# 概念图提示词模板（角色描述填 <char>；参考图是原黑猫 idle/f01，锁画风与构图）
CONCEPT_TMPL = (
    "Create a NEW character in exactly the same art style as the reference image: "
    "a {species} standing front-facing, full body centered, "
    "{char}, "
    "big round glossy black eyes with white highlights, tiny simple nose, "
    "flat vector-like shading, thick smooth dark outlines, clean simple shapes, "
    "chibi proportions, plain white background, "
    "no text, no ground shadow, no other characters, 200x200 icon composition"
)

CONVERT_TMPL = (
    "Contact sheet transformation. Transform the character in EVERY panel into "
    "the exact same {char} from the second reference image. "
    "Preserve each panel's EXACT pose, orientation, limb positions and composition. "
    "{action} "
    "Keep the strict {cols}x{rows} grid, one character centered per cell, "
    "no grid lines, no text. "
    "Exactly one complete character per panel, fully inside its own panel — leave at "
    "least 30px of empty white margin between the character and every panel border, "
    "no part of any character (tail, wing, horn, paw) may cross or touch the panel borders. "
    "The background is pure white (#FFFFFF) everywhere in the whole image — never black, "
    "never grey, never transparent-looking, no checkerboard. "
    "Pure white background only: no window frame, no glass, no sky, no floor, no shadow, "
    "no scenery, no other objects."
)

# 爬墙两组的额外约束：提示词里提了 window edge，模型会顺手把窗框画出来
WALL_NO_BG = (
    " The vertical edge the character climbs is NOT drawn: no window frame, no glass, "
    "no sky, no scenery of any kind — the character clings to an invisible edge on a "
    "pure white background."
)


def read_char(args):
    if args.char_file:
        return " ".join(open(args.char_file, encoding="utf-8").read().split())
    if args.char:
        return " ".join(args.char.split())
    raise SystemExit("需要 --char 或 --char-file（26 次调用必须逐字一致的角色描述）")


def phase_concept(args):
    out_dir = os.path.join(ROOT, "docs", args.skin + "-concepts")
    os.makedirs(out_dir, exist_ok=True)
    char = read_char(args)
    prompt = CONCEPT_TMPL.format(species=args.species, char=char)
    # 参考图用 1024x1024 的原黑猫 idle 拼图（接口要求参考图边长 ≥256px，单帧猫只有 219px）
    ref = os.path.join(WS, "sheets", "idle.png")
    if not os.path.exists(ref):
        raise SystemExit("缺参考拼图 %s（先跑 build_sheets.py）" % ref)
    for i in range(1, args.n + 1):
        stem = "%s-%02d" % (args.skin, i) + ("-" + args.tag if args.tag else "")
        out = os.path.join(out_dir, stem + ".png")
        if os.path.exists(out) and not args.force:
            print("skip", out)
            continue
        t = time.time()
        n = sensenova.edit(prompt, [ref], out, size=args.size)
        print("concept %d -> %s (%d bytes, %.1fs)" % (i, out, n, time.time() - t))


def phase_convert(args):
    import concurrent.futures

    char = read_char(args)
    sheet_dir = os.path.join(WS, "sheets")
    gen_dir = os.path.join(WS, "generated", args.skin)
    os.makedirs(gen_dir, exist_ok=True)
    only = set(args.only.split(",")) if args.only else None

    todo = []
    for name, (_rel, _count, cols, rows) in GROUPS.items():
        if only and name not in only:
            continue
        out = os.path.join(gen_dir, name + ".png")
        if os.path.exists(out) and not args.force:
            print("skip", name)
            continue
        sheet = os.path.join(sheet_dir, name + ".png")
        if not os.path.exists(sheet):
            raise SystemExit("缺参考拼图 %s（先跑 build_sheets.py）" % sheet)
        todo.append((name, cols, rows, sheet, out))

    def work(item):
        name, cols, rows, sheet, out = item
        prompt = CONVERT_TMPL.format(char=char, action=ACTIONS[name], cols=cols, rows=rows)
        if name.startswith("wall"):
            prompt += WALL_NO_BG
        t = time.time()
        try:
            n = sensenova.edit(prompt, [sheet, args.concept], out, size=args.size)
        except SystemExit as e:
            # 单组失败不拖垮整批，重跑时已存在的会被跳过、只补失败的
            return "FAILED  %-8s — %s" % (name, e)
        return "convert %-8s -> %s (%d bytes, %.1fs)" % (name, out, n, time.time() - t)

    lines = []
    if args.jobs <= 1:
        lines = [work(item) for item in todo]
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as ex:
            lines = list(ex.map(work, todo))
    for line in lines:
        print(line)
    bad = [l for l in lines if l.startswith("FAILED")]
    if bad:
        raise SystemExit("%d 组失败，重跑同一命令即可断点补齐" % len(bad))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="phase", required=True)

    c = sub.add_parser("concept", help="阶段 0：出概念图")
    c.add_argument("--skin", required=True)
    c.add_argument("--species", default="dragon", help="提示词里的物种词")
    c.add_argument("--char", help="角色描述（英文，逐字一致）")
    c.add_argument("--char-file", help="角色描述文件")
    c.add_argument("--n", type=int, default=3)
    c.add_argument("--tag", default="", help="文件名后缀，用于区分配色变体")
    c.add_argument("--size", default="1024x1024")
    c.add_argument("--force", action="store_true")

    v = sub.add_parser("convert", help="阶段 2：26 组逐组换角色")
    v.add_argument("--skin", required=True)
    v.add_argument("--concept", required=True, help="选定的概念图路径")
    v.add_argument("--char", help="角色描述（英文，逐字一致）")
    v.add_argument("--char-file", help="角色描述文件")
    v.add_argument("--only", help="只跑指定组，逗号分隔，如 idle,crawl")
    v.add_argument("--jobs", type=int, default=4, help="并发数（默认 4）")
    v.add_argument("--size", default="1024x1024")
    v.add_argument("--force", action="store_true")

    args = ap.parse_args()
    if args.phase == "concept":
        phase_concept(args)
    else:
        phase_convert(args)


if __name__ == "__main__":
    main()
