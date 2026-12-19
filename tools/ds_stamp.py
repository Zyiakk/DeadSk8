#!/usr/bin/env python3
"""Trick stamps: a short "skate-zine stamp" decal per trick word, drawn from numbers (numpy + PIL, fixed seeds).

No fonts of any kind: every letter is our own block/stencil glyph, a list of polygons in a 10-unit cap-height grid
(bold, condensed, chamfered corners). Each glyph is jittered a little (rotation, baseline, scale, vertex wobble) so the
word reads hand-stamped, then the word gets a rough broken frame, a tilt of a few degrees and rubber-stamp ink:
wobbly edges with slight spread, chipped rims, uneven coverage (speckled where the ink ran dry), ink pooling at the rim,
and a soft dark halo so it reads over bright sky and dark ground alike.

Textures are WHITE ink (tone 0.8..1) over the black halo, straight alpha; the game tints them at runtime (UMG brush tint
multiplies RGB, the halo stays dark). Fully transparent pixels carry the halo colour, so filtering makes no bright fringe.
Height is always TEX_H (256), width a multiple of 64. One texture per word: T_DS_Stamp_<Name> (see texture_name).

Usage:
  ds_stamp.py <outdir>                         writes <outdir>/T_DS_Stamp_<Name>.png for every word in WORDS
  ds_stamp.py <outdir> --sheet <png> [--bg <image> ...]
                                               also writes a preview sheet (colour candidates over screenshots, combos,
                                               all words, the timing as frames)."""
import math, os, re, sys, zlib
import numpy as np
from PIL import Image, ImageDraw

F = np.float32

# ---------------------------------------------------------------------------------------------------------------------
# Words and names

WORDS = ["KICKFLIP", "HEELFLIP", "SHOVE-IT", "GRAB", "CHRIST AIR", "180", "360", "540", "720", "50-50",
         "BOARDSLIDE", "MANUAL", "NOSE MANUAL", "+", "FRONTFLIP", "BACKFLIP"]

# Colour candidates for the runtime tint (sRGB 0..255)
COLOURS = {
    "red":   (214, 38, 40),     # old zine stamp red
    "bone":  (240, 230, 204),   # warm off-white
    "toxic": (150, 236, 46),    # toxic green, matches the deck art
}


def texture_name(word):
    """KICKFLIP -> T_DS_Stamp_Kickflip, SHOVE-IT -> ShoveIt, 50-50 -> 5050, NOSE MANUAL -> NoseManual, + -> Plus."""
    if word.strip() == "+":
        return "T_DS_Stamp_Plus"
    parts = [p for p in re.split(r"[^A-Za-z0-9]+", word) if p]
    return "T_DS_Stamp_" + "".join(p[:1].upper() + p[1:].lower() for p in parts)


# ---------------------------------------------------------------------------------------------------------------------
# Glyphs: (advance width, [(fill, polygon), ...]) in units, y down, cap height H. fill 1 = ink, 0 = clear (counters).

H = 10.0
T = 2.0      # vertical stem
TH = 1.8     # horizontal bar
C = 1.8      # outer chamfer
CI = 0.5     # inner chamfer
M0, M1 = 4.1, 5.9   # middle bar
GAP = 1.0    # letter spacing
SPACE = 3.2


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def cham(x0, y0, x1, y1, c, corners="abcd"):
    """Rectangle with chamfered corners a=top-left b=top-right c=bottom-right d=bottom-left."""
    p = []
    p += [(x0, y0 + c), (x0 + c, y0)] if "a" in corners else [(x0, y0)]
    p += [(x1 - c, y0), (x1, y0 + c)] if "b" in corners else [(x1, y0)]
    p += [(x1, y1 - c), (x1 - c, y1)] if "c" in corners else [(x1, y1)]
    p += [(x0 + c, y1), (x0, y1 - c)] if "d" in corners else [(x0, y1)]
    return p


def dg(xt, yt, xb, yb, w):
    """Diagonal stroke with horizontal ends: left edge from (xt, yt) to (xb, yb), horizontal width w."""
    return [(xt, yt), (xt + w, yt), (xb + w, yb), (xb, yb)]


def _flip(g, w):
    return [(f, [(w - x, H - y) for x, y in p]) for f, p in g]


