#!/usr/bin/env python3
"""Restrike and flicker timing for a flash or a sustained arc, sampled per video frame.

Modes:
    lightning  a cloud-to-ground flash: leader, return stroke, subsequent strokes, continuing current
    arc        a sustained arc: mains-rate ripple plus random dropouts and re-ignitions

The envelope is integrated over each frame's shutter window, so events shorter than a frame still
register in proportion to the time the shutter saw them, as on a real camera. A stroke that falls while
the shutter is closed is mostly lost, so --snap (default: first) moves strokes to a frame's start.

--safe limits the plan to at most three flashes in any one-second window by folding surplus strokes
into a steady glow. It is a planning aid; run flash_check.py on the rendered frames as well.

    python restrike.py --mode lightning --seed 4 --fps 24 --out timing.json
    python restrike.py --mode arc --duration 2 --fps 30 --safe --out arc_timing.json

Standard library only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import sys
from pathlib import Path

SCHEMA = "electrical-timing/1"
# Natural negative cloud-to-ground flashes (NHESS 21, 1909, 2021): mean 3.67 strokes per flash,
# interstroke interval geometric mean 57 ms and arithmetic mean 85 ms, continuing current mean 44.5 ms.
MEAN_STROKES = 3.67
INTERVAL_GM_MS = 57.0
INTERVAL_AM_MS = 85.0
# For a lognormal variable, arithmetic mean = geometric mean * exp(sigma**2 / 2).
INTERVAL_SIGMA = math.sqrt(2.0 * math.log(INTERVAL_AM_MS / INTERVAL_GM_MS))


def rng_for(*key) -> random.Random:
    digest = hashlib.sha256("|".join(str(k) for k in key).encode()).digest()
    return random.Random(int.from_bytes(digest[:8], "big"))


def stroke_count(rng: random.Random, mean: float = MEAN_STROKES, maximum: int = 12) -> int:
    """1 + geometric distribution with the requested mean. A modelling choice, not a measured fit."""
    p = 1.0 / max(mean, 1.0)
    count = 1
    while count < maximum and rng.random() > p:
        count += 1
    return count


def lightning_events(seed: int, *, strokes=None, start=0.1, leader=0.06, interval_scale=1.0,
                     continuing_probability=0.3):
    """Pulses of a flash. Times in seconds. Each pulse: fast rise, exponential decay with time constant tau."""
    rng = rng_for(seed, "lightning")
    n = strokes if strokes else stroke_count(rng)
    events = []
    if leader > 0:
        events.append({"type": "leader", "start": max(0.0, start - leader), "end": start, "peak": 0.12})
    t = start
    # no later stroke outlasts the first, so with a lower peak it can never expose a brighter frame
    longest_tau = rng.uniform(0.010, 0.014)
    for i in range(n):
        peak = 1.0 if i == 0 else round(rng.uniform(0.35, 0.8), 3)
        events.append({"type": "stroke", "index": i, "time": round(t, 5), "peak": peak,
                       "tau": round(longest_tau if i == 0 else rng.uniform(0.006, longest_tau), 5), "epoch": i, "branches": i == 0})
        if rng.random() < continuing_probability / max(1, n - i) or (i == n - 1 and rng.random() < continuing_probability):
            length = min(0.3, rng.expovariate(1.0 / 0.0445))
            events.append({"type": "continuing", "start": round(t, 5), "end": round(t + length, 5),
                           "peak": 0.08, "epoch": i})
        gap = INTERVAL_GM_MS / 1000.0 * math.exp(rng.gauss(0.0, INTERVAL_SIGMA)) * interval_scale
        t += min(0.4, max(0.02, gap))
    return events


def snap_strokes(events, fps: float, which: str = "first"):
    """Move strokes to the start of their nearest frame, where the shutter opens. The first keeps its flash together
    by shifting everything after it; "all" then also aligns each later stroke, at least one frame apart."""
    strokes = [e for e in events if e["type"] == "stroke"]
    if which == "none" or not strokes:
        return events
    first = strokes[0]["time"]
    shift = round(first * fps) / fps - first
    moved, previous = {}, -1
    for i, e in enumerate(strokes):
        t = e["time"] + shift
        if i == 0 or which == "all":
            previous = max(round(t * fps), previous + 1)
            t = previous / fps
        moved[e["epoch"]] = t - e["time"]
    out = []
    for e in events:
        delta = moved.get(e.get("epoch"), shift)
        out.append({**e, **{k: round(max(0.0, e[k] + delta), 5) for k in ("time", "start", "end") if k in e}})
    return out


def arc_events(seed: int, duration: float, *, mains_hz=50.0, ripple=0.35, dropouts_per_second=1.2):
    rng = rng_for(seed, "arc")
    events = [{"type": "sustain", "start": 0.0, "end": duration, "peak": 0.8,
               "ripple": ripple, "ripple_hz": 2.0 * mains_hz}]
    t = rng.expovariate(dropouts_per_second) if dropouts_per_second > 0 else duration
    epoch = 0
    while t < duration:
        gap = rng.uniform(0.04, 0.12)
        epoch += 1
        events.append({"type": "dropout", "start": round(t, 5), "end": round(min(duration, t + gap), 5)})
        events.append({"type": "stroke", "time": round(min(duration, t + gap), 5), "peak": 1.0,
                       "tau": 0.02, "epoch": epoch, "branches": True})
        t += gap + rng.expovariate(dropouts_per_second)
    return events


def intensity_at(t: float, events) -> float:
    value = 0.0
    for e in events:
        if e["type"] == "dropout" and e["start"] <= t < e["end"]:
            return 0.0
    for e in events:
        kind = e["type"]
        if kind == "stroke" and t >= e["time"]:
            value = max(value, e["peak"] * math.exp(-(t - e["time"]) / e["tau"]))
        elif kind == "leader" and e["start"] <= t < e["end"]:
            value = max(value, e["peak"] * (t - e["start"]) / (e["end"] - e["start"]))
        elif kind == "continuing" and e["start"] <= t < e["end"]:
            value = max(value, e["peak"])
        elif kind == "sustain" and e["start"] <= t < e["end"]:
            ripple = e["ripple"] * (0.5 - 0.5 * math.cos(2.0 * math.pi * e["ripple_hz"] * t))
            value = max(value, e["peak"] * (1.0 - ripple))
    return value


def shutter_average(events, t0: float, open_time: float, samples: int = 200) -> float:
    step = open_time / samples
    return sum(intensity_at(t0 + (i + 0.5) * step, events) for i in range(samples)) / samples


def sample_frames(events, fps: float, duration: float, shutter_angle: float = 180.0, exposure_gain=None):
    """Per-frame values. exposure_gain scales the integrated value; None makes the brightest frame 1.0."""
    open_time = shutter_angle / 360.0 / fps
    frames = []
    strokes = [e for e in events if e["type"] == "stroke"]
    for f in range(int(round(duration * fps))):
        t0 = f / fps
        raw = shutter_average(events, t0, open_time)
        seen = [e for e in strokes if e["time"] < t0 + open_time]
        frames.append({"frame": f, "time": round(t0, 5), "raw": raw,
                       "epoch": seen[-1].get("epoch", 0) if seen else 0,
                       "branches": bool(seen and seen[-1].get("branches") and seen[-1]["time"] >= t0 - 1.0 / fps),
                       "leader": any(e["type"] == "leader" and e["start"] < t0 + open_time and t0 < e["end"]
                                     for e in events)})
    top = max((x["raw"] for x in frames), default=0.0)
    gain = exposure_gain if exposure_gain else (1.0 / top if top > 0 else 1.0)
    for x in frames:
        x["intensity"] = round(min(1.0, x.pop("raw") * gain), 4)
    return frames


def flashes(values, threshold: float = 0.2):
    """(onset frame, level it rose from) for each flash: a rise of at least threshold, then a fall of the same."""
    found, low, high, rising_at = [], values[0] if values else 0.0, 0.0, None
    for i, v in enumerate(values):
        if rising_at is None:
            low = min(low, v)
            if v - low >= threshold:
                rising_at, high = i, v
        else:
            high = max(high, v)
            if high - v >= threshold:
                found.append((rising_at, low))
                rising_at, low = None, v
    return found


def flash_onsets(values, threshold: float = 0.2):
    return [onset for onset, _ in flashes(values, threshold)]


def worst_flashes_per_second(values, fps: float, threshold: float = 0.2) -> int:
    onsets = flash_onsets(values, threshold)
    window = int(math.ceil(fps))
    return max((sum(1 for j in onsets if i <= j < i + window) for i in onsets), default=0)


def make_safe(values, fps: float, threshold: float = 0.2, limit: int = 3):
    """Allow at most `limit` flashes per rolling second; a surplus one is held just under the threshold.

    Every pass lowers at least one frame that was a whole threshold above its floor to less than that,
    so the loop ends after at most len(values) passes.
    """
    out = list(values)
    window = int(math.ceil(fps))
    while True:
        found = flashes(out, threshold)
        bad = next((found[k] for k in range(limit, len(found))
                    if found[k][0] - found[k - limit][0] < window), None)
        if bad is None:
            return out
        start, floor = bad
        i = start
        while i < len(out) and out[i] >= floor + threshold:
            out[i] = floor + threshold * 0.9
            i += 1


def plan(mode="lightning", seed=1, fps=24.0, duration=1.0, shutter_angle=180.0, safe=False,
         threshold=0.2, crawl_hz=12.0, snap="first", **options) -> dict:
    if fps <= 0 or duration <= 0 or not 0 < shutter_angle <= 360:
        raise ValueError("fps and duration must be positive and shutter angle 0 to 360")
    if mode == "lightning":
        events = snap_strokes(lightning_events(seed, **options), fps, snap)
        if next(e["time"] for e in events if e["type"] == "stroke") >= duration:
            raise ValueError("the first stroke falls after the end: raise --duration or lower --start")
    elif mode == "arc":
        events = arc_events(seed, duration, **options)
    else:
        raise ValueError("mode must be lightning or arc")
    frames = sample_frames(events, fps, duration, shutter_angle)
    if mode == "arc" and crawl_hz > 0:
        # a sustained arc writhes: give its fine structure a new shape crawl_hz times a second
        for frame in frames:
            frame["epoch"] = frame["epoch"] * 1000 + int(frame["frame"] * crawl_hz / fps + 1e-9)
    values = [f["intensity"] for f in frames]
    before = worst_flashes_per_second(values, fps, threshold)
    if safe:
        for frame, value in zip(frames, make_safe(values, fps, threshold)):
            frame["intensity"] = value
    after = worst_flashes_per_second([f["intensity"] for f in frames], fps, threshold)
    return {"schema": SCHEMA, "mode": mode, "seed": seed, "fps": fps, "duration": duration,
            "shutter_angle": shutter_angle, "safe": safe, "flash_threshold": threshold,
            "worst_flashes_per_second": after, "worst_before_safety": before,
            "events": events, "frames": frames}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--mode", choices=("lightning", "arc"), default="lightning")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--fps", type=float, default=24.0)
    p.add_argument("--duration", type=float, default=1.0, help="seconds")
    p.add_argument("--shutter-angle", type=float, default=180.0)
    p.add_argument("--strokes", type=int, help="lightning: force the number of return strokes")
    p.add_argument("--start", type=float, help="lightning: time of the first return stroke")
    p.add_argument("--interval-scale", type=float, help="lightning: stretch the gaps between strokes")
    p.add_argument("--snap", choices=("first", "all", "none"), default="first",
                   help="lightning: align strokes to the shutter opening; 'all' makes every stroke register")
    p.add_argument("--mains-hz", type=float, help="arc: supply frequency; the light ripples at twice this")
    p.add_argument("--dropouts", type=float, help="arc: mean dropouts per second")
    p.add_argument("--crawl-hz", type=float, default=12.0, help="arc: new fine shape this many times a second")
    p.add_argument("--safe", action="store_true", help="limit to three flashes per rolling second")
    p.add_argument("--out", type=Path)
    a = p.parse_args(argv)
    names = {"lightning": {"strokes": "strokes", "start": "start", "interval_scale": "interval_scale"},
             "arc": {"mains_hz": "mains_hz", "dropouts": "dropouts_per_second"}}[a.mode]
    options = {target: getattr(a, src) for src, target in names.items() if getattr(a, src) is not None}
    try:
        result = plan(a.mode, a.seed, a.fps, a.duration, a.shutter_angle, a.safe,
                      crawl_hz=a.crawl_hz, snap=a.snap, **options)
    except ValueError as problem:
        print(f"restrike: {problem}", file=sys.stderr)
        return 2
    text = json.dumps(result, indent=1)
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(text + "\n", encoding="utf-8")
        times = [e["time"] for e in result["events"] if e["type"] == "stroke"]
        strokes, late = len(times), sum(t >= a.duration for t in times)
        print(f"{a.out}: {len(result['frames'])} frames, {strokes} strokes, "
              f"worst {result['worst_flashes_per_second']} flashes in any second")
        if late:
            print(f"warning: {late} stroke(s) fall after {a.duration:g} s and will not be seen; raise --duration",
                  file=sys.stderr)
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
