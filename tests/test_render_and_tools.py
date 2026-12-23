import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import blender_bolt  # noqa: E402
import lightning  # noqa: E402
import render_bolt  # noqa: E402

DATA = lightning.generate((0, 4, 0), (0.5, 0, 0), seed=3, levels=6)


@pytest.mark.parametrize("script", ["lightning.py", "restrike.py", "render_bolt.py", "flash_check.py",
                                    "assemble.py"])
def test_help_exits_zero(script):
    done = subprocess.run([sys.executable, str(ROOT / "scripts" / script), "--help"], capture_output=True)
    assert done.returncode == 0, done.stderr


def test_blender_script_argument_parser_and_missing_bpy_message():
    with pytest.raises(SystemExit) as stop:
        blender_bolt.parse_args(["--help"])
    assert stop.value.code == 0
    assert blender_bolt.to_blender((1, 2, 3)) == (1, -3, 2)
    tip = blender_bolt.point_radius(DATA["channels"][1], len(DATA["channels"][1]["points"]) - 1)
    assert tip == pytest.approx(DATA["channels"][1]["width"] * 0.15)


def test_overlapping_segments_do_not_add_up():
    buffer = np.zeros((40, 40), np.float32)
    for _ in range(3):
        render_bolt.draw_segment(np, buffer, (5, 20, 1), (35, 20, 1), 2.0, 2.0, 1.0)
    assert buffer.max() <= 1.0


def test_glow_reaches_the_stated_peak_on_a_long_line():
    core = np.zeros((200, 400), np.float32)
    render_bolt.draw_segment(np, core, (-50, 100, 1), (450, 100, 1), 2.0, 2.0, 1.0)
    glow = render_bolt.glow_from_core(np, core, 4.0, scales=((0.05, 0.5),))
    assert float(glow[100, 200]) == pytest.approx(0.5, abs=0.08)


def test_render_is_deterministic_and_the_element_is_black_at_zero_intensity():
    a = render_bolt.render(DATA, 160, 90, ground=0.0, seed=1)
    assert a.shape == (90, 160, 3) and a.max() > 240
    assert np.array_equal(a, render_bolt.render(DATA, 160, 90, ground=0.0, seed=1))
    dark = render_bolt.render(DATA, 160, 90, intensity=0.0, element=True)
    assert dark.max() <= 1  # dither only


def test_light_on_the_ground_follows_intensity():
    camera = render_bolt.frame_camera(DATA, 160, 90, ground=0.0)
    full = render_bolt.ground_light(np, camera, DATA, 0.0, 1.0)
    half = render_bolt.ground_light(np, camera, DATA, 0.0, 0.5)
    assert full.max() > 0 and half.sum() == pytest.approx(full.sum() / 2, rel=1e-3)


def test_ground_light_does_not_depend_on_scene_scale():
    def total(scale):
        data = lightning.generate((0, 4 * scale, 0), (0.5 * scale, 0, 0), seed=3, levels=6)
        camera = render_bolt.frame_camera(data, 160, 90, ground=0.0)
        return render_bolt.ground_light(np, camera, data, 0.0, 1.0).sum()
    assert total(10) == pytest.approx(total(1), rel=0.01)


def test_render_cli_and_assemble(tmp_path):
    import assemble
    import json
    bolt = tmp_path / "bolt.json"
    bolt.write_text(json.dumps(DATA), encoding="utf-8")
    timing = tmp_path / "t.json"
    import restrike
    timing.write_text(json.dumps(restrike.plan(seed=4, duration=0.25)), encoding="utf-8")
    assert render_bolt.main(["--bolt", str(bolt), "--timing", str(timing), "--out-dir", str(tmp_path / "seq"),
                             "--size", "160x90", "--sparks", "--ground", "0"]) == 0
    assert len(list((tmp_path / "seq").glob("*.png"))) == 6
    assert assemble.main(["--frames", str(tmp_path / "seq"), "--webp", str(tmp_path / "a.webp"),
                          "--width", "80", "--sheet", str(tmp_path / "s.jpg")]) == 0
    with Image.open(tmp_path / "a.webp") as animation:
        assert animation.size == (80, 45) and animation.n_frames > 1