def _glyphs():
    W = 6.0
    g = {}
    g["A"] = (W, [(1, cham(0, 0, W, H, C, "ab")), (0, cham(T, TH, W - T, M0, CI, "ab")), (0, rect(T, M1, W - T, H + 1))])
    g["B"] = (W, [(1, [(0, 0), (W - 1.5, 0), (W, 1.5), (W, 4.3), (W - 0.5, 5.0), (W, 5.7), (W, H - 1.5), (W - 1.5, H), (0, H)]),
                  (0, rect(T, TH, W - T, M0)), (0, rect(T, M1, W - T, H - TH))])
    g["C"] = (W, [(1, cham(0, 0, W, H, C)), (0, rect(T, TH, W + 1, H - TH)),
                  (1, rect(W - T, TH - 0.1, W, 3.5)), (1, rect(W - T, H - 3.5, W, H - TH + 0.1))])
    g["D"] = (W, [(1, cham(0, 0, W, H, C, "bc")), (0, cham(T, TH, W - T, H - TH, CI, "bc"))])
    g["E"] = (5.6, [(1, rect(0, 0, T, H)), (1, rect(0, 0, 5.6, TH)), (1, rect(0, H - TH, 5.6, H)), (1, rect(0, M0, 4.9, M1))])
    g["F"] = (5.6, [(1, rect(0, 0, T, H)), (1, rect(0, 0, 5.6, TH)), (1, rect(0, M0, 4.7, M1))])
    g["G"] = (W, [(1, cham(0, 0, W, H, C)), (0, rect(T, TH, W + 1, H - TH)), (1, rect(W - T, TH - 0.1, W, 2.8)),
                  (1, rect(W - T, 4.8, W, H - TH + 0.1)), (1, rect(3.1, 4.8, W, 4.8 + TH))])
    g["H"] = (W, [(1, rect(0, 0, T, H)), (1, rect(W - T, 0, W, H)), (1, rect(0, M0, W, M1))])
    g["I"] = (2.2, [(1, rect(0, 0, 2.2, H))])
    g["J"] = (W, [(1, [(W - T, 0), (W, 0), (W, H - C), (W - C, H), (C, H), (0, H - C), (0, 6.4), (T, 6.4), (T, H - TH),
                       (W - T, H - TH)])])
    g["K"] = (W, [(1, rect(0, 0, T, H)), (1, dg(W - 2.4, 0, T - 0.4, 5.8, 2.4)), (1, dg(T - 0.4, 4.2, W - 2.4, H, 2.4))])
    g["L"] = (5.4, [(1, rect(0, 0, T, H)), (1, rect(0, H - TH, 5.4, H))])
    Wm = 7.6
    g["M"] = (Wm, [(1, rect(0, 0, T, H)), (1, rect(Wm - T, 0, Wm, H)), (1, dg(0, 0, Wm / 2 - 1.2, 6.4, 2.4)),
                   (1, dg(Wm - 2.4, 0, Wm / 2 - 1.2, 6.4, 2.4))])
    g["N"] = (W, [(1, rect(0, 0, T, H)), (1, rect(W - T, 0, W, H)), (1, dg(0, 0, W - 2.5, H, 2.5))])
    g["O"] = (W, [(1, cham(0, 0, W, H, C)), (0, cham(T, TH, W - T, H - TH, CI))])
    g["P"] = (W, [(1, rect(0, 0, T, H)), (1, cham(0, 0, W, 6.2, C, "bc")), (0, cham(T, TH, W - T, 6.2 - TH, CI, "bc"))])
    g["Q"] = (W, [(1, cham(0, 0, W, H, C)), (0, cham(T, TH, W - T, H - TH, CI)),
                  (1, [(2.9, 6.6), (4.9, 6.6), (W + 0.3, H + 0.4), (W - 1.7, H + 0.4)])])
    g["R"] = (W, [(1, rect(0, 0, T, H)), (1, cham(0, 0, W, 6.2, C, "bc")), (0, cham(T, TH, W - T, 6.2 - TH, CI, "bc")),
                  (1, dg(2.2, 5.6, W - 2.4, H, 2.4))])
    g["S"] = (W, [(1, cham(0, 0, W, M1, C)), (0, rect(T, TH, W + 1, M0)), (1, cham(0, M0, W, H, C)),
                  (0, rect(-1, M1, W - T, H - TH)), (1, rect(W - T, TH - 0.1, W, 2.9)), (1, rect(0, H - 2.9, T, H - TH + 0.1))])
    g["T"] = (W, [(1, rect(0, 0, W, TH)), (1, rect(W / 2 - T / 2, 0, W / 2 + T / 2, H))])
    g["U"] = (W, [(1, [(0, 0), (T, 0), (T, H - TH), (W - T, H - TH), (W - T, 0), (W, 0), (W, H - C), (W - C, H), (C, H),
                       (0, H - C)])])
    Wv = 6.4
    g["V"] = (Wv, [(1, dg(0, 0, Wv / 2 - 1.2, H, 2.4)), (1, dg(Wv - 2.4, 0, Wv / 2 - 1.2, H, 2.4))])
    Ww = 7.8
    g["W"] = (Ww, [(1, rect(0, 0, T, H)), (1, rect(Ww - T, 0, Ww, H)), (1, dg(Ww / 2 - 1.2, 3.6, 0, H, 2.4)),
                   (1, dg(Ww / 2 - 1.2, 3.6, Ww - 2.4, H, 2.4))])
    Wx = 6.2
    g["X"] = (Wx, [(1, dg(0, 0, Wx - 2.5, H, 2.5)), (1, dg(Wx - 2.5, 0, 0, H, 2.5))])
    g["Y"] = (Wx, [(1, dg(0, 0, Wx / 2 - 1.1, 5.6, 2.4)), (1, dg(Wx - 2.4, 0, Wx / 2 - 1.3, 5.6, 2.4)),
                   (1, rect(Wx / 2 - T / 2, 5.0, Wx / 2 + T / 2, H))])
    g["Z"] = (W, [(1, rect(0, 0, W, TH)), (1, rect(0, H - TH, W, H)), (1, dg(W - 2.6, TH - 0.05, 0, H - TH + 0.05, 2.6))])
    # digits
    g["0"] = (W, [(1, cham(0, 0, W, H, C)), (0, cham(T, TH, W - T, H - TH, CI))])
    g["1"] = (4.0, [(1, rect(1.9, 0, 3.9, H)), (1, [(0, 1.4), (1.9, 0), (1.9, 2.9), (0, 2.9)])])
    g["2"] = (W, [(1, cham(0, 0, W, M1, C, "abc")), (0, rect(-1, TH, W - T, M0)), (1, rect(0, TH - 0.1, T, 2.8)),
                  (1, rect(0, M0, T, H)), (1, rect(0, H - TH, W, H))])
    g["3"] = (W, [(1, [(0, 0), (W - C, 0), (W, C), (W, 4.3), (W - 0.5, 5.0), (W, 5.7), (W, H - C), (W - C, H), (0, H)]),
                  (0, rect(-1, TH, W - T, M0)), (0, rect(-1, M1, W - T, H - TH)), (0, rect(-1, M0 - 0.1, 1.5, M1 + 0.1))])
    g["4"] = (6.2, [(1, [(2.6, 0), (6.2, 0), (6.2, 7.8), (0, 7.8), (0, 6.0)]), (0, [(4.2, 2.6), (4.2, 6.0), (2.1, 6.0)]),
                    (1, rect(4.2, 0, 6.2, H))])
    g["5"] = (W, [(1, rect(0, 0, W, TH)), (1, rect(0, 0, T, M1)), (1, cham(0, M0, W, H, C, "bcd")),
                  (0, rect(-1, M1, W - T, H - TH)), (1, rect(0, H - 2.7, T, H - TH + 0.1))])
    six = [(1, cham(0, 0, W, H, C)), (0, rect(T, TH, W + 1, M0)), (0, cham(T, M1, W - T, H - TH, CI)),
           (1, rect(W - T, TH - 0.1, W, 2.7))]
    g["6"] = (W, six)
    g["9"] = (W, _flip(six, W))
    g["7"] = (W, [(1, rect(0, 0, W, TH)), (1, dg(W - 2.6, TH - 0.1, 1.2, H, 2.6))])
    g["8"] = (W, [(1, [(0, C), (C, 0), (W - C, 0), (W, C), (W, 4.3), (W - 0.5, 5.0), (W, 5.7), (W, H - C), (W - C, H), (C, H),
                       (0, H - C), (0, 5.7), (0.5, 5.0), (0, 4.3)]),
                  (0, rect(T, TH, W - T, M0)), (0, rect(T, M1, W - T, H - TH))])
    g["-"] = (4.0, [(1, rect(0.2, M0, 3.8, M1))])
    g["+"] = (6.4, [(1, rect(0, M0, 6.4, M1)), (1, rect(3.2 - 1.0, 1.8, 3.2 + 1.0, 8.2))])
    g[" "] = (SPACE, [])
    g["."] = (2.0, [(1, rect(0, H - 2.0, 2.0, H))])
    g[":"] = (2.0, [(1, rect(0, 2.6, 2.0, 4.6)), (1, rect(0, H - 2.0, 2.0, H))])
    return g


