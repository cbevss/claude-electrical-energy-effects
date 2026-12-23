#!/usr/bin/env python3
"""Turn a folder of numbered frames into an animated WebP, a contact sheet, or both.

    python assemble.py --frames out/arc --fps 24 --webp arc.webp --width 480 --sheet arc_sheet.jpg

Needs Pillow.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--frames", type=Path, required=True)
    p.add_argument("--fps", type=float, default=24.0)
    p.add_argument("--width", type=int, default=480, help="width of the animated output")
    p.add_argument("--step", type=int, default=1, help="keep every Nth frame (duration is preserved)")
    p.add_argument("--quality", type=int, default=75)
    p.add_argument("--webp", type=Path)
    p.add_argument("--sheet", type=Path)
    p.add_argument("--columns", type=int, default=4)
    a = p.parse_args(argv)
    if not (a.webp or a.sheet):
        p.error("give --webp, --sheet or both")
    if a.fps <= 0 or a.step < 1 or a.width < 16:
        p.error("fps must be positive, step at least 1 and width at least 16")
    try:
        from PIL import Image
    except ImportError:
        print("assemble: Pillow is required: python -m pip install pillow", file=sys.stderr)
        return 2
    paths = sorted(a.frames.glob("*.png")) if a.frames.is_dir() else []
    if not paths:
        print(f"assemble: no PNG frames in {a.frames}", file=sys.stderr)
        return 2
    frames = []
    for path in paths[::a.step]:
        with Image.open(path) as im:
            frames.append(im.convert("RGB"))
    if a.webp:
        size = (a.width, round(frames[0].height * a.width / frames[0].width))
        small = [f.resize(size, Image.LANCZOS) for f in frames]
        a.webp.parent.mkdir(parents=True, exist_ok=True)
        small[0].save(a.webp, save_all=True, append_images=small[1:], loop=0,
                      duration=round(1000 * a.step / a.fps), quality=a.quality, method=6)
    if a.sheet:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from render_bolt import contact_sheet
        a.sheet.parent.mkdir(parents=True, exist_ok=True)
        contact_sheet(Image, frames, a.columns).save(a.sheet, quality=88)
    print(f"assembled {len(frames)} frames")
    return 0


if __name__ == "__main__":
    sys.exit(main())
