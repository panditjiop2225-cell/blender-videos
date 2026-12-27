"""Sets and props: mirror room, village lane, sunflower field. All built from voxels."""
from math import cos, pi, sin

import bpy
import numpy as np
from mathutils import Matrix, Vector

from vox import Vox, mesh_object

MARI, YEL, PINK, TEAL, CREAM, RED, GREEN, GOLD = (
    "#FF8A12", "#FFC81E", "#EC2F86", "#12A89A", "#FFEFD0", "#D8262E", "#2FA24A", "#FFC23A")


def at(o, loc, rz=0, s=1):
    o.matrix_world = Matrix.Translation(loc) @ Matrix.Rotation(rz, 4, "Z") @ Matrix.Scale(s, 4)
    return o


def garland(name, a, b, sag, mat, u=.05, step=.155, colors=(MARI, YEL)):
    """Marigold string: one merged mesh of small flower blobs along a sagging line."""
    a, b = Vector(a), Vector(b)
    n = max(3, int((b - a).length / step))
    V, C, E = [], [], []
    blobs = []
    for c in colors:
        v = Vox((-1, 1), (-1, 1), (-1, 1)).ell((0, 0, 0), (1.5, 1.5, 1.5), c)
        blobs.append(v.arrays(u, .12))
    for i in range(n + 1):
        t = i / n
        p = a.lerp(b, t) - Vector((0, 0, sag * 4 * t * (1 - t)))
        bv, bc, be = blobs[(i // 2) % len(blobs)]
        V.append(bv + np.array(p)); C.append(bc); E.append(be)
    return mesh_object(name, np.concatenate(V), np.concatenate(C), np.concatenate(E), mat)


def pot(name, mat, color="#C4562A", u=.05):
    v = Vox((-7, 7), (-7, 7), (0, 15)).ell((0, 0, 6), (7, 7, 6.4), color)
    v.box((-3, 3), (-3, 3), (12, 13), color).box((-4, 4), (-4, 4), (14, 15), color).box((-3, 3), (-3, 3), (15, 15), "#5A2412")
    v.paint((v.Z == 7), CREAM, only=True).paint((v.Z == 8) & ((v.X + v.Y) % 3 == 0), CREAM, only=True)
    return v.obj(name, u, mat)


# ------------------------------------------------------------------ mirror room
CIRCLE_N = 44
MIRROR_C = Vector((0, -.12, 1.78))
MIRROR_R = 1.02


def heart_pt(a):
    """Heart outline sampled by angle parameter, scaled to match the round mirror."""
    x = 16 * sin(a) ** 3
    z = 13 * cos(a) - 5 * cos(2 * a) - 2 * cos(3 * a) - cos(4 * a)
    return x / 16 * 1.16, (z + 2.2) / 15 * 1.08


class MirrorProp:
    """Mirror whose glass and block frame morph between a circle (h=0) and a heart (h=1)."""

    def __init__(self, mat, glass, petals=True):
        n = 96
        me = bpy.data.meshes.new("Glass")
        me.from_pydata([(0, 0, 0)] * (n + 1), [], [(0, 1 + (i + 1) % n, 1 + i) for i in range(n)])
        me.materials.append(glass)
        self.glass = bpy.data.objects.new("Glass", me)
        bpy.context.scene.collection.objects.link(self.glass)
        self.n = n
        self.blocks = []
        for i in range(CIRCLE_N):
            v = Vox((-2, 2), (-2, 1), (-2, 2)).box((-2, 2), (-2, 1), (-2, 2), GOLD if i % 2 else PINK)
            v.box((-1, 1), (-2, -2), (-1, 1), YEL if i % 2 else "#FF8CC0")
            self.blocks.append(v.obj(f"Frame{i}", .036, mat))
        v = Vox((-31, 31), (0, 1), (-31, 31))
        self.back = v.paint(v.X ** 2 + v.Z ** 2 < 29 ** 2, "#8A2A1E").obj("MirrorBack", .036, mat)
        self.objs = [self.glass, self.back, *self.blocks]

    def pt(self, a, h):
        # a runs clockwise from the top for both outlines
        cx, cz = sin(a), cos(a)
        hx, hz = heart_pt(a)
        return (cx + (hx - cx) * h) * MIRROR_R, (cz + (hz - cz) * h) * MIRROR_R

    def set(self, h, pulse=0, c=MIRROR_C):
        co = [(0, 0, 0)] + [(x, 0, z) for x, z in (self.pt(2 * pi * i / self.n, h) for i in range(self.n))]
        self.glass.data.vertices.foreach_set("co", np.array(co, np.float32).ravel())
        self.glass.data.update()
        self.glass.matrix_world = Matrix.Translation(c)
        self.back.matrix_world = Matrix.Translation(c + Vector((0, .05, 0))) @ Matrix.Diagonal((1 - .22 * h, 1, 1 - .22 * h, 1))
        pts = [Vector(self.pt(2 * pi * i / 400, h)) for i in range(401)]      # even spacing by arc length
        L = np.concatenate([[0], np.cumsum([(pts[i + 1] - pts[i]).length for i in range(400)])])
        for i, b in enumerate(self.blocks):
            k = min(399, int(np.searchsorted(L, L[-1] * i / CIRCLE_N)))
            d = pts[min(400, k + 1)] - pts[max(0, k - 1)]
            wob = 1 + pulse * (.35 + .25 * sin(i * 1.7))
            b.matrix_world = (Matrix.Translation(c + Vector((pts[k].x * 1.05, -.03, pts[k].y * 1.05)))
                              @ Matrix.Rotation(-np.arctan2(d.y, d.x), 4, "Y") @ Matrix.Scale(wob, 4))


def room(mat):
    u, O = .08, []
    v = Vox((-46, 45), (0, 1), (0, 80)).box((-46, 45), (0, 1), (0, 80), "#1E9C93")
    X, Z = v.X, v.Z
    v.paint(Z < 11, "#F6B63C")
    v.paint(np.isin(Z, (11, 12)), CREAM).paint((Z == 5) & (X % 6 < 3), RED).paint((Z == 6) & ((X + 1) % 6 < 1), RED)
    v.paint((Z > 14) & (Z < 50) & (X % 10 == 0) & (Z % 10 == 4), "#7FE0CE")
    v.paint((Z > 14) & (Z < 50) & ((abs((X + 5) % 10 - 5) + abs((Z - 4) % 10 - 5)) == 5) & ((X + Z) % 2 == 0), "#45B9AC")
    v.paint((Z > 49), "#D8407F").paint(Z == 50, GOLD).paint((Z > 51) & ((X + Z) % 5 == 0), YEL)
    O.append(at(v.obj("Wall", u, mat), (0, 0, 0)))
    b = Vox((-46, 45), (0, 1), (0, 90)).box((-46, 45), (0, 1), (0, 90), "#F29A3E")
    b.paint(b.Z < 11, "#B4376F").paint(np.isin(b.Z, (11, 12)), CREAM)
    b.paint((b.Z > 14) & (b.X % 8 == 0) & (b.Z % 8 == 2), "#FFD27A")
    b.paint((abs(abs(b.X + .5) - 24) < 8) & (b.Z > 14) & (b.Z < 36), "#7C3A1E")                  # shuttered windows
    b.paint((abs(abs(b.X + .5) - 24) < 6.5) & (b.Z > 15) & (b.Z < 35), "#2FB7C4").paint(
        (abs(abs(b.X + .5) - 24) < 6.5) & (b.Z > 15) & (b.Z < 35) & ((b.X % 4 == 0) | (b.Z % 6 == 0)), "#7C3A1E")
    O.append(at(b.obj("Back", u, mat), (0, -7.6, 0), pi))
    for sx in (-1, 1):
        O.append(at(b.obj("Side", u, mat), (sx * 3.7, -3.9, 0), -sx * pi / 2))
    for o in O:
        o.visible_shadow = False                      # diorama: light passes through the walls
    f = Vox((-46, 45), (-98, 2), (-1, -1)).box((-46, 45), (-98, 2), (-1, -1), "#C9683A")
    f.paint(((f.X // 6 + f.Y // 6) % 2 == 0), "#DB7F49")
    O.append(at(f.obj("Floor", u, mat), (0, 0, .04)))
    r = Vox((-26, 25), (-18, 18), (0, 0)).box((-26, 25), (-18, 18), (0, 0), "#B81E4E")
    q = np.maximum(abs(r.X + .5) / 26, abs(r.Y) / 18.5)
    r.paint(q > .9, GOLD).paint((q > .72) & (q < .78), CREAM).paint((abs(r.X + .5) / 12 + abs(r.Y) / 9) < 1, TEAL)
    r.paint((abs(r.X + .5) / 6 + abs(r.Y) / 5) < 1, YEL)
    O.append(at(r.obj("Rug", .06, mat), (0, -2, .09)))
    for sx in (-1, 1):
        O.append(garland("g", (sx * 1.55, -.16, 3.75), (sx * 1.55, -.16, 1.5), 0, mat))
        O.append(garland("g", (sx * 1.95, -.16, 3.75), (sx * 1.95, -.16, 2.0), 0, mat, colors=(PINK, CREAM)))
        s = Vox((-7, 7), (-8, 0), (0, 2)).box((-7, 7), (-8, 0), (0, 2), "#7C3A1E")                # diya shelf
        O.append(at(s.obj("Shelf", .05, mat), (sx * 1.75, -.05, 1.05)))
        d = Vox((-3, 3), (-3, 3), (0, 7)).ell((0, 0, 2), (3.4, 3.4, 2.3), "#C4562A")
        d.ell((0, 0, 5), (1.2, 1.2, 2.4), "#FFB02E", 5)
        O.append(at(d.obj("Diya", .045, mat), (sx * 1.75, -.25, 1.2)))
        O.append(at(pot("p", mat, "#D8407F" if sx < 0 else "#2B8FC4"), (sx * 2.15, -.7, .05)))
    O += [garland("g", (-3.6, -.18, 3.8), (0, -.18, 3.8), .32, mat), garland("g", (.16, -.18, 3.785), (3.6, -.18, 3.8), .32, mat)]
    O += [garland("g", (-3.6, -7.3, 3.8), (0, -7.3, 3.8), .4, mat), garland("g", (.16, -7.3, 3.785), (3.6, -7.3, 3.8), .4, mat)]
    return O


# ------------------------------------------------------------------ village lane
def house(name, mat, wall, trim, door, w=34, h=52, seed=0):
    """Facade facing -Y; width along X."""
    v = Vox((0, w - 1), (-7, 8), (0, h + 4))
    v.box((0, w - 1), (0, 8), (0, h), wall)
    X, Y, Z = v.X, v.Y, v.Z
    front = Y == 0
    v.paint(front & (Z < 5), trim).paint(front & (Z == 5), CREAM)
    v.box((0, w - 1), (-2, 8), (h, h + 1), trim).paint((Y >= -2) & (Y < 0) & (Z == h + 2) & (X % 4 < 2), CREAM)
    v.paint((Y >= 0) & (Z > h + 1) & (X % 6 < 4), wall)
    dx = 4 + seed % 3
    v.box((dx - 1, dx + 11), (-1, 0), (0, 23), CREAM).box((dx, dx + 10), (-1, 0), (0, 21), door)
    v.paint((Y == -1) & (abs(X - dx - 5) < .5) & (Z < 21), "#5A2412", only=True)
    v.paint((Y == -1) & (X > dx) & (X < dx + 10) & (Z % 5 == 2) & (Z < 21) & (X % 3 == 0), GOLD, only=True)
    wx = dx + 15
    v.box((wx - 1, wx + 11), (-1, 0), (9, 23), CREAM).box((wx, wx + 10), (-1, 0), (10, 22), "#1F4E6B")
    v.paint((Y == -1) & (X >= wx) & (X <= wx + 10) & (Z > 9) & (Z < 23) & ((X - wx) % 4 == 1), "#7C3A1E", only=True)
    jx = w // 2 - 8                                                                     # jharokha balcony
    v.box((jx - 1, jx + 17), (-6, 0), (28, 30), trim).box((jx, jx + 16), (-5, 0), (31, 35), CREAM)
    v.paint((Y == -5) & (Z > 30) & (Z < 35) & (X >= jx) & (X <= jx + 16) & ((X + Z) % 3 == 0), trim, only=True)
    v.box((jx + 1, jx + 15), (-1, 0), (36, 45), "#5E2140")
    for px in (jx, jx + 8, jx + 16):
        v.box((px, px), (-5, -5), (36, 45), CREAM)
    v.box((jx - 2, jx + 18), (-7, 0), (46, 47), trim)
    v.paint((Y == 0) & (Z > 5) & (Z < h) & (X % 8 == 4) & (Z % 8 == 4) & (v.a == v.c(wall)), CREAM)
    return v.obj(name, .08, mat, seed=seed)


def tree(name, mat, u=.09):
    v = Vox((-20, 20), (-18, 18), (0, 52))
    v.paint(np.hypot(v.X - np.sin(v.Z / 6), v.Y) < 4.4 - v.Z * .05 + np.clip(5 - v.Z, 0, 5) * .6, "#7A4322")
    v.paint(v.Z > 32, None)
    rng = np.random.default_rng(3)
    for i in range(13):
        a = i * 2.4
        c = (10 * cos(a) * (i % 3) / 2, 9 * sin(a) * (i % 3) / 2, 35 + rng.integers(-5, 10))
        v.ell(c, (7.5, 7.5, 5.5), ("#2FA24A", "#3DB856", "#25893E")[i % 3], only=False)
    return v.obj(name, u, mat, .15)


def lane(mat):
    O = []
    f = Vox((-34, 33), (-90, 90), (0, 0)).box((-34, 33), (-90, 90), (0, 0), "#E2A860")
    rng = np.random.default_rng(5)
    f.paint((rng.random(f.X.shape) < .06) & (f.a > 0), "#C98C48").paint(abs(f.X + .5) > 27, "#B9743A")
    f.paint((abs(abs(f.X + .5) - 27) < 1), CREAM)
    O.append(at(f.obj("Ground", .1, mat, .08), (0, 0, -.05)))
    cols = [("#FF7FA8", TEAL, "#1F7FA8"), ("#FFC02E", RED, "#2FA24A"), ("#35B7C9", "#EC2F86", "#B8461E"),
            ("#FF8A3C", "#7A3FA0", TEAL), ("#A7D84A", "#D8407F", "#1F7FA8"), ("#B58AE8", YEL, "#B8461E")]
    for side in (0, 1):
        for i in range(6):
            w, t, d = cols[(i + side * 3) % 6]
            o = house(f"House{side}{i}", mat, w, t, d, 34, 48 + 5 * ((i + side) % 3), i + side)
            y = -8 + i * 2.75
            at(o, (3.0, y + 2.72, 0) if side else (-3.0, y, 0), -pi / 2 if side else pi / 2)
            O.append(o)
    for i in range(6):
        O.append(garland("g", (-2.9, -5 + i * 2.6, 3.6), (2.9, -5 + i * 2.6, 3.6), .55, mat, u=.06, step=.185,
                         colors=[(MARI, YEL), (PINK, CREAM)][i % 2]))
    g = Vox((-34, 33), (-3, 3), (0, 58)).box((-34, 33), (-3, 3), (0, 50), "#FFDFA0")       # gateway at the end
    g.paint((abs((g.X + .5) / 15) ** 2 + (np.clip(g.Z - 22, 0, 99) / 16) ** 2) < 1, None)
    g.paint((abs((g.X + .5) / 18) ** 2 + (np.clip(g.Z - 22, 0, 99) / 19) ** 2) < 1, RED, only=True)
    g.box((-34, 33), (-3, 3), (46, 50), TEAL).paint((g.Z > 50) & (abs((g.X + .5) % 12 - 6) < 4 - (g.Z - 50) * .5), PINK)
    O.append(at(g.obj("Gate", .1, mat), (0, 8.8, 0)))
    O.append(at(tree("Tree", mat), (0, 12.5, 0)))
    for i, (x, y, c) in enumerate([(-2.3, -1.2, "#C4562A"), (-2.35, -.3, "#2B8FC4"), (2.3, 1.0, "#D8407F"), (2.3, 3.6, "#C4562A"),
                                   (-2.3, 4.6, "#FFC23A"), (2.3, -3.4, "#2B8FC4")]):
        O.append(at(pot(f"Pot{i}", mat, c), (x, y, 0)))
    b = Vox((-16, 15), (-8, 8), (0, 11))                                                   # charpai
    for x in (-15, 13):
        for y in (-8, 6):
            b.box((x, x + 1), (y, y + 1), (0, 11), "#7C3A1E")
    b.box((-15, 14), (-7, 6), (8, 8), CREAM).paint((b.Z == 8) & ((b.X + b.Y) % 4 < 2), "#E0506A", only=True)
    O.append(at(b.obj("Charpai", .06, mat), (2.2, 5.6, 0), pi / 2))
    return O


# ------------------------------------------------------------------ sunflower field
def field(mat):
    O = []
    f = Vox((-70, 69), (-50, 90), (0, 3))
    f.paint(f.Z <= 1 + (np.sin(f.X * .21) + np.sin(f.Y * .17 + f.X * .05)) * .6, "#58A83A").box((-70, 69), (-50, 90), (0, 0), "#58A83A")
    stage = (np.hypot(f.X / 24, (f.Y + 4) / 26) < 1)                                          # flat where they stand
    f.paint(stage & (f.Z > 1), None).paint(stage & (f.Z == 1), "#58A83A")
    f.paint((f.X * 7 + f.Y * 13) % 11 == 0, "#7CC94A", only=True)
    O.append(at(f.obj("Grass", .1, mat, .15), (0, 0, -.15)))
    m = Vox((-90, 89), (0, 30), (0, 13))                                                   # mustard rows
    rng = np.random.default_rng(8)
    m.paint((m.Z < 4 + rng.random(m.X.shape) * 6 + m.Y * .16) & (m.Y % 5 < 3), "#FFD21E")
    m.paint((m.Z < 4 + m.Y * .1) & (m.a > 0), "#6DB23A")
    O.append(at(m.obj("Mustard", .1, mat, .15), (0, 4.2, -.12)))
    h = Vox((-24, 23), (0, 12), (0, 34)).box((-20, 19), (0, 12), (0, 20), "#F6D7A0")        # small farmhouse
    for z in range(21, 34):
        k = 24 - (z - 21) * 1.7
        h.box((-k, k), (0, 12), (z, z), "#C4562A" if z % 3 else "#A8431E")
    h.box((-4, 3), (0, 0), (0, 13), TEAL).box((8, 14), (0, 0), (7, 13), "#1F4E6B").box((-15, -9), (0, 0), (7, 13), "#1F4E6B")
    O.append(at(h.obj("Farm", .11, mat), (3.6, 9.5, 0)))
    O.append(at(tree("Tree2", mat, .1), (-3.9, 9, 0)))
    return O


def sunflower(name, mat):
    """Returns (stem, head); head origin is the neck so it can bow."""
    s = Vox((-4, 4), (-1, 1), (0, 36)).box((0, 0), (0, 0), (0, 36), "#3E9A34").box((-1, 0), (0, 1), (0, 36), "#3E9A34")
    s.ell((3, 0, 14), (3, 1, 2), "#4DB842").ell((-3, 0, 21), (3, 1, 2), "#4DB842")
    h = Vox((-9, 9), (-2, 2), (-9, 9))
    a = np.arctan2(h.Z, h.X)
    r = np.hypot(h.X, h.Z)
    h.paint((r < 7.4 + 1.6 * np.cos(a * 10)) & (abs(h.Y) < 1), YEL).paint((r < 6) & (h.Y == 0), MARI)
    h.paint((r < 4.3) & (h.Y >= -2) & (h.Y < 1), "#5A2E12").paint((r < 4) & (h.Y == -2) & ((h.X + h.Z) % 2 == 0), "#7C431C")
    return s.obj(name + "S", .045, mat), h.obj(name + "H", .045, mat)


def cloud(mat, seed):
    rng = np.random.default_rng(seed)
    v = Vox((-16, 16), (-5, 5), (0, 10))
    for i in range(6):
        v.ell((rng.integers(-9, 10), 0, 3 + rng.integers(0, 3)), (6, 4.5, 3 + rng.integers(0, 3)), "#FFFFFF", .25)
    v.paint(v.Z < 2, None)
    return v.obj("Cloud", .12, mat)
