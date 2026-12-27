"""Locked character designs and a procedural rig with live faces.

Characters face -Y. One body voxel is U, face details use half-size voxels.
"""
import math
from math import cos, pi, radians, sin

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

from vox import Vox, lin, voxel_material

U = .04
SKIN, SKIN_D = "#EBB083", "#D6946A"
HAIR, HAIR_L = "#2A1614", "#4A2820"
PINK, PINK_D, GOLD = "#EC2F86", "#B81866", "#FFC23A"
TEAL, TEAL_D, CREAM, MARI = "#12A89A", "#0A7C76", "#FFF0D2", "#FF9A1F"

MOUTHS = {
    "smile": ["d......d", ".d....d.", "..dddd.."],
    "shy": ["......d", "d....d.", ".dddd.."],
    "grin": ["dddddddd", "dwwwwwwd", ".drrrrd.", "..dddd.."],
    "o": [".dd.", "drrd", "drrd", ".dd."],
    "flat": ["......", "dddddd"],
}
HEART = [".##.##.", "#######", "#######", ".#####.", "..###..", "...#..."]


def seg(a, b):
    """Matrix placing a -Z aligned part so that it runs from a towards b."""
    d = b - a
    return Matrix.Translation(a) @ (-d).to_track_quat("Z", "Y").to_matrix().to_4x4()


