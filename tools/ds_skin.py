#!/usr/bin/env python3
"""Paints the board's textures from numbers (numpy + PIL, fixed seeds; nothing is taken from any picture or any game's files): per slot
of names.TEX_SLOTS a set T_DS_<Slot>_D (base colour, sRGB), _N (normal, DirectX green as the engine wants it), _M (R occlusion,
G roughness, B metallic, linear).
- Grip (1024, tiles every model.GRIP_TILE): fine sandpaper grain on a neutral light grey whose mean linear value is names.GRIP_TONE
  (M_DS_Grip multiplies by GripColor / GRIP_TONE, so GripColor is the grip's colour).
- Wood (512): v 0..model.WOOD_BAND_V the edge band (seven maple plies across, v by depth from the underside, one dark middle ply,
  thin glue lines; tiles along u); above it plain maple with its grain (since stage 2 unused: the underside has its own slot Deck).
- Metal (512, an atlas, see model.METAL_CELLS): neutral cast aluminium (satin, nicked edges), the hanger's ground underside, bright
  steel. Wheel (512, u around, v across the profile): matt ivory urethane, the tread a
  little scuffed. Bush (512): smooth orange-red urethane.
Usage: ds_skin.py <outdir> [--small]   (--small: quarter size, for quick looks)"""
import os, sys
import numpy as np
from PIL import Image

W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(W, "scripts"))
from deadsk8 import model as M, names as N

F = np.float32


def srgb(lin):
    lin = np.clip(lin, 0.0, 1.0)
    return np.where(lin <= 0.0031308, lin * 12.92, 1.055 * np.power(lin, 1.0 / 2.4) - 0.055)


def save(path, arr):
    """arr: float 0..1, (rows, cols, 3), row 0 = v 0 (the bottom of the picture)."""
    a = np.clip(np.rint(np.asarray(arr)[::-1] * 255.0), 0, 255).astype(np.uint8)
    Image.fromarray(a, "RGB").save(path, optimize=False, compress_level=6)


def noise(shape, scale, seed, aniso=1.0):
    """Tileable noise 0..1: white noise filtered in frequency space; scale = feature size in texels, aniso < 1 stretches it along u."""
    rng = np.random.default_rng(seed)
    f = np.fft.rfft2(rng.standard_normal(shape).astype(F))
    ky = np.fft.fftfreq(shape[0])[:, None]; kx = np.fft.rfftfreq(shape[1])[None, :]
    k2 = (ky * scale) ** 2 + (kx * scale / aniso) ** 2
    n = np.fft.irfft2(f * np.exp(-k2 * 18.0), s=shape).astype(F)
    n -= n.min(); return n / max(float(n.max()), 1e-9)


def step(x, a, b):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def normal_map(height, mu, mv, strength=1.0):
    """Normal map (DirectX green) of a height field in metres; mu / mv = metres per texel along u / v."""
    du = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) / (2.0 * mu)
    dv = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) / (2.0 * mv)
    nx, ny = -du * strength, -dv * strength
    ln = np.sqrt(nx * nx + ny * ny + 1.0)
    return np.stack([nx / ln * 0.5 + 0.5, -ny / ln * 0.5 + 0.5, 1.0 / ln * 0.5 + 0.5], axis=2).astype(F)


def pack(occ, rough, metal):
    return np.stack([np.clip(occ, 0.0, 1.0), np.clip(rough, 0.04, 1.0), np.clip(metal, 0.0, 1.0)], axis=2).astype(F)


def grip(q):
    n = 1024 // q; px = M.GRIP_TILE / n
    g1 = noise((n, n), 0.9, 101); g2 = noise((n, n), 2.2, 102); big = noise((n, n), 160.0 / q, 103)
    grain = np.clip((g1 - 0.5) * 2.2 + (g2 - 0.5) * 1.2, -1.0, 1.0)              # sharp grit over a softer bed
    tips = step(grain, 0.35, 0.8)                                                  # the grit's tips catch light
    pits = step(-grain, 0.30, 0.8)
    v = 1.0 + 0.16 * tips - 0.30 * pits + 0.05 * (big - 0.5)
    L = v / float(v.mean()) * N.GRIP_TONE                                         # mean linear value = GRIP_TONE
    d = np.repeat(srgb(L)[..., None], 3, axis=2)
    h = (grain * 0.00012 + (g2 - 0.5) * 0.00006).astype(F)
    rough = 0.86 - 0.18 * tips + 0.05 * pits
    return d, normal_map(h, px, px), pack(1.0 - 0.28 * pits, rough, np.zeros_like(rough))


