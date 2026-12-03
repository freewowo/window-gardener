"""Copy only the frames needed by the macOS slice into the app bundle."""
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(ROOT)
GROUPS = ("sprites/idle", "sprites/crawl", "sprites/water", "moves/fall", "plants")


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: copy_assets.py <Resources dir>", file=sys.stderr)
        return 2
    dest_root = sys.argv[1]
    copied = 0
    for group in GROUPS:
        src = os.path.join(REPO, "art", group)
        dst = os.path.join(dest_root, group.replace("/", os.sep))
        if not os.path.isdir(src):
            print("missing source group: " + src, file=sys.stderr)
            return 1
        os.makedirs(dst, exist_ok=True)
        for name in sorted(os.listdir(src)):
            if not name.lower().endswith(".png"):
                continue
            shutil.copy2(os.path.join(src, name), os.path.join(dst, name))
            copied += 1
    print("copied %d PNG frames into %s" % (copied, dest_root))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
