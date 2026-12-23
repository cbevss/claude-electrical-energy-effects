#!/usr/bin/env python3
"""Seeded lightning and arc geometry: midpoint displacement with branching, exported as JSON polylines.

The geometry is deterministic for a given set of parameters. Displacement is keyed by
(seed, channel, subdivision level, epoch), so changing --epoch re-jitters only the levels finer than
--stable-levels: the channel keeps its shape and its fine structure crawls, which is how a restrike or a
sustained arc should look. Changing --branches never alters the main channel.

Examples:
    python lightning.py --start 0 10 0 --end 1 0 0 --seed 7 --out bolt.json
    python lightning.py --preset arc-contact --start -1 0 0 --end 1 0 0 --epoch 3 --out arc.json
    python lightning.py --list-presets

Standard library only. Coordinates are unit-agnostic (metres in the presets), y is up.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import sys
from pathlib import Path

SCHEMA = "electrical-channels/1"
PRESET_FILE = Path(__file__).resolve().parent.parent / "templates" / "bolt-presets.json"

DEFAULTS = {
    "levels": 7,            # subdivision passes on the main channel: 2**levels segments
    "jitter": 0.18,         # first-pass maximum offset as a fraction of the chord length
    "hurst": 0.85,          # offset shrinks by 2**-hurst each pass; lower is rougher
    "stable_levels": 4,     # passes that ignore --epoch, so the large shape holds still
    "branches": 7,          # exact number of primary branches
    "branch_depth": 2,      # 1 = primary only, 2 = branches on branches
    "branch_angle": 16.0,   # mean angle to the parent channel, degrees
    "branch_angle_sd": 6.0,
    "branch_length": 0.45,  # mean fraction of the parent's remaining length
    "branch_intensity": 0.4,
    "branch_width": 0.55,
    "planar": False,        # offsets stay sideways to z: a chord drawn in the x-y plane gives a flat x-y figure
    "sag": 0.0,             # upward bow at mid-span as a fraction of the chord (buoyant arcs)
}

Vec = tuple


def add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def mul(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def norm(a):
    return math.sqrt(dot(a, a))


def unit(a):
    n = norm(a)
    return (0.0, 0.0, 0.0) if n == 0 else mul(a, 1.0 / n)


def basis(direction, planar=False):
    """Two unit vectors perpendicular to direction. In planar mode the second one is zero."""
    d = unit(direction)
    if planar:
        side = unit(cross((0.0, 0.0, 1.0), d))
        if norm(side) == 0:
            side = (1.0, 0.0, 0.0)
        return side, (0.0, 0.0, 0.0)
    helper = (0.0, 0.0, 1.0) if abs(d[2]) < 0.9 else (1.0, 0.0, 0.0)
    u = unit(cross(helper, d))
    return u, cross(d, u)


def rng_for(*key) -> random.Random:
    """A reproducible generator for one (seed, purpose, ...) key, independent of call order."""
    digest = hashlib.sha256("|".join(str(k) for k in key).encode()).digest()
    return random.Random(int.from_bytes(digest[:8], "big"))


def max_deviation(chord: float, jitter: float, hurst: float, levels: int) -> float:
    """Upper bound on how far any point can sit from the start-end chord (geometric series)."""
    ratio = 2.0 ** -hurst
    return chord * jitter * sum(ratio ** k for k in range(levels))


def displace(start, end, *, levels, jitter, hurst, seed, key, epoch=0, stable_levels=4, planar=False):
    """Midpoint displacement between two fixed endpoints. Returns 2**levels + 1 points."""
    points = [tuple(float(v) for v in start), tuple(float(v) for v in end)]
    amplitude = jitter * norm(sub(end, start))
    for level in range(levels):
        rng = rng_for(seed, key, level, epoch if level >= stable_levels else 0)
        out = [points[0]]
        for a, b in zip(points, points[1:]):
            mid = mul(add(a, b), 0.5)
            u, v = basis(sub(b, a), planar)
            if planar:
                offset = mul(u, rng.uniform(-1.0, 1.0) * amplitude)
            else:
                # uniform over a disc, so the offset magnitude never exceeds the amplitude
                radius = amplitude * math.sqrt(rng.random())
                theta = rng.uniform(0.0, 2.0 * math.pi)
                offset = add(mul(u, radius * math.cos(theta)), mul(v, radius * math.sin(theta)))
            out.append(add(mid, offset))
            out.append(b)
        points = out
        amplitude *= 2.0 ** -hurst
    return points


def arc_lengths(points, start_at=0.0):
    total, out = start_at, [start_at]
    for a, b in zip(points, points[1:]):
        total += norm(sub(b, a))
        out.append(total)
    return out


def apply_sag(points, sag, chord):
    """Parabolic bow towards +y that leaves both endpoints where they are."""
    n = len(points) - 1
    return [add(p, (0.0, 4.0 * sag * chord * (i / n) * (1 - i / n), 0.0)) for i, p in enumerate(points)]


def branch_direction(tangent, angle_deg, rng, planar):
    u, v = basis(tangent, planar)
    a = math.radians(angle_deg)
    if planar:
        side = mul(u, 1.0 if rng.random() < 0.5 else -1.0)
    else:
        theta = rng.uniform(0.0, 2.0 * math.pi)
        side = add(mul(u, math.cos(theta)), mul(v, math.sin(theta)))
    return unit(add(mul(unit(tangent), math.cos(a)), mul(side, math.sin(a))))


def generate(start, end, seed=1, epoch=0, **overrides) -> dict:
    """Build a channel tree. See DEFAULTS for the parameters."""
    params = dict(DEFAULTS)
    unknown = set(overrides) - set(params)
    if unknown:
        raise ValueError(f"unknown parameter(s): {', '.join(sorted(unknown))}")
    params.update(overrides)
    validate_params(params)
    chord = norm(sub(end, start))
    if chord == 0:
        raise ValueError("start and end must differ")

    main = displace(start, end, levels=params["levels"], jitter=params["jitter"], hurst=params["hurst"],
                    seed=seed, key="main", epoch=epoch, stable_levels=params["stable_levels"],
                    planar=params["planar"])
    if params["sag"]:
        main = apply_sag(main, params["sag"], chord)
    channels = [{
        "id": "main", "level": 0, "parent": None, "parent_index": None,
        "intensity": 1.0, "width": 1.0, "points": main, "distance": arc_lengths(main),
    }]

    def grow(parent, count, level):
        n = len(parent["points"])
        # skip the first tenth and the last quarter: a fork next to the strike point reads as a split channel
        candidates = list(range(max(1, n // 10), max(2, (3 * n) // 4)))
        rng = rng_for(seed, "sites", parent["id"])
        rng.shuffle(candidates)
        sites = sorted(candidates[:count])
        for number, index in enumerate(sites):
            cid = f"{parent['id']}.{number}"
            brng = rng_for(seed, "branch", cid)
            here = parent["points"][index]
            tangent = sub(parent["points"][min(index + 4, n - 1)], parent["points"][max(index - 4, 0)])
            angle = max(4.0, brng.gauss(params["branch_angle"], params["branch_angle_sd"]))
            direction = branch_direction(tangent, angle, brng, params["planar"])
            remaining = parent["distance"][-1] - parent["distance"][index]
            length = remaining * params["branch_length"] * brng.uniform(0.6, 1.4)
            if length <= 0:
                continue
            tip = add(here, mul(direction, length))
            levels = max(2, params["levels"] - 2 * level)
            points = displace(here, tip, levels=levels, jitter=params["jitter"], hurst=params["hurst"],
                              seed=seed, key=cid, epoch=epoch,
                              stable_levels=max(1, params["stable_levels"] - 2 * level),
                              planar=params["planar"])
            child = {
                "id": cid, "level": level, "parent": parent["id"], "parent_index": index,
                "intensity": params["branch_intensity"] ** level,
                "width": params["branch_width"] ** level,
                "points": points, "distance": arc_lengths(points, parent["distance"][index]),
            }
            channels.append(child)
            if level < params["branch_depth"]:
                grow(child, max(0, count // 3), level + 1)

    if params["branches"] and params["branch_depth"]:
        grow(channels[0], params["branches"], 1)

    for channel in channels:
        channel["points"] = [[round(v, 5) for v in p] for p in channel["points"]]
        channel["distance"] = [round(v, 5) for v in channel["distance"]]
    return {
        "schema": SCHEMA, "seed": seed, "epoch": epoch, "up_axis": "y",
        "start": [float(v) for v in start], "end": [float(v) for v in end],
        "params": params, "channels": channels,
    }


def validate_params(p):
    if not 1 <= p["levels"] <= 11:
        raise ValueError("levels must be 1..11 (2**levels segments per channel)")
    if not 0 <= p["jitter"] <= 0.5:
        raise ValueError("jitter must be 0..0.5")
    if not 0.1 <= p["hurst"] <= 1.5:
        raise ValueError("hurst must be 0.1..1.5")
    if not 0 <= p["branches"] <= 64:
        raise ValueError("branches must be 0..64")
    if not 0 <= p["branch_depth"] <= 3:
        raise ValueError("branch_depth must be 0..3")


def load_presets(path: Path = PRESET_FILE) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))["presets"]


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--start", nargs=3, type=float, default=[0.0, 10.0, 0.0], metavar=("X", "Y", "Z"))
    p.add_argument("--end", nargs=3, type=float, default=[0.0, 0.0, 0.0], metavar=("X", "Y", "Z"))
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--epoch", type=int, default=0, help="re-jitter index for restrikes and crawling arcs")
    p.add_argument("--preset", help="name from templates/bolt-presets.json; explicit flags override it")
    p.add_argument("--list-presets", action="store_true")
    for name, default in DEFAULTS.items():
        flag = "--" + name.replace("_", "-")
        if isinstance(default, bool):
            p.add_argument(flag, action="store_true", default=None)
        else:
            p.add_argument(flag, type=type(default), default=None, help=f"default {default}")
    p.add_argument("--out", type=Path, help="write JSON here (default: standard output)")
    return p


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        presets = load_presets() if (args.preset or args.list_presets) else {}
        if args.list_presets:
            for name, entry in presets.items():
                print(f"{name:18s} {entry['use']}")
            return 0
        overrides = {}
        if args.preset:
            if args.preset not in presets:
                parser.error(f"unknown preset {args.preset!r}; try --list-presets")
            overrides.update(presets[args.preset]["params"])
        overrides.update({k: getattr(args, k) for k in DEFAULTS if getattr(args, k) is not None})
        data = generate(args.start, args.end, seed=args.seed, epoch=args.epoch, **overrides)
    except (ValueError, OSError) as problem:
        print(f"lightning: {problem}", file=sys.stderr)
        return 2
    text = json.dumps(data, separators=(",", ":"))
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
        segments = sum(len(c["points"]) - 1 for c in data["channels"])
        print(f"{args.out}: {len(data['channels'])} channels, {segments} segments")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