GLYPHS = _glyphs()
ALPHABET = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-+ ")

# ---------------------------------------------------------------------------------------------------------------------
# Rendering

TEX_H = 256          # texture height (power of two)
WIDTH_STEP = 64      # texture width is a multiple of this
CAP_PX = 112         # cap height in the texture
SS = 3               # supersampling
UNIT = CAP_PX / H    # px per unit (final)
FRAME_PAD = 1.7      # units between letters and frame
FRAME_W = 0.75       # frame stroke (units)
HALO = 1.4           # units of room for the halo
TILT_MAX = 5.0       # degrees


def seed_of(text):
    return zlib.crc32(text.encode("utf-8")) & 0x7FFFFFFF


def word_width(word):
    gl = [GLYPHS[ch] for ch in word]
    return sum(w for w, _ in gl) + GAP * max(0, len(gl) - 1)


def _noise(h, w, cell, rng, octaves=1):
    """Value noise in 0..1 with cells of `cell` px, fbm over `octaves`."""
    out = np.zeros((h, w), F)
    amp, tot = 1.0, 0.0
    for _ in range(octaves):
        c = max(1.0, cell)
        gh, gw = int(h / c) + 3, int(w / c) + 3
        grid = rng.random((gh, gw)).astype(F)
        im = Image.fromarray(grid, mode="F").resize((int(gw * c), int(gh * c)), Image.BICUBIC)
        a = np.asarray(im, F)
        ox, oy = int(rng.integers(0, max(1, int(c)))), int(rng.integers(0, max(1, int(c))))
        out += amp * a[oy:oy + h, ox:ox + w]
        tot += amp
        amp *= 0.5
        cell /= 2.0
    return np.clip(out / tot, 0.0, 1.0)


