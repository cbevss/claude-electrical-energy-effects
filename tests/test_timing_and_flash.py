import json
import math
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import flash_check  # noqa: E402
import restrike  # noqa: E402


def test_lognormal_sigma_reproduces_published_means():
    mean = restrike.INTERVAL_GM_MS * math.exp(restrike.INTERVAL_SIGMA ** 2 / 2)
    assert mean == pytest.approx(85.0)


def test_stroke_count_mean_and_range():
    rng = restrike.rng_for("t")
    counts = [restrike.stroke_count(rng) for _ in range(20000)]
    assert 1 <= min(counts) and max(counts) <= 12
    assert sum(counts) / len(counts) == pytest.approx(3.67, abs=0.2)


def test_first_stroke_is_brightest_and_only_it_shows_branches():
    for seed in range(20):
        strokes = [e for e in restrike.lightning_events(seed, strokes=4) if e["type"] == "stroke"]
        assert len(strokes) == 4 and strokes[0]["peak"] == 1.0 and strokes[0]["branches"]
        assert all(e["peak"] < 1.0 and not e["branches"] for e in strokes[1:])
        times = [e["time"] for e in strokes]
        assert all(b - a >= 0.0199 for a, b in zip(times, times[1:]))


def test_shutter_integration_of_an_exponential_pulse():
    events = [{"type": "stroke", "time": 0.0, "peak": 1.0, "tau": 0.01}]
    expected = 0.01 * (1 - math.exp(-2.0)) / 0.02
    assert restrike.shutter_average(events, 0.0, 0.02, samples=2000) == pytest.approx(expected, rel=1e-4)


def test_plan_is_normalised_and_deterministic():
    a = restrike.plan("lightning", seed=4, fps=24, duration=1.0)
    assert a == restrike.plan("lightning", seed=4, fps=24, duration=1.0)
    assert len(a["frames"]) == 24
    assert max(f["intensity"] for f in a["frames"]) == 1.0
    assert all(0 <= f["intensity"] <= 1 for f in a["frames"])


def test_flash_counting_and_safety_limiter():
    strobe = [1.0, 0.0] * 24
    assert restrike.worst_flashes_per_second(strobe, 24) == 12
    safe = restrike.make_safe(strobe, 24)
    assert restrike.worst_flashes_per_second(safe, 24) <= 3


def test_safe_arc_plan_never_exceeds_three():
    for seed in range(15):
        result = restrike.plan("arc", seed=seed, fps=30, duration=3.0, safe=True, dropouts_per_second=6.0)
        assert result["worst_flashes_per_second"] <= 3


def test_arc_crawls_at_the_requested_rate():
    frames = restrike.plan("arc", seed=1, fps=24, duration=1.0, dropouts_per_second=0)["frames"]
    assert [f["epoch"] for f in frames[:5]] == [0, 0, 1, 1, 2]


def test_restrike_cli(tmp_path):
    out = tmp_path / "t.json"
    assert restrike.main(["--seed", "4", "--strokes", "3", "--out", str(out)]) == 0
    events = json.loads(out.read_text(encoding="utf-8"))["events"]
    assert sum(e["type"] == "stroke" for e in events) == 3


def grey(value, shape=(20, 40)):
    return np.full((*shape, 3), value, np.float32)


def test_display_model_matches_bt1702_code_values():
    # BT.1702-3 table: 10-bit narrow-range 400 is about 20.1 cd/m2 and 863 about 160.4 cd/m2
    for code, nits in ((400, 20.1), (863, 160.4)):
        value = (code - 64) / 876
        assert float(flash_check.luminance(np, grey(value, (1, 1)))[0, 0]) == pytest.approx(nits, abs=0.2)


def strobe(period, seconds=2, fps=24, area=1.0, on=1.0):
    for i in range(seconds * fps):
        frame = grey(0.0)
        if (i // (period // 2)) % 2:
            frame[:, : int(40 * area)] = on
        yield frame


def test_full_screen_strobe_fails():
    report = flash_check.analyse(strobe(4), 24)  # 6 flashes a second
    assert not report["pass"] and report["worst_flashes_per_second"] == 6


def test_three_flashes_a_second_passes():
    assert flash_check.analyse(strobe(8), 24)["pass"]  # 3 flashes a second


def test_strobe_on_a_fifth_of_the_screen_passes():
    assert flash_check.analyse(strobe(4, area=0.2), 24)["pass"]


def test_low_contrast_strobe_passes():
    # code value 0.35 is about 16 cd/m2, under the 20 cd/m2 step
    assert flash_check.analyse(strobe(4, on=0.35), 24)["pass"]


def test_ramped_flash_spread_over_frames_is_still_counted():
    values = [0.0, 0.3, 0.5, 0.7, 0.5, 0.3] * 8  # four flashes a second, each rising over three frames
    assert not flash_check.analyse((grey(v) for v in values), 24)["pass"]


def test_saturated_red_strobe_is_reported():
    def frames():
        for i in range(48):
            frame = grey(0.0)
            if (i // 2) % 2:
                frame[..., 0] = 1.0
            yield frame
    report = flash_check.analyse(frames(), 24)
    assert report["worst_red_flashes_per_second"] == 6 and not report["pass"]


def test_empty_input_is_an_error():
    with pytest.raises(ValueError):
        flash_check.analyse(iter(()), 24)


@pytest.mark.parametrize("fps", [24, 25, 30, 60])
def test_first_stroke_is_the_brightest_frame_for_every_seed(fps):
    for seed in range(60):
        result = restrike.plan("lightning", seed=seed, fps=fps, duration=2.0)
        first = next(e["time"] for e in result["events"] if e["type"] == "stroke")
        assert result["frames"][round(first * fps)]["intensity"] == 1.0


def test_requested_frame_is_hit_and_snap_all_opens_the_shutter_on_every_stroke():
    result = restrike.plan("lightning", seed=3, fps=24, duration=3.0, start=1.5, strokes=4, snap="all")
    hits = [e["time"] * 24 for e in result["events"] if e["type"] == "stroke"]
    assert hits[0] == pytest.approx(36)
    assert all(abs(h - round(h)) < 1e-3 for h in hits) and len({round(h) for h in hits}) == 4


def test_stroke_after_the_end_is_an_error():
    with pytest.raises(ValueError):
        restrike.plan("lightning", seed=1, duration=1.0, start=1.5)


def test_flash_that_sweeps_over_three_frames_is_counted():
    def frames():
        for i in range(48):
            frame = grey(0.0)
            step = i % 6  # lit in 20 % bands: no single frame changes more than a fifth of the screen
            frame[:, : 8 * (step if step <= 3 else 6 - step)] = 1.0
            yield frame
    assert flash_check.analyse(frames(), 24)["worst_flashes_per_second"] == 4


def test_long_flashing_is_warned_about():
    assert flash_check.analyse(strobe(8, seconds=7), 24)["longer_than_5s_warning"]
    assert not flash_check.analyse(strobe(8, seconds=3), 24)["longer_than_5s_warning"]