MAPLE = (0.83, 0.68, 0.47)              # sRGB
MAPLE_EDGE = [(0.84, 0.70, 0.50), (0.80, 0.65, 0.44), (0.86, 0.73, 0.53), (0.23, 0.13, 0.08), (0.85, 0.71, 0.50), (0.81, 0.66, 0.45), (0.85, 0.71, 0.51)]
GLUE = (0.42, 0.32, 0.22)


def wood(q):
    n = 512 // q
    d = np.zeros((n, n, 3), F); h = np.zeros((n, n), F); rough = np.zeros((n, n), F); occ = np.ones((n, n), F)
    band = int(round(n * M.WOOD_BAND_V))
    # the underside: maple veneer, grain along the board (u), a satin finish
    vv = n - band
    gr = noise((vv, n), 2.0, 201, aniso=0.04); fl = noise((vv, n), 14.0, 202, aniso=0.15); bl = noise((vv, n), 60.0 / q, 203)
    lines = step(gr, 0.62, 0.85)
    col = np.asarray(MAPLE, F) * (0.93 + 0.10 * bl + 0.05 * fl)[..., None]
    col = col * (1.0 - 0.13 * lines)[..., None]
    col[..., 2] *= (1.0 - 0.06 * lines)
    d[band:] = col; rough[band:] = 0.55 + 0.08 * fl; h[band:] = (gr - 0.5) * 0.00004
    # the edge band: seven plies stacked from the underside (v 0) to the top (v band), tiling along u
    v = (np.arange(band, dtype=F) + 0.5) / band                     # 0 bottom .. 1 top
    ply = np.minimum((v * M.PLIES).astype(int), M.PLIES - 1)
    edge_g = noise((band, n), 1.5, 211, aniso=0.05); edge_b = noise((band, n), 6.0, 212, aniso=0.2)
    col = np.asarray(MAPLE_EDGE, F)[ply][:, None, :] * (0.92 + 0.10 * edge_g + 0.05 * edge_b)[..., None]
    frac = v * M.PLIES - ply                                        # 0..1 within a ply
    glue = (1.0 - step(np.minimum(frac, 1.0 - frac), 0.0, 0.09))[:, None]       # a thin dark line between two plies ...
    glue[(v < 0.5 / M.PLIES) | (v > 1.0 - 0.5 / M.PLIES)] *= 0.0                # ... none on the outer faces
    glue = np.broadcast_to(glue, (band, n))
    col = col + (np.asarray(GLUE, F) - col) * (glue * 0.6)[..., None]
    d[:band] = col; rough[:band] = 0.70 + 0.06 * edge_b; h[:band] = -glue * 0.00008 + (edge_g - 0.5) * 0.00003
    occ[:band] = 1.0 - 0.2 * glue
    mu = M.LENGTH / n; mv = M.WIDTH / max(vv, 1)
    return d, normal_map(h, mu, mv), pack(occ, rough, np.zeros_like(rough))


CAST, WORN, STEEL = (0.70, 0.70, 0.70), (0.86, 0.86, 0.85), (0.82, 0.82, 0.82)    # sRGB, neutral (no blue tint)


def metal(q):
    """The atlas of model.METAL_CELLS: cast aluminium (satin, slightly mottled, a few bright nicks where edges got knocked), the
    hanger's underside ground bright (scratched across, along u = the board's length), steel (bright, finely brushed)."""
    n = 512 // q; px = M.METAL_SPAN / (M.METAL_CELL * n)
    uu, vv = np.meshgrid((np.arange(n, dtype=F) + 0.5) / n, (np.arange(n, dtype=F) + 0.5) / n)
    steel = uu >= 0.5; worn = (uu < 0.5) & (vv >= 0.5); cast = ~steel & ~worn
    fine = noise((n, n), 1.0, 301); mott = noise((n, n), 40.0 / q, 302); br = noise((n, n), 1.2, 303, aniso=0.03)
    nick_a = noise((n, n), 1.0, 304, aniso=0.08); nick_b = noise((n, n), 1.0, 305, aniso=12.0); spots = noise((n, n), 18.0 / q, 306)
    nicks = np.maximum(step(nick_a, 0.80, 0.90), step(nick_b, 0.80, 0.90)) * step(spots, 0.62, 0.75)     # short scratches in patches
    grind = step(noise((n, n), 1.0, 307, aniso=0.02), 0.55, 0.85); gpatch = noise((n, n), 30.0 / q, 308)
    d = np.zeros((n, n, 3), F); rough = np.zeros((n, n), F); met = np.zeros((n, n), F); occ = np.ones((n, n), F); h = np.zeros((n, n), F)
    # cast aluminium: satin, mottled, nicks brighter and smoother
    k = (0.93 + 0.06 * fine + 0.07 * (mott - 0.5))[..., None]
    c = np.asarray(CAST, F) * k + (np.asarray(WORN, F) - np.asarray(CAST, F)) * (0.8 * nicks)[..., None]
    d[cast] = c[cast]; rough[cast] = (0.50 + 0.10 * (mott - 0.5) + 0.06 * fine - 0.20 * nicks)[cast]; met[cast] = 0.85
    occ[cast] = (1.0 - 0.10 * step(mott, 0.35, 0.1))[cast]; h[cast] = ((fine - 0.5) * 0.00002 - nicks * 0.00003)[cast]
    # the ground underside: bright, scratched across, a little uneven
    c = np.asarray(WORN, F) * (0.90 + 0.10 * grind + 0.05 * (gpatch - 0.5))[..., None]
    d[worn] = c[worn]; rough[worn] = (0.30 - 0.08 * grind + 0.08 * gpatch)[worn]; met[worn] = 1.0; h[worn] = (-grind * 0.00003)[worn]
    # steel: bright, finely brushed
    c = np.asarray(STEEL, F) * (0.95 + 0.05 * br)[..., None]
    d[steel] = c[steel]; rough[steel] = (0.24 + 0.06 * br)[steel]; met[steel] = 1.0; h[steel] = ((br - 0.5) * 0.00001)[steel]
    return np.clip(d, 0, 1), normal_map(h, px, px), pack(occ, rough, met)