def _box(a, k, axis):
    """Box filter of odd width 2k+1 along axis, edges padded with the border value."""
    pad = [(0, 0), (0, 0)]
    pad[axis] = (k + 1, k)
    c = np.cumsum(np.pad(a, pad, mode="edge"), axis=axis, dtype=np.float64)
    n = a.shape[axis]
    hi = np.take(c, np.arange(2 * k + 1, 2 * k + 1 + n), axis=axis)
    lo = np.take(c, np.arange(0, n), axis=axis)
    return ((hi - lo) / (2 * k + 1)).astype(F)


def _blur(a, r):
    """Gaussian-like blur of radius (sigma) r px: three box passes per axis."""
    if r <= 0.3:
        return a.astype(F)
    k = max(1, int(round((math.sqrt(4 * r * r + 1) - 1) / 2)))
    a = a.astype(F)
    for _ in range(3):
        a = _box(_box(a, k, 0), k, 1)
    return a


def _smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def _glyph_layer(size, ops, xf):
    im = Image.new("L", size, 0)
    d = ImageDraw.Draw(im)
    for fill, poly in ops:
        d.polygon([xf(x, y) for x, y in poly], fill=255 if fill else 0)
    return np.asarray(im, np.uint8)


def _frame_polys(x0, y0, x1, y1, w, rng):
    """Rough frame: four slightly crooked bars, each with one or two breaks."""
    def jit(v, a=0.18):
        return v + float(rng.uniform(-a, a))
    corners = [(jit(x0), jit(y0)), (jit(x1), jit(y0)), (jit(x1), jit(y1)), (jit(x0), jit(y1))]
    polys = []
    for i in range(4):
        (ax, ay), (bx, by) = corners[i], corners[(i + 1) % 4]
        L = math.hypot(bx - ax, by - ay)
        nx, ny = -(by - ay) / L, (bx - ax) / L
        ww = w * float(rng.uniform(0.85, 1.15))
        # breaks as fractions along the side
        nb = 1 if L < 20 else 2
        cuts = sorted(float(rng.uniform(0.15, 0.85)) for _ in range(nb))
        spans, s = [], -ww / L / 2
        for c in cuts:
            g = float(rng.uniform(0.6, 1.4)) / L
            spans.append((s, c - g / 2))
            s = c + g / 2
        spans.append((s, 1 + ww / L / 2))
        for s0, s1 in spans:
            p0 = (ax + (bx - ax) * s0, ay + (by - ay) * s0)
            p1 = (ax + (bx - ax) * s1, ay + (by - ay) * s1)
            polys.append([(p0[0] - nx * ww / 2, p0[1] - ny * ww / 2), (p1[0] - nx * ww / 2, p1[1] - ny * ww / 2),
                          (p1[0] + nx * ww / 2, p1[1] + ny * ww / 2), (p0[0] + nx * ww / 2, p0[1] + ny * ww / 2)])
    return polys


