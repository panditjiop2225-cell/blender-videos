"""SHEESHA - VYX voxel lyric film. Everything is a pure function of the beat, so any frame renders alone.

  python3 film.py OUT_DIR [--frames 0-513 | 0,40,80] [--scale 100] [--samples 12] [--skip-existing]
"""
import argparse
import math
import sys
from math import cos, pi, sin
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
import numpy as np
from mathutils import Matrix, Vector

import sets
from chars import HEART, U, Character
from lyric import Lyric
from timing import BEATS, BPM, FPS, FRAMES
from vox import Vox, voxel_material

# Words as sung and as captioned in the user's clip. Offsets are absolute beats, read from the clip's own word timing.
PHRASES = [
    (0, 4.75, [[("तेरे", .1, 0), ("कर", .5, 0), ("द्यूँ", .8, 0), ("हवाले", 1.1, 0)],
               [("काळा", 1.8, 1), ("डोरा", 2.45, 1), ("छोरी", 3.6, 0), ("का", 4.05, 0)]]),
    (4.75, 8.95, [[("हाय", 4.75, 0), ("जब", 5.15, 0), ("तै", 5.65, 0), ("रै", 6.2, 0)], [("पकड़्या", 6.5, 1), ("यो", 7.2, 0)],
                  [("हाथ", 7.5, 1), ("तन्\u200dनै", 7.9, 0), ("मेरा", 8.3, 0)]]),
    (8.95, 12.4, [[("थोड़ी-", 8.95, 0), ("थोड़ी", 9.3, 0)], [("मैं", 9.65, 0), ("तो", 10.2, 0), ("घबराँदी", 10.6, 1)],
                  [("फ़िरूँ", 11.2, 0), ("सूँ", 11.65, 0)]]),
    (12.4, 16.65, [[("हो", 12.4, 0), ("मैं", 12.9, 0), ("तो", 13.45, 0)], [("देख-", 13.85, 0), ("देख", 14.05, 0), ("शीशा", 14.35, 1)],
                   [("शरमाँदी", 14.9, 1), ("फ़िरूँ", 15.3, 0), ("सूँ", 15.95, 0)]]),
    (16.65, 20.85, [[("मैं", 16.65, 0), ("तो", 17.15, 0), ("देख-", 17.65, 0), ("देख", 18.05, 0)], [("शीशा", 18.4, 1), ("शरमाँदी", 19.0, 1)],
                    [("फ़िरूँ", 19.6, 0), ("सूँ", 20.15, 0)]]),
    (20.85, 24.85, [[("देख-", 20.85, 0), ("देख", 20.95, 0)], [("शीशा", 21.55, 1), ("शरमाँदी", 22.1, 1)],
                    [("फ़िरूँ", 22.9, 0), ("सूँ", 23.4, 0)]]),
    (24.85, 29.2, [[("मैं", 24.85, 0), ("तो", 25.45, 0), ("देख-", 25.8, 0), ("देख", 26.2, 0)], [("शीशा", 26.65, 1), ("शरमाँदी", 27.3, 1)],
                   [("फ़िरूँ", 27.85, 0), ("सूँ", 28.4, 0)]]),
]
EXPECTED = ["तेरे कर द्यूँ हवाले काळा डोरा छोरी का", "हाय जब तै रै पकड़्या यो हाथ तन्नै मेरा", "थोड़ी-थोड़ी मैं तो घबराँदी फ़िरूँ सूँ",
            "हो मैं तो देख-देख शीशा शरमाँदी फ़िरूँ सूँ", "मैं तो देख-देख शीशा शरमाँदी फ़िरूँ सूँ", "देख-देख शीशा शरमाँदी फ़िरूँ सूँ",
            "मैं तो देख-देख शीशा शरमाँदी फ़िरूँ सूँ"]
for (_, _, L), want in zip(PHRASES, EXPECTED, strict=True):
    assert " ".join(w for line in L for w, _, _ in line).replace("- ", "-").replace("\u200d", "") == want, want


def cl(x, a=0., b=1.):
    return max(a, min(b, x))


def sm(x, a=0., b=1.):
    """Smoothstep of x between a and b."""
    x = cl((x - a) / (b - a))
    return x * x * (3 - 2 * x)


def snap(x, a, b):
    """Fast ease-out with a little overshoot."""
    x = cl((x - a) / (b - a)) - 1
    return 1 + 2.7 * x ** 3 + 1.7 * x ** 2


def mix(a, b, t):
    return a + (b - a) * t


def V(*a):
    return Vector(a)


def bounce(b, amp=.05):
    return amp * abs(sin(b * pi))


def blink(b, at):
    return max((max(0, 1 - abs(b - a) / .11) for a in at), default=0)


