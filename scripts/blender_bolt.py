#!/usr/bin/env python3
"""Build lightning or arc curves in Blender from lightning.py JSON, with emission, scene light and bloom.

Run inside Blender 5.x:
    blender -b -t 4 --factory-startup --python-exit-code 1 --python blender_bolt.py -- \
        --bolt bolt.json --render strike.png --save strike.blend
    ... -- --bolt bolt.json --timing timing.json --render hero.png --frame 3

The JSON is y-up; Blender is z-up, so (x, y, z) becomes (x, -z, y).
With --timing, one set of curves is built per geometry epoch and emission, lamp power and visibility
are keyframed per frame, so the .blend plays the flash.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lightning  # noqa: E402

COLOURS = {  # scene-linear emission and lamp colours
    "storm": (0.36, 0.48, 1.0), "violet": (0.55, 0.26, 1.0), "cyan": (0.08, 0.65, 1.0), "amber": (1.0, 0.42, 0.08),
}


def to_blender(p):
    return (p[0], -p[2], p[1])


def point_radius(channel, i):
    """Branches taper to 15 % at the tip; the main channel keeps its width."""
    n = len(channel["points"]) - 1
    taper = 1.0 if channel["level"] == 0 else 1.0 - 0.85 * i / n
    return channel["width"] * taper


def chord(data):
    return lightning.norm(lightning.sub(data["end"], data["start"]))


def parse_args(argv):
    p = argparse.ArgumentParser(prog="blender_bolt.py", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--bolt", type=Path, required=True)
    p.add_argument("--timing", type=Path)
    p.add_argument("--render", type=Path, help="render one still to this PNG")
    p.add_argument("--save", type=Path, help="save the .blend here")
    p.add_argument("--frame", type=int, default=1, help="1-based frame to render when --timing is given")
    p.add_argument("--size", default="960x540")
    p.add_argument("--samples", type=int, default=64)
    p.add_argument("--colour", choices=sorted(COLOURS), default="storm")
    p.add_argument("--radius", type=float, help="core radius in scene units (default: chord / 700)")
    p.add_argument("--emission", type=float, default=18.0, help="emission strength of the main channel")
    p.add_argument("--light-power", type=float, help="total lamp power in watts (default: 8 * chord squared)")
    p.add_argument("--no-ground", action="store_true")
    p.add_argument("--ground", type=float, default=0.0, help="ground height in the JSON's y axis")
    p.add_argument("--bloom", type=float, default=1.4, help="compositor bloom strength, 0 disables")
    return p.parse_args(argv)


def ensure_nodes(bpy, datablock):
    """4.x needs use_nodes; in 5.x materials and worlds always have a node tree and the flag is deprecated."""
    if bpy.app.version < (5, 0, 0):
        datablock.use_nodes = True


def emission_material(bpy, name, colour, strength):
    material = bpy.data.materials.new(name)
    ensure_nodes(bpy, material)
    nodes = material.node_tree.nodes
    nodes.clear()
    emission = nodes.new("ShaderNodeEmission")
    # slightly whiter than the lamp colour: the channel clips towards white, the halo keeps the hue
    emission.inputs["Color"].default_value = (*(0.35 + 0.65 * c for c in colour), 1.0)
    emission.inputs["Strength"].default_value = strength
    output = nodes.new("ShaderNodeOutputMaterial")
    material.node_tree.links.new(emission.outputs["Emission"], output.inputs["Surface"])
    return material, emission.inputs["Strength"]


def build_channels(bpy, data, collection, radius, materials):
    objects = []
    for channel in data["channels"]:
        curve = bpy.data.curves.new(channel["id"], "CURVE")
        curve.dimensions = "3D"
        curve.bevel_depth = radius
        curve.bevel_resolution = 2
        curve.use_fill_caps = True
        spline = curve.splines.new("POLY")  # POLY keeps the kinks; smoothing them reads as rope
        spline.points.add(len(channel["points"]) - 1)
        for i, (point, sp) in enumerate(zip(channel["points"], spline.points)):
            sp.co = (*to_blender(point), 1.0)
            sp.radius = point_radius(channel, i)
        curve.materials.append(materials[channel["level"]])
        obj = bpy.data.objects.new(channel["id"], curve)
        obj.visible_shadow = False
        collection.objects.link(obj)
        objects.append((channel, obj))
    return objects


def add_lamps(bpy, data, collection, colour, power, count=6):
    main = data["channels"][0]["points"]
    lamps = []
    for k in range(count):
        point = main[round((k + 0.5) / count * (len(main) - 1))]
        lamp = bpy.data.lights.new(f"channel_light_{k}", "POINT")
        lamp.color = colour
        lamp.energy = power / count
        lamp.shadow_soft_size = chord(data) * 0.02
        obj = bpy.data.objects.new(lamp.name, lamp)
        obj.location = to_blender(point)
        obj.visible_camera = False
        collection.objects.link(obj)
        lamps.append((lamp, obj))
    return lamps


def build_scene(bpy, a, data, timing):
    scene = bpy.context.scene
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj)
    width, height = (int(v) for v in a.size.split("x"))
    size = chord(data)
    colour = COLOURS[a.colour]
    radius = a.radius or size / 700.0
    power = a.light_power if a.light_power is not None else 8.0 * size * size

    levels = sorted({c["level"] for c in data["channels"]})
    materials, strengths = {}, {}
    for level in levels:
        gain = data["params"]["branch_intensity"] ** level
        materials[level], socket = emission_material(bpy, f"channel_l{level}", colour, a.emission * gain)
        strengths[level] = (socket, a.emission * gain)

    epochs = sorted({f["epoch"] for f in timing["frames"]}) if timing else [0]
    built = {}
    for epoch in epochs:
        geometry = lightning.generate(data["start"], data["end"], seed=data["seed"], epoch=data["epoch"] + epoch,
                                      **data["params"]) if timing else data
        collection = bpy.data.collections.new(f"epoch_{epoch}")
        scene.collection.children.link(collection)
        built[epoch] = (build_channels(bpy, geometry, collection, radius, materials),
                        add_lamps(bpy, geometry, collection, colour, power))

    if not a.no_ground:
        half = size * 6
        mesh = bpy.data.meshes.new("ground")
        mesh.from_pydata([(-half, -half, a.ground), (half, -half, a.ground), (half, half, a.ground),
                          (-half, half, a.ground)], [], [(0, 1, 2, 3)])
        ground = bpy.data.materials.new("ground")
        ensure_nodes(bpy, ground)
        bsdf = ground.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Base Color"].default_value = (0.05, 0.055, 0.065, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.35  # damp surface: the channel reads as a soft reflection
        mesh.materials.append(ground)
        scene.collection.objects.link(bpy.data.objects.new("ground", mesh))

    world = bpy.data.worlds.new("night")
    ensure_nodes(bpy, world)
    background = world.node_tree.nodes["Background"]
    background.inputs["Color"].default_value = (0.0015, 0.0022, 0.005, 1.0)
    background.inputs["Strength"].default_value = 1.0
    scene.world = world

    points = [to_blender(p) for c in data["channels"] for p in c["points"]]
    xs, zs = [p[0] for p in points], [p[2] for p in points]
    if not a.no_ground:
        zs.append(a.ground)
    centre = ((min(xs) + max(xs)) / 2, 0.0, (min(zs) + max(zs)) / 2)
    span = max(max(zs) - min(zs), (max(xs) - min(xs)) * height / width) * 1.3
    camera = bpy.data.cameras.new("camera")
    camera.sensor_fit = "VERTICAL"
    camera.angle_y = math.radians(35.0)
    camera_object = bpy.data.objects.new("camera", camera)
    distance = span / 2 / math.tan(camera.angle_y / 2)
    camera_object.location = (centre[0], -distance, centre[2])
    camera_object.rotation_euler = (math.pi / 2, 0.0, 0.0)
    camera.clip_end = distance * 20
    scene.collection.objects.link(camera_object)
    scene.camera = camera_object

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = a.samples
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    if a.bloom > 0:
        add_bloom(bpy, scene, a.bloom, colour)
    if timing:
        animate(scene, timing, built, strengths, power)
    return scene


def add_bloom(bpy, scene, strength, colour):
    """Blender 5.x compositor: a node group on the scene; Glare options are input sockets."""
    tree = bpy.data.node_groups.new("bloom", "CompositorNodeTree")
    tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    layers = tree.nodes.new("CompositorNodeRLayers")
    glare = tree.nodes.new("CompositorNodeGlare")
    glare.inputs["Type"].default_value = "Bloom"
    glare.inputs["Quality"].default_value = "High"
    glare.inputs["Threshold"].default_value = 1.0
    glare.inputs["Strength"].default_value = strength
    glare.inputs["Size"].default_value = 0.65
    # tint the halo so it keeps the hue the white-clipped channel has lost
    glare.inputs["Tint"].default_value = (*(0.25 + 0.75 * c for c in colour), 1.0)
    output = tree.nodes.new("NodeGroupOutput")
    tree.links.new(layers.outputs["Image"], glare.inputs["Image"])
    tree.links.new(glare.outputs["Image"], output.inputs["Image"])
    if hasattr(scene, "compositor_effects"):  # 5.3 replaces the single node group with a list of effects
        scene.compositor_effects.new(name="bloom").node_group = tree
    else:
        scene.compositing_node_group = tree


def animate(scene, timing, built, strengths, power):
    scene.render.fps = max(1, round(timing["fps"]))
    scene.render.fps_base = scene.render.fps / timing["fps"]
    scene.frame_start, scene.frame_end = 1, len(timing["frames"])
    for frame in timing["frames"]:
        number, value = frame["frame"] + 1, frame["intensity"]
        for socket, base in strengths.values():
            socket.default_value = base * value
            socket.keyframe_insert("default_value", frame=number)
        for epoch, (channels, lamps) in built.items():
            active = epoch == frame["epoch"] and value > 0.002
            for channel, obj in channels:
                hidden = not active or (channel["level"] > 0 and not (frame["branches"] or frame["leader"]))
                if timing["mode"] == "arc":
                    hidden = not active
                obj.hide_render = obj.hide_viewport = hidden
                obj.keyframe_insert("hide_render", frame=number)
                obj.keyframe_insert("hide_viewport", frame=number)
            for lamp, obj in lamps:
                lamp.energy = power / len(lamps) * value
                lamp.keyframe_insert("energy", frame=number)
                obj.hide_render = not active
                obj.keyframe_insert("hide_render", frame=number)


def main() -> int:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    a = parse_args(argv)
    try:
        import bpy
    except ImportError:
        print("blender_bolt: run this inside Blender: blender -b --python blender_bolt.py -- --bolt ...",
              file=sys.stderr)
        return 2
    data = json.loads(a.bolt.read_text(encoding="utf-8"))
    if data.get("schema") != lightning.SCHEMA:
        print(f"blender_bolt: {a.bolt} is not {lightning.SCHEMA} JSON", file=sys.stderr)
        return 2
    timing = json.loads(a.timing.read_text(encoding="utf-8")) if a.timing else None
    scene = build_scene(bpy, a, data, timing)
    if timing:
        scene.frame_set(a.frame)
    if a.save:
        a.save.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(a.save.resolve()))
    if a.render:
        a.render.parent.mkdir(parents=True, exist_ok=True)
        scene.render.filepath = str(a.render.resolve())
        bpy.ops.render.render(write_still=True)
        print(f"rendered {a.render} frame {scene.frame_current}")
    curves = sum(1 for o in scene.objects if o.type == "CURVE")
    print(f"built {curves} curve objects")
    return 0


if __name__ == "__main__":
    code = main()
    if code:
        sys.exit(code)