def word_mask(word, frame=True, tilt=None):
    """Glyph (and frame) coverage at SS resolution, tilted. Returns (mask float 0..1, tilt degrees)."""
    rng = np.random.default_rng(seed_of("mask:" + word))
    ww = word_width(word)
    pad = (FRAME_PAD + FRAME_W if frame else 0.4) + HALO
    W_u, H_u = ww + 2 * pad, H + 2 * pad
    s = UNIT * SS
    size = (int(math.ceil(W_u * s)), int(math.ceil(H_u * s)))
    mask = np.zeros((size[1], size[0]), np.uint8)
    x = pad
    for i, ch in enumerate(word):
        gw, ops = GLYPHS[ch]
        if ops:
            rot = math.radians(float(rng.uniform(-2.2, 2.2)))
            sc = float(rng.uniform(0.97, 1.03))
            dy = float(rng.uniform(-0.22, 0.22))
            dx = float(rng.uniform(-0.12, 0.12))
            cx, cy = gw / 2, H / 2
            cr, sr = math.cos(rot), math.sin(rot)
            vj = rng.uniform(-0.07, 0.07, size=(64, 2))
            ctr = [0]

            def xf(px, py, x=x, cx=cx, cy=cy, cr=cr, sr=sr, sc=sc, dx=dx, dy=dy, vj=vj, ctr=ctr):
                j = vj[ctr[0] % 64]
                ctr[0] += 1
                u, v = (px - cx) * sc + j[0], (py - cy) * sc + j[1]
                return ((x + cx + dx + u * cr - v * sr) * s, (pad + cy + dy + u * sr + v * cr) * s)

            mask = np.maximum(mask, _glyph_layer(size, ops, xf))
        x += gw + GAP
    if frame:
        im = Image.fromarray(mask)
        d = ImageDraw.Draw(im)
        fx0, fy0 = pad - FRAME_PAD - FRAME_W / 2, pad - FRAME_PAD - FRAME_W / 2
        fx1, fy1 = pad + ww + FRAME_PAD + FRAME_W / 2, pad + H + FRAME_PAD + FRAME_W / 2
        for poly in _frame_polys(fx0, fy0, fx1, fy1, FRAME_W, rng):
            d.polygon([(px * s, py * s) for px, py in poly], fill=255)
        mask = np.asarray(im, np.uint8)
    if tilt is None:
        mag = float(rng.uniform(2.5, TILT_MAX))
        tilt = mag if rng.random() < 0.5 else -mag
    # largest tilt that still fits TEX_H
    hu, wu = H_u * UNIT, W_u * UNIT
    for _ in range(60):
        r = math.radians(abs(tilt))
        if hu * math.cos(r) + wu * math.sin(r) <= TEX_H - 2 or abs(tilt) < 0.3:
            break
        tilt *= 0.9
    im = Image.fromarray(mask).rotate(tilt, resample=Image.BICUBIC, expand=True, fillcolor=0)
    return np.asarray(im, F) / 255.0, tilt


def ink(mask, seed):
    """Stamp ink from a coverage mask (SS resolution): returns (alpha_ink, tone, shape) float arrays; shape is the
    letter area before chips and wear (dry spots inside it show the background, not the halo)."""
    rng = np.random.default_rng(seed)
    h, w = mask.shape
    u = UNIT * SS
    # ink spread + wobbly edge: blur, then a noisy threshold slightly below 0.5
    mb = _blur(mask, 0.16 * u)
    edge_n = _noise(h, w, 0.32 * u, rng, octaves=2)
    thr = 0.44 + 0.30 * (edge_n - 0.5)
    m = _smooth(thr - 0.06, thr + 0.06, mb)
    shape = m.copy()
    # chips: bites out of the rim
    band = _blur(m, 0.45 * u)
    rim = np.clip(1.0 - np.abs(band - 0.5) * 2.2, 0, 1)
    chip_n = _noise(h, w, 0.55 * u, rng, octaves=2)
    chips = _smooth(0.66, 0.74, chip_n) * rim
    m = m * (1.0 - chips)
    # uneven coverage: big soft dry patches turn speckled
    low = _noise(h, w, 4.0 * u, rng, octaves=3)
    cover = _smooth(0.22, 0.52, low)                 # 1 = full ink, 0 = dry
    grain = _noise(h, w, 0.09 * u, rng, octaves=2)
    speck = _smooth(0.55 - 0.5 * cover - 0.06, 0.55 - 0.5 * cover + 0.06, grain)
    mid = _noise(h, w, 0.9 * u, rng, octaves=2)
    a = m * speck * (0.80 + 0.20 * mid)
    # pooling at the rim: the edge prints a bit stronger and darker
    inner = _blur(m, 0.3 * u)
    pool = np.clip((m - inner) * 3.0, 0, 1)
    a = np.clip(a + 0.25 * pool * m, 0, 1)
    tone = np.clip(0.94 - 0.14 * pool + 0.08 * (mid - 0.5), 0.78, 1.0)
    return a, tone, shape


