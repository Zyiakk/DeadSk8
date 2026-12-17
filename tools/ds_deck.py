#!/usr/bin/env python3
"""Draws the built-in deck graphic (the board's underside) from numbers: numpy + PIL, fixed seeds, no fonts, no pictures.
Every shape is a polygon, ellipse or stroke written here; the letters come from our own glyph outlines. Drawn at SS times the
size and reduced with LANCZOS, so edges come out clean.

Motif: a bone-white skull with toxic slime dripping over its crown and angry green-glowing eyes, laid over two crossed
skateboards; under it "DEADSK8" in chunky chamfered letters (acid yellow to toxic green, black and bone outline, green
extrusion) running along the board, reading upwards. Background: near black-purple with a soft glow behind the skull, a
halftone dot field and green splatter.

Picture: portrait, 512 x 2048, RGB (sRGB), top of the picture = nose of the board. The rounded nose and tail cut the top and
bottom ~13 %, the rounded edges ~6 % at the sides, so nothing essential sits there.

Usage: ds_deck.py <outdir> [--test]
  writes <outdir>/T_DS_DeckDefault.png; --test also writes Deck_1.png (portrait 600 x 1800) and Deck_2.jpg (landscape
  1800 x 700), orientation test pictures (grid, arrow "TOP", "L" left, "R" right, coloured quadrants, centre cross, frame)."""
import math, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

DECK_W, DECK_H = 512, 2048
SS = 2                                   # supersampling factor
F = np.float32

# Palette (sRGB 0..255)
BG_TOP = (18, 10, 26)
BG_MID = (34, 16, 48)
DOTS = (58, 30, 82)
INK = (10, 6, 14)
BONE = (238, 230, 205)
BONE_SHADE = (184, 170, 140)
BONE_HI = (255, 252, 240)
TOXIC = (118, 255, 40)
TOXIC_DARK = (34, 120, 22)
TOXIC_HI = (214, 255, 160)
ACID = (238, 255, 46)
PURPLE = (96, 44, 132)
PURPLE_HI = (150, 80, 190)
GREY = (64, 58, 76)


# ---------------------------------------------------------------- helpers

def col(c):
    return np.asarray(c, F) / 255.0


def new_mask(w, h):
    return Image.new("L", (w, h), 0)


def arr(mask):
    return np.asarray(mask, dtype=F) / 255.0


def to_img(a):
    return Image.fromarray(np.clip(np.rint(a * 255.0), 0, 255).astype(np.uint8), "L")


def bbox(m, pad=0):
    """Row and column slices around the non-zero part of mask m, widened by pad pixels (None when empty)."""
    rows = np.flatnonzero(m.any(axis=1))
    if rows.size == 0:
        return None
    cols = np.flatnonzero(m.any(axis=0))
    h, w = m.shape
    return (slice(max(0, rows[0] - pad), min(h, rows[-1] + 1 + pad)),
            slice(max(0, cols[0] - pad), min(w, cols[-1] + 1 + pad)))


def paint(canvas, m, c, alpha=1.0):
    """canvas (h, w, 3) float; m mask 0..1 (h, w) or PIL L; c colour (3,) or per-pixel (h, w, 3). Only the mask's
    bounding box is touched."""
    if isinstance(m, Image.Image):
        m = arr(m)
    b = bbox(m > 0)
    if b is None:
        return
    mb = m[b]
    sub = canvas[b]
    c = col(c) if not isinstance(c, np.ndarray) else c[b]
    if np.count_nonzero(mb) * 3 < mb.size:          # sparse (e.g. spread-out small parts): touch only covered pixels
        ys, xs = np.nonzero(mb)
        mm = mb[ys, xs][:, None]
        if alpha != 1.0:
            mm = mm * F(alpha)
        cc = c if c.ndim == 1 else c[ys, xs]
        px = sub[ys, xs]
        sub[ys, xs] = px + mm * (cc - px)
        return
    mm = mb[..., None]
    if alpha != 1.0:
        mm = mm * F(alpha)
    sub += mm * (c - sub)


def _blur(m, sigma):
    """Gaussian blur of a float mask, done only around its non-zero part."""
    out = np.zeros_like(m)
    b = bbox(m > 0, int(4 * sigma) + 2)
    if b is None:
        return out
    out[b] = arr(to_img(m[b]).filter(ImageFilter.GaussianBlur(sigma)))
    return out


def grow(m, d):
    """Dilates mask m (float) by about d pixels with round corners (Gaussian blur, then a soft threshold)."""
    if d <= 0:
        return m
    b = _blur(m, d / 1.6)
    return np.maximum(m, np.clip((b - 0.06) / 0.05, 0.0, 1.0))


def smooth(m, r):
    """Rounds the corners of a hard mask: blur and threshold at one half."""
    b = _blur(m, r)
    return np.clip((b - 0.5) / 0.08 + 0.5, 0.0, 1.0)


