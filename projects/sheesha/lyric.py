"""3D voxel lyrics: each word is made of blocks that fly together on its beat."""
import bpy
import numpy as np
from mathutils import Matrix, Vector
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path

from vox import lin

FONT = str(Path(__file__).resolve().parent / "fonts/LilitaOne-Regular.ttf")
HINDI = str(Path(__file__).resolve().parent / "fonts/Baloo2-VF.ttf")
CUBE = np.array([[x, y, z] for x in (-.5, .5) for y in (-.5, .5) for z in (-.5, .5)])
FACES = np.array([[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]])


def raster(word, px):
    if word.isascii():
        f = ImageFont.truetype(FONT, px * 4)
    else:                                                  # Devanagari needs real shaping (raqm) for matras and conjuncts
        f = ImageFont.truetype(HINDI, px * 4, layout_engine=ImageFont.Layout.RAQM)
        f.set_variation_by_axes([800])
    x0, _, x1, _ = f.getbbox(word)
    im = Image.new("L", (x1 - x0 + 8, px * 7), 0)
    ImageDraw.Draw(im).text((4 - x0, 0), word, 255, f)
    im = im.resize((im.width // 4, im.height // 4), Image.BOX)
    return np.array(im) > 135


def ease_back(t):
    t = np.clip(t, 0, 1) - 1
    return 1 + 2.4 * t ** 3 + 1.4 * t ** 2


class Lyric:
    """lines: [[(word, start_beat, highlight)]]. Local space: X right, Y up, Z towards the camera, width 1."""

    def __init__(self, name, lines, mat, px=20, seed=0, lead=1.0):
        P, C, S, W, lay = [], [], [], [], []
        y = 0
        rng = np.random.default_rng(seed)
        widths = []
        for line in lines:
            imgs = [raster(w, px) for w, _, _ in line]
            gaps = [round(px * (.05 if w.endswith('-') else .28)) for w, _, _ in line]
            total = sum(i.shape[1] for i in imgs) + sum(gaps[:-1])
            widths.append(total)
            x = -total / 2
            for (word, start, hi), im, gap in zip(line, imgs, gaps):
                j, i = np.nonzero(im)
                pad = np.pad(im, 2)
                rim = np.zeros_like(pad)
                for dx in range(-2, 3):
                    for dy in range(-2, 3):
                        if abs(dx) + abs(dy) < 4:
                            rim |= np.roll(pad, (dy, dx), (0, 1))
                rj, ri = np.nonzero(rim)
                top, bot = (lin("#FFD93B"), lin("#FF9A12")) if hi else (lin("#FFFFFF"), lin("#FFE3B0"))
                for ii, jj, z, kind in ((i, j, 1.0, 0), (ri - 2, rj - 2, 0.0, 1)):
                    n = len(ii)
                    P.append(np.c_[ii + x, y - jj, np.full(n, z)])
                    k = np.clip((jj - px * .25) / (px * .8), 0, 1)[:, None]
                    c = top * (1 - k) + bot * k if kind == 0 else np.tile(lin("#5A0F33"), (n, 1))
                    C.append(c * (1 + .1 * (rng.random((n, 1)) - .5)))
                    S.append(start + .16 * (ii / max(1, im.shape[1])) + .05 * rng.random(n))
                    lay.append(np.full(n, kind))
                x += im.shape[1] + gap
            y -= round(px * lead)
        self.P, self.S, self.k = np.concatenate(P), np.concatenate(S), np.concatenate(lay)
        self.P[:, 1] -= (self.P[:, 1].max() + self.P[:, 1].min()) / 2
        self.width = max(widths) + 4
        self.height = np.ptp(self.P[:, 1]) + 1
        n = len(self.P)
        d = rng.normal(size=(n, 3))
        self.scatter = d / np.linalg.norm(d, axis=1)[:, None] * rng.uniform(10, 45, (n, 1)) + [0, 14, 18]
        me = bpy.data.meshes.new(name)
        me.vertices.add(n * 8)
        me.loops.add(n * 24)
        me.loops.foreach_set("vertex_index", (FACES.ravel()[None] + 8 * np.arange(n)[:, None]).ravel().astype(np.int32))
        me.polygons.add(n * 6)
        me.polygons.foreach_set("loop_start", np.arange(n * 6, dtype=np.int32) * 4)
        me.update(calc_edges=True)
        uv = me.uv_layers.new(name="UV")
        uv.data.foreach_set("uv", np.tile(np.array([0, 0, 1, 0, 1, 1, 0, 1], np.float32), n * 6))
        a = me.attributes.new("Col", "FLOAT_COLOR", "FACE")
        a.data.foreach_set("color", np.repeat(np.c_[np.concatenate(C), np.ones(n)], 6, 0).astype(np.float32).ravel())
        e = me.attributes.new("Emit", "FLOAT", "FACE")
        e.data.foreach_set("value", np.repeat(np.where(self.k == 0, .5, .1), 6).astype(np.float32))
        me.materials.append(mat)
        self.o = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(self.o)
        self.o.visible_shadow = self.o.visible_glossy = self.o.visible_diffuse = False

    def update(self, beat, out, cam, dist, cx, cy, width, tilt=0):
        """beat: beats since the phrase began; out: 0..1 exit progress. cx, cy, width in frame-half-width units."""
        t = np.clip((beat - self.S) / .3, 0, 1)
        e = ease_back(t)[:, None]
        pos = self.P + self.scatter * (1 - e)
        size = np.where(t > 0, np.clip(t * 2.5, 0, 1), 0) * (1 - out)
        pop = 1 + .10 * np.exp(-np.maximum(beat - self.S - .3, 0) * 9) * (t >= 1)
        pos = pos + self.scatter * out * .5
        dims = np.stack([size, size, size * np.where(self.k == 0, 2.6, 1.6)], 1) * pop[:, None]
        v = pos[:, None, :] + CUBE[None] * dims[:, None, :]
        v[:, :, 2] += np.where(self.k == 0, .8, 0)[:, None]
        self.o.data.vertices.foreach_set("co", v.astype(np.float32).ravel())
        self.o.data.update()
        self.o.hide_render = bool(size.max() <= 0)
        half = dist * np.tan(cam.data.angle_y / 2) * 9 / 16
        s = 2 * half * width / self.width
        self.o.matrix_world = (cam.matrix_world @ Matrix.Translation((cx * half, cy * half, -dist))
                               @ Matrix.Rotation(tilt, 4, "Y") @ Matrix.Rotation(-.10, 4, "X") @ Matrix.Scale(s, 4))