def _reduce(a, f):
    h, w = a.shape[0] // f * f, a.shape[1] // f * f
    a = a[:h, :w]
    return a.reshape(h // f, f, w // f, f).mean(axis=(1, 3))


def render_word(word, frame=None, tilt=None):
    """RGBA uint8 (TEX_H x n*64 x 4), white ink + dark halo, straight alpha."""
    for ch in word:
        if ch not in GLYPHS:
            raise KeyError("no glyph for %r" % ch)
    if frame is None:
        frame = word.strip() != "+"
    mask, tilt = word_mask(word, frame, tilt)
    a_ink, tone, shape = ink(mask, seed_of("ink:" + word))
    a_ink = _reduce(a_ink, SS)
    tone = _reduce(tone, SS)
    shape = _reduce(shape, SS)
    # halo: soft dark shadow, slightly offset down-right, plus a tight dark rim
    sh_soft = _blur(shape, 0.9 * UNIT)
    sh_soft = np.roll(np.roll(sh_soft, int(0.18 * UNIT), axis=0), int(0.12 * UNIT), axis=1)
    sh_tight = _blur(shape, 0.25 * UNIT)
    a_sh = np.clip(1.0 * sh_soft + 1.2 * sh_tight, 0, 0.8) * (1.0 - 0.85 * shape)
    a_out = a_ink + a_sh * (1 - a_ink)
    halo_rgb = np.array([12, 8, 10], F) / 255.0
    col = (tone[..., None] * a_ink[..., None] + halo_rgb * (a_sh * (1 - a_ink))[..., None]) / np.maximum(a_out, 1e-6)[..., None]
    col = np.where(a_out[..., None] > 1e-4, col, halo_rgb)
    h, w = a_out.shape
    out_w = int(math.ceil((w + 4) / WIDTH_STEP) * WIDTH_STEP)
    canvas = np.zeros((TEX_H, out_w, 4), F)
    canvas[..., :3] = halo_rgb
    y0, x0 = (TEX_H - h) // 2, (out_w - w) // 2
    if y0 < 0:  # never expected (tilt is fitted), crop symmetrically to stay safe
        cut = -y0
        a_out, col, h, y0 = a_out[cut:cut + TEX_H], col[cut:cut + TEX_H], TEX_H, 0
    canvas[y0:y0 + h, x0:x0 + w, :3] = col
    canvas[y0:y0 + h, x0:x0 + w, 3] = a_out
    return (np.clip(canvas, 0, 1) * 255 + 0.5).astype(np.uint8)


def tint(rgba, colour):
    """What the game's brush tint does: multiply RGB."""
    out = rgba.astype(F)
    out[..., :3] *= np.array(colour, F) / 255.0
    return (out + 0.5).astype(np.uint8)


def write_words(outdir):
    os.makedirs(outdir, exist_ok=True)
    paths = []
    for wd in WORDS:
        p = os.path.join(outdir, texture_name(wd) + ".png")
        Image.fromarray(render_word(wd), "RGBA").save(p, optimize=False)
        paths.append(p)
    return paths


# ---------------------------------------------------------------------------------------------------------------------
# Preview sheet

SCREEN = (1280, 720)
DISPLAY_H = 0.15     # displayed texture height as a share of the screen height
CENTRE_Y = 0.20      # stamp centre, share of the screen height (upper third, above her)
MAX_W = 0.80         # a combo never gets wider than this share of the screen
POP_T, HOLD_T, OUT_T = 0.08, 0.50, 0.20
POP_SCALE = 1.30
FLOAT_UP = 0.035     # share of the screen height the stamp rises while fading


def _over(bg, rgba, x, y, alpha=1.0):
    """Straight-alpha composite rgba (uint8) onto bg (float RGB 0..1) at integer x, y with clipping."""
    h, w = rgba.shape[:2]
    H_, W_ = bg.shape[:2]
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W_, x + w), min(H_, y + h)
    if x0 >= x1 or y0 >= y1:
        return
    src = rgba[y0 - y:y1 - y, x0 - x:x1 - x].astype(F) / 255.0
    a = src[..., 3:4] * alpha
    bg[y0:y1, x0:x1] = src[..., :3] * a + bg[y0:y1, x0:x1] * (1 - a)


