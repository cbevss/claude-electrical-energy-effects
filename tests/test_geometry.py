import json
import math
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import lightning  # noqa: E402

START, END = (0.0, 10.0, 0.0), (1.0, 0.0, 0.0)


def distance_to_chord(p, a, b):
    ab, ap = lightning.sub(b, a), lightning.sub(p, a)
    t = max(0.0, min(1.0, lightning.dot(ap, ab) / lightning.dot(ab, ab)))
    return lightning.norm(lightning.sub(ap, lightning.mul(ab, t)))


def test_endpoints_are_fixed_and_point_count_is_a_power_of_two_plus_one():
    for seed in range(8):
        points = lightning.generate(START, END, seed=seed, levels=6)["channels"][0]["points"]
        assert points[0] == list(START) and points[-1] == list(END)
        assert len(points) == 2 ** 6 + 1


@pytest.mark.parametrize("hurst", [0.5, 0.85, 1.0])
def test_displacement_is_bounded_by_the_geometric_series(hurst):
    bound = lightning.max_deviation(lightning.norm(lightning.sub(END, START)), 0.2, hurst, 8)
    for seed in range(20):
        data = lightning.generate(START, END, seed=seed, levels=8, jitter=0.2, hurst=hurst, branches=0)
        assert max(distance_to_chord(p, START, END) for p in data["channels"][0]["points"]) <= bound + 1e-4


def test_series_bound_known_value():
    # ratio 1/2 over three passes: 1 + 0.5 + 0.25
    assert lightning.max_deviation(10.0, 0.1, 1.0, 3) == pytest.approx(1.75)


def test_primary_branch_count_is_exact_and_total_within_range():
    for seed in range(20):
        channels = lightning.generate(START, END, seed=seed, branches=7, branch_depth=2)["channels"]
        primary = [c for c in channels if c["level"] == 1]
        assert len(primary) == 7
        assert 7 <= len(channels) - 1 <= 7 + 7 * (7 // 3)


def test_branches_start_on_their_parent_and_are_dimmer():
    channels = lightning.generate(START, END, seed=3)["channels"]
    by_id = {c["id"]: c for c in channels}
    for c in channels[1:]:
        parent = by_id[c["parent"]]
        assert c["points"][0] == parent["points"][c["parent_index"]]
        assert c["intensity"] < parent["intensity"] and c["width"] < parent["width"]


def test_same_seed_same_result_and_branch_settings_do_not_move_the_main_channel():
    a = lightning.generate(START, END, seed=5)
    assert a == lightning.generate(START, END, seed=5)
    assert a != lightning.generate(START, END, seed=6)
    assert a["channels"][0] == lightning.generate(START, END, seed=5, branches=0)["channels"][0]


def test_epoch_keeps_coarse_points_and_changes_fine_ones():
    levels, stable = 7, 4
    a = lightning.generate(START, END, seed=2, epoch=0, levels=levels, stable_levels=stable)["channels"][0]["points"]
    b = lightning.generate(START, END, seed=2, epoch=1, levels=levels, stable_levels=stable)["channels"][0]["points"]
    step = 2 ** (levels - stable)
    assert a[::step] == b[::step]
    assert a != b


def test_planar_mode_stays_in_plane():
    data = lightning.generate((0, 5, 0), (0, 0, 0), seed=1, planar=True)
    assert all(abs(p[2]) < 1e-9 for c in data["channels"] for p in c["points"])


def test_sag_raises_the_middle_only():
    flat = lightning.generate((-1, 0, 0), (1, 0, 0), seed=1, jitter=0.0, branches=0)
    bowed = lightning.generate((-1, 0, 0), (1, 0, 0), seed=1, jitter=0.0, branches=0, sag=0.2)
    mid = len(flat["channels"][0]["points"]) // 2
    assert bowed["channels"][0]["points"][mid][1] == pytest.approx(0.4)
    assert bowed["channels"][0]["points"][-1] == [1.0, 0.0, 0.0]


@pytest.mark.parametrize("bad", [{"levels": 0}, {"jitter": 0.9}, {"hurst": 0.0}, {"branches": -1}, {"nope": 1}])
def test_bad_parameters_are_rejected(bad):
    with pytest.raises(ValueError):
        lightning.generate(START, END, **bad)


def test_every_preset_generates():
    presets = json.loads((ROOT / "templates" / "bolt-presets.json").read_text(encoding="utf-8"))["presets"]
    for name, preset in presets.items():
        assert set(preset) == {"use", "params"}, name
        data = lightning.generate(START, END, seed=1, **preset["params"])
        assert data["schema"] == lightning.SCHEMA


def test_cli_round_trip(tmp_path):
    out = tmp_path / "bolt.json"
    assert lightning.main(["--preset", "arc-contact", "--seed", "9", "--out", str(out)]) == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["seed"] == 9 and data["params"]["sag"] > 0
    assert all(math.isfinite(v) for c in data["channels"] for p in c["points"] for v in p)


def test_committed_example_matches_the_generator():
    committed = json.loads((ROOT / "examples" / "basic" / "bolt.json").read_text(encoding="utf-8"))
    fresh = lightning.generate(committed["start"], committed["end"], seed=committed["seed"],
                               **committed["params"])
    assert len(fresh["channels"]) == len(committed["channels"])
    for a, b in zip(fresh["channels"], committed["channels"]):
        flat_a = [v for p in a["points"] for v in p]
        assert flat_a == pytest.approx([v for p in b["points"] for v in p], abs=1e-4)
