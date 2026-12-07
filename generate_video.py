#!/usr/bin/env python3
"""Astral Age Sprint — generate the pilot video end to end.

Renders a 60-second vertical video (720x1280, 24 fps) for the 80s New Age
space magic fantasy series "Astral Age": a hooded traveller crosses a nebula
sky, a sigil portal, a crystal cavern, chrome geometry, casts a spell, reads
a constellation, faces a ringed planet, and ends holding a small star.

Everything is drawn from scratch with PIL + numpy: no borrowed footage, art,
music or characters. The soundtrack is synthesized here too (additive sine
pads + bell plucks, written to a WAV and encoded as AAC by ffmpeg).

Usage: python3 generate_video.py   (writes video.mp4 next to this script)
Requires: ffmpeg + ffprobe on PATH, PIL, numpy.
"""
import math
import os
import random
import struct
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
W, H = 720, 1280
FPS = 24
DUR = 60.0
NFRAMES = int(FPS * DUR)
SHOT = DUR / 8.0  # 7.5 s per shot, so each of the 8 keyframes lands mid-shot
OUT = os.path.join(HERE, "video.mp4")
AUDIO_WAV = os.path.join(HERE, "_audio.wav")

rng = random.Random(19860711)  # fixed seed: the video is deterministic

# ---------------------------------------------------------------- helpers

def vgrad(top, bottom, height=H, width=W):
    """Vertical RGB gradient as a numpy array -> PIL image."""
    t = np.linspace(0, 1, height, dtype=np.float32)[:, None, None]
    top_a = np.array(top, dtype=np.float32)
    bot_a = np.array(bottom, dtype=np.float32)
    arr = (top_a * (1 - t) + bot_a * t).astype(np.uint8)
    arr = np.repeat(arr, width, axis=1)
    return Image.fromarray(arr, "RGB")