def _scaled(rgba, k):
    h, w = rgba.shape[:2]
    nw, nh = max(1, int(round(w * k))), max(1, int(round(h * k)))
    # premultiply for the resize so the halo colour does not bleed
    f = rgba.astype(F) / 255.0
    pm = np.concatenate([f[..., :3] * f[..., 3:4], f[..., 3:4]], axis=2)
    chans = [np.asarray(Image.fromarray(pm[..., i], mode="F").resize((nw, nh), Image.LANCZOS), F) for i in range(4)]
    pm = np.clip(np.stack(chans, axis=2), 0, 1)
    a = pm[..., 3:4]
    rgb = np.where(a > 1e-4, pm[..., :3] / np.maximum(a, 1e-6), 0)
    return (np.clip(np.concatenate([rgb, a], axis=2), 0, 1) * 255 + 0.5).astype(np.uint8)


def _crop_alpha(rgba):
    ys, xs = np.nonzero(rgba[..., 3] > 2)
    return rgba[ys.min():ys.max() + 1, xs.min():xs.max() + 1] if len(xs) else rgba


def compose(bg, parts, colour, t=None, screen=SCREEN):
    """Draw a stamp (one word or a combo: list of words, joined by '+') top-centre onto bg (float RGB), at time t."""
    sw, sh = screen
    imgs = []
    for p in parts:
        imgs.append(_crop_alpha(tint(_STAMP_CACHE.setdefault(p, render_word(p)), colour)))
    k = DISPLAY_H * sh / TEX_H
    overlap = 0.10 * TEX_H          # stamps overlap a little (only their halo margins)
    total = sum(im.shape[1] for im in imgs) - overlap * (len(imgs) - 1)
    k = min(k, MAX_W * sw / total)
    scale, alpha, lift = 1.0, 1.0, 0.0
    if t is not None:
        if t < POP_T:
            e = 1 - (1 - t / POP_T) ** 3
            scale = POP_SCALE + (1 - POP_SCALE) * e
            alpha = min(1.0, t / (POP_T * 0.5))
        elif t > POP_T + HOLD_T:
            u = min(1.0, (t - POP_T - HOLD_T) / OUT_T)
            alpha = 1 - u
            lift = FLOAT_UP * sh * u
    kk = k * scale
    scaled = [_scaled(im, kk) for im in imgs]
    total = sum(im.shape[1] for im in scaled) - overlap * kk * (len(scaled) - 1)
    x = sw / 2 - total / 2
    cy = CENTRE_Y * sh - lift
    for im in scaled:
        _over(bg, im, int(round(x)), int(round(cy - im.shape[0] / 2)), alpha)
        x += im.shape[1] - overlap * kk
    return bg


_STAMP_CACHE = {}


def _label(img, text, x, y, cap=18, colour=(1.0, 1.0, 1.0)):
    """Plain sheet label from our own glyphs (no font)."""
    s = cap / H
    d_w = int(word_width(text) * s) + 4
    layer = Image.new("L", (d_w + 4, int(cap * 1.3) + 4), 0)
    d = ImageDraw.Draw(layer)
    xx = 2
    for ch in text:
        gw, ops = GLYPHS[ch]
        for fill, poly in ops:
            d.polygon([((xx + px * s) * 1, 2 + py * s) for px, py in poly], fill=255 if fill else 0)
        xx += (gw + GAP) * s
    a = np.asarray(layer, F)[..., None] / 255.0
    h, w = a.shape[:2]
    H_, W_ = img.shape[:2]
    h, w = min(h, H_ - y), min(w, W_ - x)
    if h <= 0 or w <= 0:
        return
    a = a[:h, :w]
    pad = img[y - 3:y + h + 3, x - 4:x + w + 4]
    pad *= 0.35
    img[y:y + h, x:x + w] = np.array(colour, F) * a + img[y:y + h, x:x + w] * (1 - a)