class Film:
    def __init__(self):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        s = self.s = bpy.context.scene
        self.mat = m = voxel_material()
        glass = bpy.data.materials.new("Mirror")
        glass.use_nodes = True
        bs = glass.node_tree.nodes["Principled BSDF"]
        bs.inputs["Metallic"].default_value, bs.inputs["Roughness"].default_value = 1, 0
        bs.inputs["Base Color"].default_value = (.93, .95, .96, 1)
        self.girl, self.boy = Character(True, m), Character(False, m)
        self.sets = {"room": sets.room(m), "lane": sets.lane(m), "field": sets.field(m)}
        self.mirror = sets.MirrorProp(m, glass)
        self.minis = []
        for o in self.mirror.objs:
            o.visible_shadow = False
        for i in range(7):
            v = Vox((-17, 17), (-1, 1), (-17, 17))
            r = np.hypot(v.X, v.Z)
            v.paint((r < 17.2) & (r > 13.4), [sets.GOLD, sets.PINK, "#35B7C9"][i % 3])
            v.paint((r < 17.2) & (r > 13.4) & ((np.floor(np.arctan2(v.Z, v.X) * 5)) % 2 == 0), "#FFE9A8")
            v.paint((r <= 13.4) & (v.Y == 1), "#8A2A1E")
            o = v.obj(f"Mini{i}", .034, m)
            me = bpy.data.meshes.new("mg")
            me.from_pydata([(14 * .034 * sin(k * pi / 24), -.01, 14 * .034 * cos(k * pi / 24)) for k in range(48)], [], [list(range(48))])
            me.materials.append(glass)
            g = bpy.data.objects.new("MiniGlass", me)
            s.collection.objects.link(g)
            o.visible_shadow = g.visible_shadow = False
            self.minis.append((o, g))
        self.flowers = [sets.sunflower(f"Sun{i}", m) for i in range(9)]
        self.clouds = [sets.cloud(m, i) for i in range(5)]
        p = Vox((-9, 9), (-9, 9), (0, 72))                       # carved pillar she hides behind
        p.box((-9, 9), (-9, 9), (0, 72), sets.TEAL).paint((p.Z % 18) < 3, sets.GOLD, only=True)
        p.paint(((p.X + p.Y + p.Z) % 8 == 0) & ((p.Z % 18) > 4), sets.CREAM, only=True)
        p.paint((abs(p.X) > 7) & (abs(p.Y) > 7), sets.PINK, only=True)
        self.pillar = p.obj("Pillar", .06, m)
        self.hearts = []
        for i in range(30):
            v = Vox((0, 6), (0, 1), (0, 5))
            v.art(HEART, {"#": ["#FF3D7F", "#FF7FB2", "#FF2E5C"][i % 3]}, 0, 0, 0, 2)
            v.o = v.o - np.array([3, 0, 3])
            o = v.obj(f"Heart{i}", .03, m)
            for e in o.data.attributes["Emit"].data:
                e.value = .7
            self.hearts.append(o)
        lm = voxel_material("LyricMat", rough=.35, line=.7)
        self.lyrics = [Lyric(f"Lyric{i}", [[(w, t - p0, h) for w, t, h in l] for l in L], lm, px=40, seed=i, lead=1.32) for i, (p0, _, L) in enumerate(PHRASES)]
        self.vyx = Lyric("VYX", [[("VYX", 0, 1)]], lm, px=30, seed=9)
        self._light()
        self.cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
        s.collection.objects.link(self.cam)
        s.camera = self.cam
        self.cam.data.sensor_fit = "VERTICAL"
        self.shots = [(0, 2.4, self.hook, "room"), (2.4, 4.75, self.thread, "lane"), (4.75, 6.9, self.hand_a, "lane"), (6.9, 8.95, self.hand_b, "lane"),
                      (8.95, 10.9, self.run, "lane"), (10.9, 12.4, self.peek, "lane"),
                      (12.4, 14.7, self.check, "room"), (14.7, 16.65, self.many, "room"),
                      (16.65, 18.9, self.field_mirror, "field"), (18.9, 20.85, self.bow, "field"),
                      (20.85, 22.9, self.held, "lane"), (22.9, 24.85, self.hide, "lane"),
                      (24.85, 27.85, self.flower, "room"), (27.85, 29.2, self.reveal, "room"), (29.2, 31, self.heart, "room"),
                      (31, 33.01, self.card, "room")]
        self._props(glass)

    def _props(self, glass):
        m, s = self.mat, self.s
        v = Vox((-9, 9), (-9, 9), (-1, 1))                       # kala dora: black thread bracelet with a gold bead
        q = np.maximum(abs(v.X), abs(v.Y)) + .45 * np.minimum(abs(v.X), abs(v.Y))
        v.paint((q < 8.6) & (q > 5.6) & (abs(v.Z) < 1), "#17121C").paint((q < 8.6) & (q > 5.6) & (v.Z == 0) & ((v.X + v.Y) % 4 == 0), "#4A3A58")
        v.box((-2, 2), (-9, -6), (-1, 1), sets.GOLD).box((-1, 1), (-9, -9), (0, 0), "#D8262E")
        self.dora = v.obj("Dora", U / 2, m)
        w = Vox((-26, 26), (0, 6), (0, 60))                      # easel for the mirror in the field
        w.paint((abs(abs(w.X) - 8 - (60 - w.Z) * .2) < 1.6) & (w.Y > 2) & (w.Y < 5), "#8A4A22")
        w.box((-19, 19), (0, 5), (16, 18), "#A85C2A").box((-10, 10), (3, 4), (58, 60), "#A85C2A")
        self.easel = w.obj("Easel", .05, m)
        h = Vox((-17, 17), (-1, 1), (-34, 17))                   # hand mirror: glass in front, heart on the back
        r = np.hypot(h.X, h.Z)
        h.paint((r < 17.2) & (r > 13.4), sets.GOLD).paint((r < 17.2) & (r > 13.4) & ((np.floor(np.arctan2(h.Z, h.X) * 5)) % 2 == 0), sets.PINK)
        h.paint((r <= 13.4) & (h.Y == 1), sets.TEAL).box((-3, 3), (-1, 1), (-34, -17), sets.GOLD).box((-3, 3), (-1, 1), (-28, -26), sets.PINK)
        rows = HEART
        W = len(rows[0])
        for j, row in enumerate(rows):
            for i, c in enumerate(row):
                if c == "#":
                    x, z = 2 * (i - W // 2), 2 * (len(rows) // 2 - j)
                    h.box((x, x + 1), (1, 1), (z, z + 1), "#FF4F8B")
        self.hm = h.obj("HandMirror", .030, m)
        g = self.minis[0][1].copy()
        s.collection.objects.link(g)
        self.hmg = g
        self.back_field = []
        for o in self.sets["field"][:2]:                         # ground and flowers behind the camera, for the reflection
            c = o.copy()
            s.collection.objects.link(c)
            self.back_field.append(c)
        sets.at(self.back_field[0], (0, -14, -.17))
        sets.at(self.back_field[1], (0, -6.6, -.12), pi)
        for o in (self.easel, self.hm, g):
            o.visible_shadow = False
        self.props = [self.dora, self.easel, self.hm, self.hmg, *self.back_field]

    def hand_mirror(self, c, yaw=0., pitch=0., roll=0., s=1.):
        M = Matrix.Translation(c) @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Rotation(pitch, 4, "X") @ Matrix.Rotation(roll, 4, "Y")
        self.hm.hide_render = self.hmg.hide_render = False
        self.hm.matrix_world = M @ Matrix.Scale(s, 4)
        self.hmg.matrix_world = M @ Matrix.Scale(s * .030 / .034, 4)
        return M @ V(0, 0, -.76 * s)

    def wear_dora(self):
        """The thread she gave him stays on his wrist from then on."""
        self.dora.hide_render = False
        self.dora.matrix_world = self.worn()

    def worn(self):
        return self.boy.parts["foreL"].matrix_world @ Matrix.Translation((-U, -U, -8.9 * U)) @ Matrix.Scale(.86, 4)

    def _light(self):
        s = self.s
        w = bpy.data.worlds.new("World")
        s.world = w
        w.use_nodes = True
        nt = w.node_tree
        bg = nt.nodes["Background"]
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        self.ramp = nt.nodes.new("ShaderNodeValToRGB")
        nt.links.new(geo.outputs["Incoming"], sep.inputs[0])
        neg = nt.nodes.new("ShaderNodeMath")
        neg.operation = "MULTIPLY_ADD"
        neg.inputs[1].default_value, neg.inputs[2].default_value = -1.6, .12
        nt.links.new(sep.outputs["Z"], neg.inputs[0])
        nt.links.new(neg.outputs[0], self.ramp.inputs[0])
        nt.links.new(self.ramp.outputs[0], bg.inputs[0])
        self.bg = bg
        self.sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
        self.sun.data.angle = .12
        self.key = bpy.data.objects.new("Key", bpy.data.lights.new("Key", "SUN"))
        self.key.data.angle = .5
        for o in (self.sun, self.key):
            s.collection.objects.link(o)
            o.visible_camera = o.visible_glossy = False

    def light(self, lo, hi, amb, sun_dir, sun, sun_col, key_pos, key_to, key):
        r = self.ramp.color_ramp.elements
        r[0].color, r[1].color = (*sets_lin(lo), 1), (*sets_lin(hi), 1)
        self.bg.inputs[1].default_value = amb
        self.sun.rotation_euler = Vector(sun_dir).to_track_quat("-Z", "Y").to_euler()
        self.sun.data.energy, self.sun.data.color = sun, sun_col
        self.key.location = key_pos
        self.key.rotation_euler = (Vector(key_to) - Vector(key_pos)).to_track_quat("-Z", "Y").to_euler()
        self.key.data.energy, self.key.data.color = key / 50, (1, .9, .8)

    # ------------------------------------------------------------ per frame
    def frame(self, f):
        beat = f / FPS * BPM / 60
        a, z, fn, place = next(x for x in self.shots if x[0] <= beat < x[1])
        for name, objs in self.sets.items():
            for o in objs:
                o.hide_render = name != place
        for o in [*self.mirror.objs, *self.hearts, self.pillar, *self.clouds, *(x for p in self.minis for x in p),
                  *(x for p in self.flowers for x in p), *(l.o for l in self.lyrics), self.vyx.o, *self.props]:
            o.hide_render = True
        self.t = f / FPS
        if place == "room":
            for o in self.mirror.objs:
                o.hide_render = False
            self.mirror.set(0)
            self.light("#FFD9B0", "#FFE9D0", .62, (.35, .75, -1), 1.9, (1, .88, .72), (0, 0, 3.0), (0, -2.4, 1.5), 130)
        elif place == "lane":
            self.light("#FFE3B8", "#4FB4EE", .75, (.5, .8, -1), 3.0, (1, .9, .74), (0, -6, 5), (0, 0, 1), 40)
            self.sky([(-5, 26, 9), (4, 28, 11), (0, 30, 13.5)])
        else:
            self.light("#FFD08A", "#5FB8E8", .8, (.55, .7, -.9), 3.1, (1, .84, .62), (0, -6, 4), (0, 0, 1), 60)
            self.sky([(-6, 26, 8), (5, 28, 10), (-1, 30, 12.5)])
        self.key.data.use_shadow = fn not in (self.held, self.field_mirror)       # fill for her face in the mirror
        pos, look, fov = fn(beat - a, z - a)
        if a >= 4 and not self.boy.parts["foreL"].hide_render:
            self.wear_dora()
        fov *= 1 - .035 * math.exp(-(beat % 1) * 7) * (beat > .5)               # punch on every beat
        shake = .008
        pos = Vector(pos) + V(sin(self.t * 3.1), 0, cos(self.t * 2.7)) * shake
        c = self.cam
        q = (Vector(look) - pos).to_track_quat("-Z", "Y")
        c.matrix_world = Matrix.Translation(pos) @ q.to_matrix().to_4x4() @ Matrix.Rotation(.012 * sin(self.t * 2.2), 4, "Z")
        c.data.angle_y = math.radians(fov)
        c.data.clip_start = .05
        for (p0, p1, _), ly in zip(PHRASES, self.lyrics):
            if p0 <= beat < p1:
                out = cl((beat - (p1 - .16)) / .16)
                d = 1.6
                k = .86 * min(1, .50 / (ly.height / ly.width * .86))
                ly.update(beat - p0, out, c, d, -.02, 1.56 - k * ly.height / ly.width, k, .10 * sin((beat - p0) * .9 - 1.6))

    def sky(self, spots):
        for c, p in zip(self.clouds, spots):
            c.hide_render = False
            sets.at(c, V(*p) + V(sin(self.t * .1) * .5 + self.t * .06, 0, 0), 0, 1.4)

    def burst(self, origin, b, n=16, seed=0, speed=1.6, up=1.1, spread=1.0, y=.6, size=1.0, life=2.4, avoid=None):
        rng = np.random.default_rng(seed)
        for i, o in enumerate(self.hearts[:n]):
            a, r, d, sz = rng.uniform(-1, 1), rng.uniform(.5, 1), rng.uniform(0, .35), rng.uniform(.6, 1.25)
            x = b - d
            if not 0 < x < life:
                continue
            e = 1 - math.exp(-x * 2.2)
            p = Vector(origin) + V(a * spread * r * speed * e, y * e + .02 * i, (up * r * e + .18 * x))
            if avoid and avoid(p):
                continue
            o.hide_render = False
            k = size * sz * snap(x, 0, .25) * (1 - sm(x, life * .7, life))
            o.matrix_world = Matrix.Translation(p) @ Matrix.Rotation(.5 * sin(x * 4 + i), 4, "Z") @ Matrix.Rotation(.25 * sin(x * 3 + i), 4, "Y") @ Matrix.Scale(max(k, .001), 4)

    # ---------------------------------------------------------------- shots
    def hook(self, b, n):
        t, wow = self.t, sm(b, 1.0, 1.2)
        self.girl.pose(pos=(.80, -1.35, .06), yaw=pi + .36 + .05 * sin(t * 3), bob=bounce(b, .02), t=t, hr=.08 * sin(t * 2.4),
                       blush=mix(.55, 1, sm(b, .2, 1.2)), lid=blink(b, [.55]) , gx=.45 * wow - .1, brow=wow, mouth="o" if wow > .5 else "smile",
                       handL=("h", (.36, -.52, .13 + .03 * sin(t * 6))), hp=.03)
        x = mix(2.6, .52, snap(b, .75, 1.15))
        self.boy.pose(pos=(x, -2.95, .06), yaw=pi + .30, t=t, bob=bounce(b, .03), mouth="grin", brow=.6, gx=-.5, hr=.10 * sm(b, .9, 1.3),
                      handR=("b", (-.62, -.35, 1.45 + .08 * sin(t * 14))), visible=b > .7)
        k = sm(b, 0, n)
        return (mix(-2.05, -1.9, k), mix(-5.25, -4.85, k), 2.1), (-.02, 0, 1.70), 45

    def couple(self, b, gx=.74):
        return dict(pos=(-gx, 0, 0), yaw=.55), dict(pos=(gx, 0, 0), yaw=-.55)

    def thread(self, b, n):
        """She hands him her black thread and it lands on his wrist."""
        t = self.t
        B, G = self.couple(b, .72)
        give, wear = sm(b, .05, .5), snap(b, 1.0, 1.4)
        wrist = V(-.26, -.60, .92 + bounce(b, .02))
        hold = V(.42, -.5, .95).lerp(V(.10, -.66, .92), give).lerp(V(.36, -.55, .95), sm(b, 1.35, 1.7))
        self.boy.pose(**B, t=t, bob=bounce(b), handL=("w", wrist), mouth="smile" if b < 1.2 else "grin", gx=.6, gy=-.7 * (1 - sm(b, 1.5, 1.7)), hy=.2, hp=.08, blush=.35, brow=.7 * wear, lid=blink(b, [.6]))
        self.girl.pose(**G, t=t, bob=bounce(b + .1), handR=("w", hold), mouth="smile" if b < 1.6 else "shy", gx=-.6, gy=mix(-.6, .1, sm(b, 1.5, 1.7)), hy=-.2, hp=.06, blush=mix(.35, .8, wear), wind=.3, lid=blink(b, [.9, 1.9]))
        self.dora.hide_render = False
        offer = Matrix.Translation(hold + V(-.04, -.12, .20 + .02 * sin(t * 7))) @ Matrix.Rotation(.25 * sin(t * 5), 4, "Z") @ Matrix.Rotation(pi / 2, 4, "X") @ Matrix.Rotation(pi, 4, "Z") @ Matrix.Scale(1.5, 4)
        self.dora.matrix_world = offer.lerp(self.worn(), sm(b, 1.0, 1.3))
        if b > 1.3:
            self.burst((-.1, -.3, 1.15), b - 1.3, 10, 31, 1.4, .7, 1.1, .7, size=.8)
        k = sm(b, 0, n)
        return (mix(1.1, .1, k), mix(-5.6, -4.7, k), mix(1.45, 1.6, k)), (.07, 0, 1.68), 51

    def hand_a(self, b, n):
        t, grab = self.t, sm(b, .55, .95)
        B, G = self.couple(b)
        hold = V(0, -.34, .98 + bounce(b, .03))
        hb = V(-.38, -.5, 1.0).lerp(hold + V(-.05, 0, 0), grab)
        hg = V(.42, -.4, .74).lerp(hold + V(.05, .02, -.02), sm(b, .75, .95))
        self.boy.pose(**B, t=t, bob=bounce(b), handL=("w", hb), mouth="smile", gx=.6, hy=.25, lean=.05, blush=.35, lid=blink(b, [1.4]))
        self.girl.pose(**G, t=t, bob=bounce(b + .1), handR=("w", hg), mouth="o" if grab > .5 and b < 1.5 else "smile", brow=grab, gx=-.6 + .3 * grab,
                       gy=-.6 * grab, hy=-.2, hp=.08 * grab, blush=mix(.25, 1, sm(b, .9, 1.5)), wind=.25, squash=.07 * sm(b, .9, 1) * (1 - sm(b, 1, 1.3)))
        if b > .9:
            self.burst((0, -.1, 1.1), b - .9, 14, 1, 1.5, .8, 1.25, .9)
        k = sm(b, 0, n)
        return (mix(-1.5, .2, k), mix(-7.2, -5.9, k), mix(1.5, 1.7, k)), (0, 0, 1.55), 50

    def hand_b(self, b, n):
        t = self.t
        hold = V(0, -.40, 1.06 + .05 * sin(b * pi * 2))
        B, G = self.couple(b, .70)
        self.boy.pose(**B, t=t, bob=bounce(b), handL=("w", hold - V(.05, 0, 0)), mouth="grin", gx=.7, hy=.3, hr=.06, brow=.5, blush=.4, lid=blink(b, [1.7]))
        shy = sm(b, .5, 1)
        self.girl.pose(**G, t=t, bob=bounce(b + .1), handR=("w", hold + V(.05, .02, -.02)), handL=("h", (.34, -.54, .12)) if b > .9 else None,
                       mouth="shy", gx=mix(-.7, .6, shy), gy=-.8 * shy, lid=.15 * shy + blink(b, [.4]), hy=mix(-.3, .25, shy), hp=.12 * shy, blush=1, wind=.25)
        self.burst((0, .0, 1.1), b + .4, 22, 2, 1.7, .9, 1.2, .9, life=3)
        k = sm(b, 0, n)
        return (mix(.9, -.7, k), mix(-5.2, -4.9, k), mix(.8, 1.15, k)), (.07, 0, 1.74), 55

    def run(self, b, n):
        t = self.t
        y = mix(6.2, .2, b / n)
        w = t * 17
        back = sm(b, .7, .95) * (1 - sm(b, 1.45, 1.65))
        self.girl.pose(pos=(.12 * sin(t * 4), y, 0), yaw=.08 * sin(t * 5), t=t, bob=.10 * abs(sin(w)), lean=.16, side=.05 * sin(w), walk=w, stride=.42,
                       hair=.55 + .12 * sin(w), wind=1.0, hy=-.75 * back, gx=-.8 * back, mouth="o" if back > .4 else "shy", brow=1, blush=1,
                       handL=("b", (.55, -.30 + .2 * sin(w), 1.05)), handR=("b", (-.55, -.30 - .2 * sin(w), 1.05)))
        self.boy.pose(pos=(-1.0, 7.9, 0), t=t, bob=bounce(b * 2, .08), mouth="grin", handR=("b", (-.55, -.2, 1.95 + .12 * sin(t * 15))), brow=.6)
        self.burst((.5, y + .8, 1.2), (b * 1.3) % 1.4, 9, int(b * 1.3 / 1.4), 1.2, .7, 1, 1.4, life=1.4)
        return (mix(.7, -.5, sm(b, 0, n)), y - mix(4.9, 3.9, b / n), 1.35), (.05, y, 1.50), 50

    def peek(self, b, n):
        t = self.t
        b, n = b * 2.1 / n, 2.1
        self.pillar.hide_render = False
        sets.at(self.pillar, (-.75, .2, 0))
        out = snap(b, .0, .35) * (1 - .55 * sm(b, 1.05, 1.2) * (1 - sm(b, 1.3, 1.5)))
        x = mix(-.75, .12, out)
        self.girl.pose(pos=(x, 1.05, 0), t=t, yaw=-.12, side=.18 * out, hr=.12 * out, bob=bounce(b, .03), handR=("w", (-.18 if out > .3 else -.4, .55, 1.30)),
                       handL=("h", (.33, -.54, .12)) if b > 1.3 else None, gx=mix(-.9, .5, sm(b, 1.3, 1.5)), gy=-.4 * sm(b, 1.3, 1.5), brow=1 - sm(b, 1.2, 1.5),
                       browa=.12, mouth="flat" if b < 1.2 else "shy", blush=1, lid=blink(b, [.75, .95]) + .25 * sm(b, 1.3, 1.6), wind=.2,
                       squash=.03 * sin(t * 40) * (b < 1.2))
        self.boy.pose(visible=False)
        self.burst((.5, 1.6, 1.4), b - 1.2, 12, 4, 1.4, .7, 1, .6)
        k = sm(b, 0, n)
        return (mix(1.2, .5, k), mix(-4.4, -3.5, k), 1.6), (.16, .8, 1.66), 48

    def check(self, b, n):
        t = self.t
        turn = .28 * sin(b * pi)
        fix = .06 * sin(t * 13)
        self.girl.pose(pos=(-.80, -1.3, .06), yaw=pi - .34 + turn * .7, t=t, bob=bounce(b, .035), hr=-.10 * sin(b * pi), hp=.02, hy=-turn * .8,
                       handL=("b", (.30, -.34, 1.10 + fix)), handR=("b", (-.12, -.40, .98 - fix)) if b < 1 else ("h", (-.36, -.52, .16 + fix * .5)),
                       mouth="smile" if b < .9 else "grin", blush=.9, brow=.3, lid=blink(b, [.45, .6, 1.6]), wind=.2)
        self.boy.pose(visible=False)
        k = sm(b, 0, n)
        return (mix(2.1, 1.9, k), mix(-5.2, -4.85, k), mix(2.3, 2.15, k)), (.02, 0, 2.05), 47

    def many(self, b, n):
        t = self.t
        for o in self.mirror.objs:
            o.hide_render = True
        cover = sm(b, .75, 1.0)
        peekout = sm(b, 1.45, 1.6)
        self.girl.pose(pos=(.92, -1.9, .06), yaw=pi + .2, t=t, bob=bounce(b, .03), hr=.10 * sin(b * 2.4), hp=.12 * cover, blush=1,
                       handL=("h", (mix(.36, .22, 0), -.56, mix(.05, .16, cover))), handR=("h", (-.36, -.56, mix(.05, .16, cover))),
                       lid=max(blink(b, [.4]), cover * (1 - peekout) * 1.0), mouth="shy", gx=.2)
        self.boy.pose(visible=False)
        k = sm(b, 0, n)
        cam = V(mix(-1.5, -1.25, k), mix(-6.1, -5.5, k), 2.35)
        face = self.girl.head @ V(0, -.45, .40)
        for i, (o, g) in enumerate(self.minis):
            if i == 4:                                   # no mirror behind her skirt
                continue
            a = i * pi / 3 + pi / 6
            c = V(-.30, -.22, 1.52) + (V(0, 0, 0) if i == 6 else V(1.0 * cos(a), 0, 1.0 * sin(a)))
            d = 0 if i == 6 else .12 + .11 * i
            s = max(.001, snap(b, d, d + .22)) * (1 + .05 * math.exp(-(b % 1) * 6)) * .92
            nrm = ((cam - c).normalized() + (face - c).normalized()).normalized()
            M = Matrix.Translation(c) @ (-nrm).to_track_quat("Y", "Z").to_matrix().to_4x4() @ Matrix.Scale(s, 4)
            for x in (o, g):
                x.hide_render = False
                x.matrix_world = M
        return cam, (-.22, 0, 1.95), 46

    def suns(self, bow, y=2.4, only=9, gap=.82):
        for i, (st, hd) in enumerate(self.flowers[:only]):
            x = (i - 4) * gap
            sw = .05 * sin(self.t * 2.4 + i)
            h = 1 + .12 * ((i * 3) % 4) / 3
            base = V(x, y + .35 * (i % 2), 0)
            st.hide_render = hd.hide_render = False
            M = Matrix.Translation(base) @ Matrix.Rotation(sw, 4, "Y") @ Matrix.Scale(h, 4)
            st.matrix_world = M
            k = bow(i)
            hd.matrix_world = M @ Matrix.Translation((0, -.08, 1.66)) @ Matrix.Rotation(1.25 * k, 4, "X") @ Matrix.Translation((0, -.06, .1))

    def field_mirror(self, b, n):
        """A big mirror among the sunflowers: she admires herself and the flowers lean in to look."""
        t = self.t
        lean = snap(b, .7, 1.1)
        for o in [*self.mirror.objs, self.easel, *self.back_field]:
            o.hide_render = False
        self.light("#FFD08A", "#5FB8E8", .85, (.55, .7, -.9), 2.2, (1, .84, .62), (-3.2, 1.6, 3.2), (.84, -1.4, 1.6), 130)
        self.mirror.set(0)
        sets.at(self.easel, (0, -.02, 0))
        spots = [(-2.35, 1.0), (-1.55, .9), (1.5, 1.0), (2.3, .9), (-.7, 1.9), (.75, 1.9), (-1.7, -6.0), (-.75, -6.4), (-2.7, -6.3)]
        for i, ((st, hd), (x, y)) in enumerate(zip(self.flowers, spots)):
            st.hide_render = hd.hide_render = False
            tw = lean * (0 if i > 5 else (.32 if x < 0 else -.32)) + .05 * sin(t * 2.4 + i)
            M = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(pi if i > 5 else 0, 4, "Z") @ Matrix.Rotation(tw, 4, "Y") @ Matrix.Scale(1.35 + .1 * (i % 3), 4)
            st.matrix_world = M
            hd.matrix_world = M @ Matrix.Translation((0, -.08, 1.66)) @ Matrix.Rotation(.35 * lean, 4, "X") @ Matrix.Translation((0, -.06, .1))
        sway = .20 * sin(b * pi)
        shy = sm(b, 1.45, 1.75)
        self.girl.pose(pos=(.84, -1.4, 0), yaw=pi + .36 + sway * .6, t=t, bob=bounce(b, .05), hr=.09 * sin(b * pi), hy=-sway * .5, hp=.08 * shy, wind=.5,
                       handL=("h", (.36, -.52, .12)) if b > 1.45 else ("b", (.62, -.25, 1.25 + .08 * sin(t * 9))), handR=("b", (-.60, -.25, 1.1)) if b < 1.45 else ("h", (-.36, -.54, .12)),
                       mouth="grin" if b < 1.45 else "shy", blush=mix(.6, 1, shy), brow=.4, lid=blink(b, [.5]) + .3 * shy)
        self.boy.pose(visible=False)
        self.burst((-.5, -.5, 2.55), b - .75, 12, 21, 1.8, .9, 1.1, -.1)
        k = sm(b, 0, n)
        return (mix(-2.2, -1.95, k), mix(-5.5, -4.95, k), 2.05), (-.02, 0, 2.0), 47

    def bow(self, b, n):
        t = self.t
        d = snap(b, .3, .8)
        self.suns(lambda i: snap(b, .35 + .07 * abs(i - 4), .85 + .07 * abs(i - 4)), 1.3, gap=1.12)
        self.girl.pose(pos=(0, 0, 0), t=t, bob=-.03 * d, hp=.30 * d, hr=.09 * d, gx=.35 * d, gy=-1 * d, lid=mix(0, .62, d) + blink(b, [1.55]), brow=-.2 * d, browa=.1 * d, mouth="shy",
                       blush=1, handL=("b", (.10, -.42, 1.02)), handR=("b", (-.10, -.42, .98)), twist=.05 * sin(t * 4), wind=.25)
        self.boy.pose(visible=False)
        k = sm(b, 0, n)
        return (mix(.75, -.35, k), mix(-5.2, -4.2, k), mix(1.9, 1.35, k)), (0, 0, 1.70), 49

    def dusk(self, key=(0, -6, 4), to=(0, 0, 1), power=70):
        self.light("#FFB27A", "#7C6BD0", .72, (.6, .7, -.75), 2.7, (1, .74, .52), key, to, power)

    def held(self, b, n):
        """Over her shoulder: he holds up a mirror so she has to see herself blush."""
        t = self.t
        self.dusk((-3.2, 1.6, 2.8), (.86, -2, 1.6), 120)
        up = snap(b, .15, .55)
        c = V(-.26, -.92, mix(.40, .98, up) + bounce(b, .02))
        cam = V(mix(-.75, -.60, sm(b, 0, n)), mix(-5.5, -5.0, sm(b, 0, n)), 1.95)
        cover = sm(b, 1.0, 1.25)
        self.girl.pose(pos=(.86, -2.0, 0), yaw=pi + .30, t=t, bob=bounce(b, .03), hr=.08 * sin(b * 2.6), hp=.08 * cover, blush=1, wind=.3, brow=1 - cover,
                       handL=("h", (.36, -.54, mix(-.15, .13, cover))), handR=("h", (-.36, -.54, mix(-.15, .13, cover))),
                       mouth="o" if b < 1.0 else "shy", lid=blink(b, [.8]) + .25 * cover)
        face = self.girl.head @ V(0, -.45, .42)
        nrm = ((cam - c).normalized() + (face - c).normalized()).normalized()
        q = (-nrm).to_track_quat("Y", "Z").to_euler()
        grip = self.hand_mirror(c, q.z, q.x, 0, 1.12)
        self.boy.pose(pos=(-.30, .05, 0), yaw=.10, t=t, bob=bounce(b, .03), handR=("w", grip + V(-.02, .04, .10)), handL=("w", grip + V(.10, .04, .02)), gx=.35, hr=.10 * sin(b * 2),
                      mouth="smile" if b < 1 else "grin", brow=.7, blush=.4, lid=blink(b, [.6, 1.7]))
        self.burst((-.3, .5, 1.6), b - 1.05, 16, 22, 1.9, .9, 1.2, .5)
        return cam, (.02, 0, 1.86), 47

    def hide(self, b, n):
        """She hides behind the mirror, then peeks over it."""
        t = self.t
        self.dusk()
        down = snap(b, .75, 1.15)
        again = sm(b, 1.55, 1.8)
        self.girl.pose(pos=(.62, 0, 0), yaw=-.18, t=t, bob=bounce(b, .03), hp=.10 * (1 - down) + .06, hr=.10 * down, gx=mix(0, -.7, down), gy=.2 * down, lid=blink(b, [.4, 1.5]) + .2 * again,
                       mouth="shy" if b < 1.0 else "smile", blush=1, brow=mix(.2, .9, down), wind=.35)
        c = self.girl.head @ V(-.02, -.80, mix(.20, -.46, down))
        grip = self.hand_mirror(c, pi - .18, 0, .10 * sin(b * 5), 1.0)
        self.girl.pose(pos=(.62, 0, 0), yaw=-.18, t=t, bob=bounce(b, .03), hp=.10 * (1 - down) + .06, hr=.10 * down, gx=mix(0, -.7, down), gy=.2 * down, lid=blink(b, [.4, 1.5]) + .2 * again,
                       mouth="shy" if b < 1.0 else "smile", blush=1, brow=mix(.2, .9, down), wind=.35,
                       handL=("w", grip + V(.10, .06, .12)), handR=("w", grip + V(-.10, .06, .04)))
        self.boy.pose(pos=(-.82, .15, 0), yaw=.62, t=t, bob=bounce(b, .03), side=.12 * sm(b, .1, .5) * (1 - down * .6), lean=.08, gx=.7, hy=.15, hr=.10 * (1 - down), mouth="smile" if b < .9 else "grin",
                      brow=.7, blush=.4, lid=blink(b, [1.3]), handR=("b", (-.3, -.42, 1.05)) if b > .9 else None)
        self.burst((0, .5, 1.5), b - .85, 20, 23, 2.0, 1.0, 1.1, .5)
        k = sm(b, 0, n)
        return (mix(.9, -.2, k), mix(-6.0, -5.2, k), 1.55), (0, 0, 1.72), 49

    def flower(self, b, n):
        """Seen from the mirror's side: he puts the flower in her hair."""
        t = self.t
        for o in self.mirror.objs:
            o.hide_render = True
        put, back = sm(b, .55, 1.15), sm(b, 1.45, 1.9)
        self.girl.pose(pos=(-.66, -4.5, .06), yaw=pi + .22, t=t, bob=bounce(b, .02) * (b > 1.4), hr=mix(0, -.12, sm(b, 1.5, 1.9)), hy=.05, hp=.10 * put * (1 - back) + .04, gx=mix(-.6, .1, back),
                       gy=mix(.2, -.6, put) + .5 * back, lid=mix(.1, 1, sm(b, 1.15, 1.35)) * (1 - sm(b, 1.75, 1.95)) + blink(b, [2.5]), mouth="shy" if b < 1.9 else "grin", blush=mix(.5, 1, put), flower=1,
                       handL=("b", (.10, -.42, 1.0)), handR=("b", (-.10, -.42, .97)))
        F = self.girl.parts["flower"]
        seat = F.matrix_world.copy()
        s = seat.to_translation()
        start = V(.10, -3.95, 1.05)
        hand = start.lerp(s + V(.24, .10, -.12), put) + V(0, .22 * sin(put * pi), .1 * sin(put * pi))
        if b < 1.2:
            F.matrix_world = Matrix.Translation(hand + V(-.12, .10, .14)).lerp(seat, sm(b, 1.0, 1.2))
        hand = hand.lerp(V(.18, -4.2, .95), back)
        self.boy.pose(pos=(.70, -4.5, .06), yaw=pi - .30, t=t, bob=bounce(b, .02), handL=("w", hand), gx=.7, gy=.3 * put, hy=.18, mouth="smile" if b < 1.6 else "grin", blush=.4, brow=.3, lid=blink(b, [1.9]))
        self.burst((-.1, -5.3, 1.6), b - 1.25, 22, 8, 1.9, 1.3, 1.1, -.6)
        k = sm(b, 0, n)
        self.light("#FFD9B0", "#FFE9D0", .7, (.3, -.75, -1), 1.9, (1, .88, .72), (0, -.6, 3.9), (0, -4.5, 1.4), 70)
        return (mix(.5, -.35, k), mix(-.35, -.7, k), mix(1.75, 1.95, k)), (mix(0, -.16, k), -4.5, 1.72), mix(62, 58, k)

    def reveal(self, b, n):
        t = self.t
        self.mirror.set(snap(b, .35, .8), .3 * math.exp(-max(0, b - .35) * 4) * (b > .35))
        self.girl.pose(pos=(.80, -1.3, .06), yaw=pi + .36, t=t, bob=bounce(b, .02), hr=.10, blush=1, mouth="grin", flower=1, brow=.5, lid=blink(b, [.3]))
        self.boy.pose(pos=(.52, -2.95, .06), yaw=pi + .32, t=t, bob=bounce(b, .02), mouth="grin", gx=-.4, blush=.4, hr=-.06)
        k = sm(b, 0, n)
        return (mix(-2.0, -1.9, k), mix(-5.1, -4.85, k), 2.1), (-.02, 0, 1.78), 46

    def heart(self, b, n):
        t = self.t
        g = snap(b, 0, .45)
        c = V(0, -.12, mix(1.85, 2.5, g))
        self.mirror.set(1, .5 * math.exp(-(b % 1) * 5), c)
        S = Matrix.Translation(c) @ Matrix.Scale(mix(1.0, 1.24, g), 4) @ Matrix.Translation(-c)
        for o in self.mirror.objs:
            o.matrix_world = S @ o.matrix_world
        close = sm(b, .2, .7)
        x = mix(.82, .69, close)
        self.boy.pose(pos=(-x, -1.6, .06), yaw=.42, t=t, bob=bounce(b), hy=.12, hr=.10 * close, gx=.6, mouth="grin", blush=.5, brow=.4, lid=blink(b, [.9]),
                      handL=("w", (-.05, -2.05, 1.0)))
        self.girl.pose(pos=(x, -1.6, .06), yaw=-.36, t=t, bob=bounce(b), hy=-.05, hr=-.10 * close, hp=.05, gx=-.5, mouth="grin" if b < .7 else "smile", blush=1, flower=1,
                       lid=1 if b > 1.25 else blink(b, [.4]), handR=("w", (.05, -2.03, .98)))
        self.burst((0, -.5, 2.0), b - .1, 30, 9, 2.3, 1.7, 1, .05, 1.2, 3)
        self.light("#FFD9B0", "#FFE9D0", .7, (.35, .75, -1), 2.1, (1, .88, .72), (0, -6, 3.6), (0, -1.5, 1.5), 70)
        k = sm(b, 0, n)
        return (mix(-.25, .25, k), mix(-6.2, -6.6, k), mix(1.6, 1.8, k)), (0, 0, 2.08), 52

    def card(self, b, n):
        back = sm(b, 1.55, 1.95)
        c = V(0, -.12, mix(2.12, 1.78, back))
        k = mix(1.12, 1.0, back)
        self.mirror.set(1 - back, .5 * math.exp(-(b % 1) * 5), c)
        S = Matrix.Translation(c) @ Matrix.Scale(k, 4) @ Matrix.Translation(-c)
        for o in self.mirror.objs:
            o.matrix_world = S @ o.matrix_world
        self.girl.pose(visible=False)
        self.boy.pose(visible=False)
        self.burst((0, -.4, 1.3), b - .1, 16, 11, 2.3, 1.9, 1, .05, 1.1, 1.9, avoid=lambda p: abs(p.x) < 1.25 and p.z < 3.0)
        self.light("#FFD9B0", "#FFE9D0", .7, (.35, .75, -1), 2.1, (1, .88, .72), (0, -6, 3.6), (0, 0, 2), 70)
        p = V(mix(0, -.9, back), mix(-6.6, -6.0, sm(b, 0, 1.5)), 2.1)
        self.end = b
        self.pending_vyx = (b, sm(b, 1.55, 1.8))
        return p, (0, 0, mix(2.2, 1.85, back)), 45


def sets_lin(h):
    from vox import lin
    return lin(h)


def configure(s, scale, samples):
    r = s.render
    r.engine = "CYCLES"
    r.resolution_x, r.resolution_y, r.resolution_percentage = 1080, 1920, scale
    r.fps = FPS
    r.use_persistent_data = True
    r.image_settings.file_format = "PNG"
    r.image_settings.compression = 20
    c = s.cycles
    c.samples, c.use_denoising, c.adaptive_threshold = samples, True, .05
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces = 3, 1, 2
    c.transmission_bounces = c.transparent_max_bounces = c.volume_bounces = 0
    c.caustics_reflective = c.caustics_refractive = False
    c.sample_clamp_indirect = 3
    s.view_settings.view_transform = "Khronos PBR Neutral"
    s.view_settings.exposure = .3


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--frames", default=f"0-{FRAMES - 1}")
    ap.add_argument("--beats", help="comma separated beats instead of frames")
    ap.add_argument("--scale", type=int, default=100)
    ap.add_argument("--samples", type=int, default=12)
    ap.add_argument("--skip-existing", action="store_true")
    a = ap.parse_args()
    if a.beats:
        frames = [min(FRAMES - 1, round(float(x) * 60 / BPM * FPS)) for x in a.beats.split(",")]
    elif "-" in a.frames:
        lo, hi = map(int, a.frames.split("-"))
        frames = range(lo, hi + 1)
    else:
        frames = [int(x) for x in a.frames.split(",")]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    film = Film()
    configure(film.s, a.scale, a.samples)
    for f in frames:
        path = out / f"{f:04d}.png"
        if a.skip_existing and path.exists():
            continue
        film.pending_vyx = None
        film.frame(f)
        if film.pending_vyx:
            b, o = film.pending_vyx
            bpy.context.view_layer.update()
            film.vyx.update(b + .12, o, film.cam, 3.0, 0, .02, .56, .12 * sin(b * 1.6))
        part = out / f"partial{frames[0]}.png"
        film.s.render.filepath = str(part)
        bpy.ops.render.render(write_still=True)
        part.replace(path)


if __name__ == "__main__":
    main()