def add_nebula(img, cx, cy, rx, ry, color, peak=90):
    """Soft elliptical colour cloud blended onto img (numpy, additive-ish)."""
    arr = np.asarray(img).astype(np.float32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2
    fall = np.clip(1 - d, 0, 1) ** 2
    for ch in range(3):
        arr[:, :, ch] = np.clip(
            arr[:, :, ch] + fall * color[ch] * (peak / 255.0), 0, 255)
    return Image.fromarray(arr.astype(np.uint8), "RGB")


def glow(img, cx, cy, r, color, alpha=160):
    """Soft radial glow: blurred disc on a padded layer (no square edge)."""
    blur = max(2, r / 4)
    pad = int(blur * 2) + 4
    s = int(r * 2) + 2 * pad
    layer = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse([pad, pad, s - pad, s - pad], fill=color + (alpha,))
    layer = layer.filter(ImageFilter.GaussianBlur(blur))
    img.alpha_composite(layer, (int(cx - s / 2), int(cy - s / 2)))
    return img


def grad_poly(img, points, top_color, bottom_color):
    """Polygon filled with a vertical gradient (opaque)."""
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    x0, x1 = max(0, int(min(xs))), min(W, int(max(xs)) + 1)
    y0, y1 = max(0, int(min(ys))), min(H, int(max(ys)) + 1)
    if x1 <= x0 or y1 <= y0:
        return img
    grad = vgrad(top_color, bottom_color, height=y1 - y0, width=x1 - x0)
    mask = Image.new("L", (x1 - x0, y1 - y0), 0)
    md = ImageDraw.Draw(mask)
    md.polygon([(x - x0, y - y0) for x, y in points], fill=255)
    img.paste(grad, (x0, y0), mask)
    return img


def make_stars(n, ymax=None, seed=0):
    """Precomputed star field: (x, y, radius, phase, speed)."""
    r = random.Random(seed)
    ymax = ymax if ymax is not None else H
    return [(r.uniform(0, W), r.uniform(0, ymax), r.uniform(0.7, 2.1),
             r.uniform(0, 6.28), r.uniform(0.4, 1.4)) for _ in range(n)]


def draw_stars(img, stars, t, base_alpha=200):
    """Twinkling stars onto an RGBA image."""
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for x, y, rad, ph, sp in stars:
        a = int(base_alpha * (0.45 + 0.55 * (0.5 + 0.5 * math.sin(t * sp + ph))))
        d.ellipse([x - rad, y - rad, x + rad, y + rad],
                  fill=(255, 255, 240, max(0, min(255, a))))
    img.alpha_composite(ov)
    return img


def draw_traveller(img, x, y, s=1.0, staff=True, arm_up=False):
    """Hooded traveller silhouette, feet at (x, y), height ~ 230*s px."""
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    dark = (12, 9, 34, 255)
    rim = (150, 110, 255, 160)
    # cloak
    d.polygon([(x - 30 * s, y), (x + 30 * s, y),
               (x + 17 * s, y - 150 * s), (x - 17 * s, y - 150 * s)], fill=dark)
    # hood
    d.ellipse([x - 23 * s, y - 196 * s, x + 23 * s, y - 150 * s], fill=dark)
    # face shadow
    d.ellipse([x - 12 * s, y - 188 * s, x + 12 * s, y - 162 * s],
              fill=(4, 3, 14, 255))
    # rim light on the cloak's left edge
    d.line([(x - 28 * s, y - 6 * s), (x - 16 * s, y - 148 * s)],
           fill=rim, width=max(2, int(3 * s)))
    if staff:
        sx = x + 34 * s
        d.line([(sx, y), (sx + 5 * s, y - 205 * s)], fill=dark,
               width=max(3, int(5 * s)))
    if arm_up:
        d.line([(x + 14 * s, y - 140 * s), (x + 52 * s, y - 205 * s)],
               fill=dark, width=max(3, int(6 * s)))
    img.alpha_composite(ov)
    return img


def hill(img, y_base, amp, color=(8, 6, 22)):
    """Dark rolling hill across the bottom of the frame."""
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    pts = [(0, H), (0, y_base)]
    for x in range(0, W + 1, 20):
        pts.append((x, y_base - amp * math.sin(x / W * math.pi * 1.6 + 0.4)))
    pts.append((W, y_base))
    pts.append((W, H))
    d.polygon(pts, fill=color + (255,))
    img.alpha_composite(ov)
    return img

# ---------------------------------------------------------------- shots
# Each shot returns an RGBA frame for local time t in [0, SHOT).
# Bases are precomputed once per shot; per-frame work is overlays + motion.

def base_sky(top, bottom, nebulas, n_stars=220, seed=1):
    img = vgrad(top, bottom).convert("RGBA")
    for (cx, cy, rx, ry, col, peak) in nebulas:
        img = add_nebula(img.convert("RGB"), cx, cy, rx, ry, col, peak).convert("RGBA")
    return img, make_stars(n_stars, ymax=int(H * 0.85), seed=seed)


def shot1(t, base, stars):
    """Opening: hooded traveller on a hill under a huge nebula sky."""
    img = base.copy()
    img = draw_stars(img, stars, t)
    pulse = 0.75 + 0.25 * math.sin(t * 0.9)
    glow(img, 360, 420, 300, (255, 120, 200), alpha=int(70 * pulse))
    glow(img, 150, 250, 180, (120, 80, 255), alpha=60)
    img = hill(img, 1050, 60)
    img = draw_traveller(img, 360, 1065, s=1.3)
    # one slow shooting star
    st = t / SHOT
    if 0.25 < st < 0.6:
        p = (st - 0.25) / 0.35
        x, y = 120 + p * 420, 180 + p * 150
        d = ImageDraw.Draw(img)
        d.line([(x, y), (x - 70, y - 28)], fill=(255, 255, 255, 220), width=3)
        glow(img, x, y, 26, (255, 255, 255), alpha=120)
    return img


def shot2(t, base, stars):
    """The sigil portal: glowing rune circle on the ground, traveller walks in."""
    img = base.copy()
    img = draw_stars(img, stars, t)
    img = hill(img, 1120, 40)
    cx, cy = 360, 1080
    pulse = 0.7 + 0.3 * math.sin(t * 2.2)
    glow(img, cx, cy - 60, 260, (80, 255, 220), alpha=int(90 * pulse))
    d = ImageDraw.Draw(img)
    # portal rings, drawn as flat ellipses on the ground
    for k, (rw, rh, col, wd) in enumerate([
            (300, 78, (120, 255, 220, 220), 5),
            (220, 56, (255, 220, 120, 200), 4),
            (140, 36, (200, 140, 255, 220), 4)]):
        d.ellipse([cx - rw, cy - rh, cx + rw, cy + rh], outline=col, width=wd)
    # rune ticks around the outer ring
    for i in range(16):
        a = i / 16 * 2 * math.pi + t * 0.15
        x0 = cx + 300 * math.cos(a)
        y0 = cy + 78 * math.sin(a)
        x1 = cx + 330 * math.cos(a)
        y1 = cy + 86 * math.sin(a)
        d.line([(x0, y0), (x1, y1)], fill=(140, 255, 225, 180), width=3)
    # traveller walks from the left toward the portal
    p = min(1.0, t / (SHOT * 0.8))
    tx = 110 + p * 190
    img = draw_traveller(img, tx, 1095, s=1.0)
    return img


def shot3(t, base, stars):
    """Crystal cavern: glowing crystals, traveller small among them."""
    img = base.copy()
    img = draw_stars(img, stars, t, base_alpha=120)
    # floor glow
    glow(img, 360, 1150, 320, (60, 200, 255), alpha=70)
    crystals = [
        (90, 1180, 150, 560, (40, 220, 255), (180, 120, 255)),
        (230, 1180, 110, 420, (120, 255, 220), (60, 160, 255)),
        (420, 1180, 170, 640, (200, 120, 255), (80, 220, 255)),
        (580, 1180, 130, 480, (255, 140, 220), (120, 200, 255)),
        (660, 1180, 80, 330, (100, 240, 255), (200, 120, 255)),
    ]
    for (bx, by, wdt, hgt, top_c, bot_c) in crystals:
        pts = [(bx - wdt // 2, by), (bx, by - hgt), (bx + wdt // 2, by)]
        grad_poly(img, pts, top_c, bot_c)
        shimmer = 0.6 + 0.4 * math.sin(t * 1.6 + bx * 0.05)
        glow(img, bx, by - hgt, 60, top_c, alpha=int(110 * shimmer))
    # dark cave floor
    d = ImageDraw.Draw(img)
    d.polygon([(0, 1180), (720, 1180), (720, 1280), (0, 1280)],
              fill=(10, 6, 26, 255))
    img = draw_traveller(img, 330, 1200, s=0.85)
    return img


def shot4(t, base, stars):
    """Chrome geometry: synthwave grid, striped sun, floating pyramids."""
    img = base.copy()
    img = draw_stars(img, stars, t)
    # striped sun low on the horizon
    sx, sy, sr = 360, 700, 210
    sun = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sun)
    sd.ellipse([sx - sr, sy - sr, sx + sr, sy + sr],
               fill=(255, 120, 90, 255))
    for k in range(6):
        yy = sy + 10 + k * 26
        sd.rectangle([sx - sr, yy, sx + sr, yy + 10], fill=(0, 0, 0, 0))
        # punch gaps by drawing sky-coloured bars
        sd.rectangle([sx - sr, yy, sx + sr, yy + 9], fill=(20, 8, 60, 255))
    img.alpha_composite(sun)
    glow(img, sx, sy, 320, (255, 90, 120), alpha=80)
    # grid floor
    d = ImageDraw.Draw(img)
    horizon = 820
    d.polygon([(0, horizon), (720, horizon), (720, 1280), (0, 1280)],
              fill=(16, 6, 40, 255))
    for i in range(-8, 9):
        x_bottom = 360 + i * 110
        d.line([(360 + i * 22, horizon), (x_bottom, 1280)],
               fill=(255, 60, 180, 130), width=2)
    for k in range(7):
        yy = horizon + int((k / 6) ** 1.7 * (1280 - horizon))
        d.line([(0, yy), (720, yy)], fill=(80, 255, 240, 110), width=2)
    # floating chrome pyramids, bobbing
    for k, (px, py, ps) in enumerate([(170, 620, 0.9), (540, 560, 1.15),
                                      (360, 470, 0.7)]):
        bob = math.sin(t * 1.1 + k * 2.1) * 14
        pts = [(px - 90 * ps, py + 40 * ps + bob), (px, py - 110 * ps + bob),
               (px + 90 * ps, py + 40 * ps + bob)]
        grad_poly(img, pts, (230, 235, 245), (90, 100, 130))
        d.line([pts[0], pts[1]], fill=(255, 255, 255, 200), width=2)
        d.line([pts[1], pts[2]], fill=(255, 120, 200, 160), width=2)
    img = draw_traveller(img, 360, 1180, s=0.9)
    return img

def shot5(t, base, stars):
    """Spell casting: staff raised, sigil ignites above, light rays."""
    img = base.copy()
    img = draw_stars(img, stars, t)
    img = hill(img, 1100, 50)
    cx, cy = 360, 620
    charge = min(1.0, t / 4.0)
    glow(img, cx, cy, 200 + 160 * charge, (255, 200, 90),
         alpha=int(60 + 110 * charge))
    d = ImageDraw.Draw(img)
    # rotating rune sigil
    for r, col, wd in [(150, (255, 210, 120, 230), 4),
                       (105, (140, 255, 230, 220), 3)]:
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=col, width=wd)
    for i in range(12):
        a = i / 12 * 2 * math.pi + t * 0.5
        x0 = cx + 150 * math.cos(a)
        y0 = cy + 150 * math.sin(a)
        x1 = cx + 172 * math.cos(a)
        y1 = cy + 172 * math.sin(a)
        d.line([(x0, y0), (x1, y1)], fill=(255, 220, 140, 200), width=3)
    # light rays from the sigil
    for i in range(8):
        a = i / 8 * math.pi + t * 0.25
        x1 = cx + 420 * math.cos(a)
        y1 = cy + 420 * math.sin(a)
        d.line([(cx, cy), (x1, y1)], fill=(255, 220, 150, 40), width=6)
    # rising spark particles
    for i in range(26):
        px = 360 + ((i * 67) % 480) - 240
        py = 1080 - ((t * 90 + i * 53) % 560)
        rr = 2 + (i % 3)
        d.ellipse([px - rr, py - rr, px + rr, py + rr],
                  fill=(255, 230, 150, 200))
    img = draw_traveller(img, 360, 1115, s=1.1, arm_up=True)
    glow(img, 412, 905, 40, (255, 220, 130), alpha=int(120 + 100 * charge))
    return img


def shot6(t, base, stars):
    """Constellation: stars connect into the traveller's shape."""
    img = base.copy()
    img = draw_stars(img, stars, t)
    # constellation points forming a hooded figure
    pts = [(300, 420), (360, 330), (420, 420), (330, 560), (360, 700),
           (390, 560), (300, 760), (420, 760), (360, 880)]
    d = ImageDraw.Draw(img)
    links = [(0, 1), (1, 2), (0, 3), (2, 5), (3, 4), (5, 4), (4, 8),
             (3, 6), (5, 7), (6, 8), (7, 8)]
    reveal = min(1.0, t / 5.0)
    shown = int(len(links) * reveal)
    for k in range(shown):
        a, b = links[k]
        d.line([pts[a], pts[b]], fill=(150, 220, 255, 170), width=3)
    for (x, y) in pts:
        glow(img, x, y, 30, (180, 230, 255), alpha=150)
        d.ellipse([x - 5, y - 5, x + 5, y + 5], fill=(255, 255, 255, 255))
    # shooting star
    st = t / SHOT
    if 0.5 < st < 0.85:
        p = (st - 0.5) / 0.35
        x, y = 600 - p * 420, 200 + p * 130
        d.line([(x, y), (x + 70, y - 26)], fill=(255, 255, 255, 220), width=3)
    img = draw_traveller(img, 360, 1150, s=0.95)
    glow(img, 360, 330, 200, (140, 120, 255), alpha=50)
    return img


def shot7(t, base, stars):
    """Ringed planet over a glowing sea; traveller on the shore."""
    img = base.copy()
    img = draw_stars(img, stars, t)
    px, py, pr = 360, 480, 260
    # planet with horizontal bands, clipped to a circle
    planet = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    pd = ImageDraw.Draw(planet)
    bands = [(255, 150, 120), (255, 210, 140), (200, 120, 200),
             (140, 180, 255), (255, 170, 160), (120, 140, 220)]
    mask = Image.new("L", (W, H), 0)
    md = ImageDraw.Draw(mask)
    md.ellipse([px - pr, py - pr, px + pr, py + pr], fill=255)
    band_img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bd = ImageDraw.Draw(band_img)
    for k, col in enumerate(bands):
        yy = py - pr + k * (2 * pr // len(bands))
        bd.rectangle([px - pr, yy, px + pr, yy + 2 * pr // len(bands)],
                     fill=col + (255,))
    planet.paste(band_img, (0, 0), mask)
    img.alpha_composite(planet)
    # ring
    d = ImageDraw.Draw(img)
    d.ellipse([px - 420, py - 70, px + 420, py + 70],
              outline=(255, 220, 180, 200), width=10)
    d.ellipse([px - 360, py - 52, px + 360, py + 52],
              outline=(200, 160, 255, 130), width=4)
    glow(img, px, py, 380, (255, 160, 140), alpha=55)
    # glowing sea
    sea = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sea)
    for k in range(14):
        yy = 900 + k * 26
        xoff = math.sin(t * 0.8 + k) * 24
        sd.line([(60 + xoff, yy), (660 + xoff, yy)],
                fill=(120, 200, 255, 90), width=3)
    img.alpha_composite(sea)
    d.polygon([(0, 1120), (720, 1120), (720, 1280), (0, 1280)],
              fill=(8, 6, 24, 255))
    img = draw_traveller(img, 360, 1140, s=1.0)
    return img


def shot8(t, base, stars):
    """Finale: back on the hill at dawn, traveller holds up a small star."""
    img = base.copy()
    img = draw_stars(img, stars, t)
    img = hill(img, 1050, 60)
    # the held star, flaring brighter through the shot
    sx, sy = 412, 850
    flare = 0.6 + 0.4 * math.sin(t * 1.4)
    glow(img, sx, sy, 130, (255, 240, 180), alpha=int(170 * flare))
    d = ImageDraw.Draw(img)
    for i in range(8):
        a = i / 8 * math.pi
        x1 = sx + 150 * math.cos(a)
        y1 = sy + 150 * math.sin(a)
        d.line([(sx, sy), (x1, y1)], fill=(255, 240, 190, 90), width=4)
    d.ellipse([sx - 16, sy - 16, sx + 16, sy + 16],
              fill=(255, 250, 220, 255))
    img = draw_traveller(img, 360, 1065, s=1.15, arm_up=True)
    # sparkles rising around the traveller
    for i in range(18):
        px = 360 + ((i * 89) % 360) - 180
        py = 1040 - ((t * 70 + i * 47) % 420)
        rr = 2 + (i % 2)
        d.ellipse([px - rr, py - rr, px + rr, py + rr],
                  fill=(255, 240, 180, 190))
    # dawn glow on the horizon
    glow(img, 360, 980, 420, (255, 150, 120), alpha=45)
    return img


SHOTS = [shot1, shot2, shot3, shot4, shot5, shot6, shot7, shot8]

BASES = [
    base_sky((16, 8, 52), (64, 24, 96),
             [(520, 330, 260, 150, (255, 90, 170), 70),
              (170, 620, 220, 130, (90, 70, 220), 60)], seed=11),
    base_sky((12, 10, 48), (30, 60, 80),
             [(360, 300, 300, 160, (60, 220, 190), 45)], seed=12),
    base_sky((10, 6, 34), (26, 12, 52),
             [(360, 500, 320, 200, (90, 60, 200), 55)], seed=13),
    base_sky((24, 6, 64), (90, 20, 90),
             [(360, 420, 300, 170, (255, 80, 160), 55)], seed=14),
    base_sky((14, 8, 50), (70, 26, 90),
             [(360, 400, 280, 160, (255, 170, 80), 50)], seed=15),
    base_sky((6, 6, 30), (24, 14, 60),
             [(500, 260, 240, 140, (120, 90, 240), 50)], seed=16),
    base_sky((12, 10, 52), (70, 40, 90),
             [(360, 350, 300, 170, (255, 120, 130), 45)], seed=17),
    base_sky((52, 20, 80), (150, 70, 60),
             [(360, 500, 340, 180, (255, 150, 110), 70),
              (180, 300, 200, 120, (255, 200, 140), 45)], seed=18),
]

# ---------------------------------------------------------------- audio

CHORDS = [  # one chord per shot; frequencies in Hz (original pad progression)
    [110.00, 130.81, 164.81, 246.94, 329.63],   # Am9
    [87.31, 110.00, 130.81, 164.81],            # Fmaj7
    [146.83, 174.61, 220.00, 261.63, 329.63],   # Dm9
    [98.00, 123.47, 146.83, 164.81],            # G6
    [130.81, 164.81, 196.00, 246.94],           # Cmaj7
    [164.81, 196.00, 246.94, 293.66],           # Em7
    [110.00, 130.81, 164.81, 246.94, 329.63],   # Am9
    [130.81, 164.81, 196.00, 261.63, 329.63],   # C major shimmer
]
PENTA = [523.25, 587.33, 659.25, 783.99, 880.00, 1046.50]


def synth_audio():
    """Original synth-pad soundtrack: slow chords, sub drone, bell plucks."""
    sr = 44100
    n = int(sr * DUR)
    t = np.arange(n, dtype=np.float32) / sr
    mix = np.zeros(n, dtype=np.float32)
    # chord pads with 1 s crossfades
    for ci, freqs in enumerate(CHORDS):
        start = ci * SHOT
        seg = np.zeros(n, dtype=np.float32)
        tt = t - start
        on = (tt >= 0) & (tt < SHOT + 1.0)
        env = np.zeros(n, dtype=np.float32)
        env[on] = np.minimum(1.0, np.maximum(0.0, tt[on]))  # attack
        rel = tt - SHOT
        env[(rel > 0) & (rel < 1.0)] = 1.0 - rel[(rel > 0) & (rel < 1.0)]
        env[tt >= SHOT + 1.0] = 0.0
        trem = 0.85 + 0.15 * np.sin(2 * np.pi * 0.11 * t + ci)
        for f in freqs:
            seg += np.sin(2 * np.pi * f * t) * 0.16
            seg += np.sin(2 * np.pi * f * 2 * t) * 0.04  # soft octave shimmer
        mix += seg * env * trem
    # sub drone
    mix += np.sin(2 * np.pi * 55.0 * t) * 0.10
    # sparse bell plucks, seeded
    pr = random.Random(77)
    for k in range(14):
        at = pr.uniform(2.0, DUR - 3.0)
        f = pr.choice(PENTA) * pr.choice([1.0, 1.0, 2.0])
        idx = int(at * sr)
        ln = int(2.2 * sr)
        tt = np.arange(ln, dtype=np.float32) / sr
        bell = np.sin(2 * np.pi * f * tt) * np.exp(-tt * 2.4) * 0.22
        bell += np.sin(2 * np.pi * f * 2.76 * tt) * np.exp(-tt * 4.0) * 0.06
        end = min(n, idx + ln)
        mix[idx:end] += bell[:end - idx]
    # master fade in/out + normalize
    fade = np.minimum(1.0, t / 1.5) * np.minimum(1.0, (DUR - t) / 2.0)
    mix *= fade
    peak = np.max(np.abs(mix))
    mix = mix / peak * 0.85
    stereo = np.stack([mix, mix], axis=1)
    pcm = (stereo * 32767).astype(np.int16)
    with wave.open(AUDIO_WAV, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return AUDIO_WAV


# ---------------------------------------------------------------- render

def main():
    print("synthesizing audio ...", flush=True)
    synth_audio()
    print("rendering %d frames ..." % NFRAMES, flush=True)
    cmd = ["ffmpeg", "-v", "error", "-y",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-",
           "-i", AUDIO_WAV,
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
           "-preset", "medium", "-movflags", "+faststart",
           "-c:a", "aac", "-b:a", "128k", "-shortest", OUT]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for fi in range(NFRAMES):
            tt = fi / FPS
            si = min(7, int(tt // SHOT))
            lt = tt - si * SHOT
            base, stars = BASES[si]
            frame = SHOTS[si](lt, base, stars)
            proc.stdin.write(frame.convert("RGB").tobytes())
            if fi % 240 == 0:
                print(f"  frame {fi}/{NFRAMES} ({tt:.1f}s)", flush=True)
    finally:
        proc.stdin.close()
        proc.wait()
    if proc.returncode != 0:
        sys.exit(f"ffmpeg failed with code {proc.returncode}")
    os.remove(AUDIO_WAV)
    print("wrote", OUT, os.path.getsize(OUT), "bytes", flush=True)


if __name__ == "__main__":
    main()