def _load_bg(path, screen=SCREEN):
    im = Image.open(path).convert("RGB").resize(screen, Image.LANCZOS)
    return np.asarray(im, F) / 255.0


def _checker(w, h, a=(0.55, 0.55, 0.55), b=(0.75, 0.75, 0.75), n=16):
    yy, xx = np.mgrid[0:h, 0:w]
    m = ((yy // n + xx // n) % 2)[..., None]
    return np.where(m == 1, np.array(a, F), np.array(b, F)).astype(F)


def make_sheet(path, bgs):
    sw, sh = SCREEN
    if not bgs:
        bgs = []
    backs = [_load_bg(b) for b in bgs] or [_checker(sw, sh)]
    scenes = [
        (["KICKFLIP"], 0),
        (["CHRIST AIR", "+", "180"], 1 % len(backs)),
        (["KICKFLIP", "+", "360"], 0),
        (["50-50"], 1 % len(backs)),
        (["NOSE MANUAL"], 0),
    ]
    cols = list(COLOURS)
    rows = []
    for parts, bi in scenes:
        row = []
        for cname in cols:
            img = backs[bi].copy()
            compose(img, parts, COLOURS[cname])
            _label(img, (cname.upper() + "  " + " ".join(parts)).replace("  +  ", " + "), 16, sh - 34)
            row.append(img)
        rows.append(np.concatenate(row, axis=1))
    # all words, 1:1 texture pixels, first colour, on dark / bright / checker strips
    strip_w = sw * len(cols)
    tiles = []
    for cname in cols:
        bg_c = {"red": (0.80, 0.86, 0.93), "bone": (0.20, 0.18, 0.16), "toxic": (0.83, 0.72, 0.52)}[cname]
        strip = np.ones((TEX_H * 3 + 40, strip_w, 3), F) * np.array(bg_c, F)
        x, y = 20, 20
        for wd in WORDS:
            im = tint(_STAMP_CACHE.setdefault(wd, render_word(wd)), COLOURS[cname])
            if x + im.shape[1] > strip_w - 20:
                x, y = 20, y + TEX_H
            _over(strip, im, x, y)
            x += im.shape[1] + 10
        _label(strip, cname.upper() + " TEXTURES 1:1", 16, strip.shape[0] - 30)
        tiles.append(strip)
    # timing frames: crop the upper band of the screen
    times = [0.0, 0.02, 0.04, 0.08, 0.30, 0.58, 0.63, 0.68, 0.74]
    band_h = int(sh * 0.42)
    fw = strip_w // 3
    fh = int(band_h * fw / sw)
    frames = []
    for i, t in enumerate(times):
        img = backs[0].copy()
        compose(img, ["KICKFLIP", "+", "360"], COLOURS["red"], t=t)
        crop = img[:band_h]
        fr = np.asarray(Image.fromarray((crop * 255).astype(np.uint8)).resize((fw, fh), Image.LANCZOS), F) / 255.0
        _label(fr, "T %.2f" % t, 12, fh - 30, cap=16)
        frames.append(fr)
    while len(frames) % 3:
        frames.append(np.zeros_like(frames[0]))
    frow = [np.concatenate(frames[i:i + 3], axis=1) for i in range(0, len(frames), 3)]
    timing = np.concatenate(frow, axis=0)
    _label(timing, "POP 130 TO 100 IN 0.08   HOLD 0.50   FADE AND RISE 0.20", 16, 12, cap=20)
    sheet = np.concatenate(rows + tiles + [timing], axis=0)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    Image.fromarray((np.clip(sheet, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB").save(path)
    return path


def main(argv):
    if not argv or argv[0].startswith("-"):
        print(__doc__)
        return 2
    outdir = argv[0]
    sheet, bgs, i = None, [], 1
    while i < len(argv):
        if argv[i] == "--sheet":
            sheet = argv[i + 1]
            i += 2
        elif argv[i] == "--bg":
            bgs.append(argv[i + 1])
            i += 2
        else:
            print("unknown argument", argv[i])
            return 2
    paths = write_words(outdir)
    print("STAMPS OK: %d words -> %s" % (len(paths), outdir))
    if sheet:
        make_sheet(sheet, bgs)
        print("SHEET:", sheet)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
