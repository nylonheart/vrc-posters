"""Replace a poster in the vrc-posters sheets.

Usage:
  python tools/swap_poster.py list
  python tools/swap_poster.py swap <slot-or-group> <image> [--push]
  python tools/swap_poster.py locate <new-slot-name> <sheet-file> <current-poster-image> --world W --label L

swap:   fits <image> into each slot (center-crop to the slot's aspect, never stretch),
        writes the sheet, and saves a preview to tools/_preview/. --push commits and pushes.
locate: finds where <current-poster-image> already sits in <sheet-file> and registers it
        in slots.json as a new slot (for posters not yet registered).
"""
import json, subprocess, sys
from pathlib import Path
from PIL import Image
import numpy as np

Image.MAX_IMAGE_PIXELS = None
REPO = Path(__file__).resolve().parent.parent
SLOTS = Path(__file__).resolve().parent / "slots.json"
PREVIEW = Path(__file__).resolve().parent / "_preview"


def load():
    return json.loads(SLOTS.read_text(encoding="utf-8"))


def crop_to(img, w, h):
    """Center-crop img to the w:h aspect, then resize to w x h."""
    sw, sh = img.size
    target = w / h
    if sw / sh > target:          # too wide -> trim left/right
        nw = round(sh * target)
        x = (sw - nw) // 2
        img = img.crop((x, 0, x + nw, sh))
    elif sw / sh < target:        # too tall -> trim top/bottom
        nh = round(sw / target)
        y = (sh - nh) // 2
        img = img.crop((0, y, sw, y + nh))
    return img.resize((w, h), Image.LANCZOS)


def resolve(cfg, name):
    if name in cfg["groups"]:
        return cfg["groups"][name]
    if name in cfg["slots"]:
        return [name]
    sys.exit(f"unknown slot/group: {name}  (see: python tools/swap_poster.py list)")


def cmd_list(cfg):
    for k, s in cfg["slots"].items():
        print(f"{k:16} {s['world']:16} {s['label']}  -> {s['file']} {s.get('rect', '(whole file)')}")
    for k, v in cfg["groups"].items():
        print(f"group {k}: {', '.join(v)}")


def cmd_swap(cfg, name, image, push):
    src = Image.open(image).convert("RGB")
    PREVIEW.mkdir(exist_ok=True)
    touched = []
    for slot in resolve(cfg, name):
        s = cfg["slots"][slot]
        path = REPO / s["file"]
        sheet = Image.open(path)
        if "rect" in s:
            x0, y0, x1, y1 = s["rect"]
            sheet = sheet.copy()
            sheet.paste(crop_to(src, x1 - x0, y1 - y0).convert(sheet.mode), (x0, y0))
        else:
            sheet = crop_to(src, *sheet.size).convert(sheet.mode)
        sheet.save(path, optimize=True)
        prev = PREVIEW / f"{slot}.jpg"
        sheet.convert("RGB").resize((1024, round(1024 * sheet.size[1] / sheet.size[0]))).save(prev, quality=85)
        print(f"updated {slot}: {s['file']}  preview: {prev}")
        touched.append(s["file"])
    if push:
        subprocess.run(["git", "-C", str(REPO), "add", *touched], check=True)
        subprocess.run(["git", "-C", str(REPO), "commit", "-m", f"Swap poster {name}: {Path(image).name}"], check=True)
        subprocess.run(["git", "-C", str(REPO), "push", "origin", "main"], check=True)
        print("pushed. Live on GitHub Pages in about a minute; shows from the next new instance.")


def cmd_locate(cfg, slot, sheet_file, current, world, label):
    a = np.asarray(Image.open(REPO / sheet_file).convert("RGB")).astype(np.float32)
    H, W = a.shape[:2]
    src = Image.open(current).convert("RGB")
    small = 256
    sa = np.asarray(Image.open(REPO / sheet_file).convert("RGB").resize((small, small))).astype(np.float32)
    ratio = src.size[0] / src.size[1]
    best = None
    # coarse search on a 256px copy of the sheet
    for h in range(40, small + 1, 4):
        w = round(h * ratio)
        if w > small:
            continue
        t = np.asarray(src.resize((w, h))).astype(np.float32)
        for y in range(0, small - h + 1, 2):
            for x in range(0, small - w + 1, 2):
                d = np.mean(np.abs(sa[y:y + h, x:x + w] - t))
                if best is None or d < best[0]:
                    best = (d, x, y, x + w, y + h)
    sc = W / small
    rect = [round(best[1] * sc), round(best[2] * sc), round(best[3] * sc), round(best[4] * sc)]
    # refine each edge at full resolution
    med = src.resize((1400, round(1400 / ratio)))
    for step in (8, 2, 1):
        improved = True
        while improved:
            improved = False
            for i in range(4):
                for dv in (-step, step):
                    r = rect.copy(); r[i] += dv
                    if r[0] < 0 or r[1] < 0 or r[2] > W or r[3] > H or r[2] - r[0] < 16 or r[3] - r[1] < 16:
                        continue
                    def err(rr):
                        t = np.asarray(med.resize((rr[2] - rr[0], rr[3] - rr[1]))).astype(np.float32)
                        return np.mean(np.abs(t[8:-8:3, 8:-8:3] - a[rr[1]:rr[3], rr[0]:rr[2]][8:-8:3, 8:-8:3]))
                    if err(r) < err(rect):
                        rect = r; improved = True
    t = np.asarray(med.resize((rect[2] - rect[0], rect[3] - rect[1]))).astype(np.float32)
    e = float(np.mean(np.abs(t - a[rect[1]:rect[3], rect[0]:rect[2]])))
    print(f"found {rect}  mean error {e:.1f} (under ~10 = good match)")
    if e > 15:
        sys.exit("match too weak; not saved. Check that the image is the poster currently in the sheet.")
    cfg["slots"][slot] = {"world": world, "label": label, "file": sheet_file, "rect": rect}
    SLOTS.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"saved slot {slot} to slots.json")


if __name__ == "__main__":
    cfg = load()
    args = sys.argv[1:]
    if not args or args[0] == "list":
        cmd_list(cfg)
    elif args[0] == "swap" and len(args) >= 3:
        cmd_swap(cfg, args[1], args[2], "--push" in args)
    elif args[0] == "locate" and len(args) >= 4:
        opt = lambda k: args[args.index(k) + 1] if k in args else ""
        cmd_locate(cfg, args[1], args[2], args[3], opt("--world"), opt("--label"))
    else:
        print(__doc__)
