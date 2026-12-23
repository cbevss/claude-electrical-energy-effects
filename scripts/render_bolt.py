#!/usr/bin/env python3
"""Render channel JSON from lightning.py to PNG frames with a white-hot core, wide glow and lit ground.

The pipeline is linear light throughout: core (max-combined, so joints do not bead), glow (the core
convolved with a sum of Gaussians), optional ground plane lit by the channel, optional contact sparks,
then an exponential tone curve and sRGB encoding.

    python render_bolt.py --bolt bolt.json --ground 0 --out-dir out/still
    python render_bolt.py --bolt bolt.json --timing timing.json --ground 0 --out-dir out/seq --webp strike.webp
    python render_bolt.py --bolt bolt.json --timing arc.json --sparks --element --out-dir out/element
    python render_bolt.py --bolt px.json --timing arc.json --pixel-space --plate plate.png --out-dir out/comp

--pixel-space reads the JSON as pixels of the output frame with y up, so plate pixel (x, y) is the point
(x, height - y, 0). --plate relights a still, or a folder of numbered stills, and adds the effect to it.

Needs numpy and Pillow.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lightning  # noqa: E402


def need():
    try:
        import numpy as np
        from PIL import Image
    except ImportError as problem:
        raise SystemExit(f"render_bolt: {problem}. Install with: python -m pip install numpy pillow")
    return np, Image


PALETTES = {
    # linear-light multipliers: (core, glow)
    "storm": ((0.92, 0.95, 1.0), (0.22, 0.30, 1.0)),
    "violet": ((0.95, 0.90, 1.0), (0.48, 0.20, 1.0)),
    "cyan": ((0.90, 1.0, 1.0), (0.05, 0.62, 1.0)),
    "amber": ((1.0, 0.94, 0.80), (1.0, 0.36, 0.05)),
}
# (sigma as a fraction of image height, peak brightness relative to the core). Tripling radii with
# falling peaks approximate the long tail of light scattered in moist or hazy air.
GLOW = ((0.004, 0.50), (0.012, 0.22), (0.036, 0.09), (0.108, 0.035))


class Camera:
    """Pinhole camera looking along -z at a target, y up."""

    pixel_space = False

    def __init__(self, width, height, target, distance, fov_y=35.0):
        self.width, self.height = width, height
        self.pos = (target[0], target[1], target[2] + distance)
        self.distance = distance
        self.focal = 0.5 * height / math.tan(math.radians(fov_y) / 2)

    def project(self, p):
        depth = max(1e-6, self.pos[2] - p[2])
        x = self.width / 2 + self.focal * (p[0] - self.pos[0]) / depth
        y = self.height / 2 - self.focal * (p[1] - self.pos[1]) / depth
        return x, y, self.distance / depth


def frame_camera(data, width, height, margin=1.12, fov_y=35.0, ground=None):
    pts = [p for c in data["channels"] for p in c["points"]]
    if ground is not None:
        pts = pts + [[pts[0][0], ground, 0.0]]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    target = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, 0.0)
    span_y = max(max(ys) - min(ys), (max(xs) - min(xs)) * height / width, 1e-3) * margin
    if ground is not None:
        # leave room below the strike point for the lit surface
        span_y *= 1.18
        target = (target[0], target[1] - 0.06 * span_y, 0.0)
    distance = span_y / 2 / math.tan(math.radians(fov_y) / 2)
    return Camera(width, height, target, distance, fov_y)


def pixel_camera(width, height, fov_y=35.0):
    """One unit is one pixel in the plane z = 0, with the origin at the bottom left of the frame."""
    camera = Camera(width, height, (width / 2, height / 2, 0.0), height / 2 / math.tan(math.radians(fov_y) / 2), fov_y)
    camera.pixel_space = True
    return camera


def draw_segment(np, buffer, a, b, radius_a, radius_b, value):
    """Max-combine an anti-aliased tapered capsule with a Gaussian cross-section."""
    height, width = buffer.shape
    pad = max(radius_a, radius_b) * 3 + 1
    x0, x1 = int(max(0, min(a[0], b[0]) - pad)), int(min(width, max(a[0], b[0]) + pad + 1))
    y0, y1 = int(max(0, min(a[1], b[1]) - pad)), int(min(height, max(a[1], b[1]) + pad + 1))
    if x0 >= x1 or y0 >= y1:
        return
    ys, xs = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    xs, ys = xs + 0.5 - a[0], ys + 0.5 - a[1]
    dx, dy = b[0] - a[0], b[1] - a[1]
    length2 = dx * dx + dy * dy
    t = np.clip((xs * dx + ys * dy) / length2, 0, 1) if length2 > 1e-12 else np.zeros_like(xs)
    d2 = (xs - t * dx) ** 2 + (ys - t * dy) ** 2
    radius = radius_a + (radius_b - radius_a) * t
    # below about 0.6 px a line aliases; keep the radius and dim instead
    drawn = np.maximum(radius, 0.6)
    patch = value * np.minimum(1.0, radius / 0.6) * np.exp(-d2 / (drawn * drawn))
    region = buffer[y0:y1, x0:x1]
    np.maximum(region, patch.astype(np.float32), out=region)


def draw_channels(np, camera, data, core_px, intensity=1.0, branch_gain=1.0, reveal=None):
    """reveal: distance along the tree already grown by the leader (None = everything)."""
    buffer = np.zeros((camera.height, camera.width), np.float32)
    for channel in data["channels"]:
        gain = channel["intensity"] * intensity * (1.0 if channel["level"] == 0 else branch_gain)
        if gain <= 0.002:
            continue
        points, distance = channel["points"], channel["distance"]
        n = len(points) - 1
        for i in range(n):
            if reveal is not None and distance[i] > reveal:
                break
            a, b = camera.project(points[i]), camera.project(points[i + 1])
            # branches taper to nothing at the tip, the main channel keeps its width
            ta = 1.0 if channel["level"] == 0 else 1.0 - 0.85 * i / n
            tb = 1.0 if channel["level"] == 0 else 1.0 - 0.85 * (i + 1) / n
            ra = core_px * channel["width"] * ta * a[2] / 2
            rb = core_px * channel["width"] * tb * b[2] / 2
            draw_segment(np, buffer, a, b, ra, rb, gain)
    return buffer


def glow_from_core(np, core, core_px, scales=GLOW, amount=1.0):
    """FFT convolution of the core with a sum of Gaussians, each sized to reach its stated peak on a line."""
    if amount <= 0 or not core.any():
        return np.zeros_like(core)
    height, width = core.shape
    pad = int(3 * max(s for s, _ in scales) * height) + 2
    shape = (height + 2 * pad, width + 2 * pad)
    padded = np.zeros(shape, np.float32)
    padded[pad:pad + height, pad:pad + width] = core
    fy = np.fft.fftfreq(shape[0])[:, None]
    fx = np.fft.rfftfreq(shape[1])[None, :]
    f2 = fx * fx + fy * fy
    transfer = np.zeros_like(f2)
    for sigma_fraction, peak in scales:
        sigma = sigma_fraction * height
        # a line of 1/e radius r convolved with a unit-area Gaussian peaks near r / (sigma * sqrt(2))
        weight = peak * sigma * math.sqrt(2.0) / (core_px / 2.0)
        transfer += weight * np.exp(-2.0 * math.pi ** 2 * sigma ** 2 * f2)
    out = np.fft.irfft2(np.fft.rfft2(padded) * transfer, s=shape)
    return np.maximum(out[pad:pad + height, pad:pad + width], 0).astype(np.float32) * amount


def light_samples(data, count=40):
    main = data["channels"][0]["points"]
    step = max(1, (len(main) - 1) // count)
    return main[::step]


def ground_light(np, camera, data, ground_y, strength, albedo=0.016, reveal=None):
    """Irradiance on the plane y = ground_y from the main channel treated as a line of point emitters."""
    out = np.zeros((camera.height, camera.width), np.float32)
    ys, xs = np.mgrid[0:camera.height, 0:camera.width].astype(np.float32)
    dy = -(ys + 0.5 - camera.height / 2) / camera.focal
    dx = (xs + 0.5 - camera.width / 2) / camera.focal
    hit = dy < -1e-4
    t = np.where(hit, (ground_y - camera.pos[1]) / np.where(hit, dy, -1.0), 0.0)
    hit &= (t > 0) & (t < camera.distance * 6)
    if not hit.any() or strength <= 0:
        return out
    gx, gz = camera.pos[0] + dx * t, camera.pos[2] - t
    samples = light_samples(data)
    count = len(samples)
    if reveal is not None:  # a leader lights the ground only from the part that has grown
        main = data["channels"][0]
        grown = sum(d <= reveal for d in main["distance"]) / len(main["distance"])
        samples = samples[:max(1, round(grown * count))]
    total = lightning.norm(lightning.sub(data["end"], data["start"]))
    soft = (0.03 * total) ** 2
    accum = np.zeros_like(gx)
    for p in samples:
        height = max(p[1] - ground_y, 0.02 * total)
        d2 = (gx - p[0]) ** 2 + (gz - p[2]) ** 2 + height ** 2 + soft
        accum += height / (d2 * np.sqrt(d2))  # Lambert cosine over inverse square
    accum *= total * total / count  # dimensionless, so scene scale does not matter
    fade = np.clip(2.0 - t / (camera.distance * 3), 0, 1)
    out[hit] = (accum * albedo * strength * fade)[hit]
    return out


def contact_sparks(np, camera, data, core_px, time, strikes, shutter, seed, count=26, ground=None):
    """Short ballistic streaks from the contact point after each strike. For full systems see particle-simulation."""
    buffer = np.zeros((camera.height, camera.width), np.float32)
    origin = data["end"]
    size = lightning.norm(lightning.sub(data["end"], data["start"]))
    gravity, drag = 9.81 if size > 5 and not camera.pixel_space else size * 3.0, 3.0

    def position(v, age):
        k = (1 - math.exp(-drag * age)) / drag  # linear drag, closed form
        x = origin[0] + v[0] * k
        y = origin[1] + v[1] * k - gravity * (age - k) / drag
        z = origin[2] + v[2] * k
        if ground is not None and y < ground:
            y = ground + (ground - y) * 0.3
        return (x, y, z)

    for number, when in enumerate(strikes):
        rng = random.Random(seed * 1009 + number)
        for _ in range(count):
            life = rng.uniform(0.08, 0.4)
            speed = size * rng.uniform(0.3, 1.3)
            theta, up = rng.uniform(0, 2 * math.pi), rng.uniform(0.15, 1.0)
            flat = math.sqrt(1 - up * up)
            v = (speed * flat * math.cos(theta), speed * up, speed * flat * math.sin(theta) * 0.5)
            age = time + shutter - when
            if age <= 0 or age - shutter > life:
                continue
            tail = max(0.0, age - max(shutter, 0.012))
            a, b = camera.project(position(v, tail)), camera.project(position(v, min(age, life)))
            heat = max(0.15, 1.0 - min(age, life) / life)
            draw_segment(np, buffer, a, b, core_px * 0.12, core_px * 0.2, heat)
    return buffer


def tonemap(np, linear, exposure):
    mapped = 1.0 - np.exp(-np.maximum(linear, 0) * exposure)
    return np.where(mapped <= 0.0031308, mapped * 12.92, 1.055 * np.power(mapped, 1 / 2.4) - 0.055)


def to_linear(np, srgb):
    return np.where(srgb <= 0.04045, srgb / 12.92, ((srgb + 0.055) / 1.055) ** 2.4)


def to_srgb(np, linear):
    linear = np.clip(linear, 0, 1)
    return np.where(linear <= 0.0031308, linear * 12.92, 1.055 * linear ** (1 / 2.4) - 0.055)


def composite(plate, element, relight=14.0):
    """Relight an 8-bit sRGB plate with a very soft copy of the element, then add the element, in linear light.

    Multiplying keeps black black and surfaces their own colour; adding the soft glow would look like fog."""
    np, Image = need()
    from PIL import ImageFilter
    h, w, _ = element.shape
    small = Image.fromarray(element).resize((max(1, w // 4), max(1, h // 4)))
    soft = small.filter(ImageFilter.GaussianBlur(h / 40)).resize((w, h), Image.BILINEAR)
    light = to_linear(np, np.asarray(soft, np.float32) / 255.0)
    linear = to_linear(np, np.asarray(plate, np.float32) / 255.0) * (1.0 + relight * light)
    linear = linear + to_linear(np, element.astype(np.float32) / 255.0)
    return (to_srgb(np, linear) * 255 + 0.5).astype(np.uint8)


def load_plates(Image, path):
    """One still, or a folder of numbered stills. Returns a list of paths and the picture size."""
    paths = [path] if path.is_file() else sorted(
        p for p in path.glob("*") if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".tif", ".tiff"))
    if not paths:
        raise ValueError(f"no plate image at {path}")
    with Image.open(paths[0]) as first:
        return paths, first.size


def to_8bit(np, rgb, seed):
    # triangular dither of one code value hides banding in the glow tail
    rng = np.random.default_rng(seed)
    noise = rng.random(rgb.shape, np.float32) - rng.random(rgb.shape, np.float32)
    return np.clip(rgb * 255.0 + noise * 0.8, 0, 255).astype(np.uint8)


def render(data, width=960, height=540, *, camera=None, intensity=1.0, palette="storm", core_px=None,
           glow=1.0, exposure=2.2, ground=None, branch_gain=1.0, reveal=None, sparks=None,
           background=(0.0012, 0.0018, 0.004), element=False, seed=0):
    """Return an (h, w, 3) uint8 image."""
    np, _ = need()
    camera = camera or frame_camera(data, width, height, ground=ground)
    core_px = core_px or max(1.4, height / 190.0)
    core_colour, glow_colour = (np.array(c, np.float32) for c in PALETTES[palette])
    core = draw_channels(np, camera, data, core_px, intensity, branch_gain, reveal)
    linear = core[..., None] * core_colour * 3.0
    linear += glow_from_core(np, core, core_px, amount=glow)[..., None] * glow_colour * 1.4
    if sparks:
        time, strikes, shutter, spark_seed = sparks
        hot = contact_sparks(np, camera, data, core_px, time, strikes, shutter, spark_seed, ground=ground)
        if hot.any():
            colour = np.array((1.0, 0.55, 0.18), np.float32)
            linear += hot[..., None] * colour * 2.5
            linear += glow_from_core(np, hot, core_px * 0.3, GLOW[:2], glow)[..., None] * colour
    if not element:
        linear += np.array(background, np.float32)
        if ground is not None:
            light = ground_light(np, camera, data, ground, intensity, reveal=reveal)
            linear += light[..., None] * glow_colour * 0.6 + light[..., None] * 0.25
    return to_8bit(np, tonemap(np, linear, exposure), seed)


def regenerate(data, epoch):
    params = data["params"]
    return lightning.generate(data["start"], data["end"], seed=data["seed"], epoch=epoch, **params)


def render_sequence(data, timing, width, height, *, camera=None, sparks=False, ground=None, **options):
    """Yield one image per timing frame. The camera is fixed on the first geometry."""
    camera = camera or frame_camera(data, width, height, ground=ground)
    longest = max(max(c["distance"]) for c in data["channels"])
    leaders = [e for e in timing["events"] if e["type"] == "leader"]
    strikes = [e["time"] for e in timing["events"] if e["type"] == "stroke"]
    shutter = timing["shutter_angle"] / 360.0 / timing["fps"]
    cache = {}
    for frame in timing["frames"]:
        epoch = data["epoch"] + frame["epoch"]
        if epoch not in cache:
            cache[epoch] = regenerate(data, epoch)
        intensity, reveal, branch_gain = frame["intensity"], None, 1.0 if frame["branches"] else 0.0
        in_leader = frame["leader"] and leaders and strikes and frame["time"] + shutter <= strikes[0]
        if in_leader:
            e = leaders[0]
            progress = (frame["time"] + shutter - e["start"]) / max(1e-6, e["end"] - e["start"])
            reveal, branch_gain = longest * min(1.0, max(0.05, progress)), 1.0
            intensity = max(intensity, 0.08)
        if timing["mode"] == "arc":
            branch_gain = 1.0
        yield render(cache[epoch], width, height, camera=camera, intensity=intensity, ground=ground,
                     reveal=reveal, branch_gain=branch_gain, seed=frame["frame"],
                     sparks=(frame["time"], strikes, shutter, data["seed"]) if sparks else None, **options)


def parse_size(text):
    try:
        w, h = (int(v) for v in text.lower().split("x"))
        if w < 16 or h < 16:
            raise ValueError
    except ValueError:
        raise argparse.ArgumentTypeError(f"size must look like 960x540, got {text!r}")
    return w, h


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--bolt", type=Path, required=True, help="JSON from lightning.py")
    p.add_argument("--timing", type=Path, help="JSON from restrike.py; without it one still is written")
    p.add_argument("--out-dir", type=Path, required=True)
    p.add_argument("--size", type=parse_size, help="default 960x540, or the size of --plate")
    p.add_argument("--pixel-space", action="store_true", help="JSON units are output pixels, origin bottom left, y up")
    p.add_argument("--plate", type=Path, help="still or folder of stills to relight and composite onto (implies --element)")
    p.add_argument("--relight", type=float, default=14.0, help="strength of the light the effect casts on the plate")
    p.add_argument("--palette", choices=sorted(PALETTES), default="storm")
    p.add_argument("--core-px", type=float, help="core diameter in pixels at the focus plane (default height/190)")
    p.add_argument("--glow", type=float, default=1.0, help="0 disables, to add bloom in the composite instead")
    p.add_argument("--exposure", type=float, default=2.2)
    p.add_argument("--ground", type=float, help="height of a ground plane lit by the channel")
    p.add_argument("--sparks", action="store_true", help="contact sparks at the end point after each strike")
    p.add_argument("--element", action="store_true", help="black background, no ground: for Add/Screen compositing")
    p.add_argument("--webp", type=Path, help="also write an animated WebP of the sequence")
    p.add_argument("--sheet", type=Path, help="also write a contact sheet of the frames")
    p.add_argument("--sheet-columns", type=int, default=4)
    a = p.parse_args(argv)
    np, Image = need()
    try:
        data = json.loads(a.bolt.read_text(encoding="utf-8"))
        if data.get("schema") != lightning.SCHEMA:
            raise ValueError(f"{a.bolt} is not {lightning.SCHEMA} JSON")
        timing = json.loads(a.timing.read_text(encoding="utf-8")) if a.timing else None
        plates, plate_size = load_plates(Image, a.plate) if a.plate else ([], None)
        if plates and a.size and a.size != plate_size:
            raise ValueError(f"--size must match the plate, which is {plate_size[0]}x{plate_size[1]}")
        if timing and len(plates) > 1 and len(plates) < len(timing["frames"]):
            raise ValueError(f"{len(plates)} plates for {len(timing['frames'])} timing frames")
    except (OSError, ValueError) as problem:
        print(f"render_bolt: {problem}", file=sys.stderr)
        return 2
    width, height = a.size or plate_size or (960, 540)
    camera = pixel_camera(width, height) if a.pixel_space else None
    options = dict(palette=a.palette, core_px=a.core_px, glow=a.glow, exposure=a.exposure,
                   element=a.element or bool(plates), camera=camera)
    a.out_dir.mkdir(parents=True, exist_ok=True)
    if timing:
        images = render_sequence(data, timing, width, height, ground=a.ground, sparks=a.sparks, **options)
    else:
        images = [render(data, width, height, ground=a.ground, **options)]
    frames = []
    for number, image in enumerate(images):
        if plates:
            with Image.open(plates[min(number, len(plates) - 1)]) as plate:
                image = composite(plate.convert("RGB"), image, a.relight)
        picture = Image.fromarray(image)
        picture.save(a.out_dir / f"frame_{number:04d}.png")
        frames.append(picture)
    if a.webp and timing:
        a.webp.parent.mkdir(parents=True, exist_ok=True)
        frames[0].save(a.webp, save_all=True, append_images=frames[1:], loop=0,
                       duration=round(1000 / timing["fps"]), quality=80, method=6)
    if a.sheet:
        a.sheet.parent.mkdir(parents=True, exist_ok=True)
        contact_sheet(Image, frames, a.sheet_columns).save(a.sheet, quality=88)
    print(f"{a.out_dir}: {len(frames)} frame(s) at {width}x{height}")
    return 0


def contact_sheet(Image, frames, columns=4, cell_width=240):
    from PIL import ImageDraw
    columns = max(1, min(columns, len(frames)))
    scale = cell_width / frames[0].width
    cell = (cell_width, round(frames[0].height * scale))
    rows = math.ceil(len(frames) / columns)
    sheet = Image.new("RGB", (columns * cell[0] + (columns - 1) * 2, rows * cell[1] + (rows - 1) * 2), (40, 40, 40))
    draw = ImageDraw.Draw(sheet)
    for i, frame in enumerate(frames):
        x, y = (i % columns) * (cell[0] + 2), (i // columns) * (cell[1] + 2)
        sheet.paste(frame.resize(cell, Image.LANCZOS), (x, y))
        draw.text((x + 4, y + 3), f"f{i}", fill=(200, 200, 200))
    return sheet


if __name__ == "__main__":
    sys.exit(main())
