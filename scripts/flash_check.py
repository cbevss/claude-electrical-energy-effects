#!/usr/bin/env python3
"""Screen an image sequence or video for flashes that risk triggering photosensitive seizures.

Criteria follow Guideline 1 of Recommendation ITU-R BT.1702-3 for SDR pictures:
    display model   luminance = 200 cd/m2 * V**2.4 per full-range channel V, BT.709 weights
    a transition    a change of 20 cd/m2 or more where the darker state is below 160 cd/m2
    a flash         a pair of opposing transitions
    failure         more than 3 flashes in any one second over more than 25 % of the screen
Pixels that change within about a tenth of a second of each other count as one screen-wide change, so a
flash that blooms or sweeps across the picture over a few frames is still caught.
Saturated red transitions are reported separately (R/(R+G+B) of 0.8 or more in linear light).

This is a pre-delivery screening tool, not a certified test. It ignores viewing geometry and the
pattern guideline. Broadcasters may require a result from an approved analyser.

    python flash_check.py --frames out/seq --fps 24
    python flash_check.py --video master.mp4            (needs ffmpeg and ffprobe on PATH)

Exit code 0 pass, 1 fail, 2 usage or input error. Needs numpy (and Pillow for image folders).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path

PEAK_NITS = 200.0
DELTA_NITS = 20.0
DARK_LIMIT_NITS = 160.0
AREA_LIMIT = 0.25
MAX_FLASHES = 3
ANALYSIS_WIDTH = 160


def luminance(np, rgb):
    """rgb: float array (..., 3) of display code values 0..1. Returns cd/m2."""
    linear = np.power(rgb, 2.4)
    return PEAK_NITS * (0.2126 * linear[..., 0] + 0.7152 * linear[..., 1] + 0.0722 * linear[..., 2])


def saturated_red(np, rgb):
    linear = np.power(rgb, 2.4)
    total = linear.sum(axis=-1)
    return (total > 0.02) & (linear[..., 0] >= 0.8 * total)


class Tracker:
    """Per-pixel detector of opposing luminance transitions, tolerant of ramps spread over frames."""

    def __init__(self, np, first):
        self.np = np
        self.low = first.copy()
        self.high = first.copy()
        self.direction = np.zeros(first.shape, np.int8)

    def step(self, frame):
        np = self.np
        self.low = np.minimum(self.low, frame)
        self.high = np.maximum(self.high, frame)
        up = (frame - self.low >= DELTA_NITS) & (self.low < DARK_LIMIT_NITS) & (self.direction != 1)
        down = (self.high - frame >= DELTA_NITS) & (frame < DARK_LIMIT_NITS) & (self.direction != -1)
        self.direction[up] = 1
        self.direction[down] = -1
        changed = up | down
        # after a transition, and while moving on in the same direction, track the new extreme
        rising = self.direction == 1
        falling = self.direction == -1
        self.low = np.where(changed | rising, frame, self.low)
        self.high = np.where(changed | falling, frame, self.high)
        return up, down


def analyse(frames, fps: float) -> dict:
    """frames: iterable of (h, w, 3) float arrays of display code values 0..1."""
    import numpy as np
    if fps <= 0:
        raise ValueError("fps must be positive")
    tracker = None
    previous_red = None
    transitions, reds, areas = [], [], []
    memory = max(2, round(fps * 0.1))  # frames over which changing areas are accumulated
    last = {}
    count = 0
    for rgb in frames:
        lum = luminance(np, rgb)
        red = saturated_red(np, rgb)
        if tracker is None:
            tracker = Tracker(np, lum)
            last = {sign: np.full(lum.shape, -memory, np.int64) for sign in (1, -1)}
        else:
            up, down = tracker.step(lum)
            last[1][up], last[-1][down] = count, count
            up_area, down_area = (float((count - last[s] < memory).mean()) for s in (1, -1))
            areas.append(round(max(up_area, down_area), 4))
            for sign, area in ((1, up_area), (-1, down_area)):
                # only an opposing screen-wide change counts as a new transition
                if area > AREA_LIMIT and (not transitions or transitions[-1][1] != sign):
                    transitions.append((count, sign))
                    last[sign][:] = count - memory
            if float((red ^ previous_red).mean()) > AREA_LIMIT:
                reds.append(count)
        previous_red = red
        count += 1
    if count == 0:
        raise ValueError("no frames to analyse")
    window = int(math.ceil(fps))

    def worst(indices):
        best = (0, 0)
        for i in indices:
            n = sum(1 for j in indices if i <= j < i + window)
            if n > best[0]:
                best = (n, i)
        return best

    # longest stretch in which flashing never pauses for a full second
    longest, began = 0.0, None
    for (a, _), (b, _) in zip(transitions, transitions[1:]):
        began = a if began is None else began
        if b - a >= window:
            began = b
        longest = max(longest, (b - began) / fps)
    n, at = worst([i for i, _ in transitions])
    red_n, red_at = worst(reds)
    flashes, red_flashes = n // 2, red_n // 2
    passed = flashes <= MAX_FLASHES and red_flashes <= MAX_FLASHES
    return {"frames": count, "fps": fps, "pass": passed,
            "worst_flashes_per_second": flashes, "worst_window_start_frame": at,
            "worst_red_flashes_per_second": red_flashes, "red_window_start_frame": red_at,
            "screen_transition_frames": [i for i, _ in transitions],
            "largest_changing_area": max(areas, default=0.0),
            "longest_flashing_seconds": round(longest, 2), "longer_than_5s_warning": longest > 5,
            "standard": "ITU-R BT.1702-3 guideline 1, SDR screening"}


def image_frames(folder: Path, width: int):
    import numpy as np
    from PIL import Image
    paths = sorted(p for p in folder.iterdir() if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"))
    if not paths:
        raise ValueError(f"no images in {folder}")
    for path in paths:
        with Image.open(path) as im:
            im = im.convert("RGB")
            size = (width, max(1, round(im.height * width / im.width)))
            yield np.asarray(im.resize(size, Image.BOX), np.float32) / 255.0


def find_tool(name: str) -> str:
    path = os.environ.get(name.upper()) or shutil.which(name)
    if not path:
        raise ValueError(f"{name} not found: put it on PATH or set the {name.upper()} environment variable")
    return path


def video_info(path: Path):
    done = subprocess.run([find_tool("ffprobe"), "-v", "error", "-select_streams", "v:0", "-show_entries",
                           "stream=width,height,r_frame_rate", "-of", "json", str(path)],
                          capture_output=True, text=True)
    if done.returncode:
        raise ValueError(f"ffprobe could not read {path}: {done.stderr.strip()}")
    stream = json.loads(done.stdout)["streams"][0]
    num, den = stream["r_frame_rate"].split("/")
    return stream["width"], stream["height"], float(num) / float(den)


def video_frames(path: Path, width: int, source_width: int, source_height: int):
    import numpy as np
    height = max(2, round(source_height * width / source_width / 2) * 2)
    command = [find_tool("ffmpeg"), "-v", "error", "-i", str(path), "-vf",
               f"scale={width}:{height}:flags=area", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    process = subprocess.Popen(command, stdout=subprocess.PIPE)
    size = width * height * 3
    try:
        while True:
            raw = process.stdout.read(size)
            if len(raw) < size:
                break
            yield np.frombuffer(raw, np.uint8).reshape(height, width, 3).astype(np.float32) / 255.0
    finally:
        process.stdout.close()
        if process.wait():
            raise ValueError(f"ffmpeg failed to decode {path}")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument("--frames", type=Path, help="folder of numbered images")
    source.add_argument("--video", type=Path)
    p.add_argument("--fps", type=float, help="required with --frames; read from the file for --video")
    p.add_argument("--width", type=int, default=ANALYSIS_WIDTH, help="analysis width in pixels")
    p.add_argument("--json", type=Path, help="also write the report here")
    a = p.parse_args(argv)
    try:
        if a.video:
            w, h, fps = video_info(a.video)
            report = analyse(video_frames(a.video, a.width, w, h), a.fps or fps)
        else:
            if not a.fps:
                p.error("--frames needs --fps")
            report = analyse(image_frames(a.frames, a.width), a.fps)
    except (ValueError, OSError, ImportError) as problem:
        print(f"flash_check: {problem}", file=sys.stderr)
        return 2
    if a.json:
        a.json.parent.mkdir(parents=True, exist_ok=True)
        a.json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"{'PASS' if report['pass'] else 'FAIL'}: worst {report['worst_flashes_per_second']} flashes and "
          f"{report['worst_red_flashes_per_second']} red flashes in one second "
          f"(limit {MAX_FLASHES}), {report['frames']} frames at {report['fps']:g} fps")
    if report["longer_than_5s_warning"]:
        print(f"warning: flashing continues for {report['longest_flashing_seconds']:g} s; BT.1702 notes that more than "
              "5 s may be a risk even when each second complies")
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