def shift(m, dx, dy):
    out = np.zeros_like(m)
    h, w = m.shape
    xs, xd = (slice(0, w - dx), slice(dx, w)) if dx >= 0 else (slice(-dx, w), slice(0, w + dx))
    ys, yd = (slice(0, h - dy), slice(dy, h)) if dy >= 0 else (slice(-dy, h), slice(0, h + dy))
    out[yd, xd] = m[ys, xs]
    return out


def poly_mask(w, h, polys, ellipses=(), cut_polys=(), cut_ellipses=()):
    im = new_mask(w, h)
    d = ImageDraw.Draw(im)
    for p in polys:
        d.polygon([tuple(map(float, q)) for q in p], fill=255)
    for e in ellipses:
        d.ellipse([float(v) for v in e], fill=255)
    for p in cut_polys:
        d.polygon([tuple(map(float, q)) for q in p], fill=0)
    for e in cut_ellipses:
        d.ellipse([float(v) for v in e], fill=0)
    return arr(im)


def stadium(cx, cy, length, half_w, angle, n=24):
    """Outline of a board (rectangle with half-circle ends) centred at (cx, cy), long axis turned by angle (radians from
    the picture's vertical)."""
    a = length / 2.0 - half_w
    pts = []
    for i in range(n + 1):
        t = math.pi * i / n
        pts.append((half_w * math.cos(t), -a - half_w * math.sin(t)))
    for i in range(n + 1):
        t = math.pi * i / n
        pts.append((-half_w * math.cos(t), a + half_w * math.sin(t)))
    ca, sa = math.cos(angle), math.sin(angle)
    return [(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in pts]


def rot_pts(pts, cx, cy, angle):
    ca, sa = math.cos(angle), math.sin(angle)
    return [(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in pts]


# ---------------------------------------------------------------- block font (own glyphs, chamfered)

GW, GT, GC = 0.50, 0.17, 0.12           # glyph width, stroke, chamfer (in cap heights)


def _glyph(ch):
    """Returns (add_polys, cut_polys) in a unit box: x 0..GW, y 0..1 (y down)."""
    w, t, c = GW, GT, GC
    m = 0.5                              # middle bar centre
    if ch == "D":
        add = [[(0, 0), (w - c, 0), (w, c), (w, 1 - c), (w - c, 1), (0, 1)]]
        cut = [[(t, t), (w - t - c * 0.5, t), (w - t, t + c * 0.5), (w - t, 1 - t - c * 0.5), (w - t - c * 0.5, 1 - t),
                (t, 1 - t)]]
    elif ch == "E":
        add = [[(0, 0), (w, 0), (w, t), (t, t), (t, m - t / 2), (w * 0.85, m - t / 2), (w * 0.85, m + t / 2),
                (t, m + t / 2), (t, 1 - t), (w, 1 - t), (w, 1), (0, 1)]]
        cut = []
    elif ch == "A":
        add = [[(0, 1), (0, c * 1.6), (c * 1.6, 0), (w - c * 1.6, 0), (w, c * 1.6), (w, 1), (w - t, 1),
                (w - t, m + t * 0.6), (t, m + t * 0.6), (t, 1)]]
        cut = [[(t, m - t * 0.2), (t, t + c * 0.4), (t + c * 0.4, t), (w - t - c * 0.4, t), (w - t, t + c * 0.4),
                (w - t, m - t * 0.2)]]
    elif ch == "S":
        add = [[(c, 0), (w, 0), (w, t), (t, t), (t, m - t / 2), (w - c, m - t / 2), (w, m - t / 2 + c),
                (w, 1 - c), (w - c, 1), (0, 1), (0, 1 - t), (w - t, 1 - t), (w - t, m + t / 2), (c, m + t / 2),
                (0, m + t / 2 - c), (0, c)]]
        cut = []
    elif ch == "K":
        add = [[(0, 0), (t, 0), (t, 1), (0, 1)],
               [(t * 0.6, m + t * 0.1), (w - t * 1.05, 0), (w, 0), (t * 0.6 + t * 1.6, m + t * 0.1)],
               [(t * 0.6 + t * 0.9, m - t * 0.6), (w, 1), (w - t * 1.05, 1), (t * 0.6, m + t * 0.05)]]
        cut = []
    elif ch == "8":
        k = 0.47                         # waist height
        add = [[(c, 0), (w - c, 0), (w, c), (w, k - c * 0.6), (w - c * 0.6, k + 0.02), (w, k + 0.02 + c * 0.6),
                (w, 1 - c), (w - c, 1), (c, 1), (0, 1 - c), (0, k + 0.02 + c * 0.6), (c * 0.6, k + 0.02),
                (0, k - c * 0.6), (0, c)]]
        cut = [[(t + c * 0.4, t), (w - t - c * 0.4, t), (w - t, t + c * 0.4), (w - t, k - t / 2 - c * 0.3),
                (w - t - c * 0.3, k - t / 2), (t + c * 0.3, k - t / 2), (t, k - t / 2 - c * 0.3), (t, t + c * 0.4)],
               [(t + c * 0.4, k + t / 2 + 0.02), (w - t - c * 0.4, k + t / 2 + 0.02), (w - t, k + t / 2 + 0.02 + c * 0.4),
                (w - t, 1 - t - c * 0.4), (w - t - c * 0.4, 1 - t), (t + c * 0.4, 1 - t), (t, 1 - t - c * 0.4),
                (t, k + t / 2 + 0.02 + c * 0.4)]]
    else:
        raise ValueError(ch)
    return add, cut


def text_mask(text, w, h, x0, y0, cap, gap, slant=0.0):
    """Block letters into a (h, w) mask, top-left of the first glyph at (x0, y0), cap height in px, slant = x shift per
    px upwards (italic)."""
    im = new_mask(w, h)
    d = ImageDraw.Draw(im)
    x = x0
    for ch in text:
        add, cut = _glyph(ch)
        def tr(p):
            return (x + p[0] * cap + (1.0 - p[1]) * cap * slant, y0 + p[1] * cap)
        for p in add:
            d.polygon([tr(q) for q in p], fill=255)
        for p in cut:
            d.polygon([tr(q) for q in p], fill=0)
        x += GW * cap + gap
    return arr(im)


def text_length(text, cap, gap):
    return len(text) * GW * cap + (len(text) - 1) * gap


# ---------------------------------------------------------------- stroke font for the test pictures

STROKES = {
    "T": [[(0, 0), (1, 0)], [(0.5, 0), (0.5, 1)]],
    "O": [[(0.5, 0), (0.15, 0.12), (0, 0.5), (0.15, 0.88), (0.5, 1), (0.85, 0.88), (1, 0.5), (0.85, 0.12), (0.5, 0)]],
    "P": [[(0, 1), (0, 0), (0.7, 0), (0.95, 0.12), (0.95, 0.38), (0.7, 0.5), (0, 0.5)]],
    "L": [[(0, 0), (0, 1), (0.85, 1)]],
    "R": [[(0, 1), (0, 0), (0.7, 0), (0.95, 0.12), (0.95, 0.38), (0.7, 0.5), (0, 0.5)], [(0.45, 0.5), (1, 1)]],
}


def draw_strokes(d, text, x0, y0, size, width, fill):
    """Draws text with the stroke font; size = cap height in px, glyph width 0.7 size."""
    x = x0
    for ch in text:
        for line in STROKES[ch]:
            pts = [(x + px * size * 0.7, y0 + py * size) for px, py in line]
            d.line(pts, fill=fill, width=int(width), joint="curve")
            r = width / 2.0
            for px, py in (pts[0], pts[-1]):
                d.ellipse([px - r, py - r, px + r, py + r], fill=fill)
        x += size * 0.7 + size * 0.3


def strokes_length(text, size):
    return len(text) * size * 0.7 + (len(text) - 1) * size * 0.3


# ---------------------------------------------------------------- the deck graphic

def _background(w, h, scx, scy):
    y = np.arange(h, dtype=F)[:, None] / h
    x = np.arange(w, dtype=F)[None, :] / w
    # vertical gradient: darker at the ends, a little lighter in the middle
    t = np.clip(1.0 - np.abs(y - 0.5) * 2.0, 0, 1) ** 1.5
    c = col(BG_TOP)[None, None] * (1 - t[..., None]) + col(BG_MID)[None, None] * t[..., None]
    c = np.broadcast_to(c, (h, w, 3)).copy()
    # soft glow behind the skull
    gx, gy = (np.arange(w, dtype=F)[None, :] - scx) / w, (np.arange(h, dtype=F)[:, None] - scy) / w
    g = np.exp(-(gx * gx + gy * gy) / 0.30)
    c += (col(PURPLE) * 0.55)[None, None] * g[..., None]
    c += (col(TOXIC) * 0.10)[None, None] * (np.exp(-(gx * gx + gy * gy) / 0.10))[..., None]
    # halftone dots on a 45 degree grid, big near the skull, fading to the ends
    pitch = 13.0 * SS
    xx = np.arange(w, dtype=F)[None, :]; yy = np.arange(h, dtype=F)[:, None]
    u = (xx + yy) / math.sqrt(2.0); v = (xx - yy) / math.sqrt(2.0)
    du = (u / pitch) - np.floor(u / pitch) - 0.5; dv = (v / pitch) - np.floor(v / pitch) - 0.5
    dist = np.sqrt(du * du + dv * dv) * pitch
    level = np.clip(0.85 * np.exp(-(gx * gx + gy * gy * 0.35) / 0.55) - 0.05 + 0.1 * x * 0, 0, 1)
    rad = level * pitch * 0.48
    dots = np.clip(rad - dist + 0.5, 0, 1)
    paint(c, dots, DOTS, 0.9)
    return c


def _splatter(w, h, rng, centres):
    """Paint splashes: a blob of overlapping circles with droplets and thin streaks around it."""
    im = new_mask(w, h)
    d = ImageDraw.Draw(im)
    for (cx, cy, size) in centres:
        for _ in range(9):
            a = rng.uniform(0, 2 * math.pi); r = rng.uniform(0, size * 0.35); s = size * rng.uniform(0.25, 0.45)
            px, py = cx + math.cos(a) * r, cy + math.sin(a) * r
            d.ellipse([px - s, py - s, px + s, py + s], fill=255)
        for _ in range(14):
            a = rng.uniform(0, 2 * math.pi); r0 = size * 0.4; r1 = size * rng.uniform(0.8, 1.7)
            wdt = size * rng.uniform(0.04, 0.10)
            ca, sa = math.cos(a), math.sin(a)
            nx, ny = -sa * wdt, ca * wdt
            p0 = (cx + ca * r0, cy + sa * r0); p1 = (cx + ca * r1, cy + sa * r1)
            d.polygon([(p0[0] + nx, p0[1] + ny), (p1[0], p1[1]), (p0[0] - nx, p0[1] - ny)], fill=255)
            s = wdt * rng.uniform(0.8, 1.6)
            d.ellipse([p1[0] - s, p1[1] - s, p1[0] + s, p1[1] + s], fill=255)
        for _ in range(16):
            a = rng.uniform(0, 2 * math.pi); r = size * rng.uniform(0.9, 2.2); s = size * rng.uniform(0.02, 0.07)
            px, py = cx + math.cos(a) * r, cy + math.sin(a) * r
            d.ellipse([px - s, py - s, px + s, py + s], fill=255)
    return smooth(arr(im), 1.5 * SS)


def _boards(c, w, h, cx, cy):
    """Two crossed skateboards seen from below (deck, trucks, wheels)."""
    L, hw = 820.0 * SS, 64.0 * SS
    for ang in (math.radians(32), math.radians(-32)):
        deck = poly_mask(w, h, [stadium(cx, cy, L, hw, ang)])
        parts = np.zeros((h, w), F)
        trucks = []; wheels = []
        for s in (-1, 1):
            ay = s * L * 0.33
            trucks.append(rot_pts([(-hw * 1.45, ay - 14 * SS), (hw * 1.45, ay - 14 * SS), (hw * 1.45, ay + 14 * SS),
                                   (-hw * 1.45, ay + 14 * SS)], cx, cy, ang))
            trucks.append(rot_pts([(-hw * 0.45, ay - 30 * SS), (hw * 0.45, ay - 30 * SS), (hw * 0.45, ay + 30 * SS),
                                   (-hw * 0.45, ay + 30 * SS)], cx, cy, ang))
            for sx in (-1, 1):
                wx, wy = rot_pts([(sx * hw * 1.45, ay)], cx, cy, ang)[0]
                wheels.append((wx, wy))
        tm = poly_mask(w, h, trucks)
        r = 24.0 * SS
        wm = poly_mask(w, h, [], ellipses=[(x - r, y - r * 1.15, x + r, y + r * 1.15) for x, y in wheels])
        hub = poly_mask(w, h, [], ellipses=[(x - r * 0.38, y - r * 0.38, x + r * 0.38, y + r * 0.38) for x, y in wheels])
        sil = np.maximum(np.maximum(deck, tm), wm)
        paint(c, grow(sil, 7 * SS), INK)
        paint(c, deck, PURPLE)
        # a stripe along the deck and a lighter rim on one side
        stripe = poly_mask(w, h, [stadium(cx, cy, L * 0.86, hw * 0.30, ang)])
        paint(c, deck * (1 - shift(deck, int(-10 * SS * math.cos(ang)), int(-10 * SS * math.sin(ang)))), PURPLE_HI)
        paint(c, stripe, TOXIC)
        paint(c, grow(tm, 3 * SS), INK); paint(c, tm, GREY)
        paint(c, grow(wm, 3 * SS), INK); paint(c, wm, ACID); paint(c, hub, INK)


def _skull(c, w, h, cx, cy, R):
    """Bone skull, angry eyes, slime cap with drips."""
    cr = poly_mask(w, h, [], ellipses=[(cx - R, cy - 1.28 * R, cx + R, cy + 0.72 * R)])
    cheeks = poly_mask(w, h, [[(cx - 0.93 * R, cy - 0.15 * R), (cx + 0.93 * R, cy - 0.15 * R),
                               (cx + 0.86 * R, cy + 0.40 * R), (cx + 0.62 * R, cy + 0.66 * R),
                               (cx - 0.62 * R, cy + 0.66 * R), (cx - 0.86 * R, cy + 0.40 * R)]])
    jaw = poly_mask(w, h, [[(cx - 0.58 * R, cy + 0.45 * R), (cx + 0.58 * R, cy + 0.45 * R),
                            (cx + 0.55 * R, cy + 1.00 * R), (cx + 0.32 * R, cy + 1.16 * R),
                            (cx - 0.32 * R, cy + 1.16 * R), (cx - 0.55 * R, cy + 1.00 * R)]])
    skull = smooth(np.maximum(np.maximum(cr, cheeks), jaw), 6 * SS)
    # temple notches between cranium and cheekbones
    notch = poly_mask(w, h, [], ellipses=[(cx - 1.08 * R, cy + 0.22 * R, cx - 0.80 * R, cy + 0.62 * R),
                                          (cx + 0.80 * R, cy + 0.22 * R, cx + 1.08 * R, cy + 0.62 * R)])
    skull = skull * (1 - notch)

    # slime cap: above a wavy line, a little wider than the crown, with drips
    xs = np.arange(w, dtype=F)[None, :]
    ys = np.arange(h, dtype=F)[:, None]
    wave = cy - 0.62 * R + 0.07 * R * np.sin((xs - cx) / R * 7.0 + 0.6) + 0.04 * R * np.sin((xs - cx) / R * 13.0)
    cap = grow(cr, 9 * SS) * (ys < wave)
    im = new_mask(w, h); d = ImageDraw.Draw(im)
    drips = [(-0.78, 0.10, 0.07), (-0.52, 0.34, 0.09), (-0.16, 0.12, 0.08), (0.06, 0.48, 0.10), (0.30, 0.18, 0.07),
             (0.56, 0.42, 0.085), (0.80, 0.05, 0.06)]
    for fx, ln, fw in drips:
        x = cx + fx * R; y0 = cy - 0.7 * R; y1 = cy - 0.62 * R + ln * R; hwid = fw * R
        d.rectangle([x - hwid * 0.75, y0, x + hwid * 0.75, y1], fill=255)
        d.ellipse([x - hwid, y1 - hwid, x + hwid, y1 + hwid], fill=255)
    dr = arr(im)
    slime = smooth(np.maximum(cap, dr * grow(skull, 6 * SS)), 3 * SS)
    # inner fillets where drips meet the cap
    slime = smooth(grow(slime, 5 * SS), 5 * SS)
    slime = np.minimum(slime, grow(np.maximum(cr, cheeks), 10 * SS))

    sil = np.maximum(skull, slime)
    paint(c, grow(sil, 14 * SS), INK)

    # bone with cel shading
    paint(c, skull, BONE)
    shade = skull * (1 - shift(skull, -26 * SS, -30 * SS))
    paint(c, smooth(shade, 2 * SS), BONE_SHADE)
    hi = poly_mask(w, h, [], ellipses=[(cx - 0.70 * R, cy - 0.55 * R, cx - 0.40 * R, cy - 0.25 * R)])
    paint(c, smooth(hi, 6 * SS) * skull, BONE_HI, 0.8)

    # cracks
    im = new_mask(w, h); d = ImageDraw.Draw(im)
    d.line([(cx + 0.30 * R, cy - 1.25 * R), (cx + 0.22 * R, cy - 0.95 * R), (cx + 0.40 * R, cy - 0.78 * R),
            (cx + 0.30 * R, cy - 0.52 * R)], fill=255, width=int(5 * SS), joint="curve")
    d.line([(cx + 0.40 * R, cy - 0.78 * R), (cx + 0.58 * R, cy - 0.70 * R)], fill=255, width=int(4 * SS))
    d.line([(cx - 0.86 * R, cy + 0.05 * R), (cx - 0.70 * R, cy + 0.18 * R), (cx - 0.74 * R, cy + 0.32 * R)],
           fill=255, width=int(4 * SS), joint="curve")
    paint(c, arr(im) * skull, INK)

    # eye sockets (angry brows), nose, mouth
    eyes = []
    for s in (-1, 1):
        eyes.append([(cx + s * 0.10 * R, cy - 0.10 * R), (cx + s * 0.40 * R, cy - 0.26 * R),
                     (cx + s * 0.74 * R, cy - 0.36 * R), (cx + s * 0.76 * R, cy + 0.05 * R),
                     (cx + s * 0.55 * R, cy + 0.26 * R), (cx + s * 0.28 * R, cy + 0.26 * R),
                     (cx + s * 0.12 * R, cy + 0.10 * R)])
    sock = smooth(poly_mask(w, h, eyes), 9 * SS)
    nose = smooth(poly_mask(w, h, [[(cx, cy + 0.20 * R), (cx + 0.16 * R, cy + 0.48 * R), (cx + 0.05 * R, cy + 0.50 * R),
                                    (cx, cy + 0.44 * R), (cx - 0.05 * R, cy + 0.50 * R),
                                    (cx - 0.16 * R, cy + 0.48 * R)]]), 4 * SS)
    paint(c, grow(sock, 3 * SS) * skull, BONE_SHADE)
    paint(c, sock, INK)
    paint(c, nose, INK)
    # glowing pupils
    gl = np.zeros((h, w), F)
    pups = []
    for s in (-1, 1):
        px, py = cx + s * 0.44 * R, cy - 0.02 * R
        pups.append((px, py))
        gl = np.maximum(gl, np.exp(-((xs - px) ** 2 + (ys - py) ** 2) / (2 * (0.16 * R) ** 2)))
    paint(c, gl * sock, TOXIC, 0.85)
    r1, r2 = 0.10 * R, 0.04 * R
    paint(c, poly_mask(w, h, [], ellipses=[(x - r1, y - r1, x + r1, y + r1) for x, y in pups]), TOXIC)
    paint(c, poly_mask(w, h, [], ellipses=[(x - r2 - 0.03 * R, y - r2 - 0.03 * R, x + r2 - 0.03 * R, y + r2 - 0.03 * R)
                                           for x, y in pups]), TOXIC_HI)

    mouth = smooth(poly_mask(w, h, [[(cx - 0.50 * R, cy + 0.60 * R), (cx + 0.50 * R, cy + 0.60 * R),
                                     (cx + 0.46 * R, cy + 0.98 * R), (cx - 0.46 * R, cy + 0.98 * R)]]), 4 * SS)
    paint(c, mouth, INK)
    teeth = []
    n = 6
    tw = 0.92 * R / n
    for i in range(n):
        x0 = cx - 0.46 * R + i * tw + 0.012 * R
        x1 = x0 + tw - 0.024 * R
        dip = 0.03 * R * (1 - abs(i - (n - 1) / 2) / n)
        teeth.append((x0, cy + 0.60 * R, x1, cy + 0.78 * R + dip))
        teeth.append((x0 + 0.01 * R, cy + 0.81 * R + dip, x1 - 0.01 * R, cy + 0.96 * R))
    im = new_mask(w, h); d = ImageDraw.Draw(im)
    for t in teeth:
        d.rounded_rectangle([float(v) for v in t], radius=0.035 * R, fill=255)
    tm = arr(im) * mouth
    paint(c, tm, BONE)
    paint(c, tm * (1 - shift(tm, -4 * SS, -7 * SS)), BONE_SHADE)

    # slime on top, with highlight and shadow
    paint(c, grow(slime, 6 * SS) * (1 - slime), INK)
    paint(c, slime, TOXIC)
    paint(c, smooth(slime * (1 - shift(slime, -14 * SS, -16 * SS)), 2 * SS), TOXIC_DARK)
    hl = slime * (1 - shift(slime, 9 * SS, 11 * SS))
    hl = hl * shift(slime, -5 * SS, -5 * SS)
    paint(c, smooth(hl, 1.5 * SS), TOXIC_HI)
    # glints on the drip ends
    gli = []
    for fx, ln, fw in drips:
        x = cx + fx * R - fw * R * 0.35; y = cy - 0.62 * R + ln * R - fw * R * 0.25; r = fw * R * 0.28
        gli.append((x - r, y - r, x + r, y + r))
    paint(c, poly_mask(w, h, [], ellipses=gli) * slime, BONE_HI)


def _drops(c, w, h, items):
    """Falling slime drops (teardrop shapes)."""
    polys, ells = [], []
    for x, y, r in items:
        polys.append([(x, y - r * 2.6), (x + r * 0.92, y - r * 0.3), (x - r * 0.92, y - r * 0.3)])
        ells.append((x - r, y - r, x + r, y + r))
    m = smooth(poly_mask(w, h, polys, ells), 1.5 * SS)
    paint(c, grow(m, 5 * SS), INK)
    paint(c, m, TOXIC)
    gl = [(x - r * 0.55, y - r * 0.45, x - r * 0.15, y - r * 0.05) for x, y, r in items]
    paint(c, poly_mask(w, h, [], gl) * m, TOXIC_HI)


def _lettering(c, w, h, y_top, y_bottom):
    """'DEADSK8' along the board, reading upwards (bottom to top), letters' tops facing the left edge."""
    text = "DEADSK8"
    length = y_bottom - y_top           # along the board
    across = w                          # the text canvas is (across rows, length cols) before turning
    cap = 188.0 * SS
    gap = 10.0 * SS
    tl = text_length(text, cap, gap) + cap * 0.12
    x0 = (length - tl) / 2.0
    y0 = (across - cap) / 2.0 + 4 * SS
    m = text_mask(text, int(length), int(across), x0, y0, cap, gap, slant=0.12)
    # extrusion towards bottom right of the text (towards the board's right edge and tail after turning)
    ext = m.copy()
    k = 1
    while k < 16 * SS:                   # diagonal smear over 0..31 px by doubling steps
        ext = np.maximum(ext, shift(ext, -k, k))
        k *= 2
    body = np.maximum(m, ext)
    tc = np.zeros((int(across), int(length), 3), F)
    tmask = np.zeros((int(across), int(length)), F)
    outer = grow(body, 22 * SS)
    mid = grow(body, 12 * SS)
    # build the text layer as colour + coverage
    def lay(mm, cc):
        paint(tc, mm, cc)
        np.maximum(tmask, mm, out=tmask)
    lay(outer, INK)
    lay(mid * (1 - grow(body, 5 * SS) * 0) , BONE)
    lay(grow(body, 6 * SS), INK)
    lay(ext * (1 - m), TOXIC_DARK)
    # face: acid yellow at the top of the letters to toxic green at the bottom
    yy = np.arange(int(across), dtype=F)[:, None]
    t = np.clip((yy - y0) / cap, 0, 1)
    grad = col(ACID)[None, None] * (1 - t[..., None]) + col(TOXIC)[None, None] * t[..., None]
    grad = np.ascontiguousarray(np.broadcast_to(grad, tc.shape))
    lay(m, grad)
    # a thin inner highlight along the upper-left of each stroke
    hl = m * (1 - shift(m, 5 * SS, 5 * SS))
    lay(hl, (255, 255, 220))
    # halftone shade in the lower part of the face
    xx = np.arange(int(length), dtype=F)[None, :]
    pitch = 9.0 * SS
    du = xx / pitch - np.floor(xx / pitch) - 0.5; dv = yy / pitch - np.floor(yy / pitch) - 0.5
    dist = np.sqrt(du * du + dv * dv) * pitch
    rad = np.clip((t - 0.55) / 0.45, 0, 1) * pitch * 0.42
    dots = np.clip(rad - dist + 0.5, 0, 1) * m
    lay(dots, TOXIC_DARK)
    # turn: text's left (start) to the picture's bottom
    tc = np.rot90(tc, 1); tmask = np.rot90(tmask, 1)
    region = c[y_top:y_top + int(length), :]
    m3 = tmask[..., None]
    region[:] = region * (1 - m3) + tc * m3


def _tip_bands(c, w, h):
    """Thin stripes towards nose and tail (decoration only, may be cut)."""
    for yc, s in ((int(0.135 * h), 1), (int(0.885 * h), -1)):
        for i, (th, cc) in enumerate(((10, TOXIC), (5, ACID), (3, BONE))):
            y = yc + s * i * 16 * SS
            m = np.zeros((h, w), F)
            m[y - th * SS // 2: y + th * SS // 2 + 1, :] = 1.0
            paint(c, m, cc)


def _hazard(c, w, h, cx, cy, r):
    """A small three-blade toxic sign (decoration for the tips)."""
    polys = []
    for k in range(3):
        a0 = math.radians(-90 + k * 120 - 30); a1 = math.radians(-90 + k * 120 + 30)
        pts = [(cx + math.cos(a0 + (a1 - a0) * i / 12) * r, cy + math.sin(a0 + (a1 - a0) * i / 12) * r) for i in range(13)]
        pts += [(cx + math.cos(a1 - (a1 - a0) * i / 12) * r * 0.32, cy + math.sin(a1 - (a1 - a0) * i / 12) * r * 0.32)
                for i in range(13)]
        polys.append(pts)
    m = poly_mask(w, h, polys, [(cx - r * 0.18, cy - r * 0.18, cx + r * 0.18, cy + r * 0.18)])
    ring = poly_mask(w, h, [], [(cx - r * 1.18, cy - r * 1.18, cx + r * 1.18, cy + r * 1.18)],
                     cut_ellipses=[(cx - r * 1.04, cy - r * 1.04, cx + r * 1.04, cy + r * 1.04)])
    paint(c, grow(np.maximum(m, ring), 4 * SS), INK)
    paint(c, m, ACID)
    paint(c, ring, ACID)


def default_picture():
    """The default deck graphic: uint8 (2048, 512, 3), row 0 = nose."""
    w, h = DECK_W * SS, DECK_H * SS
    rng = np.random.default_rng(20261214)
    scx, scy = w / 2.0, 640.0 * SS
    c = _background(w, h, scx, scy)
    spl = _splatter(w, h, rng, [(0.20 * w, 0.20 * h, 110 * SS), (0.80 * w, 0.43 * h, 95 * SS),
                                (0.16 * w, 0.50 * h, 70 * SS), (0.84 * w, 0.78 * h, 80 * SS)])
    paint(c, spl, TOXIC_DARK, 0.85)
    _tip_bands(c, w, h)
    # the parts below draw into windows of the canvas (views), which keeps the work small
    for yc in (0.09 * h, 0.93 * h):
        y0 = int(yc - 90 * SS)
        _hazard(c[y0:y0 + 180 * SS], w, 180 * SS, w / 2.0, yc - y0, 46 * SS)
    y0, y1 = 250 * SS, 1100 * SS
    _boards(c[y0:y1], w, y1 - y0, scx, scy + 30 * SS - y0)
    _skull(c[y0:y1], w, y1 - y0, scx, scy - y0, 168.0 * SS)
    _lettering(c, w, h, int(985 * SS), int(1795 * SS))
    _drops(c, w, h, [(0.46 * w, 900 * SS, 9 * SS), (0.55 * w, 945 * SS, 6 * SS)])
    img = Image.fromarray(np.clip(np.rint(c * 255.0), 0, 255).astype(np.uint8), "RGB")
    img = img.resize((DECK_W, DECK_H), Image.LANCZOS)
    return np.asarray(img).copy()


# ---------------------------------------------------------------- orientation test pictures

def _test_picture(W, H):
    s = 2
    w, h = W * s, H * s
    im = Image.new("RGB", (w, h), (0, 0, 0))
    d = ImageDraw.Draw(im)
    quad = {(0, 0): (150, 40, 40), (1, 0): (40, 70, 160), (0, 1): (40, 130, 60), (1, 1): (150, 120, 30)}
    for (qx, qy), cc in quad.items():
        d.rectangle([qx * w // 2, qy * h // 2, (qx + 1) * w // 2, (qy + 1) * h // 2], fill=cc)
    # grid every 10 %, the halves thicker
    for i in range(1, 10):
        x = w * i / 10; y = h * i / 10
        wd = 3 * s if i == 5 else 1 * s
        d.line([(x, 0), (x, h)], fill=(220, 220, 220), width=wd)
        d.line([(0, y), (w, y)], fill=(220, 220, 220), width=wd)
    # centre cross
    cx, cy = w / 2, h / 2; r = min(w, h) * 0.08
    d.line([(cx - r, cy), (cx + r, cy)], fill=(255, 255, 255), width=6 * s)
    d.line([(cx, cy - r), (cx, cy + r)], fill=(255, 255, 255), width=6 * s)
    d.ellipse([cx - r * 0.5, cy - r * 0.5, cx + r * 0.5, cy + r * 0.5], outline=(255, 255, 255), width=3 * s)
    # arrow to the top, "TOP" under its head
    ah = min(w, h) * 0.20
    top = h * 0.05
    d.polygon([(cx, top), (cx + ah * 0.6, top + ah), (cx + ah * 0.22, top + ah), (cx + ah * 0.22, cy - r * 1.4),
               (cx - ah * 0.22, cy - r * 1.4), (cx - ah * 0.22, top + ah), (cx - ah * 0.6, top + ah)],
              fill=(255, 255, 255), outline=(0, 0, 0), width=2 * s)
    size = min(w, h) * 0.09
    tl = strokes_length("TOP", size)
    tx, ty = cx + ah * 0.75, top + ah * 0.55 - size / 2      # right of the arrow head
    d.rectangle([tx - size * 0.2, ty - size * 0.2, tx + tl + size * 0.2, ty + size * 1.2], fill=(0, 0, 0))
    draw_strokes(d, "TOP", tx, ty, size, size * 0.16, (255, 255, 0))
    # L left, R right (lower half, so they are clear of the arrow)
    size = min(w, h) * 0.18
    for ch, fx in (("L", 0.25), ("R", 0.75)):
        x = w * fx - size * 0.35; y = h * 0.70 - size / 2
        draw_strokes(d, ch, x, y, size, size * 0.17, (0, 0, 0))
        draw_strokes(d, ch, x - 2 * s, y - 2 * s, size, size * 0.13, (255, 255, 255))
    # frame
    fw = 5 * s
    d.rectangle([0, 0, w - 1, h - 1], outline=(255, 0, 255), width=fw)
    d.rectangle([fw, fw, w - 1 - fw, h - 1 - fw], outline=(0, 255, 255), width=2 * s)
    im = im.resize((W, H), Image.LANCZOS)
    return np.asarray(im).copy()


def test_pictures():
    return {"Deck_1.png": _test_picture(600, 1800), "Deck_2.jpg": _test_picture(1800, 700)}


def main(argv):
    if not argv or argv[0].startswith("-"):
        print(__doc__); return 2
    out = argv[0]
    os.makedirs(out, exist_ok=True)
    files = []
    p = os.path.join(out, "T_DS_DeckDefault.png")
    Image.fromarray(default_picture(), "RGB").save(p, optimize=False, compress_level=6)
    files.append(p)
    if "--test" in argv[1:]:
        for name, a in test_pictures().items():
            p = os.path.join(out, name)
            if name.endswith(".jpg"):
                Image.fromarray(a, "RGB").save(p, quality=92)
            else:
                Image.fromarray(a, "RGB").save(p)
            files.append(p)
    print("DECK OK %d files" % len(files))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