def test_dock_arc_example(tmp_path):
    sys.path.insert(0, str(ROOT / "examples" / "advanced"))
    import dock_arc
    report = dock_arc.build(tmp_path, width=192, height=108, seconds=0.5)
    assert report["pass"] and report["frames"] == 12
    assert len(list((tmp_path / "element").glob("*.png"))) == 12


def test_threejs_version_is_pinned_exactly():
    package = (ROOT / "examples" / "intermediate" / "package.json").read_text(encoding="utf-8")
    assert re.search(r'"three": "\d+\.\d+\.\d+"', package)


@pytest.mark.skipif(shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None, reason="ffmpeg not on PATH")
def test_flash_check_reads_video(tmp_path):
    import flash_check
    video = tmp_path / "strobe.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=black:s=160x90:r=24:d=2", "-vf",
                    "drawbox=c=white:t=fill:enable='lt(mod(n,4),2)'", "-pix_fmt", "yuv420p", str(video)],
                   check=True)
    assert flash_check.main(["--video", str(video)]) == 1


@pytest.mark.skipif(shutil.which("blender") is None and not os.environ.get("BLENDER"), reason="Blender not available")
def test_blender_builds_curves(tmp_path):
    import json
    bolt = tmp_path / "bolt.json"
    bolt.write_text(json.dumps(DATA), encoding="utf-8")
    done = subprocess.run([os.environ.get("BLENDER") or shutil.which("blender"), "-b", "-t", "4",
                           "--factory-startup", "--python-exit-code", "1", "--python",
                           str(ROOT / "scripts" / "blender_bolt.py"), "--", "--bolt", str(bolt)],
                          capture_output=True, text=True, timeout=300)
    assert done.returncode == 0, done.stdout + done.stderr
    assert f"built {len(DATA['channels'])} curve objects" in done.stdout


def test_pixel_camera_maps_units_to_pixels():
    x, y, scale = render_bolt.pixel_camera(1080, 1350).project((300, 1350 - 800, 0))
    assert (x, y, scale) == pytest.approx((300, 800, 1))


def test_plate_composite_lands_on_the_contacts_and_keeps_black(tmp_path):
    import json
    plate = np.full((180, 144, 3), 40, np.uint8)
    plate[150:] = 0
    Image.fromarray(plate).save(tmp_path / "plate.png")
    data = lightning.generate((40, 180 - 90, 0), (104, 180 - 90, 0), seed=2, levels=5, jitter=0.05, branches=0)
    (tmp_path / "b.json").write_text(json.dumps(data), encoding="utf-8")
    base = ["--bolt", str(tmp_path / "b.json"), "--pixel-space", "--plate", str(tmp_path / "plate.png"),
            "--out-dir", str(tmp_path / "comp")]
    assert render_bolt.main(base) == 0
    out = np.asarray(Image.open(tmp_path / "comp" / "frame_0000.png"))
    assert out.shape == plate.shape
    assert out[90, 41].min() > 200 and out[90, 102].min() > 200 and out[90, 10].max() < 200
    assert render_bolt.main(base + ["--size", "320x180"]) == 2
    black = render_bolt.composite(np.zeros((90, 160, 3), np.uint8), np.zeros((90, 160, 3), np.uint8))
    assert black.max() == 0


@pytest.mark.skipif(shutil.which("node") is None, reason="node not on PATH")
def test_threejs_json_adapter():
    folder = ROOT / "examples" / "intermediate"
    code = ("import {positionsFromJSON as f} from './channels.mjs'; import {readFileSync} from 'node:fs';"
            "const d = JSON.parse(readFileSync('../basic/bolt.json')); console.log(f(d, 0).length)")
    done = subprocess.run(["node", "--input-type=module", "-e", code], cwd=folder, capture_output=True, text=True)
    assert done.stdout.strip() == str(256 * 6), done.stderr
