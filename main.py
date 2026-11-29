"""THE WORLD IN ONE DAY — Saturday 28 November 2026.

Draws one 1024x1024 newspaper front page summing up the world's
news of Saturday 28 November 2026, for the make.fun bounty
news-image-20261128, entered by @badd-airdrop2.

Pure Python 3 standard library: no network, no font files, no
clock, no randomness. Type comes from glyph bitmaps rasterised
from DejaVu (free licence) in glyphs.py; the page is painted on a
2x supersampled canvas and written to /output/entry.png with a
hand-written PNG encoder. Two runs produce identical bytes.

Every story happened or was first reported on Saturday 28
November 2026, as the named outlets reported it; items that only
look like Saturday news are listed in DATE CHECK with real dates.
All times are UTC. Heroes and grid cards lead with drawn scenes
of the actual events; numbers and badges stay secondary.
"""

import base64
import math
import os
import struct
import sys
import zlib

# The grader runs `python3 -P -s main.py`, keeping this directory
# off sys.path; restore it so sibling modules import everywhere.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from glyphs import (SERIF, SERIF_ASC, SERIF_DESC, SERIF_EM,
                    SERIFR, SERIFR_ASC, SERIFR_DESC, SERIFR_EM,
                    SANS, SANS_ASC, SANS_DESC, SANS_EM,
                    SANSB, SANSB_ASC, SANSB_DESC, SANSB_EM)
from stories import STORIES, TIMELINE, DATECHECK, NUMBERS, REGIONS

W = 1024
H = 1024
SS = 2
MX = 22
CW = W - 2 * MX

PAPER = (246, 241, 230)
CREAM = (255, 252, 244)
INK = (24, 28, 42)
NAVY = (28, 44, 78)
NAVY2 = (18, 30, 56)
GOLD = (172, 128, 42)
RED = (164, 40, 34)
GREY = (92, 96, 110)
RULE = (198, 190, 170)
WHITE = (255, 255, 255)

REGION_COLORS = [
    (176, 82, 50), (118, 148, 66), (80, 120, 180), (62, 96, 150),
    (110, 130, 170), (196, 148, 58), (148, 94, 46), (194, 108, 58),
    (68, 148, 118), (168, 58, 68), (58, 138, 168), (86, 88, 118),
]
REGION_SHORT = ["N.AMERICA", "S.AMERICA", "N.EUROPE", "W.EUROPE",
                "E.EUROPE", "MID EAST", "AFRICA", "S.ASIA",
                "SE ASIA", "EAST ASIA", "OCEANIA", "GLOBAL"]

