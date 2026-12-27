"""Character reference sheet: front, side, back and expressions."""
import sys
from math import pi
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
from mathutils import Vector
from chars import Character
from vox import voxel_material

bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
mat = voxel_material()
g, b = Character(True, mat), Character(False, mat)
w = bpy.data.worlds.new("W"); s.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (.75, .62, .5, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = .6
l = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN")); l.data.energy = 3; l.data.angle = .2
l.rotation_euler = (.7, .2, -.5); s.collection.objects.link(l)
cam = bpy.data.objects.new("C", bpy.data.cameras.new("C")); s.collection.objects.link(cam); s.camera = cam
cam.location = (0, -9, 1.5); cam.rotation_euler = (Vector((0, 0, 1.15)) - cam.location).to_track_quat("-Z", "Y").to_euler()
cam.data.lens = 85
r = s.render; r.engine = "CYCLES"; s.cycles.samples = 8; s.cycles.use_denoising = True
r.resolution_x, r.resolution_y = 760, 640
s.view_settings.view_transform = "Khronos PBR Neutral"
views = [dict(yaw=0), dict(yaw=pi / 2.6), dict(yaw=pi),
         dict(yaw=.3, lid=.5, gy=-1, hp=.25, mouth="shy", blush=1, browa=.15, flower=1),
         dict(yaw=-.2, mouth="grin", brow=1, handL=("h", (.55, -.45, .2))), dict(lid=1, mouth="smile", blush=1, flower=1)]
for i, v in enumerate(views):
    g.pose(pos=(.85, 0, 0), **v); b.pose(pos=(-.85, 0, 0), **{k: x for k, x in v.items() if k != "flower"})
    r.filepath = f"{sys.argv[1]}/sheet{i}.png"; bpy.ops.render.render(write_still=True)
