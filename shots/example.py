"""Example: a gold ring turning around a glowing orb while the camera pushes in."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import bpy
from kit import studio

SECONDS = 3
CENTER = (0, 0, 1.25)


def build(scene):
    studio.backdrop()
    studio.three_point(target=CENTER)

    gold = studio.material("Gold", (1.0, 0.58, 0.2), metallic=1, roughness=0.18)
    bpy.ops.mesh.primitive_torus_add(location=CENTER, major_radius=0.95, minor_radius=0.11,
                                     major_segments=128, minor_segments=32)
    ring = studio.assign(bpy.context.object, gold)
    bpy.ops.object.shade_smooth()
    studio.key(ring, "rotation_euler",
               {0: (math.radians(65), 0, 0), SECONDS: (math.radians(115), 0, math.radians(120))})

    glow = studio.material("Glow", (0.02, 0.16, 1.0), emission=1.6)
    bpy.ops.mesh.primitive_uv_sphere_add(location=CENTER, radius=0.42, segments=64, ring_count=32)
    studio.assign(bpy.context.object, glow)
    bpy.ops.object.shade_smooth()

    studio.camera((1.8, -9, 2.4), (0, -7.2, 1.7), CENTER, SECONDS)


if __name__ == "__main__":
    studio.run(build, __file__, seconds=SECONDS)