def wheel(q):
    n = 512 // q
    v = (np.arange(n, dtype=F) + 0.5) / n
    a = noise((n, n), 3.0, 401); b = noise((n, n), 30.0 / q, 402, aniso=0.3); c = noise((n, n), 1.0, 403, aniso=0.05)
    # where the profile is the tread: about the middle third of v (the profile runs from recess over the tread to recess)
    prof = M.wheel_profile(); ln = np.concatenate([[0.0], np.cumsum([np.hypot(p1[0] - p0[0], p1[1] - p0[1]) for p0, p1 in zip(prof, prof[1:])])])
    ln /= ln[-1]
    ta, tb = ln[[i for i, (aa, rr) in enumerate(prof) if abs(aa) <= M.WHEEL_W / 2.0 - M.WHEEL_EDGE_R + 1e-9][0]], \
        ln[[i for i, (aa, rr) in enumerate(prof) if abs(aa) <= M.WHEEL_W / 2.0 - M.WHEEL_EDGE_R + 1e-9][-1]]
    tread = (step(v, ta - 0.02, ta + 0.02) * (1.0 - step(v, tb - 0.02, tb + 0.02)))[:, None]
    ivory = np.asarray((0.90, 0.86, 0.74), F)
    d = ivory * (0.96 + 0.04 * a)[..., None] * (1.0 - tread * (0.05 + 0.05 * b))[..., None] * (1.0 - 0.05 * tread * step(c, 0.6, 0.9))[..., None]
    rough = 0.72 + 0.06 * a + tread * 0.10
    h = (a - 0.5) * 0.00002 + tread * (c - 0.5) * 0.00003
    return np.clip(d, 0, 1), normal_map(h, 0.166 / n, 0.06 / n), pack(np.ones((n, n), F), rough, np.zeros((n, n), F))


def bush(q):
    n = 512 // q; px = TILE_METAL / n
    a = noise((n, n), 3.0, 501); b = noise((n, n), 40.0 / q, 502)
    d = np.asarray((0.88, 0.27, 0.07), F) * (0.95 + 0.05 * a + 0.04 * b)[..., None]
    return np.clip(d, 0, 1), normal_map((a - 0.5) * 0.00001, px, px), pack(np.ones((n, n), F), 0.42 + 0.06 * b, np.zeros((n, n), F))


TILE_METAL = 0.08                       # ds_board.TILE: the bushings are box projected, one repeat every 8 cm
PAINT = {"Grip": grip, "Wood": wood, "Metal": metal, "Wheel": wheel, "Bush": bush}


def main(out, q=1):
    os.makedirs(out, exist_ok=True)
    made = []
    for slot in N.TEX_SLOTS:
        d, nrm, m = PAINT[slot](q)
        for kind, arr in (("D", d), ("N", nrm), ("M", m)):
            name = N.tex_name(slot, kind); save(os.path.join(out, name + ".png"), arr); made.append(name)
    if made != [t for t, _ in N.TEXTURES]: raise SystemExit("painted %s, names.TEXTURES says %s" % (made, [t for t, _ in N.TEXTURES]))
    print("SKIN OK %d" % len(made))


if __name__ == "__main__":
    main(sys.argv[1], 4 if "--small" in sys.argv else 1)
