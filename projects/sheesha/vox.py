"""Voxel engine: numpy grids -> Blender meshes made of tiny visible blocks."""
import bpy
import numpy as np


def lin(h):
    c = np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


class Vox:
    """Integer grid with paint operations. Coordinates are voxel centres relative to `origin`."""

    def __init__(self, x, y, z):
        """x, y, z are (min, max) inclusive voxel index ranges."""
        self.o = np.array([x[0], y[0], z[0]])
        self.a = np.zeros((x[1] - x[0] + 1, y[1] - y[0] + 1, z[1] - z[0] + 1), np.int16)
        self.X, self.Y, self.Z = np.meshgrid(*(np.arange(r[0], r[1] + 1) for r in (x, y, z)), indexing="ij")
        self.pal, self.keys = [(0, 0, 0, 0)], {}

    def c(self, h, emit=0.0):
        if (h, emit) not in self.keys:
            self.pal.append((*lin(h), emit))
            self.keys[(h, emit)] = len(self.pal) - 1
        return self.keys[(h, emit)]

    def paint(self, mask, h, emit=0.0, only=None):
        """only=True recolours filled voxels, only=False fills empty voxels, None does both."""
        if only is not None:
            mask = mask & ((self.a > 0) == only)
        self.a[mask] = self.c(h, emit) if h else 0
        return self

    def box(self, x, y, z, h, emit=0.0, only=None):
        return self.paint((self.X >= x[0]) & (self.X <= x[1]) & (self.Y >= y[0]) & (self.Y <= y[1])
                          & (self.Z >= z[0]) & (self.Z <= z[1]), h, emit, only)

    def ell(self, c, r, h, emit=0.0, only=None, p=2):
        return self.paint(self.inside(c, r, p), h, emit, only)

    def inside(self, c, r, p=2):
        return (abs((self.X - c[0]) / r[0]) ** p + abs((self.Y - c[1]) / r[1]) ** p
                + abs((self.Z - c[2]) / r[2]) ** p) <= 1

    def art(self, rows, colors, x0, y, z0, depth=1):
        """ASCII art on the XZ plane; first row is the top, z0 is the bottom."""
        for j, row in enumerate(reversed(rows)):
            for i, ch in enumerate(row):
                if ch in colors:
                    self.box((x0 + i,) * 2, (y, y + depth - 1), (z0 + j,) * 2, colors[ch])
        return self

    def obj(self, name, u, mat, jitter=.05, seed=1):
        return mesh_object(name, *self.arrays(u, jitter, seed), mat)

    def arrays(self, u, jitter=.05, seed=1):
        full = np.pad(self.a > 0, 1)
        core = full[1:-1, 1:-1, 1:-1]
        rng = np.random.default_rng(seed)
        shade = 1 + jitter * (rng.random(self.a.shape) * 2 - 1)
        pal = np.array(self.pal)
        V, C, Em = [], [], []
        for ax in range(3):
            for sgn in (1, -1):
                sl = [slice(1, -1)] * 3
                sl[ax] = slice(2, None) if sgn == 1 else slice(0, -2)
                idx = np.argwhere(core & ~full[tuple(sl)])
                if not len(idx):
                    continue
                b, c = (ax + 1) % 3, (ax + 2) % 3
                quad = np.zeros((4, 3))
                quad[:, ax] = .5 * sgn
                quad[:, b] = np.array([-.5, .5, .5, -.5]) * sgn
                quad[:, c] = [-.5, -.5, .5, .5]
                V.append((idx[:, None, :] + self.o + quad[None]).reshape(-1, 3) * u)
                ii = tuple(idx.T)
                col = pal[self.a[ii]].copy()
                col[:, :3] *= shade[ii][:, None]
                C.append(col[:, :3])
                Em.append(col[:, 3])
        return np.concatenate(V), np.concatenate(C), np.concatenate(Em)


def mesh_object(name, v, col, emit, mat):
    n = len(v) // 4
    me = bpy.data.meshes.new(name)
    me.vertices.add(n * 4)
    me.vertices.foreach_set("co", v.astype(np.float32).ravel())
    me.loops.add(n * 4)
    me.loops.foreach_set("vertex_index", np.arange(n * 4, dtype=np.int32))
    me.polygons.add(n)
    me.polygons.foreach_set("loop_start", np.arange(n, dtype=np.int32) * 4)
    me.update(calc_edges=True)
    uv = me.uv_layers.new(name="UV")
    uv.data.foreach_set("uv", np.tile(np.array([0, 0, 1, 0, 1, 1, 0, 1], np.float32), n))
    a = me.attributes.new("Col", "FLOAT_COLOR", "FACE")
    a.data.foreach_set("color", np.c_[col, np.ones(n)].astype(np.float32).ravel())
    e = me.attributes.new("Emit", "FLOAT", "FACE")
    e.data.foreach_set("value", emit.astype(np.float32))
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def voxel_material(name="Voxel", tint=None, rough=.55, line=.62):
    """Colour comes from the mesh; UVs darken each block's edges so single cubes stay visible."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    N, L = nt.nodes.new, nt.links.new

    def math(op, a, b=None):
        n = N("ShaderNodeMath")
        n.operation = op
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                L(v, n.inputs[i])
        return n.outputs[0]

    sep = N("ShaderNodeSeparateXYZ")
    L(N("ShaderNodeUVMap").outputs[0], sep.inputs[0])
    d = [math("SUBTRACT", .5, math("ABSOLUTE", math("SUBTRACT", sep.outputs[i], .5))) for i in (0, 1)]
    edge = math("MINIMUM", math("DIVIDE", math("MINIMUM", *d), .09), 1.0)
    shade = math("ADD", math("MULTIPLY", edge, 1 - line), line)
    if tint is None:
        at = N("ShaderNodeAttribute")
        at.attribute_name = "Col"
        col = at.outputs["Color"]
    else:
        rgb = N("ShaderNodeRGB")
        rgb.name = "Tint"
        rgb.outputs[0].default_value = (*tint, 1)
        col = rgb.outputs[0]
    mul = N("ShaderNodeVectorMath")
    mul.operation = "SCALE"
    L(col, mul.inputs[0])
    L(shade, mul.inputs["Scale"])
    L(mul.outputs[0], bsdf.inputs["Base Color"])
    em = N("ShaderNodeAttribute")
    em.attribute_name = "Emit"
    L(mul.outputs[0], bsdf.inputs["Emission Color"])
    L(em.outputs["Fac"], bsdf.inputs["Emission Strength"])
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Specular IOR Level"].default_value = .25
    return m