class Character:
    def __init__(self, girl, mat):
        self.girl, self.mat, self.parts = girl, mat, {}
        self.tag = "Girl" if girl else "Boy"
        self.blush_mat = voxel_material(self.tag + "Blush", tint=lin(SKIN))
        self.hip = 18 if girl else 20
        (self._girl if girl else self._boy)()
        self._arms()
        self._face()

    def add(self, name, v, u=U, mat=None, seed=1):
        self.parts[name] = v.obj(f"{self.tag}.{name}", u, mat or self.mat, seed=seed)

    # ---------------------------------------------------------------- bodies
    def _head(self):
        v = Vox((-16, 15), (-15, 15), (-3, 31))
        v.ell((-.5, 0, 11.5), (13, 11.6, 12.6), SKIN, p=4)
        v.box((-10, 9), (-11, -6), (3, 18), SKIN)            # flat face plate
        v.box((-3, 2), (-3, 3), (-3, 0), SKIN_D)             # neck
        for x in ((-15, -13), (12, 14)):
            v.box(x, (-2, 2), (7, 12), SKIN)                 # ears
        v.box((-1, 0), (-12, -12), (6, 7), SKIN_D)           # nose
        return v

    def _girl(self):
        v = self._head()
        X, Y, Z = v.X + .5, v.Y, v.Z
        shell = v.inside((-.5, 1, 12.5), (15, 13.5, 14.2), 3.2) & ~v.inside((-.5, 0, 11.5), (13, 11.4, 12.4), 4)
        hairline = 17.5 + 3.2 * np.cos(np.clip(X / 12, -1, 1) * pi / 2) ** .7   # centre-parted curve
        front = Y < -5
        side_lock = (abs(X) > 10.6) & (Z > -4)
        v.paint(shell & (~front | (Z > hairline) | side_lock) & (Z > -3), HAIR)
        v.paint((v.a == v.c(HAIR)) & ((np.floor(abs(X)) % 5 == 2)) & (Z > 4), HAIR_L)
        v.paint((abs(X) < 1) & (Z > 20) & (Y < 2) & (v.a == v.c(HAIR)), SKIN_D)       # parting
        v.box((-1, 0), (-14, -12), (18, 21), GOLD)                                    # maang tikka
        for x in (-15, 13):                                                           # jhumka
            v.box((x, x + 1), (-6, -4), (3, 4), GOLD)
            v.box((x - (x < 0), x + 1 + (x > 0)), (-7, -3), (0, 2), GOLD)
            v.box((x, x + 1), (-6, -4), (-1, -1), "#E0263C")
        self.add("head", v)

        h = Vox((-14, 13), (0, 7), (-34, 2))
        w = 13.5 - np.clip((-h.Z - 14) / 20, 0, 1) ** 1.6 * 7
        h.paint((abs(h.X + .5 + 1.2 * np.sin(h.Z / 5)) < w) & (abs(h.Y - 3) < 3.4 - .06 * abs(h.X)), HAIR)
        h.paint((h.a > 0) & ((h.X + np.round(1.2 * np.sin(h.Z / 5))) % 5 == 2), HAIR_L)
        self.add("longhair", h)

        t = Vox((-9, 8), (-6, 6), (0, 14))
        t.ell((-.5, 0, 6.5), (7.6, 4.9, 9), PINK, p=5)
        t.box((-9, 8), (-6, 6), (0, 1), GOLD, only=True)
        t.paint((t.Z > 11) & (t.Y < 0) & (abs(t.X + .5) < 3.6 - (13 - t.Z)), SKIN, only=True)
        t.paint((t.Z == 10) & (t.Y < 0) & (abs(t.X + .5) < 4), GOLD, only=True)
        t.paint((t.Z < 9) & (t.Z > 2) & ((t.X * 2 + t.Z * 3) % 8 == 0) & (t.Z % 2 == 0), GOLD, only=True)
        sash = abs((t.X + .5) - (t.Z - 6.5) * 1.05) < 2.8                             # dupatta
        big = t.inside((-.5, 0, 6.5), (8.6, 5.9, 9.4), 5)
        t.paint(big & sash, MARI)
        t.paint(big & (abs(abs((t.X + .5) - (t.Z - 6.5) * 1.05) - 2.4) < .5), "#FFE27A", only=True)
        self.add("torso", t)

        s = Vox((-17, 16), (-14, 14), (-17, 1))
        r = 7.2 + (1 - s.Z) * .47
        ang = np.arctan2(s.Y / .85, s.X + .5)
        rad = np.hypot(s.X + .5, s.Y / .85)
        s.paint((rad < r + .5 * np.sin(ang * 14)) & (rad > r - 3), PINK)
        s.paint((s.a > 0) & (np.sin(ang * 14) < -.45), PINK_D)
        s.paint((s.a > 0) & (np.isin(s.Z, (-17, -16, -13, 1))), GOLD)
        s.paint((s.a > 0) & (np.isin(s.Z, (-15, -14))), TEAL)
        s.paint((s.a > 0) & (s.Z == -8) & (np.sin(ang * 14) > .5), GOLD)
        self.add("skirt", s)
        f = Vox((-3, 2), (-6, 3), (-18, -8))
        f.box((-2, 1), (-1, 2), (-15, -8), SKIN).box((-3, 2), (-5, 2), (-18, -16), GOLD)
        f.box((-3, 2), (-6, -5), (-16, -15), "#E0263C")
        self.add("legL", f)
        self.add("legR", f)
        d = Vox((-3, 2), (0, 0), (-7, 0))
        d.box((-3, 2), (0, 0), (-7, 0), MARI)
        d.paint(abs(d.X + .5) > 2, "#FFE27A").paint((d.X + d.Z) % 4 == 0, PINK, only=True)
        for i in range(4):
            self.add(f"tail{i}", d, seed=i + 5)
        g = Vox((-4, 4), (-2, 2), (-4, 4))                                            # payoff flower
        for i in range(5):
            a = i * 2 * pi / 5 + pi / 2
            g.ell((2.4 * cos(a), 0, 2.4 * sin(a)), (1.75, 1.1, 1.75), "#FFFFFF")
        g.ell((0, -1, 0), (1.3, 1.3, 1.3), GOLD)
        self.add("flower", g)

    def _boy(self):
        v = self._head()
        X, Y, Z = v.X + .5, v.Y, v.Z
        lump = 1.1 * np.sin(X * .9 + Y * .5) + .9 * np.sin(Y * .8)
        top = v.inside((-.5, .5, 13), (14.2, 13.2, 14.4), 3) & ~v.inside((-.5, 0, 11.5), (13, 11.4, 12.4), 4)
        hairline = 18.5 + .22 * X
        v.paint(top & ((Z > hairline) | ((Y > -2) & (Z > 8)) | ((abs(X) > 11) & (Y > -7) & (Z > 11))), HAIR)
        v.paint((v.a == v.c(SKIN)) & (Z > hairline + 1), HAIR)
        v.paint((abs((X - 1) / 13) ** 2.4 + abs((Y + 2) / 12.5) ** 2.4 < 1) & (Z > 22) & (Z < 27.6 + lump + X * .12), HAIR)
        v.paint((v.a == v.c(HAIR)) & (np.floor(X * .8 + Y * .4) % 5 == 0) & (Z > 20), HAIR_L)
        self.add("head", v)

        t = Vox((-10, 9), (-7, 7), (0, 15))
        t.ell((-.5, 0, 6.5), (8.3, 5.2, 9), TEAL, p=5)
        t.paint((abs(t.X + .5) < 1.6) & (t.Y < 0), GOLD, only=True)
        t.paint((abs(t.X + .5) < .6) & (t.Y < 0) & (t.Z % 3 == 1), "#E0263C", only=True)
        t.paint((t.Z % 4 == 2) & ((t.X + t.Z // 4 * 2) % 4 == 0) & (abs(t.X + .5) > 2), "#7FE3D2", only=True)
        big = t.inside((-.5, 0, 7), (9.3, 6.3, 9.4), 5)                               # gamcha
        band = (abs(abs(t.X + .5) - 5) < 1.7) & ((t.Y < 0) & (t.Z > 1) | (t.Z > 9))
        t.paint(big & band, MARI)
        t.paint(big & band & (t.Z % 4 == 0), "#E0263C", only=True)
        t.paint(big & (t.Z > 12) & (t.Y > 2), MARI, only=True)
        self.add("torso", t)
        s = Vox((-11, 10), (-8, 8), (-11, 1))
        s.paint(abs((s.X + .5) / (8.2 + (1 - s.Z) * .1)) ** 5 + abs(s.Y / (5.3 + (1 - s.Z) * .1)) ** 5 <= 1, TEAL)
        s.paint((abs(s.X + .5) < 1.6) & (s.Y < 0), GOLD, only=True)
        s.paint((s.Z % 4 == 2) & ((s.X + s.Z // 4 * 2) % 4 == 0) & (abs(s.X + .5) > 2), "#7FE3D2", only=True)
        s.paint(s.Z <= -10, GOLD, only=True).paint(s.Z == -9, TEAL_D, only=True)
        self.add("skirt", s)
        f = Vox((-4, 3), (-6, 3), (-20, 0))
        f.box((-3, 2), (-3, 2), (-18, 0), CREAM).box((-3, 2), (-6, 3), (-20, -18), "#8A3B1C")
        f.box((-2, 1), (-6, -5), (-18, -17), GOLD)
        self.add("legL", f)
        self.add("legR", f)

    def _arms(self):
        sleeve = PINK if self.girl else TEAL
        a = Vox((-3, 2), (-3, 2), (-9, 1))
        a.ell((-.5, -.5, -4), (3, 3, 6.4), sleeve, p=6)
        if self.girl:
            a.box((-3, 2), (-3, 2), (-9, -8), GOLD, only=True)
        b = Vox((-3, 2), (-3, 2), (-12, 1))
        b.box((-2, 1), (-2, 1), (-8, 0), SKIN if self.girl else sleeve)
        if self.girl:
            for z, c in ((-7, "#E0263C"), (-6, GOLD), (-5, "#27B36A"), (-4, GOLD)):
                b.box((-3, 2), (-3, 2), (z, z), c)
        else:
            b.box((-3, 2), (-3, 2), (-8, -7), GOLD)
        b.box((-2, 1), (-2, 1), (-12, -9), SKIN).box((-3, -3), (-2, -1), (-11, -9), SKIN)
        for s in "LR":
            self.add("arm" + s, a)
            self.add("fore" + s, b)

    # ------------------------------------------------------------------ face
    def _face(self):
        h = U / 2
        w, ht = (12, 15) if self.girl else (11, 13)
        self.eye = (w, ht)
        for s, sx in (("L", 1), ("R", -1)):
            v = Vox((0, w - 1), (0, 1), (0, ht - 1)).box((0, w - 1), (0, 1), (0, ht - 1), "#FFFFFF", .12)
            for x in (0, w - 1):
                for z in (0, ht - 1):
                    v.box((x, x), (0, 1), (z, z), None)
            self.add("eye" + s, v, h)
            iw, ih = 8, ht - 4
            v = Vox((0, iw - 1), (0, 0), (0, ih - 1)).box((0, iw - 1), (0, 0), (0, ih - 1), "#3A1C12")
            v.box((1, iw - 2), (0, 0), (0, 2), "#8A4A22").box((2, 5), (0, 0), (3, ih - 4), "#140A08")
            for x in (0, iw - 1):
                for z in (0, ih - 1):
                    v.box((x, x), (0, 0), (z, z), None)
            v.box((1, 3), (0, 0), (ih - 4, ih - 2), "#FFFFFF", .8).box((5, 6), (0, 0), (2, 3), "#FFE9D0", .5)
            self.add("iris" + s, v, h)
            self.add("lid" + s, Vox((0, w + 1), (0, 0), (-ht, -1)).box((0, w + 1), (0, 0), (-ht, -1), SKIN), h)
            v = Vox((-3, w + 4), (0, 1), (-1, 4)).box((0, w + 1), (0, 1), (0, 1), HAIR)
            if self.girl:
                o = w + 2 if sx == 1 else -2
                v.box((o, o + 1), (0, 1), (1, 2), HAIR).box((o + sx, o + sx + 1), (0, 1), (2, 3), HAIR)
            self.add("lash" + s, v, h)
            v = Vox((-1, w + 2), (0, 1), (-3, 5))
            for x in range(-1, w + 3):                                   # closed eye, a soft U
                k = round(3.2 * ((x - (w + 1) / 2) / (w / 2 + 1)) ** 2)
                v.box((x, x), (0, 1), (k, k + 1), HAIR)
            self.add("shut" + s, v, h)
            v = Vox((-6, 5), (0, 1), (-1, 2)).box((-6, 5), (0, 1), (0, 0 if self.girl else 1), HAIR)
            v.box((-4, 3), (0, 1), (1, 1 if self.girl else 2), HAIR)
            self.add("brow" + s, v, h)
            v = Vox((-5, 4), (0, 0), (-3, 2)).ell((-.5, 0, -.5), (5, 1, 3), PINK)
            self.add("blush" + s, v, h, self.blush_mat)
        for name, rows in MOUTHS.items():
            n = len(rows[0])
            v = Vox((0, n - 1), (0, 1), (0, len(rows) - 1))
            lip = "#C2224E" if self.girl else "#7A2E22"
            v.art(rows, {"d": lip, "w": "#FFFFFF", "r": "#E0506A"}, 0, 0, 0, 2)
            self.add("mouth_" + name, v, h)
        if self.girl:
            v = Vox((0, 2), (0, 1), (0, 3)).box((0, 2), (0, 1), (1, 2), "#E0162C").box((1, 1), (0, 1), (0, 3), "#E0162C")
            self.add("bindi", v, h)

    # ------------------------------------------------------------------ pose
    REST = dict(pos=(0, 0, 0), yaw=0, bob=0, lean=0, side=0, twist=0, hy=0, hp=0, hr=0, handL=None, handR=None,
                gx=0, gy=0, lid=0, brow=0, browa=0, mouth="smile", blush=.25, walk=0, stride=0, hair=0,
                wind=.12, t=0, flower=0, squash=0, visible=True)

    def show(self, on):
        for o in self.parts.values():
            o.hide_render = o.hide_viewport = not on

    def pose(self, **kw):
        p = {**self.REST, **kw}
        self.show(p["visible"])
        if not p["visible"]:
            return
        T, R, P = Matrix.Translation, Matrix.Rotation, self.parts
        up = self.hip * U
        sq = p["squash"]
        root = T(p["pos"]) @ R(p["yaw"], 4, "Z") @ Matrix.Diagonal((1 + sq / 2, 1 + sq / 2, 1 - sq, 1))
        hip = root @ T((0, 0, up + p["bob"]))
        torso = hip @ R(p["lean"], 4, "X") @ R(p["side"], 4, "Y") @ R(p["twist"], 4, "Z")
        head = torso @ T((0, 0, 14 * U)) @ R(p["hy"], 4, "Z") @ R(p["hp"], 4, "X") @ R(p["hr"], 4, "Y")
        self.root, self.head, self.torso = root, head, torso
        P["torso"].matrix_world = torso
        P["skirt"].matrix_world = hip @ Matrix.Diagonal((1.03, 1.03, 1, 1)) @ R(p["lean"] * .4, 4, "X") @ R(p["side"] * .4 + p["stride"] * .12 * sin(p["walk"]), 4, "Y")
        P["head"].matrix_world = head
        for s, sx in (("L", 1), ("R", -1)):
            sw = p["stride"] * sin(p["walk"] + (0 if sx == 1 else pi))
            lift = p["stride"] * .18 * max(0, cos(p["walk"] + (0 if sx == 1 else pi)))
            P["leg" + s].matrix_world = hip @ T((sx * 4 * U, 0, lift - p["bob"] * (p["stride"] == 0))) @ R(sw, 4, "X")
            a = torso @ Vector((sx * 9.2 * U, 0, 11 * U))
            hand = p["hand" + s]
            if hand is None:
                hand = root @ Vector((sx * 12.5 * U, -1.5 * U - sx * .5 * sw * .4, up - 3 * U + p["bob"]))
            elif hand[0] == "w":
                hand = Vector(hand[1])
            else:                                                       # "b" root space, "h" head space
                hand = {"b": root, "h": head}[hand[0]] @ Vector(hand[1])
            self._ik(s, a, hand, (root.to_quaternion() @ Vector((sx * .7, .55, -.75))).normalized())
        self._hair(p, root, head)
        self._pose_face(p, head)

    def _ik(self, s, a, target, pole):
        l1, l2 = 8.2 * U, 9.6 * U
        d = target - a
        D = d.length
        k = max(1, D / ((l1 + l2) * .995))                              # slight stretch, never detach
        l1, l2 = l1 * k, l2 * k
        n = d.normalized()
        x = (l1 * l1 - l2 * l2 + D * D) / (2 * D)
        off = math.sqrt(max(0, l1 * l1 - x * x))
        side = (pole - n * pole.dot(n)).normalized()
        e = a + n * x + side * off
        S = Matrix.Diagonal((1, 1, k, 1))
        self.parts["arm" + s].matrix_world = seg(a, e) @ S
        self.parts["fore" + s].matrix_world = seg(e, target) @ S

    def _hair(self, p, root, head):
        if not self.girl:
            return
        T, R, P = Matrix.Translation, Matrix.Rotation, self.parts
        nape = head @ Vector((0, 8 * U, 7 * U))
        yaw = root.to_quaternion() @ Quaternion((0, 0, 1), p["hy"] * .55)
        P["longhair"].matrix_world = (T(nape) @ yaw.to_matrix().to_4x4()
                                      @ R(p["hair"] + .05 + .02 * sin(p["t"] * 5), 4, "X")
                                      @ R(.05 * sin(p["t"] * 4.4) - p["hr"] * .3, 4, "Y"))
        q = self.torso @ Vector((6.8 * U, 4.6 * U, 12 * U))             # dupatta tail
        ang = p["wind"]
        for i in range(4):
            a = min(1.5, ang * (1 + .35 * i)) + (.05 + .25 * ang) * sin(p["t"] * 9 - i * 1.1)
            M = T(q) @ root.to_quaternion().to_matrix().to_4x4() @ R(a, 4, "X") @ R(.05 * sin(p["t"] * 6 - i), 4, "Y")
            P[f"tail{i}"].matrix_world = M
            q = M @ Vector((0, 0, -7.2 * U))
        f = p["flower"]
        P["flower"].hide_render = f <= 0
        if f:
            P["flower"].matrix_world = head @ T((-11.5 * U, -11 * U, 19.5 * U)) @ R(-.45, 4, "Z") @ Matrix.Scale(f * 1.25, 4)

    def _pose_face(self, p, head):
        T, h, P = Matrix.Translation, U / 2, self.parts
        w, ht = self.eye
        fy = -11.5 * U
        lid = min(1, max(0, p["lid"]))
        shut = lid > .86
        for s, sx in (("L", 1), ("R", -1)):
            c = Vector((sx * 5.6 * U - w * h / 2 + h / 2 - U / 2, fy, 10.4 * U - ht * h / 2))
            P["eye" + s].matrix_world = head @ T(c + Vector((0, -.004, 0)))
            m = (w - 8) / 2
            P["iris" + s].matrix_world = head @ T(c + Vector(((m + p["gx"] * m) * h, -.024, (2 + p["gy"] * 2) * h)))
            top = c.z + (ht + .3) * h
            P["lid" + s].matrix_world = head @ T((c.x - h, fy - .036, top)) @ Matrix.Diagonal((1, 1, max(.001, lid), 1))
            P["lash" + s].matrix_world = head @ T((c.x - h, fy - .052, top - lid * ht * h))
            P["shut" + s].matrix_world = head @ T((c.x - h, fy - .056, c.z + 3 * h))
            P["lash" + s].hide_render = shut
            P["shut" + s].hide_render = not shut
            P["brow" + s].matrix_world = (head @ T((c.x + w * h / 2, fy - .012, top + (3.4 + p["brow"] * 2.5) * h))
                                          @ Matrix.Rotation(sx * (p["browa"] + (.12 if self.girl else .04)), 4, "Y"))
            P["blush" + s].matrix_world = head @ T((sx * 8.7 * U - U / 2, fy - .008, 5.3 * U))
        self.blush_mat.node_tree.nodes["Tint"].outputs[0].default_value = (
            *(lin(SKIN) * (1 - p["blush"]) + lin("#FF4A78") * p["blush"]), 1)
        for name, rows in MOUTHS.items():
            o = P["mouth_" + name]
            o.hide_render = name != p["mouth"]
            o.matrix_world = head @ T((-len(rows[0]) * h / 2 + h / 2 - U / 2, fy - .02, 4.6 * U - len(rows) * h / 2))
        if self.girl:
            P["bindi"].matrix_world = head @ T((-h - U / 2, fy - .02, 16 * U))
