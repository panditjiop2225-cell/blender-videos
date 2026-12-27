"""Reusable Blender studio: scene reset, materials, lights, camera, rendering.

A shot file defines build(scene) and ends with studio.run(build, __file__, seconds=3).
"""
import argparse
import math
import shutil
import subprocess
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parent.parent

# scale %, Cycles samples, render every Nth frame
MODES = {
    "still": (50, 24, 1),
    "preview": (25, 6, 2),
    "final": (100, 8, 1),
}
SIZES = {"wide": (1920, 1080), "vertical": (1080, 1920), "square": (1080, 1080)}


def material(name, color, metallic=0.0, roughness=0.4, emission=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    rgba = (*color, 1.0)
    bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if emission:
        bsdf.inputs["Emission Color"].default_value = rgba
        bsdf.inputs["Emission Strength"].default_value = emission
    return mat


def assign(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    return obj


def aim(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def area_light(name, location, target, power, size, color=(1, 1, 1)):
    data = bpy.data.lights.new(name, "AREA")
    data.energy, data.size, data.color = power, size, color
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.location = location
    aim(obj, target)
    return obj


def three_point(target=(0, 0, 1), key=(1, 0.93, 0.85), rim=(0.55, 0.7, 1), power=1.0):
    """Warm key, soft fill, cool rim. The camera is expected on the -Y side."""
    area_light("Key", (-3.5, -3.5, 4.5), target, 450 * power, 2.0, key)
    area_light("Fill", (4, -3, 2), target, 90 * power, 4.0)
    area_light("Rim", (2.5, 3.5, 4), target, 600 * power, 1.5, rim)


def backdrop(color=(0.03, 0.035, 0.05), roughness=0.6):
    """Studio cyclorama: a floor that curves up into a wall, so there is no horizon line."""
    width, front, back, radius, height = 60, -30, 6, 5, 30
    profile = [(front, 0)]
    for i in range(33):
        a = math.pi / 2 * i / 32
        profile.append((back + radius * math.sin(a), radius * (1 - math.cos(a))))
    profile.append((back + radius, height))
    verts = [(x, y, z) for y, z in profile for x in (-width, width)]
    faces = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(profile) - 1)]
    mesh = bpy.data.meshes.new("Backdrop")
    mesh.from_pydata(verts, [], faces)
    mesh.shade_smooth()
    obj = bpy.data.objects.new("Backdrop", mesh)
    bpy.context.collection.objects.link(obj)
    assign(obj, material("Backdrop", color, roughness=roughness))
    world = bpy.context.scene.world or bpy.data.worlds.new("World")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (*color, 1)
    return obj


def camera(start, end, target, seconds, lens=60, fstop=2.8):
    """Camera that eases from start to end while staying aimed and focused on target."""
    scene = bpy.context.scene
    focus = bpy.data.objects.new("Focus", None)
    focus.location = target
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    for obj in (focus, cam):
        scene.collection.objects.link(obj)
    cam.data.lens = lens
    cam.data.dof.use_dof = True
    cam.data.dof.focus_object = focus
    cam.data.dof.aperture_fstop = fstop
    track = cam.constraints.new("TRACK_TO")
    track.target, track.track_axis, track.up_axis = focus, "TRACK_NEGATIVE_Z", "UP_Y"
    key(cam, "location", {0: start, seconds: end})
    scene.camera = cam
    return cam


def key(obj, prop, values, interpolation="BEZIER"):
    """Animate: key(obj, "location", {0: (0,0,0), 1.5: (0,0,2)}), times in seconds."""
    edit = bpy.context.preferences.edit
    old, edit.keyframe_new_interpolation_type = edit.keyframe_new_interpolation_type, interpolation
    try:
        for seconds, value in values.items():
            setattr(obj, prop, value)
            obj.keyframe_insert(prop, frame=1 + seconds * bpy.context.scene.render.fps)
    finally:
        edit.keyframe_new_interpolation_type = old


def run(build, shot_file, seconds, size="wide", fps=24):
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=MODES)
    ap.add_argument("--at", type=float, default=seconds / 2, help="still: time in seconds")
    ap.add_argument("--resume", action="store_true", help="keep already rendered frames")
    args = ap.parse_args()

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = fps
    scene.frame_start, scene.frame_end = 1, math.ceil(seconds * fps)
    build(scene)

    percent, samples, step = MODES[args.mode]
    r = scene.render
    r.engine = "CYCLES"
    r.resolution_x, r.resolution_y = SIZES[size]
    r.resolution_percentage = percent
    r.image_settings.file_format = "PNG"
    r.use_persistent_data = True
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True

    name = Path(shot_file).stem
    out = ROOT / "out" / name
    out.mkdir(parents=True, exist_ok=True)

    def render(frame, path):
        scene.frame_set(frame)
        part = path.with_name("partial.png")
        r.filepath = str(part)
        bpy.ops.render.render(write_still=True)
        part.replace(path)  # an interrupted render never leaves a broken frame

    if args.mode == "still":
        frame = min(scene.frame_end, 1 + round(args.at * fps))
        path = out / f"still_{frame:04d}.png"
        render(frame, path)
        print("Saved", path)
        return

    frames = out / args.mode
    if frames.exists() and not args.resume:
        shutil.rmtree(frames)
    frames.mkdir(exist_ok=True)
    for i, frame in enumerate(range(1, scene.frame_end + 1, step)):
        path = frames / f"{i:05d}.png"
        if not path.exists():
            render(frame, path)
    video = out / f"{name}_{args.mode}.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-framerate", f"{fps}/{step}",
         "-i", str(frames / "%05d.png"), "-c:v", "libx264", "-crf", "16",
         "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(video)], check=True)
    print("Saved", video)