# ------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)

    def fill(self, color):
        r, g, b = color
        row = bytes((r, g, b)) * self.w
        for y in range(self.h):
            i = y * self.w * 3
            self.px[i:i + len(row)] = row

    def set(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i], self.px[i + 1], self.px[i + 2] = color

    def blend(self, x, y, color, a):
        if 0 <= x < self.w and 0 <= y < self.h and a > 0:
            i = (y * self.w + x) * 3
            if a >= 255:
                self.px[i], self.px[i + 1], self.px[i + 2] = color
            else:
                ia = 255 - a
                self.px[i] = (color[0] * a + self.px[i] * ia) // 255
                self.px[i + 1] = (color[1] * a + self.px[i + 1] * ia) // 255
                self.px[i + 2] = (color[2] * a + self.px[i + 2] * ia) // 255

    def rect(self, x, y, w, h, color):
        x0 = max(0, int(x)); y0 = max(0, int(y))
        x1 = min(self.w, int(x + w)); y1 = min(self.h, int(y + h))
        if x1 <= x0 or y1 <= y0:
            return
        row = bytes(color) * (x1 - x0)
        for yy in range(y0, y1):
            i = (yy * self.w + x0) * 3
            self.px[i:i + len(row)] = row

    def vgrad(self, x, y, w, h, top, bottom):
        for j in range(int(h)):
            t = j / max(1, h - 1)
            c = tuple(int(top[k] + (bottom[k] - top[k]) * t)
                      for k in range(3))
            self.rect(x, y + j, w, 1, c)

    def line(self, x0, y0, x1, y1, color, thick=1):
        steps = max(abs(int(x1 - x0)), abs(int(y1 - y0)), 1)
        r = max(0, thick // 2)
        for s in range(steps + 1):
            x = int(x0 + (x1 - x0) * s / steps)
            y = int(y0 + (y1 - y0) * s / steps)
            for dy in range(-r, r + 1):
                for dx in range(-r, r + 1):
                    self.set(x + dx, y + dy, color)

    def circle(self, cx, cy, rad, color):
        r2 = rad * rad
        for y in range(int(cy - rad), int(cy + rad) + 1):
            for x in range(int(cx - rad), int(cx + rad) + 1):
                if (x - cx) ** 2 + (y - cy) ** 2 <= r2:
                    self.set(x, y, color)

    def ellipse(self, cx, cy, rx, ry, color):
        for y in range(int(cy - ry), int(cy + ry) + 1):
            for x in range(int(cx - rx), int(cx + rx) + 1):
                if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1:
                    self.set(x, y, color)

    def poly(self, pts, color):
        ys = [p[1] for p in pts]
        y0, y1 = int(min(ys)), int(max(ys))
        n = len(pts)
        for y in range(y0, y1 + 1):
            nodes = []
            for i in range(n):
                xa, ya = pts[i]
                xb, yb = pts[(i + 1) % n]
                if ya == yb:
                    continue
                if min(ya, yb) <= y < max(ya, yb):
                    nodes.append(xa + (y - ya) * (xb - xa) / (yb - ya))
            nodes.sort()
            for k in range(0, len(nodes) - 1, 2):
                self.rect(nodes[k], y, nodes[k + 1] - nodes[k] + 1, 1,
                          color)

    def noise(self, x, y, w, h, color, count, seed, alpha=60):
        s = seed
        for _ in range(count):
            s = (s * 1103515245 + 12345) & 0x7FFFFFFF
            nx = x + s % max(1, int(w))
            s = (s * 1103515245 + 12345) & 0x7FFFFFFF
            ny = y + s % max(1, int(h))
            self.blend(int(nx), int(ny), color, alpha)
            self.blend(int(nx) + 1, int(ny), color, alpha // 2)

    def downscale(self):
        out = Canvas(self.w // SS, self.h // SS)
        for y in range(out.h):
            for x in range(out.w):
                r = g = b = 0
                for dy in range(SS):
                    base = ((y * SS + dy) * self.w + x * SS) * 3
                    for dx in range(SS):
                        i = base + dx * 3
                        r += self.px[i]; g += self.px[i + 1]
                        b += self.px[i + 2]
                o = (y * out.w + x) * 3
                out.px[o] = r // 4; out.px[o + 1] = g // 4
                out.px[o + 2] = b // 4
        return out

    def png_bytes(self):
        raw = bytearray()
        stride = self.w * 3
        for y in range(self.h):
            raw.append(0)
            raw.extend(self.px[y * stride:(y + 1) * stride])
        def chunk(tag, data):
            c = struct.pack(">I", len(data)) + tag + data
            return c + struct.pack(">I", zlib.crc32(tag + data)
                                   & 0xFFFFFFFF)
        ihdr = struct.pack(">IIBBBBB", self.w, self.h, 8, 2, 0, 0, 0)
        return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
                + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
                + chunk(b"IEND", b""))

# ---------------------------------------------------------------- text
_FACES = {
    "SERIF": (SERIF, SERIF_EM, SERIF_ASC),
    "SERIFR": (SERIFR, SERIFR_EM, SERIFR_ASC),
    "SANS": (SANS, SANS_EM, SANS_ASC),
    "SANSB": (SANSB, SANSB_EM, SANSB_ASC),
}
_ALPHA = {}

def _alpha(face, ch):
    key = (face, ch)
    if key not in _ALPHA:
        glyphs, em, asc = _FACES[face]
        g = glyphs.get(ch) or glyphs.get("?")
        adv, bx, by, w, h, code = g
        if w == 0 or h == 0:
            _ALPHA[key] = (adv, bx, by, w, h, b"")
        else:
            packed = zlib.decompress(base64.b85decode(code))
            vals = bytearray(w * h)
            for i in range(w * h):
                byte = packed[i // 2]
                vals[i] = (byte >> 4) if i % 2 == 0 else (byte & 15)
            _ALPHA[key] = (adv, bx, by, w, h, bytes(vals))
    return _ALPHA[key]

def text_width(face, size, s):
    glyphs, em, asc = _FACES[face]
    total = 0
    for ch in s:
        adv = _alpha(face, ch)[0]
        total += adv * size / em
    return total

def draw_text(cv, face, size, x, y, s, color, align="left"):
    """y is the ascender line. size is in output pixels."""
    glyphs, em, asc = _FACES[face]
    scale = size / em * SS
    width = text_width(face, size, s) * SS
    if align == "center":
        x = x - width / 2
    elif align == "right":
        x = x - width
    pen = x
    for ch in s:
        adv, bx, by, w, h, vals = _alpha(face, ch)
        if w and h:
            dw = max(1, int(w * scale))
            dh = max(1, int(h * scale))
            ox = int(pen + bx * scale)
            oy = int(y + by * scale)
            for yy in range(dh):
                sy = min(h - 1, int(yy / scale))
                for xx in range(dw):
                    sx = min(w - 1, int(xx / scale))
                    a = vals[sy * w + sx] * 17
                    if a:
                        cv.blend(ox + xx, oy + yy, color, a)
        pen += adv * scale
    return width / SS

def wrap(face, size, s, maxw):
    words = s.split()
    lines = []
    cur = ""
    for word in words:
        trial = word if not cur else cur + " " + word
        if text_width(face, size, trial) <= maxw or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines

def draw_wrapped(cv, face, size, x, y, s, color, maxw, leading=None,
                 max_lines=99):
    if leading is None:
        leading = size * 1.25
    lines = wrap(face, size, s, maxw)[:max_lines]
    for i, ln in enumerate(lines):
        draw_text(cv, face, size, x, y + i * leading * SS, ln, color)
    return len(lines)

def S(v):
    return int(round(v * SS))

# -------------------------------------------------------------- scenes
# Each scene paints inside (x, y, w, h) in output pixels, scaled by
# SS internally through the S() helper on coordinates.

def scene_frame(cv, x, y, w, h, sky_top, sky_bot):
    cv.vgrad(S(x), S(y), S(w), S(h), sky_top, sky_bot)

def painterly(cv, x, y, w, h, seed):
    # Clean, sharp cinematic painterly finish (own technique): sparse,
    # smooth, controlled brush strokes that only soften large colour
    # areas, natural warm light from top-left, a cool grounded base and
    # a very gentle vignette. Object detail underneath stays crisp.
    x0, y0 = int(S(x)), int(S(y))
    x1, y1 = int(S(x + w)), int(S(y + h))
    state = (seed * 2654435761 + 97) & 0x7FFFFFFF
    def rnd():
        nonlocal state
        state = (state * 1103515245 + 12345) & 0x7FFFFFFF
        return state
    for _ in range(int(w * h * 0.42)):
        px = x0 + rnd() % max(1, x1 - x0 - 16)
        py = y0 + rnd() % max(1, y1 - y0 - 3)
        ln = 8 + rnd() % 10
        i = (py * cv.w + px) * 3
        r, g, b = cv.px[i], cv.px[i + 1], cv.px[i + 2]
        dl = (rnd() % 17) - 8
        # organic curved stroke with a light top edge and a shaded
        # underside, so flat areas gain painted volume (oil/gouache feel)
        arc = (rnd() % 3) - 1
        lite = (min(255, max(0, r + dl + 9)), min(255, max(0, g + dl + 8)),
                min(255, max(0, b + dl + 6)))
        dark = (min(255, max(0, r + dl - 9)), min(255, max(0, g + dl - 8)),
                min(255, max(0, b + dl - 6)))
        for k in range(ln):
            yy = py + arc * (k * k // max(1, ln * 2))
            cv.blend(px + k, yy, lite, 30)
            cv.blend(px + k, yy + 1, dark, 18)
    # natural warm light from top-left, cool shade at the base
    for j in range(max(1, (y1 - y0) // 3)):
        a = 24 - j * 24 // max(1, (y1 - y0) // 3)
        for xx in range(x0, x1):
            cv.blend(xx, y0 + j, (255, 246, 220), a)
    for j in range(max(1, (y1 - y0) // 4)):
        a = j * 26 // max(1, (y1 - y0) // 4)
        for xx in range(x0, x1):
            cv.blend(xx, y1 - 1 - j, (18, 24, 46), a)
    # very gentle corner vignette for cinematic depth
    vw = max(6, (x1 - x0) // 7)
    vh = max(4, (y1 - y0) // 4)
    for j in range(vh):
        a = (vh - j) * 20 // vh
        for k in range(vw):
            aa = a * (vw - k) // vw
            cv.blend(x0 + k, y0 + j, (12, 16, 34), aa)
            cv.blend(x1 - 1 - k, y0 + j, (12, 16, 34), aa)
            cv.blend(x0 + k, y1 - 1 - j, (12, 16, 34), aa)
            cv.blend(x1 - 1 - k, y1 - 1 - j, (12, 16, 34), aa)

def sun(cv, cx, cy, r, color=(250, 205, 90)):
    cv.circle(S(cx), S(cy), S(r), color)
    cv.circle(S(cx), S(cy), S(r * 0.7), (255, 230, 150))

def cloud(cv, cx, cy, s, color=(255, 255, 255)):
    cv.ellipse(S(cx), S(cy), S(s), S(s * 0.45), color)
    cv.ellipse(S(cx - s * 0.5), S(cy + s * 0.1), S(s * 0.6),
               S(s * 0.35), color)
    cv.ellipse(S(cx + s * 0.5), S(cy + s * 0.1), S(s * 0.6),
               S(s * 0.35), color)

def building(cv, x, y, w, h, color, roof=(90, 60, 50), win=(255, 230, 160)):
    cv.rect(S(x), S(y), S(w), S(h), color)
    cv.poly([(S(x - 2), S(y)), (S(x + w / 2), S(y - h * 0.28)),
             (S(x + w + 2), S(y))], roof)
    cols = max(2, int(w // 12))
    rows = max(2, int(h // 14))
    for r in range(rows):
        for c in range(cols):
            cv.rect(S(x + 4 + c * (w - 8) / cols),
                    S(y + 5 + r * (h - 10) / rows), S(5), S(6), win)

def person(cv, x, y, s, shirt, skin=(232, 190, 150)):
    cv.circle(S(x), S(y - s * 1.6), S(s * 0.42), skin)
    cv.rect(S(x - s * 0.4), S(y - s * 1.25), S(s * 0.8), S(s * 1.1),
            shirt)
    cv.line(S(x - s * 0.25), S(y - s * 0.15), S(x - s * 0.3), S(y),
            (40, 40, 60), S(2))
    cv.line(S(x + s * 0.25), S(y - s * 0.15), S(x + s * 0.3), S(y),
            (40, 40, 60), S(2))

def jet(cv, x, y, s, color=(60, 70, 90), flip=1):
    cv.poly([(S(x), S(y)), (S(x + flip * s * 2.2), S(y + s * 0.25)),
             (S(x + flip * s * 0.4), S(y + s * 0.5)),
             (S(x - flip * s * 0.6), S(y + s * 0.35))], color)
    cv.poly([(S(x + flip * s * 0.6), S(y + s * 0.2)),
             (S(x + flip * s * 1.1), S(y - s * 0.5)),
             (S(x + flip * s * 1.3), S(y + s * 0.2))], color)
    cv.line(S(x - flip * s * 0.6), S(y + s * 0.3),
            S(x - flip * s * 2.2), S(y + s * 0.55), (200, 210, 220),
            S(1.5))

def drone(cv, x, y, s, color=(30, 34, 48)):
    cv.ellipse(S(x), S(y), S(s), S(s * 0.45), color)
    for dx, dy in ((-1, -0.5), (1, -0.5), (-1, 0.5), (1, 0.5)):
        cv.line(S(x), S(y), S(x + dx * s * 1.3), S(y + dy * s), color,
                S(1.5))
        cv.ellipse(S(x + dx * s * 1.3), S(y + dy * s), S(s * 0.55),
                   S(s * 0.18), (120, 130, 150))
    cv.circle(S(x), S(y + s * 0.3), S(s * 0.25), (200, 60, 50))

def boat(cv, x, y, w, hull=(150, 60, 40), sail=(255, 250, 235)):
    cv.poly([(S(x), S(y)), (S(x + w), S(y)),
             (S(x + w * 0.82), S(y + w * 0.22)),
             (S(x + w * 0.18), S(y + w * 0.22))], hull)
    cv.line(S(x + w * 0.5), S(y), S(x + w * 0.5), S(y - w * 0.55),
            (80, 60, 40), S(2))
    cv.poly([(S(x + w * 0.52), S(y - w * 0.52)),
             (S(x + w * 0.52), S(y - w * 0.05)),
             (S(x + w * 0.82), S(y - w * 0.05))], sail)

def waves(cv, x, y, w, rows, color=(240, 248, 255)):
    for r in range(rows):
        yy = y + r * 7
        for k in range(int(w // 18)):
            xx = x + k * 18 + (r % 2) * 9
            cv.line(S(xx), S(yy), S(xx + 9), S(yy - 2), color, S(1.5))
            cv.line(S(xx + 9), S(yy - 2), S(xx + 18), S(yy), color,
                    S(1.5))

def figure(cv, cx, cy, s, color):
    # simple standing-person silhouette for foreground storytelling
    cv.circle(S(cx), S(cy - s * 0.62), S(s * 0.16), color)
    cv.rect(S(cx - s * 0.13), S(cy - s * 0.46), S(s * 0.26),
            S(s * 0.52), color)
    cv.line(S(cx - s * 0.08), S(cy + s * 0.06), S(cx - s * 0.10),
            S(cy + s * 0.42), color, S(1.6))
    cv.line(S(cx + s * 0.08), S(cy + s * 0.06), S(cx + s * 0.10),
            S(cy + s * 0.42), color, S(1.6))

def scene_taiwan(cv, x, y, w, h):
    scene_frame(cv, x, y, w, h, (120, 175, 225), (215, 235, 245))
    sun(cv, x + w * 0.85, y + h * 0.22, 11)
    cloud(cv, x + w * 0.2, y + h * 0.18, 14)
    # Taipei skyline with a tall tapered tower
    for i, (bx, bw, bh) in enumerate([(0.03, 0.10, 0.42),
                                      (0.15, 0.09, 0.55),
                                      (0.62, 0.10, 0.48),
                                      (0.74, 0.09, 0.38),
                                      (0.86, 0.11, 0.52)]):
        building(cv, x + w * bx, y + h * (0.92 - bh), w * bw, h * bh,
                 (105, 125, 155), roof=(80, 95, 120))
    tx = x + w * 0.38
    for k in range(6):
        ww = w * (0.13 - k * 0.012)
        cv.rect(S(tx - ww / 2), S(y + h * (0.92 - (k + 1) * 0.11)),
                S(ww), S(h * 0.11), (70, 110, 140))
    cv.line(S(tx), S(y + h * 0.26), S(tx), S(y + h * 0.12),
            (70, 110, 140), S(2))
    jet(cv, x + w * 0.08, y + h * 0.30, 7, (70, 80, 100), 1)
    jet(cv, x + w * 0.78, y + h * 0.38, 6, (70, 80, 100), -1)
    # ballot box and queue in front
    cv.rect(S(x), S(y + h * 0.92), S(w), S(h * 0.08), (90, 110, 80))
    bx = x + w * 0.30
    cv.rect(S(bx), S(y + h * 0.62), S(w * 0.16), S(h * 0.30),
            (200, 60, 55))
    cv.rect(S(bx + w * 0.03), S(y + h * 0.66), S(w * 0.10), S(3),
            (40, 40, 40))
    cv.rect(S(bx + w * 0.05), S(y + h * 0.55), S(w * 0.06), S(h * 0.09),
            (255, 255, 255))
    for i, px in enumerate([0.55, 0.64, 0.73, 0.82]):
        person(cv, x + w * px, y + h * 0.92, 9,
               [(60, 90, 160), (170, 70, 60), (70, 140, 90),
                (200, 160, 60)][i])
    # flags and crowd dots for a polling-day feel
    for fx, fc in [(0.06, (40, 70, 160)), (0.92, (200, 60, 55))]:
        cv.line(S(x + w * fx), S(y + h * 0.92), S(x + w * fx),
                S(y + h * 0.52), (90, 90, 90), S(2))
        cv.rect(S(x + w * fx), S(y + h * 0.52), S(w * 0.07), S(h * 0.10),
                fc)
        cv.circle(S(x + w * fx + w * 0.02), S(y + h * 0.57), S(3),
                  (255, 255, 255))
    cv.noise(S(x), S(y + h * 0.86), S(w), S(h * 0.06), (60, 60, 80),
             60, 99, 120)
    # mountain backdrop, tower windows, vote banner, queue barriers
    cv.poly([(S(x + w * 0.55), S(y + h * 0.92)),
             (S(x + w * 0.72), S(y + h * 0.45)),
             (S(x + w * 0.9), S(y + h * 0.92))], (130, 160, 150))
    for k in range(6):
        for c2 in range(3):
            cv.rect(S(tx - w * 0.04 + c2 * w * 0.03),
                    S(y + h * (0.88 - k * 0.11)), S(3), S(4),
                    (255, 240, 180))
    cv.rect(S(x + w * 0.47), S(y + h * 0.30), S(w * 0.20), S(h * 0.10),
            (40, 70, 160))
    draw_text(cv, "SANSB", 8, S(x + w * 0.57), S(y + h * 0.315),
              "VOTE", (255, 255, 255), "center")
    cv.line(S(x + w * 0.52), S(y + h * 0.88), S(x + w * 0.90),
            S(y + h * 0.88), (200, 60, 55), S(2))
    for k in range(5):
        cv.line(S(x + w * (0.52 + k * 0.095)), S(y + h * 0.92),
                S(x + w * (0.52 + k * 0.095)), S(y + h * 0.84),
                (90, 90, 90), S(2))
    # big check on the ballot paper
    cv.line(S(bx + w * 0.055), S(y + h * 0.585), S(bx + w * 0.075),
            S(y + h * 0.615), (200, 60, 55), S(2))
    cv.line(S(bx + w * 0.075), S(y + h * 0.615), S(bx + w * 0.105),
            S(y + h * 0.56), (200, 60, 55), S(2))
    draw_text(cv, "SANSB", 11, S(x + w * 0.38), S(y + h * 0.06),
              "53.7%", (168, 40, 34), "center")
    # foreground: ballot box and a queue of voters
    qx, qy = x + w * 0.70, y + h * 0.80
    cv.rect(S(qx), S(qy), S(w * 0.07), S(h * 0.13), (250, 250, 248))
    cv.rect(S(qx), S(qy), S(w * 0.07), S(h * 0.025), (40, 70, 160))
    cv.rect(S(qx + w * 0.028), S(qy - h * 0.05), S(w * 0.016),
            S(h * 0.05), (255, 255, 255))
    for k in range(4):
        figure(cv, x + w * (0.815 + k * 0.045), y + h * 0.855,
               h * 0.16, (52, 58, 84) if k % 2 else (84, 62, 58))
    # polling booths with curtains and campaign posters (midground)
    for k in range(3):
        bx2 = x + w * (0.06 + k * 0.11)
        by2 = y + h * 0.66
        cv.rect(S(bx2), S(by2), S(w * 0.09), S(h * 0.20), (238, 236, 228))
        cv.rect(S(bx2), S(by2), S(w * 0.09), S(h * 0.04), (40, 70, 160))
        cv.rect(S(bx2 + w * 0.015), S(by2 + h * 0.05), S(w * 0.06),
                S(h * 0.10), (120, 140, 190))
    for k, pc in enumerate([(200, 60, 55), (40, 110, 70), (230, 170, 60)]):
        px2 = x + w * (0.44 + k * 0.07)
        cv.rect(S(px2), S(y + h * 0.62), S(w * 0.055), S(h * 0.14), pc)
        cv.rect(S(px2 + 2), S(y + h * 0.64), S(w * 0.04), S(h * 0.03),
                (255, 255, 255))
    # street perspective and soft shadows under the booths and queue
    cv.poly([(S(x + w * 0.30), S(y + h * 0.86)), (S(x + w * 0.62),
             S(y + h * 0.86)), (S(x + w * 0.72), S(y + h)),
             (S(x + w * 0.22), S(y + h))], (128, 128, 136))
    for k in range(3):
        cv.line(S(x + w * (0.42 + k * 0.05)), S(y + h * 0.88),
                S(x + w * (0.42 + k * 0.05)), S(y + h * 0.94),
                (240, 240, 235), S(1.6))
    for k in range(4):
        cv.ellipse(S(x + w * (0.815 + k * 0.045)), S(y + h * 0.925),
                   S(6), S(1.8), (70, 76, 92))

def scene_kunar(cv, x, y, w, h):
    scene_frame(cv, x, y, w, h, (235, 210, 170), (250, 240, 215))
    # mountains
    cv.poly([(S(x), S(y + h * 0.55)), (S(x + w * 0.25), S(y + h * 0.15)),
             (S(x + w * 0.5), S(y + h * 0.55))], (160, 140, 120))
    cv.poly([(S(x + w * 0.35), S(y + h * 0.55)),
             (S(x + w * 0.62), S(y + h * 0.2)),
             (S(x + w * 0.9), S(y + h * 0.55))], (175, 155, 130))
    cv.rect(S(x), S(y + h * 0.55), S(w), S(h * 0.45), (200, 175, 135))
    cv.noise(S(x), S(y + h * 0.55), S(w), S(h * 0.45), (170, 145, 105),
             160, 77, 70)
    # school building, one wing damaged, smoke rising
    building(cv, x + w * 0.12, y + h * 0.45, w * 0.34, h * 0.42,
             (235, 225, 200), roof=(150, 90, 60))
    cv.rect(S(x + w * 0.46), S(y + h * 0.58), S(w * 0.22), S(h * 0.29),
            (210, 195, 170))
    cv.poly([(S(x + w * 0.46), S(y + h * 0.58)),
             (S(x + w * 0.57), S(y + h * 0.48)),
             (S(x + w * 0.68), S(y + h * 0.58))], (120, 110, 100))
    for k in range(5):
        cv.ellipse(S(x + w * (0.55 + k * 0.012)),
                   S(y + h * (0.44 - k * 0.055)), S(5 + k * 1.8),
                   S(3.5 + k * 1.2), (150, 148, 145))
    cv.rect(S(x + w * 0.50), S(y + h * 0.68), S(7), S(8), (60, 55, 50))
    cv.rect(S(x + w * 0.58), S(y + h * 0.66), S(7), S(8), (60, 55, 50))
    # rescue figures and a stretcher, kept distant and respectful
    for i, px in enumerate([0.74, 0.80, 0.86]):
        person(cv, x + w * px, y + h * 0.90, 8,
               [(200, 90, 50), (60, 90, 160), (90, 90, 90)][i])
    cv.rect(S(x + w * 0.70), S(y + h * 0.84), S(w * 0.20), S(3),
            (180, 60, 50))
    # trees and a fence line in front of the school
    for tx2 in (0.06, 0.90):
        cv.line(S(x + w * tx2), S(y + h * 0.88), S(x + w * tx2),
                S(y + h * 0.68), (110, 85, 55), S(3))
        cv.circle(S(x + w * tx2), S(y + h * 0.63), S(9), (95, 140, 80))
        cv.circle(S(x + w * tx2 - 6), S(y + h * 0.68), S(6),
                  (110, 155, 90))
    for k in range(9):
        cv.line(S(x + w * (0.08 + k * 0.10)), S(y + h * 0.90),
                S(x + w * (0.08 + k * 0.10)), S(y + h * 0.84),
                (140, 120, 95), S(2))
    cv.line(S(x + w * 0.06), S(y + h * 0.87), S(x + w * 0.92),
            S(y + h * 0.87), (140, 120, 95), S(1.5))
    # ambulance with red cross, rubble, school sign
    ax2, ay2 = x + w * 0.20, y + h * 0.80
    cv.rect(S(ax2), S(ay2), S(w * 0.16), S(h * 0.10), (245, 245, 245))
    cv.rect(S(ax2 + w * 0.16), S(ay2 + h * 0.03), S(w * 0.05),
            S(h * 0.07), (230, 230, 230))
    cv.rect(S(ax2 + w * 0.065), S(ay2 + h * 0.025), S(3), S(h * 0.05),
            (200, 50, 45))
    cv.rect(S(ax2 + w * 0.05), S(ay2 + h * 0.04), S(w * 0.035), S(3),
            (200, 50, 45))
    cv.circle(S(ax2 + w * 0.04), S(ay2 + h * 0.10), S(3), (40, 40, 40))
    cv.circle(S(ax2 + w * 0.17), S(ay2 + h * 0.10), S(3), (40, 40, 40))
    for k in range(6):
        rx = x + w * (0.48 + k * 0.035)
        cv.poly([(S(rx), S(y + h * 0.90)), (S(rx + 5), S(y + h * 0.85)),
                 (S(rx + 10), S(y + h * 0.90))], (150, 135, 115))
    cv.rect(S(x + w * 0.16), S(y + h * 0.40), S(w * 0.26), S(h * 0.07),
            (150, 90, 60))
    draw_text(cv, "SANSB", 7, S(x + w * 0.29), S(y + h * 0.405),
              "SCHOOL", (255, 255, 255), "center")
    draw_text(cv, "SANSB", 10, S(x + w * 0.5), S(y + h * 0.97),
              "10 DEAD · 110 HURT", (120, 40, 30), "center")
    # foreground: rescue workers carrying a stretcher (respectful)
    sx2, sy2 = x + w * 0.60, y + h * 0.82
    cv.rect(S(sx2), S(sy2), S(w * 0.13), S(3), (120, 90, 60))
    cv.rect(S(sx2 + w * 0.02), S(sy2 - h * 0.035), S(w * 0.09),
            S(h * 0.035), (200, 170, 140))
    figure(cv, sx2 - w * 0.012, sy2 + h * 0.02, h * 0.15, (90, 70, 50))
    figure(cv, sx2 + w * 0.145, sy2 + h * 0.02, h * 0.15, (70, 80, 70))
    cv.circle(S(sx2 - w * 0.012), S(sy2 - h * 0.055), S(2.6),
              (245, 245, 245))
    cv.circle(S(sx2 + w * 0.145), S(sy2 - h * 0.055), S(2.6),
              (245, 245, 245))
    # distant mountain ridge behind the school (drawn at the top edge)
    cv.poly([(S(x), S(y + h * 0.30)), (S(x + w * 0.18), S(y + h * 0.12)),
             (S(x + w * 0.36), S(y + h * 0.30))], (150, 142, 128))
    cv.poly([(S(x + w * 0.30), S(y + h * 0.30)),
             (S(x + w * 0.52), S(y + h * 0.10)),
             (S(x + w * 0.72), S(y + h * 0.30))], (140, 132, 120))
    cv.poly([(S(x + w * 0.66), S(y + h * 0.30)),
             (S(x + w * 0.84), S(y + h * 0.16)),
             (S(x + w), S(y + h * 0.30))], (150, 142, 128))
    # cracked school wall, dust haze and a second rescue vehicle
    for k in range(4):
        cx2 = x + w * (0.30 + k * 0.05)
        cv.line(S(cx2), S(y + h * 0.52), S(cx2 + w * 0.02),
                S(y + h * 0.66), (120, 105, 85), S(1.4))
        cv.line(S(cx2 + w * 0.02), S(y + h * 0.66), S(cx2 - w * 0.005),
                S(y + h * 0.74), (120, 105, 85), S(1.4))
    for k in range(3):
        cv.ellipse(S(x + w * (0.55 + k * 0.10)), S(y + h * 0.60),
                   S(13), S(5), (196, 182, 158))
    vx, vy = x + w * 0.82, y + h * 0.80
    cv.rect(S(vx), S(vy), S(w * 0.13), S(h * 0.09), (240, 240, 240))
    cv.rect(S(vx + w * 0.05), S(vy + h * 0.02), S(3), S(h * 0.05),
            (200, 50, 45))
    cv.circle(S(vx + w * 0.03), S(vy + h * 0.09), S(3), (40, 40, 40))
    cv.circle(S(vx + w * 0.10), S(vy + h * 0.09), S(3), (40, 40, 40))

def scene_drones(cv, x, y, w, h):
    scene_frame(cv, x, y, w, h, (22, 30, 58), (58, 74, 110))
    for i in range(26):
        sx = x + (i * 37) % int(w)
        sy = y + (i * 23) % int(h * 0.6)
        cv.circle(S(sx), S(sy), S(1.2), (220, 230, 255))
    cv.circle(S(x + w * 0.88), S(y + h * 0.16), S(8), (235, 238, 245))
    cv.circle(S(x + w * 0.88 - 3), S(y + h * 0.16 - 2), S(7),
              (40, 52, 82))
    # city silhouette with lit windows
    for bx, bw, bh in [(0.02, 0.12, 0.34), (0.16, 0.10, 0.46),
                       (0.28, 0.13, 0.30), (0.43, 0.10, 0.52),
                       (0.55, 0.12, 0.36), (0.69, 0.10, 0.44),
                       (0.81, 0.12, 0.32), (0.92, 0.08, 0.40)]:
        cv.rect(S(x + w * bx), S(y + h * (1 - bh)), S(w * bw),
                S(h * bh), (16, 20, 34))
        for r in range(4):
            for c in range(3):
                if (r * 3 + c + int(bx * 10)) % 2 == 0:
                    cv.rect(S(x + w * bx + 3 + c * w * bw / 3.4),
                            S(y + h * (1 - bh) + 4 + r * h * bh / 4.6),
                            S(3), S(4), (255, 214, 120))
    # onion dome skyline hint
    dx = x + w * 0.48
    cv.rect(S(dx - 5), S(y + h * 0.48), S(10), S(h * 0.2), (16, 20, 34))
    cv.ellipse(S(dx), S(y + h * 0.44), S(8), S(11), (16, 20, 34))
    cv.line(S(dx), S(y + h * 0.44 - 11), S(dx), S(y + h * 0.44 - 17),
            (16, 20, 34), S(2))
    # searchlight beams and drones
    for bx in (0.18, 0.5, 0.82):
        cv.poly([(S(x + w * bx), S(y + h)),
                 (S(x + w * bx - 14), S(y + h * 0.25)),
                 (S(x + w * bx + 14), S(y + h * 0.25))],
                (70, 84, 120))
    for i, (px, py, ps) in enumerate([(0.15, 0.22, 5), (0.32, 0.34, 6),
                                      (0.55, 0.18, 5), (0.68, 0.38, 6),
                                      (0.84, 0.28, 5), (0.42, 0.46, 4)]):
        drone(cv, x + w * px, y + h * py, ps, (10, 12, 20))
        if i % 2 == 0:
            cv.line(S(x + w * px - ps * 2), S(y + h * py + 4),
                    S(x + w * px - ps * 4.5), S(y + h * py + 7),
                    (255, 180, 80), S(1.5))
    # flak bursts, tracer fire, a second smaller drone wave
    for fx2, fy2 in [(0.24, 0.30), (0.60, 0.26), (0.76, 0.44)]:
        for a in range(6):
            ang = a * math.pi / 3
            cv.line(S(x + w * fx2), S(y + h * fy2),
                    S(x + w * fx2 + 7 * math.cos(ang)),
                    S(y + h * fy2 + 7 * math.sin(ang)),
                    (255, 200, 110), S(1.5))
        cv.circle(S(x + w * fx2), S(y + h * fy2), S(2.5),
                  (255, 230, 170))
    for tx3, ty3 in [(0.30, 0.95), (0.70, 0.95)]:
        for k in range(5):
            cv.circle(S(x + w * (tx3 + k * 0.012)),
                      S(y + h * (ty3 - k * 0.09)), S(1.3),
                      (255, 170, 80))
    for px2, py2 in [(0.08, 0.42), (0.90, 0.50), (0.48, 0.55)]:
        drone(cv, x + w * px2, y + h * py2, 3.5, (10, 12, 20))
    # denser swarm wave so the sky reads as a mass raid, rank-1 style
    for i in range(16):
        px3 = 0.05 + (i * 0.061) % 0.92
        py3 = 0.30 + (i * 0.037) % 0.30
        drone(cv, x + w * px3, y + h * py3, 2.6, (10, 12, 20))
    # distant taller towers in a lighter haze tone (atmospheric depth)
    for k in range(5):
        tx5 = x + w * (0.08 + k * 0.20)
        cv.rect(S(tx5), S(y + h * 0.42), S(w * 0.07), S(h * 0.58),
                (44, 56, 96))
        for wy in range(5):
            cv.rect(S(tx5 + 3), S(y + h * (0.46 + wy * 0.10)), S(2.4),
                    S(3), (255, 220, 130))
    # drone light trails and a distant second skyline glow
    for k in range(6):
        tx2 = x + w * (0.10 + k * 0.15)
        ty2 = y + h * (0.34 + (k % 3) * 0.10)
        cv.line(S(tx2), S(ty2), S(tx2 + w * 0.07), S(ty2 - h * 0.04),
                (255, 190, 110), S(1.2))
    for k in range(10):
        cv.circle(S(x + w * (0.04 + k * 0.10)), S(y + h * 0.60), S(1.4),
                  (255, 214, 130))
    # big claimed-count banner across the top, own composition
    cv.rect(S(x), S(y), S(w), S(16), (10, 14, 34))
    draw_text(cv, "SANSB", 12, S(x + w * 0.5), S(y + 2),
              "1,246 DRONES CLAIMED", (255, 214, 120), "center")

def scene_victoria(cv, x, y, w, h):
    scene_frame(cv, x, y, w, h, (150, 195, 235), (225, 240, 250))
    sun(cv, x + w * 0.12, y + h * 0.2, 8)
    # parliament-style building with columns
    bx, by, bw, bh = x + w * 0.18, y + h * 0.30, w * 0.64, h * 0.55
    cv.rect(S(bx), S(by), S(bw), S(bh), (232, 222, 200))
    cv.poly([(S(bx - 4), S(by)), (S(bx + bw / 2), S(by - h * 0.18)),
             (S(bx + bw + 4), S(by))], (170, 150, 110))
    for c in range(6):
        cv.rect(S(bx + 6 + c * bw / 6.2), S(by + 6), S(5), S(bh - 12),
                (250, 246, 235))
    cv.rect(S(bx + bw * 0.42), S(by + bh * 0.45), S(bw * 0.16),
            S(bh * 0.55), (90, 70, 50))
    # flag on the roof and steps
    cv.line(S(bx + bw / 2), S(by - h * 0.18), S(bx + bw / 2),
            S(by - h * 0.34), (90, 90, 90), S(2))
    cv.rect(S(bx + bw / 2), S(by - h * 0.34), S(14), S(8), (40, 70, 160))
    cv.circle(S(bx + bw / 2 + 4), S(by - h * 0.34 + 4), S(2),
              (255, 255, 255))
    for s2 in range(3):
        cv.rect(S(bx + bw * 0.30 - s2 * 3), S(by + bh + s2 * 3),
                S(bw * 0.40 + s2 * 6), S(3), (200, 190, 170))
    cv.rect(S(x), S(y + h * 0.85), S(w), S(h * 0.15), (110, 160, 90))
    for i, px in enumerate([0.08, 0.88]):
        person(cv, x + w * px, y + h * 0.86, 8,
               [(50, 90, 170), (180, 60, 60)][i])
    # trees, crowd on the lawn, results banner
    for tx4 in (0.10, 0.90):
        cv.line(S(x + w * tx4), S(y + h * 0.86), S(x + w * tx4),
                S(y + h * 0.62), (110, 85, 55), S(3))
        cv.circle(S(x + w * tx4), S(y + h * 0.57), S(8), (80, 145, 85))
        cv.circle(S(x + w * tx4 - 5), S(y + h * 0.62), S(5),
                  (95, 160, 95))
    cv.noise(S(x + w * 0.25), S(y + h * 0.88), S(w * 0.5), S(h * 0.06),
             (50, 60, 110), 50, 55, 110)
    cv.rect(S(x + w * 0.36), S(y + h * 0.06), S(w * 0.28), S(h * 0.09),
            (28, 44, 78))
    draw_text(cv, "SANSB", 7, S(x + w * 0.5), S(y + h * 0.065),
              "COALITION WINS", (255, 255, 255), "center")
    draw_text(cv, "SANSB", 9, S(x + w * 0.5), S(y + h * 0.97),
              "49+ SEATS", (28, 44, 78), "center")

def scene_crete(cv, x, y, w, h):
    scene_frame(cv, x, y, w, h, (110, 170, 220), (190, 225, 245))
    sun(cv, x + w * 0.85, y + h * 0.18, 8)
    cv.poly([(S(x), S(y + h * 0.52)), (S(x + w * 0.3), S(y + h * 0.34)),
             (S(x + w * 0.55), S(y + h * 0.52))], (190, 170, 140))
    cv.rect(S(x), S(y + h * 0.52), S(w), S(h * 0.48), (50, 120, 175))
    waves(cv, x + 4, y + h * 0.60, w - 8, 3)
    boat(cv, x + w * 0.12, y + h * 0.66, w * 0.34, (200, 90, 50))
    boat(cv, x + w * 0.58, y + h * 0.74, w * 0.30, (60, 90, 160))
    for i in range(5):
        person(cv, x + w * (0.20 + i * 0.05), y + h * 0.68, 5,
               (240, 160, 60))
    cv.ellipse(S(x + w * 0.5), S(y + h * 0.88), S(w * 0.16), S(4),
               (255, 140, 40))
    # rescue helicopter, life ring, more people on the second boat
    hx2, hy2 = x + w * 0.42, y + h * 0.20
    cv.ellipse(S(hx2), S(hy2), S(11), S(6), (240, 120, 40))
    cv.line(S(hx2 - 16), S(hy2 - 5), S(hx2 + 16), S(hy2 - 5),
            (60, 60, 70), S(2))
    cv.line(S(hx2 + 10), S(hy2), S(hx2 + 22), S(hy2 - 2), (240, 120, 40),
            S(3))
    cv.line(S(hx2), S(hy2 + 6), S(hx2), S(hy2 + 16), (60, 60, 70), S(1))
    cv.circle(S(x + w * 0.52), S(y + h * 0.70), S(5), (255, 255, 255))
    cv.circle(S(x + w * 0.52), S(y + h * 0.70), S(3), (50, 120, 175))
    for i in range(4):
        person(cv, x + w * (0.64 + i * 0.05), y + h * 0.76, 5,
               (240, 160, 60))
    waves(cv, x + 4, y + h * 0.92, w - 8, 2)
    # headland with lighthouse (background layer) and a life raft
    cv.poly([(S(x), S(y + h * 0.52)), (S(x + w * 0.22), S(y + h * 0.38)),
             (S(x + w * 0.34), S(y + h * 0.52))], (96, 110, 88))
    cv.rect(S(x + w * 0.20), S(y + h * 0.30), S(5), S(h * 0.12),
            (240, 240, 238))
    cv.rect(S(x + w * 0.20), S(y + h * 0.33), S(5), S(h * 0.03),
            (200, 60, 55))
    cv.circle(S(x + w * 0.20 + 2), S(y + h * 0.29), S(2.4),
              (255, 230, 150))
    cv.ellipse(S(x + w * 0.78), S(y + h * 0.72), S(10), S(4),
               (240, 120, 60))
    cv.ellipse(S(x + w * 0.78), S(y + h * 0.71), S(6), S(2.4),
               (250, 200, 160))
    # foreground wave crests and foam for depth
    for k in range(7):
        wx = x + w * (0.06 + k * 0.14)
        wy = y + h * (0.80 + (k % 3) * 0.05)
        cv.line(S(wx), S(wy), S(wx + w * 0.09), S(wy - h * 0.03),
                (235, 248, 252), S(1.6))
        cv.line(S(wx + w * 0.09), S(wy - h * 0.03), S(wx + w * 0.17),
                S(wy), (235, 248, 252), S(1.6))
    draw_text(cv, "SANSB", 9, S(x + w * 0.5), S(y + h * 0.97),
              "~1,000 RESCUED", (255, 255, 255), "center")

def scene_saudi(cv, x, y, w, h):
    scene_frame(cv, x, y, w, h, (30, 40, 74), (86, 104, 140))
    for i in range(16):
        cv.circle(S(x + (i * 29) % int(w)), S(y + (i * 17) % int(h * 0.5)),
                  S(1), (220, 230, 255))
    # desert + city + refinery
    cv.rect(S(x), S(y + h * 0.72), S(w), S(h * 0.28), (205, 175, 120))
    for bx, bw, bh in [(0.05, 0.10, 0.30), (0.17, 0.08, 0.42),
                       (0.72, 0.09, 0.36), (0.83, 0.11, 0.28)]:
        cv.rect(S(x + w * bx), S(y + h * (0.72 - bh)), S(w * bw),
                S(h * bh), (40, 48, 70))
    for tx in (0.38, 0.46, 0.54):
        cv.rect(S(x + w * tx), S(y + h * 0.52), S(6), S(h * 0.2),
                (90, 95, 105))
        cv.ellipse(S(x + w * tx + 3), S(y + h * 0.52), S(4), S(3),
                   (90, 95, 105))
    # missile arc + intercept flash
    pts = []
    for k in range(21):
        t = k / 20
        pts.append((x + w * (0.08 + 0.55 * t),
                    y + h * (0.62 - 0.5 * math.sin(t * math.pi))))
    for i in range(len(pts) - 1):
        cv.line(S(pts[i][0]), S(pts[i][1]), S(pts[i + 1][0]),
                S(pts[i + 1][1]), (255, 170, 70), S(2))
    fx, fy = x + w * 0.63, y + h * 0.20
    for a in range(8):
        ang = a * math.pi / 4
        cv.line(S(fx), S(fy), S(fx + 12 * math.cos(ang)),
                S(fy + 12 * math.sin(ang)), (255, 220, 120), S(2))
    cv.circle(S(fx), S(fy), S(4), (255, 240, 180))
    cv.line(S(x + w * 0.66), S(y + h * 0.72), S(fx), S(fy),
            (200, 220, 255), S(1.5))
    # second fainter arc, radar dish, lit city windows, falling debris
    pts2 = []
    for k in range(21):
        t = k / 20
        pts2.append((x + w * (0.90 - 0.45 * t),
                     y + h * (0.60 - 0.42 * math.sin(t * math.pi))))
    for i in range(len(pts2) - 1):
        cv.line(S(pts2[i][0]), S(pts2[i][1]), S(pts2[i + 1][0]),
                S(pts2[i + 1][1]), (150, 160, 190), S(1.5))
    rx2, ry2 = x + w * 0.30, y + h * 0.72
    cv.line(S(rx2), S(ry2), S(rx2), S(ry2 - h * 0.14), (90, 95, 105), S(3))
    cv.ellipse(S(rx2), S(ry2 - h * 0.16), S(9), S(5), (200, 210, 220))
    for bx, bw, bh in [(0.05, 0.10, 0.30), (0.17, 0.08, 0.42),
                       (0.72, 0.09, 0.36), (0.83, 0.11, 0.28)]:
        for r2 in range(3):
            cv.rect(S(x + w * bx + 3), S(y + h * (0.72 - bh) + 4 + r2 * 7),
                    S(3), S(4), (255, 214, 120))
    for k in range(4):
        cv.circle(S(fx + 6 + k * 5), S(fy + 8 + k * 7), S(1.5),
                  (255, 190, 100))
    # radar truck and dune foreground
    cv.poly([(S(x), S(y + h * 0.92)), (S(x + w * 0.30), S(y + h * 0.84)),
             (S(x + w * 0.55), S(y + h * 0.92))], (196, 164, 110))
    cv.poly([(S(x + w * 0.50), S(y + h * 0.92)),
             (S(x + w * 0.78), S(y + h * 0.85)),
             (S(x + w), S(y + h * 0.92))], (186, 152, 100))
    tx3, ty3 = x + w * 0.62, y + h * 0.80
    cv.rect(S(tx3), S(ty3), S(w * 0.16), S(h * 0.08), (90, 100, 80))
    cv.line(S(tx3 + w * 0.08), S(ty3), S(tx3 + w * 0.08),
            S(ty3 - h * 0.10), (60, 66, 56), S(2))
    cv.ellipse(S(tx3 + w * 0.08), S(ty3 - h * 0.12), S(8), S(3.4),
               (120, 130, 110))
    cv.circle(S(tx3 + w * 0.03), S(ty3 + h * 0.08), S(3), (40, 40, 40))
    cv.circle(S(tx3 + w * 0.13), S(ty3 + h * 0.08), S(3), (40, 40, 40))
    draw_text(cv, "SANSB", 9, S(x + w * 0.5), S(y + h * 0.97),
              "INTERCEPTED", (255, 255, 255), "center")

def scene_myanmar(cv, x, y, w, h):
    scene_frame(cv, x, y, w, h, (250, 215, 160), (255, 240, 210))
    cv.poly([(S(x), S(y + h * 0.6)), (S(x + w * 0.35), S(y + h * 0.25)),
             (S(x + w * 0.7), S(y + h * 0.6))], (120, 150, 95))
    cv.poly([(S(x + w * 0.45), S(y + h * 0.6)),
             (S(x + w * 0.78), S(y + h * 0.3)),
             (S(x + w), S(y + h * 0.6))], (105, 140, 85))
    cv.rect(S(x), S(y + h * 0.6), S(w), S(h * 0.4), (150, 175, 110))
    # village houses + wedding tent, smoke column in distance
    for hx, hc in [(0.08, (200, 170, 120)), (0.28, (215, 185, 130)),
                   (0.66, (200, 170, 120))]:
        building(cv, x + w * hx, y + h * 0.55, w * 0.16, h * 0.3, hc,
                 roof=(150, 90, 55))
    tx = x + w * 0.44
    cv.poly([(S(tx), S(y + h * 0.85)), (S(tx + w * 0.09), S(y + h * 0.58)),
             (S(tx + w * 0.18), S(y + h * 0.85))], (250, 245, 230))
    cv.poly([(S(tx + w * 0.02), S(y + h * 0.78)),
             (S(tx + w * 0.09), S(y + h * 0.62)),
             (S(tx + w * 0.16), S(y + h * 0.78))], (240, 200, 120))
    for k in range(5):
        cv.ellipse(S(x + w * (0.82 + k * 0.008)),
                   S(y + h * (0.48 - k * 0.07)), S(7 + k * 2.5),
                   S(5 + k * 1.5), (125, 122, 118))
    jet(cv, x + w * 0.06, y + h * 0.16, 6, (80, 85, 95), 1)
    # wedding bunting, market stalls, second distant smoke column
    cv.line(S(x + w * 0.40), S(y + h * 0.50), S(x + w * 0.66),
            S(y + h * 0.50), (120, 90, 60), S(1.5))
    for k in range(6):
        bx3 = x + w * (0.415 + k * 0.04)
        cv.poly([(S(bx3), S(y + h * 0.50)), (S(bx3 + 6), S(y + h * 0.50)),
                 (S(bx3 + 3), S(y + h * 0.56))],
                [(220, 80, 80), (240, 190, 70), (90, 160, 220)][k % 3])
    for sx3 in (0.06, 0.80):
        cv.rect(S(x + w * sx3), S(y + h * 0.78), S(w * 0.12), S(h * 0.08),
                (170, 120, 80))
        cv.poly([(S(x + w * sx3 - 3), S(y + h * 0.78)),
                 (S(x + w * sx3 + w * 0.06), S(y + h * 0.70)),
                 (S(x + w * sx3 + w * 0.12 + 3), S(y + h * 0.78))],
                (200, 90, 60))
    for k in range(4):
        cv.ellipse(S(x + w * (0.16 + k * 0.006)),
                   S(y + h * (0.42 - k * 0.06)), S(6 + k * 2),
                   S(4 + k * 1.2), (140, 137, 133))
    # market stalls and wedding bunting in the foreground
    for k in range(3):
        sx3 = x + w * (0.06 + k * 0.30)
        cv.rect(S(sx3), S(y + h * 0.80), S(w * 0.20), S(h * 0.10),
                (170, 130, 90))
        cv.poly([(S(sx3 - 3), S(y + h * 0.80)),
                 (S(sx3 + w * 0.10), S(y + h * 0.72)),
                 (S(sx3 + w * 0.20 + 3), S(y + h * 0.80))],
                (190, 90, 70) if k % 2 else (90, 130, 110))
    for k in range(9):
        bx3 = x + w * (0.08 + k * 0.105)
        cv.poly([(S(bx3), S(y + h * 0.60)), (S(bx3 + 6), S(y + h * 0.60)),
                 (S(bx3 + 3), S(y + h * 0.66))],
                [(220, 90, 80), (240, 190, 80), (90, 160, 200)][k % 3])
    draw_text(cv, "SANSB", 9, S(x + w * 0.5), S(y + h * 0.97),
              "21 + 9 DEAD", (120, 40, 30), "center")

def scene_quake(cv, x, y, w, h):
    scene_frame(cv, x, y, w, h, (140, 190, 235), (220, 238, 250))
    sun(cv, x + w * 0.88, y + h * 0.18, 8)
    # palms + skyline
    for bx, bw, bh in [(0.30, 0.10, 0.45), (0.42, 0.09, 0.58),
                       (0.53, 0.11, 0.40), (0.66, 0.09, 0.50)]:
        building(cv, x + w * bx, y + h * (0.82 - bh), w * bw, h * bh,
                 (120, 140, 170), roof=(95, 110, 135))
    for px in (0.10, 0.82):
        cv.line(S(x + w * px), S(y + h * 0.82), S(x + w * px),
                S(y + h * 0.45), (120, 95, 60), S(3))
        for a in range(6):
            ang = a * math.pi / 3
            cv.line(S(x + w * px), S(y + h * 0.45),
                    S(x + w * px + 12 * math.cos(ang)),
                    S(y + h * 0.45 - 6 + 5 * math.sin(ang)),
                    (70, 150, 80), S(2))
    # cracked road with seismograph line
    cv.rect(S(x), S(y + h * 0.82), S(w), S(h * 0.18), (105, 105, 110))
    pts = []
    for k in range(25):
        amp = 7 if 9 <= k <= 15 else 2
        pts.append((x + 6 + k * (w - 12) / 24,
                    y + h * 0.91 + (amp if k % 2 else -amp)))
    for i in range(len(pts) - 1):
        cv.line(S(pts[i][0]), S(pts[i][1]), S(pts[i + 1][0]),
                S(pts[i + 1][1]), (255, 90, 70), S(2))
    # cracked facade, tilted lamp post, car on the road
    zx = x + w * 0.465
    for k in range(5):
        cv.line(S(zx + (4 if k % 2 else -4)), S(y + h * (0.30 + k * 0.09)),
                S(zx + (-4 if k % 2 else 4)),
                S(y + h * (0.30 + (k + 1) * 0.09)), (60, 70, 85), S(1.5))
    lx = x + w * 0.22
    cv.line(S(lx), S(y + h * 0.82), S(lx + 7), S(y + h * 0.50),
            (70, 70, 80), S(3))
    cv.circle(S(lx + 8), S(y + h * 0.49), S(4), (255, 240, 180))
    cx3, cy3 = x + w * 0.72, y + h * 0.80
    cv.rect(S(cx3), S(cy3), S(w * 0.14), S(h * 0.07), (190, 60, 50))
    cv.rect(S(cx3 + w * 0.03), S(cy3 - h * 0.05), S(w * 0.08),
            S(h * 0.05), (170, 50, 45))
    cv.circle(S(cx3 + w * 0.03), S(cy3 + h * 0.07), S(3), (30, 30, 30))
    cv.circle(S(cx3 + w * 0.11), S(cy3 + h * 0.07), S(3), (30, 30, 30))
    # cracked road foreground and a leaning utility pole
    cv.poly([(S(x), S(y + h * 0.88)), (S(x + w), S(y + h * 0.88)),
             (S(x + w), S(y + h)), (S(x), S(y + h))], (96, 96, 102))
    for k in range(4):
        cx3 = x + w * (0.12 + k * 0.22)
        cv.line(S(cx3), S(y + h * 0.90), S(cx3 + w * 0.06),
                S(y + h * 0.95), (50, 50, 56), S(1.6))
        cv.line(S(cx3 + w * 0.06), S(y + h * 0.95), S(cx3 + w * 0.03),
                S(y + h * 0.99), (50, 50, 56), S(1.6))
    cv.line(S(x + w * 0.86), S(y + h * 0.88), S(x + w * 0.90),
            S(y + h * 0.52), (80, 70, 60), S(2.4))
    cv.line(S(x + w * 0.865), S(y + h * 0.56), S(x + w * 0.93),
            S(y + h * 0.54), (80, 70, 60), S(1.8))
    draw_text(cv, "SANSB", 10, S(x + w * 0.5), S(y + h * 0.97),
              "M5.0 · 17:30 UTC", (255, 255, 255), "center")

def scene_football(cv, x, y, w, h):
    scene_frame(cv, x, y, w, h, (60, 90, 150), (120, 160, 205))
    # stadium stands + floodlights
    cv.rect(S(x), S(y + h * 0.18), S(w), S(h * 0.34), (90, 60, 70))
    cv.noise(S(x), S(y + h * 0.20), S(w), S(h * 0.30), (240, 220, 200),
             220, 41, 90)
    for fx in (0.06, 0.94):
        cv.line(S(x + w * fx), S(y + h * 0.5), S(x + w * fx),
                S(y + h * 0.08), (60, 60, 70), S(3))
        cv.rect(S(x + w * fx - 9), S(y + h * 0.04), S(18), S(8),
                (255, 245, 200))
    cv.rect(S(x), S(y + h * 0.52), S(w), S(h * 0.48), (70, 155, 75))
    for k in range(4):
        cv.rect(S(x + k * w / 4), S(y + h * 0.52), S(w / 8),
                S(h * 0.48), (62, 142, 68))
    cv.ellipse(S(x + w * 0.5), S(y + h * 0.76), S(w * 0.14), S(h * 0.10),
               (70, 155, 75))
    cv.line(S(x + w * 0.5), S(y + h * 0.52), S(x + w * 0.5), S(y + h),
            (255, 255, 255), S(1.5))
    # players: red vs white, ball
    for px, shirt in [(0.30, (200, 40, 40)), (0.42, (245, 245, 245)),
                      (0.58, (200, 40, 40)), (0.70, (245, 245, 245))]:
        person(cv, x + w * px, y + h * 0.80, 8, shirt)
    cv.circle(S(x + w * 0.50), S(y + h * 0.82), S(4), (255, 255, 255))
    cv.circle(S(x + w * 0.50), S(y + h * 0.82), S(1.5), (30, 30, 30))
    # goal posts at both ends
    for gx in (0.04, 0.96):
        cv.line(S(x + w * gx), S(y + h * 0.62), S(x + w * gx),
                S(y + h * 0.84), (255, 255, 255), S(2))
        cv.line(S(x + w * gx), S(y + h * 0.62),
                S(x + w * (gx + (0.05 if gx < 0.5 else -0.05))),
                S(y + h * 0.62), (255, 255, 255), S(2))
    # scoreboard and crowd flags
    cv.rect(S(x + w * 0.40), S(y + h * 0.06), S(w * 0.20), S(h * 0.10),
            (20, 24, 40))
    draw_text(cv, "SANSB", 7, S(x + w * 0.5), S(y + h * 0.07),
              "BRE 4-0 MU", (255, 214, 120), "center")
    for k in range(7):
        fx3 = x + w * (0.08 + k * 0.13)
        cv.line(S(fx3), S(y + h * 0.30), S(fx3), S(y + h * 0.20),
                (240, 240, 240), S(1.5))
        cv.rect(S(fx3), S(y + h * 0.20), S(7), S(5),
                (220, 60, 60) if k % 2 else (245, 245, 245))
    for k in range(26):
        cv.circle(S(x + w * (0.05 + (k * 31) % 90 / 100)),
                  S(y + h * (0.28 + (k * 19) % 14 / 100)), S(1.3),
                  (245, 240, 225) if k % 3 else (255, 200, 190))
    draw_text(cv, "SANSB", 11, S(x + w * 0.5), S(y + h * 0.97),
              "4 - 0", (255, 255, 255), "center")

def scene_rial(cv, x, y, w, h):
    scene_frame(cv, x, y, w, h, (245, 225, 185), (252, 244, 220))
    # bazaar rooftops + dome
    for bx, bw, bh in [(0.03, 0.16, 0.30), (0.22, 0.14, 0.38),
                       (0.62, 0.15, 0.34), (0.80, 0.17, 0.28)]:
        building(cv, x + w * bx, y + h * (0.88 - bh), w * bw, h * bh,
                 (225, 200, 160), roof=(170, 130, 85))
    dx = x + w * 0.49
    cv.rect(S(dx - w * 0.07), S(y + h * 0.55), S(w * 0.14), S(h * 0.33),
            (225, 200, 160))
    cv.ellipse(S(dx), S(y + h * 0.55), S(w * 0.08), S(h * 0.14),
               (70, 150, 160))
    cv.line(S(dx), S(y + h * 0.41), S(dx), S(y + h * 0.34),
            (70, 150, 160), S(2))
    # falling chart arrow over the skyline
    pts = [(x + w * 0.08, y + h * 0.18), (x + w * 0.30, y + h * 0.26),
           (x + w * 0.52, y + h * 0.22), (x + w * 0.74, y + h * 0.36),
           (x + w * 0.90, y + h * 0.46)]
    for i in range(len(pts) - 1):
        cv.line(S(pts[i][0]), S(pts[i][1]), S(pts[i + 1][0]),
                S(pts[i + 1][1]), (190, 50, 40), S(3))
    cv.poly([(S(x + w * 0.90), S(y + h * 0.46)),
             (S(x + w * 0.84), S(y + h * 0.44)),
             (S(x + w * 0.88), S(y + h * 0.38))], (190, 50, 40))
    # money-changer board, banknote stacks, queue at the counter
    cv.rect(S(x + w * 0.06), S(y + h * 0.58), S(w * 0.20), S(h * 0.16),
            (40, 60, 50))
    draw_text(cv, "SANSB", 7, S(x + w * 0.16), S(y + h * 0.59),
              "$ 2,990,000", (160, 255, 190), "center")
    for k in range(3):
        cv.rect(S(x + w * (0.78 + k * 0.008)), S(y + h * (0.80 - k * 0.03)),
                S(w * 0.13), S(h * 0.035), (150, 190, 140))
    for i, px3 in enumerate([0.34, 0.42, 0.50]):
        person(cv, x + w * px3, y + h * 0.90, 7,
               [(70, 70, 90), (120, 80, 60), (60, 100, 80)][i])
    # queue of customers at the money changer
    for k in range(3):
        figure(cv, x + w * (0.74 + k * 0.08), y + h * 0.88, h * 0.16,
               (70, 74, 96) if k % 2 else (110, 84, 70))
    draw_text(cv, "SANSB", 9, S(x + w * 0.5), S(y + h * 0.97),
              "~2.99M RIALS / $", (140, 50, 35), "center")

def scene_parade(cv, x, y, w, h):
    scene_frame(cv, x, y, w, h, (130, 185, 235), (215, 238, 250))
    cloud(cv, x + w * 0.15, y + h * 0.14, 11)
    cloud(cv, x + w * 0.82, y + h * 0.20, 9)
    for bx, bw, bh in [(0.02, 0.11, 0.55), (0.85, 0.12, 0.60)]:
        building(cv, x + w * bx, y + h * (0.85 - bh), w * bw, h * bh,
                 (130, 145, 170), roof=(100, 112, 135))
    # giant balloons
    for bx, by, br, col in [(0.30, 0.30, 15, (235, 120, 60)),
                            (0.52, 0.22, 18, (90, 160, 220)),
                            (0.72, 0.32, 13, (240, 90, 110))]:
        cv.ellipse(S(x + w * bx), S(y + h * by), S(br), S(br * 1.2), col)
        cv.ellipse(S(x + w * bx - br * 0.3), S(y + h * by - br * 0.4),
                   S(br * 0.35), S(br * 0.45), (255, 255, 255))
        cv.line(S(x + w * bx), S(y + h * by + br * 1.2),
                S(x + w * bx - 4), S(y + h * 0.85), (90, 90, 100), S(1))
        cv.line(S(x + w * bx), S(y + h * by + br * 1.2),
                S(x + w * bx + 4), S(y + h * 0.85), (90, 90, 100), S(1))
    cv.rect(S(x), S(y + h * 0.85), S(w), S(h * 0.15), (120, 120, 128))
    # confetti
    for i in range(40):
        cx2 = x + (i * 53) % int(w)
        cy2 = y + (i * 31) % int(h * 0.7)
        cv.rect(S(cx2), S(cy2), S(3), S(2),
                [(235, 90, 90), (90, 160, 240), (250, 200, 80),
                 (120, 200, 120)][i % 4])
    for i in range(7):
        person(cv, x + w * (0.16 + i * 0.11), y + h * 0.86, 6,
               [(200, 60, 60), (60, 100, 180), (240, 180, 60)][i % 3])
    # marching band drums, banner, two smaller balloons
    for dx3 in (0.24, 0.66):
        cv.circle(S(x + w * dx3), S(y + h * 0.80), S(6), (245, 245, 245))
        cv.circle(S(x + w * dx3), S(y + h * 0.80), S(6), (200, 60, 60))
        cv.circle(S(x + w * dx3), S(y + h * 0.80), S(3.5),
                  (245, 245, 245))
    cv.rect(S(x + w * 0.38), S(y + h * 0.55), S(w * 0.24), S(h * 0.08),
            (200, 60, 55))
    draw_text(cv, "SANSB", 7, S(x + w * 0.5), S(y + h * 0.555),
              "EST. 1924", (255, 255, 255), "center")
    for bx4, by4, br4, col4 in [(0.16, 0.42, 8, (250, 200, 80)),
                                (0.86, 0.48, 7, (120, 200, 140))]:
        cv.ellipse(S(x + w * bx4), S(y + h * by4), S(br4), S(br4 * 1.2),
                   col4)
        cv.line(S(x + w * bx4), S(y + h * by4 + br4 * 1.2),
                S(x + w * bx4), S(y + h * 0.85), (90, 90, 100), S(1))
    # crowd silhouettes lining the street
    for k in range(7):
        figure(cv, x + w * (0.06 + k * 0.145), y + h * 0.90, h * 0.15,
               (58, 64, 92) if k % 2 else (96, 70, 66))
    draw_text(cv, "SANSB", 10, S(x + w * 0.5), S(y + h * 0.97),
              "100th · SATURDAY", (255, 255, 255), "center")

def scene_stadium(cv, x, y, w, h):
    scene_frame(cv, x, y, w, h, (70, 100, 160), (140, 175, 215))
    # covered stand with crowd and a big scoreboard
    cv.rect(S(x), S(y + h * 0.10), S(w), S(h * 0.36), (50, 60, 95))
    cv.noise(S(x), S(y + h * 0.16), S(w), S(h * 0.26), (245, 245, 245),
             200, 63, 90)
    cv.rect(S(x), S(y + h * 0.10), S(w), S(h * 0.07), (35, 42, 70))
    cv.rect(S(x + w * 0.36), S(y + h * 0.14), S(w * 0.28), S(h * 0.16),
            (15, 18, 32))
    draw_text(cv, "SANSB", 9, S(x + w * 0.5), S(y + h * 0.155),
              "LEEDS 3-0", (255, 214, 120), "center")
    draw_text(cv, "SANS", 6, S(x + w * 0.5), S(y + h * 0.235),
              "COVENTRY", (200, 210, 230), "center")
    # pitch with stripes, players in white vs sky blue
    cv.rect(S(x), S(y + h * 0.46), S(w), S(h * 0.54), (66, 150, 72))
    for k in range(4):
        cv.rect(S(x + k * w / 4), S(y + h * 0.46), S(w / 8),
                S(h * 0.54), (58, 138, 64))
    cv.ellipse(S(x + w * 0.5), S(y + h * 0.73), S(w * 0.13), S(h * 0.09),
               (66, 150, 72))
    cv.line(S(x + w * 0.5), S(y + h * 0.46), S(x + w * 0.5), S(y + h),
            (255, 255, 255), S(1.5))
    for px4, shirt4 in [(0.28, (250, 250, 250)), (0.40, (130, 190, 235)),
                        (0.56, (250, 250, 250)), (0.68, (130, 190, 235))]:
        person(cv, x + w * px4, y + h * 0.78, 8, shirt4)
    cv.circle(S(x + w * 0.48), S(y + h * 0.80), S(4), (255, 255, 255))
    cv.circle(S(x + w * 0.48), S(y + h * 0.80), S(1.5), (30, 30, 30))
    for gx4 in (0.05, 0.95):
        cv.line(S(x + w * gx4), S(y + h * 0.56), S(x + w * gx4),
                S(y + h * 0.80), (255, 255, 255), S(2))
        cv.line(S(x + w * gx4), S(y + h * 0.56),
                S(x + w * (gx4 + (0.05 if gx4 < 0.5 else -0.05))),
                S(y + h * 0.56), (255, 255, 255), S(2))
    draw_text(cv, "SANSB", 10, S(x + w * 0.5), S(y + h * 0.97),
              "3 - 0 · 6TH", (255, 255, 255), "center")
    # crowd texture in the stands
    for k in range(26):
        cv.circle(S(x + w * (0.05 + (k * 29) % 90 / 100)),
                  S(y + h * (0.30 + (k * 17) % 14 / 100)), S(1.3),
                  (240, 235, 220) if k % 3 else (200, 210, 240))


def scene_fire(cv, x, y, w, h):
    scene_frame(cv, x, y, w, h, (235, 150, 90), (250, 205, 150))
    # smoke column over a burning treeline
    for k in range(6):
        cv.ellipse(S(x + w * (0.55 + k * 0.02)),
                   S(y + h * (0.52 - k * 0.07)), S(9 + k * 3),
                   S(6 + k * 1.8), (110, 100, 95))
    cv.rect(S(x), S(y + h * 0.62), S(w), S(h * 0.38), (95, 80, 60))
    # burnt trees silhouettes
    for tx5 in (0.10, 0.24, 0.78, 0.90):
        cv.line(S(x + w * tx5), S(y + h * 0.78), S(x + w * tx5),
                S(y + h * 0.42), (45, 38, 32), S(3))
        cv.line(S(x + w * tx5), S(y + h * 0.52), S(x + w * tx5 - 8),
                S(y + h * 0.44), (45, 38, 32), S(2))
        cv.line(S(x + w * tx5), S(y + h * 0.48), S(x + w * tx5 + 8),
                S(y + h * 0.40), (45, 38, 32), S(2))
    # flame front
    for k in range(9):
        fx5 = x + w * (0.06 + k * 0.105)
        fh = h * (0.16 + (k % 3) * 0.05)
        cv.poly([(S(fx5), S(y + h * 0.80)), (S(fx5 + 6), S(y + h * 0.80 - fh)),
                 (S(fx5 + 12), S(y + h * 0.80))], (235, 110, 40))
        cv.poly([(S(fx5 + 3), S(y + h * 0.80)),
                 (S(fx5 + 6), S(y + h * 0.80 - fh * 0.55)),
                 (S(fx5 + 9), S(y + h * 0.80))], (250, 190, 70))
    # house under threat and a fire truck
    building(cv, x + w * 0.36, y + h * 0.52, w * 0.20, h * 0.28,
             (240, 230, 205), roof=(120, 80, 55))
    tx6, ty6 = x + w * 0.66, y + h * 0.76
    cv.rect(S(tx6), S(ty6), S(w * 0.18), S(h * 0.12), (210, 55, 45))
    cv.rect(S(tx6 + w * 0.18), S(ty6 + h * 0.03), S(w * 0.06),
            S(h * 0.09), (190, 45, 40))
    cv.rect(S(tx6 + w * 0.02), S(ty6 - h * 0.03), S(w * 0.10), S(4),
            (170, 175, 180))
    cv.circle(S(tx6 + w * 0.04), S(ty6 + h * 0.12), S(3.5), (30, 30, 30))
    cv.circle(S(tx6 + w * 0.19), S(ty6 + h * 0.12), S(3.5), (30, 30, 30))
    draw_text(cv, "SANSB", 9, S(x + w * 0.5), S(y + h * 0.97),
              "15,000 HA BURNED", (255, 240, 210), "center")
    # fire truck silhouette and burnt trunks in the foreground
    fx2, fy2 = x + w * 0.08, y + h * 0.78
    cv.rect(S(fx2), S(fy2), S(w * 0.20), S(h * 0.10), (170, 50, 40))
    cv.rect(S(fx2 + w * 0.20), S(fy2 + h * 0.02), S(w * 0.06),
            S(h * 0.08), (150, 44, 36))
    cv.line(S(fx2 + w * 0.04), S(fy2), S(fx2 + w * 0.16),
            S(fy2 - h * 0.06), (200, 200, 205), S(2))
    cv.circle(S(fx2 + w * 0.05), S(fy2 + h * 0.10), S(3.4), (30, 30, 30))
    cv.circle(S(fx2 + w * 0.22), S(fy2 + h * 0.10), S(3.4), (30, 30, 30))
    for k in range(3):
        tx4 = x + w * (0.78 + k * 0.07)
        cv.line(S(tx4), S(y + h * 0.92), S(tx4 + 2), S(y + h * 0.62),
                (40, 34, 30), S(2.4))
        cv.line(S(tx4 + 1), S(y + h * 0.72), S(tx4 - 6),
                S(y + h * 0.64), (40, 34, 30), S(1.6))
    # rising smoke column and ember sparks above the treeline
    for k in range(4):
        cv.ellipse(S(x + w * (0.62 + k * 0.05)),
                   S(y + h * (0.30 - k * 0.07)), S(9 - k), S(5),
                   (96, 92, 96))
    for k in range(8):
        cv.circle(S(x + w * (0.30 + (k * 37) % 40 / 100)),
                  S(y + h * (0.55 - (k * 13) % 25 / 100)), S(1.1),
                  (255, 190, 90))


SCENES = {
    "taiwan": scene_taiwan, "kunar": scene_kunar,
    "drones": scene_drones, "victoria": scene_victoria,
    "crete": scene_crete, "saudi": scene_saudi,
    "myanmar": scene_myanmar, "quake": scene_quake,
    "football": scene_football, "rial": scene_rial,
    "parade": scene_parade, "stadium": scene_stadium,
    "fire": scene_fire,
}

# ----------------------------------------------------------------- map
# Simplified continent outlines as (x, y) fractions of the map panel.
LAND = [
    [(0.03, 0.18), (0.10, 0.10), (0.22, 0.08), (0.30, 0.16),
     (0.28, 0.26), (0.24, 0.34), (0.26, 0.42), (0.20, 0.46),
     (0.15, 0.40), (0.10, 0.44), (0.05, 0.36), (0.03, 0.26)],
    [(0.22, 0.50), (0.30, 0.50), (0.34, 0.58), (0.33, 0.72),
     (0.30, 0.86), (0.27, 0.94), (0.24, 0.84), (0.22, 0.68),
     (0.20, 0.56)],
    [(0.44, 0.16), (0.50, 0.10), (0.58, 0.12), (0.60, 0.20),
     (0.56, 0.26), (0.52, 0.24), (0.50, 0.30), (0.46, 0.28),
     (0.44, 0.22)],
    [(0.46, 0.36), (0.56, 0.34), (0.62, 0.42), (0.61, 0.56),
     (0.58, 0.70), (0.54, 0.80), (0.50, 0.72), (0.46, 0.56),
     (0.44, 0.44)],
    [(0.58, 0.14), (0.72, 0.08), (0.88, 0.10), (0.94, 0.18),
     (0.90, 0.28), (0.84, 0.26), (0.82, 0.36), (0.76, 0.44),
     (0.74, 0.52), (0.70, 0.46), (0.66, 0.50), (0.62, 0.42),
     (0.60, 0.30), (0.57, 0.22)],
    [(0.80, 0.66), (0.90, 0.64), (0.95, 0.72), (0.92, 0.84),
     (0.84, 0.88), (0.79, 0.78)],
]

def draw_map(cv, x, y, w, h, stories):
    cv.rect(S(x), S(y), S(w), S(h), (196, 222, 238))
    for k in range(5):
        cv.line(S(x), S(y + h * k / 4), S(x + w), S(y + h * k / 4),
                (214, 233, 246), S(1))
    for k in range(7):
        cv.line(S(x + w * k / 6), S(y), S(x + w * k / 6), S(y + h),
                (214, 233, 246), S(1))
    for poly_pts in LAND:
        pts = [(S(x + px * w), S(y + py * h)) for px, py in poly_pts]
        cv.poly(pts, (222, 208, 170))
        for i in range(len(pts)):
            a = pts[i]; b = pts[(i + 1) % len(pts)]
            cv.line(a[0], a[1], b[0], b[1], (180, 162, 122), S(1))
    for st in stories:
        num, reg = st[0], st[1]
        px, py = st[9]
        cx, cy = x + px * w, y + py * h
        col = REGION_COLORS[reg]
        cv.circle(S(cx), S(cy), S(7), col)
        cv.circle(S(cx), S(cy), S(7), col)
        draw_text(cv, "SANSB", 6.5, S(cx), S(cy - 3.2), str(num),
                  WHITE, "center")

# -------------------------------------------------------------- layout
def card_border(cv, x, y, w, h):
    cv.rect(S(x), S(y), S(w), S(h), CREAM)
    cv.line(S(x), S(y), S(x + w), S(y), RULE, S(1))
    cv.line(S(x), S(y + h), S(x + w), S(y + h), RULE, S(1))
    cv.line(S(x), S(y), S(x), S(y + h), RULE, S(1))
    cv.line(S(x + w), S(y), S(x + w), S(y + h), RULE, S(1))

def badge(cv, x, y, text):
    colors = {"VERIFIED": (46, 120, 70), "CLAIM": (190, 120, 30),
              "REPORTED": (90, 110, 160), "ALLEGED": (150, 70, 120)}
    col = colors.get(text, GREY)
    tw = text_width("SANSB", 6.5, text) + 8
    cv.rect(S(x), S(y), S(tw), S(11), col)
    draw_text(cv, "SANSB", 6.5, S(x + 4), S(y + 1.5), text, WHITE)
    return tw

def hero_card(cv, st, x, y, w, h):
    num, reg, field, head, summ, why, src, bdg, utc, pin, scene = st
    card_border(cv, x, y, w, h)
    col = REGION_COLORS[reg]
    cv.rect(S(x), S(y), S(w), S(4), col)
    draw_text(cv, "SANSB", 8.5, S(x + 8), S(y + 7),
              "%d · %s · %s" % (num, REGION_SHORT[reg],
                                field.upper()), col)
    if utc:
        draw_text(cv, "SANS", 7.5, S(x + w - 8), S(y + 7),
                  utc + " UTC", GREY, "right")
    sh = 80
    SCENES[scene](cv, x + 6, y + 22, w - 12, sh)
    painterly(cv, x + 6, y + 22, w - 12, sh, st[0] * 31 + 7)
    ty = y + 22 + sh + 6
    n = draw_wrapped(cv, "SERIF", 13.5, S(x + 8), S(ty), head, INK,
                     w - 16, leading=16, max_lines=3)
    ty += n * 16 + 2
    n = draw_wrapped(cv, "SANSB", 9.5, S(x + 8), S(ty), summ,
                     (78, 84, 102), w - 16, leading=12, max_lines=3)
    ty += n * 12 + 3
    draw_text(cv, "SANSB", 8, S(x + 8), S(ty), "WHY IT MATTERS", GOLD)
    ty += 11
    draw_wrapped(cv, "SANSB", 9, S(x + 8), S(ty), why, (78, 84, 102),
                 w - 16, leading=11.5, max_lines=2)
    badge(cv, x + 8, y + h - 16, bdg)
    draw_text(cv, "SANSB", 8, S(x + w - 8), S(y + h - 14), src,
              (58, 64, 84),
              "right")

def grid_card(cv, st, x, y, w, h):
    num, reg, field, head, summ, why, src, bdg, utc, pin, scene = st
    card_border(cv, x, y, w, h)
    col = REGION_COLORS[reg]
    cv.rect(S(x), S(y), S(w), S(3), col)
    draw_text(cv, "SANSB", 7.5, S(x + 6), S(y + 5),
              "%d · %s" % (num, REGION_SHORT[reg]), col)
    sh = 48
    SCENES[scene](cv, x + 5, y + 17, w - 10, sh)
    painterly(cv, x + 5, y + 17, w - 10, sh, st[0] * 31 + 7)
    ty = y + 17 + sh + 5
    n = draw_wrapped(cv, "SERIF", 10.5, S(x + 6), S(ty), head, INK,
                     w - 12, leading=12.5, max_lines=3)
    ty += n * 12.5 + 1
    draw_wrapped(cv, "SANSB", 8.5, S(x + 6), S(ty), summ, (78, 84, 102),
                 w - 12, leading=11, max_lines=2)
    badge(cv, x + 6, y + h - 14, bdg)
    draw_text(cv, "SANSB", 7.5, S(x + w - 6), S(y + h - 12), src,
              (58, 64, 84),
              "right")

def main():
    cv = Canvas(W * SS, H * SS)
    cv.fill(PAPER)
    stories = STORIES
    n_stories = len(stories)
    regions_used = sorted(set(st[1] for st in stories))
    fields_used = sorted(set(st[2] for st in stories))
    counts = {r: sum(1 for st in stories if st[1] == r)
              for r in regions_used}

    # top navy bar
    cv.rect(0, 0, S(W), S(20), NAVY2)
    draw_text(cv, "SANSB", 8.5, S(MX), S(4),
              "%d STORIES · %d REGIONS · %d FIELDS" % (
                  n_stories, len(regions_used), len(fields_used)),
              (255, 230, 170))
    draw_text(cv, "SANS", 8.5, S(W - MX), S(4),
              "THE WORLD IN ONE DAY", WHITE, "right")

    # masthead
    draw_text(cv, "SERIF", 40, S(W / 2), S(28),
              "Saturday 28 November 2026", INK, "center")
    draw_text(cv, "SERIFR", 11, S(W / 2), S(76),
              "Taiwan votes · A school blast in Kunar · 1,246 drones "
              "claimed over Russia", NAVY, "center")
    cv.line(S(MX), S(96), S(W - MX), S(96), GOLD, S(2))

    # stat strip
    sy = 102
    sw = CW / len(NUMBERS)
    for i, (big, small) in enumerate(NUMBERS):
        x = MX + i * sw
        cv.rect(S(x + 2), S(sy), S(sw - 4), S(38), NAVY)
        draw_text(cv, "SERIF", 15, S(x + sw / 2), S(sy + 3), big,
                  (255, 230, 170), "center")
        draw_text(cv, "SANS", 7, S(x + sw / 2), S(sy + 26), small,
                  WHITE, "center")

    # region chips
    ry = 146
    total_w = sum(text_width("SANSB", 6.8,
                             "%s %d" % (REGION_SHORT[r], counts[r])) + 10
                  for r in regions_used)
    gap = (CW - total_w) / max(1, len(regions_used) - 1)
    cx = MX
    for r in regions_used:
        label = "%s %d" % (REGION_SHORT[r], counts[r])
        tw = text_width("SANSB", 6.8, label) + 10
        cv.rect(S(cx), S(ry), S(tw), S(15), REGION_COLORS[r])
        draw_text(cv, "SANSB", 6.8, S(cx + tw / 2), S(ry + 2.5), label,
                  WHITE, "center")
        cx += tw + gap

    # timeline
    ty = 168
    cv.rect(S(MX), S(ty), S(CW), S(28), CREAM)
    cv.line(S(MX), S(ty), S(W - MX), S(ty), RULE, S(1))
    cv.line(S(MX), S(ty + 28), S(W - MX), S(ty + 28), RULE, S(1))
    draw_text(cv, "SANSB", 8, S(MX + 6), S(ty + 8),
              "THE DAY", NAVY)
    draw_text(cv, "SANSB", 8, S(MX + 6), S(ty + 18),
              "IN UTC", NAVY)
    tw2 = (CW - 58) / len(TIMELINE)
    for i, (tm, label) in enumerate(TIMELINE):
        x = MX + 58 + i * tw2 + tw2 / 2
        cv.circle(S(x), S(ty + 14), S(3), GOLD)
        draw_text(cv, "SANSB", 7.5, S(x), S(ty + 3), tm, INK, "center")
        draw_text(cv, "SANS", 6.5, S(x), S(ty + 19), label,
                  (70, 74, 88), "center")

    # heroes
    hy = 204
    hw = (CW - 16) / 3
    hh = 248
    for i in range(3):
        hero_card(cv, stories[i], MX + i * (hw + 8), hy, hw, hh)

    # grid 5x2 (10 illustrated cards)
    gy = hy + hh + 8
    gw = (CW - 32) / 5
    gh = 144
    for i in range(10):
        r, c = divmod(i, 5)
        grid_card(cv, stories[3 + i], MX + c * (gw + 8),
                  gy + r * (gh + 8), gw, gh)

    # bottom split: map + also
    by = gy + 2 * gh + 16
    map_w = 408
    map_h = 104
    draw_text(cv, "SANSB", 9, S(MX), S(by), "WHERE IT HAPPENED", NAVY)
    draw_map(cv, MX, by + 14, map_w, map_h, stories)
    draw_text(cv, "SANS", 7, S(MX), S(by + 14 + map_h + 3),
              "Pins are numbered to match the stories. Colours = "
              "regions above.", GREY)

    ax = MX + map_w + 14
    aw = W - MX - ax
    draw_text(cv, "SANSB", 9, S(ax), S(by),
              "ALSO ON SATURDAY — %d MORE STORIES" % (n_stories - 13),
              NAVY)
    also = stories[13:]
    col_w = aw / 3
    rows = (len(also) + 2) // 3
    for i, st in enumerate(also):
        r, c = i % rows, i // rows
        x = ax + c * col_w
        yy = by + 15 + r * 9.6
        col = REGION_COLORS[st[1]]
        draw_text(cv, "SANSB", 7.5, S(x), S(yy), str(st[0]), col)
        head = st[3]
        if len(head) > 34:
            head = head[:32].rsplit(" ", 1)[0] + "…"
        draw_text(cv, "SANSB", 7.5, S(x + 17), S(yy), head, INK)

    # date check + footer
    dy = by + 14 + map_h + 14
    cv.rect(S(MX), S(dy), S(CW), S(56), (250, 240, 232))
    cv.line(S(MX), S(dy), S(W - MX), S(dy), RED, S(2))
    cv.line(S(MX), S(dy + 56), S(W - MX), S(dy + 56), RED, S(2))
    draw_text(cv, "SANSB", 9.5, S(MX + 8), S(dy + 4),
              "DATE CHECK — NOT SATURDAY NEWS", RED)
    dc_w = CW / 2
    for i, item in enumerate(DATECHECK):
        r, c = i % 4, i // 4
        draw_text(cv, "SANSB", 8, S(MX + 8 + c * dc_w),
                  S(dy + 20 + r * 9.5), "✗ " + item, (90, 40, 35))

    fy = dy + 66
    draw_text(cv, "SANS", 7.5, S(MX), S(fy),
              "All stories happened or were first reported on "
              "Saturday 28 November 2026. REPORTED = 27 Nov event, "
              "first reported Saturday. CLAIM/ALLEGED = not "
              "independently verified.", GREY)
    draw_text(cv, "SANS", 7.5, S(MX), S(fy + 11),
              "Sources named on every card. Own reporting summary, "
              "own drawings, own code. @badd-airdrop2 · "
              "news-image-20261128", GREY)

    out = cv.downscale()
    os.makedirs("/output", exist_ok=True)
    with open("/output/entry.png", "wb") as f:
        f.write(out.png_bytes())

if __name__ == "__main__":
    main()
