#!/usr/bin/env python3
"""A product shot: an arc jumps between the contacts of a charging dock (fictional product) and relights it.

Steps: build the arc and its timing, render the effect alone on black, draw a stand-in plate, relight the
plate by multiplication, add the effect in linear light, then screen the result for flashes.

    python dock_arc.py --out out
    python dock_arc.py --out out --webp preview.webp

Needs numpy and Pillow.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

import flash_check  # noqa: E402
import lightning  # noqa: E402
import render_bolt  # noqa: E402
import restrike  # noqa: E402

FPS = 24.0
START, END = (-0.55, 0.62, 0.0), (0.55, 0.62, 0.0)


def stand_in_plate(camera):
    """A dark studio plate whose terminals sit exactly under the arc's end points. Replace with a real plate."""
    w, h = camera.width, camera.height
    y = np.linspace(0, 1, h)[:, None]
    backdrop = 14 + 26 * np.clip((y - 0.45) * 1.8, 0, 1)
    image = Image.fromarray(np.repeat(np.repeat(backdrop, w, 1)[..., None], 3, 2).astype(np.uint8))
    draw = ImageDraw.Draw(image)
    (ax, ay, _), (bx, by, _) = camera.project(START), camera.project(END)
    unit = (bx - ax) / 10
    draw.rounded_rectangle([ax - 2 * unit, ay + 3.2 * unit, bx + 2 * unit, ay + 5.4 * unit], unit * 0.6,
                           fill=(58, 60, 66), outline=(92, 95, 104), width=2)
    for x, top in ((ax, ay), (bx, by)):
        draw.rectangle([x - unit * 0.35, top, x + unit * 0.35, top + 3.3 * unit], fill=(96, 92, 86))
        draw.ellipse([x - unit * 0.6, top - unit * 0.6, x + unit * 0.6, top + unit * 0.6], fill=(128, 122, 112))
    draw.text((ax + 3.4 * unit, ay + 4.0 * unit), "HALDEN  DOCK", fill=(150, 154, 164))
    return image


def build(out: Path, width=640, height=360, seconds=2.0, webp: Path | None = None) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    preset = lightning.load_presets()["arc-contact"]["params"]
    data = lightning.generate(START, END, seed=21, **preset)
    timing = restrike.plan("arc", seed=4, fps=FPS, duration=seconds, safe=True)
    (out / "arc.json").write_text(json.dumps(data), encoding="utf-8")
    (out / "timing.json").write_text(json.dumps(timing, indent=1), encoding="utf-8")

    camera = render_bolt.frame_camera(data, width, height, margin=3.2)
    plate = stand_in_plate(camera)
    strikes = [e["time"] for e in timing["events"] if e["type"] == "stroke"]
    shutter = timing["shutter_angle"] / 360.0 / FPS
    element_dir, comp_dir = out / "element", out / "comp"
    element_dir.mkdir(exist_ok=True)
    comp_dir.mkdir(exist_ok=True)
    cache, frames = {}, []
    for frame in timing["frames"]:
        epoch = frame["epoch"]
        cache.setdefault(epoch, render_bolt.regenerate(data, epoch))
        element = render_bolt.render(cache[epoch], width, height, camera=camera, intensity=frame["intensity"],
                                     element=True, seed=frame["frame"], glow=0.8,
                                     sparks=(frame["time"], strikes, shutter, data["seed"]))
        Image.fromarray(element).save(element_dir / f"frame_{frame['frame']:04d}.png")
        picture = Image.fromarray(render_bolt.composite(plate, element))
        picture.save(comp_dir / f"frame_{frame['frame']:04d}.png")
        frames.append(picture)

    report = flash_check.analyse((np.asarray(f, np.float32) / 255.0 for f in frames), FPS)
    (out / "flash_report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if webp:
        webp.parent.mkdir(parents=True, exist_ok=True)
        small = [f.resize((480, 270), Image.LANCZOS) for f in frames]
        small[0].save(webp, save_all=True, append_images=small[1:], loop=0, duration=round(1000 / FPS),
                      quality=75, method=6)
    return report


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--out", type=Path, default=Path("out"))
    p.add_argument("--seconds", type=float, default=2.0)
    p.add_argument("--webp", type=Path)
    a = p.parse_args(argv)
    report = build(a.out, seconds=a.seconds, webp=a.webp)
    print(f"{a.out / 'comp'}: {report['frames']} frames; flash screen {'PASS' if report['pass'] else 'FAIL'} "
          f"({report['worst_flashes_per_second']} per second)")
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
