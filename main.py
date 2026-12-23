#!/usr/bin/env python3
"""Corgi Astronaut Slurping Ramen in Zero Gravity.

A self-contained, deterministic procedural illustration.  It renders one
1024x1024 PNG with nothing but the Python standard library:

    python3 -P -s main.py [output_path]

The default output path is /output/entry.png (the parent folder is created
if missing).  An optional first argument or the OUTPUT_PATH environment
variable overrides it for local previews.

The picture is drawn on a small raster canvas (supersampled 2x, then box
filtered down) using flat fills, thick dark outlines and a limited palette:
a deep-navy space-station wall, a huge riveted porthole showing Earth on the
left, and a cheerful corgi in a tiny spacesuit floating diagonally on the
right, wrestling a red cup of instant ramen with chopsticks.
"""

import math
import os
import struct
import sys
import zlib

SIZE = 1024          # final image edge in pixels
SS = 2               # supersampling factor (anti-aliasing)
DEFAULT_OUTPUT = "/output/entry.png"


# --------------------------------------------------------------------------
# Palette
# --------------------------------------------------------------------------

INK = (26, 20, 34)              # main dark outline colour

# Space-station interior
BG_NAVY = (14, 24, 52)
HALO_NAVY = (19, 34, 74)
PANEL_LIGHT = (20, 34, 72)
PANEL_DARK = (10, 18, 40)
BEAM_NAVY = (9, 17, 38)
SEAM_NAVY = (7, 13, 30)
RIVET_BLUE = (46, 64, 112)

# Porthole
RIM_SHADOW = (8, 15, 36)
RIM_GREY = (201, 211, 223)
RIM_LIGHT = (241, 245, 250)
RIM_SHADE = (164, 178, 196)
RIVET_GREY = (237, 242, 247)

# Space and Earth
GLASS_SPACE = (8, 16, 36)
ATMO_OUTER = (27, 74, 128)
ATMO_MID = (42, 132, 174)
ATMO_INNER = (88, 205, 228)
OCEAN = (31, 111, 214)
OCEAN_LIGHT = (47, 134, 230)
OCEAN_DARK = (24, 89, 184)
LAND_GREEN = (63, 174, 99)
LAND_GREEN_LIGHT = (92, 201, 122)
LAND_TAN = (216, 179, 106)
LAND_TAN_DARK = (197, 154, 82)
CLOUD = (250, 253, 255)
CLOUD_SHADE = (207, 228, 250)

# Corgi
FUR = (242, 151, 60)
FUR_SHADE = (214, 116, 42)
CREAM = (255, 243, 220)
CREAM_SHADE = (244, 221, 182)
EAR_PINK = (250, 184, 168)
NOSE_DARK = (44, 28, 38)
EYE_DARK = (34, 22, 30)
IRIS = (92, 52, 32)
BROW = (122, 66, 30)
CHEEK = (255, 142, 142)
TONGUE = (255, 110, 138)
TONGUE_LINE = (224, 76, 108)
MOUTH_DARK = (92, 30, 44)
WHISKER = (201, 155, 110)

# Spacesuit
SUIT_WHITE = (242, 246, 251)
SUIT_SHADE = (206, 221, 236)
SUIT_LEG = (236, 242, 249)
TRIM_ORANGE = (245, 158, 43)
TRIM_TEAL = (46, 196, 182)
TRIM_TEAL_DARK = (28, 150, 142)
PACK_GREY = (206, 221, 236)
PACK_PAD = (176, 196, 222)
PANEL_DARK = (30, 44, 82)
BTN_RED = (255, 90, 95)
BTN_TEAL = (46, 196, 182)
BTN_YELLOW = (255, 210, 63)
HELMET_CYAN = (166, 233, 244)
HELMET_LIGHT = (232, 250, 253)

# Ramen
CUP_RED = (230, 57, 70)
CUP_DARK = (194, 43, 58)
CUP_CREAM = (255, 244, 220)
BROTH = (233, 140, 60)
NOODLE = (255, 211, 78)
NOODLE_LIGHT = (255, 238, 160)
NOODLE_DARK = (232, 158, 52)
WOOD = (217, 158, 92)
WOOD_LIGHT = (241, 196, 134)
YOLK = (255, 176, 0)
YOLK_LIGHT = (255, 214, 102)
EGG_WHITE = (255, 252, 244)
NARUTO_PINK = (255, 123, 169)
DROPLET = (255, 179, 71)
SPOON_GREY = (215, 225, 236)
SPOON_LIGHT = (245, 249, 253)
SPARKLE = (255, 243, 196)
STAR_WHITE = (255, 255, 255)
STAR_BLUE = (207, 228, 255)
STAR_WARM = (255, 233, 176)


# --------------------------------------------------------------------------
# Raster canvas
# --------------------------------------------------------------------------

class Canvas:
    """RGB byte-buffer canvas addressed in logical 1024x1024 coordinates.

    Every drawing primitive works on device rows of the supersampled buffer,
    turns the shape into one or more horizontal spans in logical units, clips
    those spans against a stack of circular clips, and blits the spans with a
    fast bytes slice assignment.
    """

    def __init__(self, size=SIZE, ss=SS):
        self.out = size
        self.ss = ss
        self.W = size * ss
        self.H = size * ss
        self.buf = bytearray(self.W * self.H * 3)
        self.clips = []

    # -- clipping ----------------------------------------------------------
    def push_clip(self, cx, cy, r):
        self.clips.append((cx, cy, r))

    def pop_clip(self):
        self.clips.pop()

    # -- low level ---------------------------------------------------------
    def _rows(self, y0, y1):
        ss = self.ss
        a = max(0, int(math.floor(y0 * ss)) - 1)
        b = min(self.H, int(math.ceil(y1 * ss)) + 2)
        return range(a, b)

    def emit(self, y, yl, spans, color):
        """Fill logical x-spans on device row y (whose logical y is yl)."""
        for cx, cy, r in self.clips:
            dy = yl - cy
            if dy <= -r or dy >= r:
                return
            dx = math.sqrt(r * r - dy * dy)
            lo, hi = cx - dx, cx + dx
            kept = []
            for a, b in spans:
                if a < lo:
                    a = lo
                if b > hi:
                    b = hi
                if b > a:
                    kept.append((a, b))
            if not kept:
                return
            spans = kept
        ss = self.ss
        W = self.W
        cb = bytes(color)
        base = y * W * 3
        buf = self.buf
        for a, b in spans:
            i0 = int(math.ceil(a * ss - 0.5))
            i1 = int(math.floor(b * ss - 0.5)) + 1
            if i0 < 0:
                i0 = 0
            if i1 > W:
                i1 = W
            if i1 > i0:
                buf[base + i0 * 3:base + i1 * 3] = cb * (i1 - i0)

    # -- primitives --------------------------------------------------------
    def rect(self, x0, y0, x1, y1, color):
        if x1 < x0:
            x0, x1 = x1, x0
        if y1 < y0:
            y0, y1 = y1, y0
        for y in self._rows(y0, y1):
            yl = (y + 0.5) / self.ss
            if y0 <= yl <= y1:
                self.emit(y, yl, [(x0, x1)], color)

    def round_rect(self, x0, y0, x1, y1, r, color):
        r = min(r, (x1 - x0) / 2.0, (y1 - y0) / 2.0)
        rr = r * r
        for y in self._rows(y0, y1):
            yl = (y + 0.5) / self.ss
            if yl < y0 or yl > y1:
                continue
            inset = 0.0
            if yl < y0 + r:
                d = y0 + r - yl
                inset = r - math.sqrt(max(0.0, rr - d * d))
            elif yl > y1 - r:
                d = yl - (y1 - r)
                inset = r - math.sqrt(max(0.0, rr - d * d))
            self.emit(y, yl, [(x0 + inset, x1 - inset)], color)

    def ellipse(self, cx, cy, rx, ry, color, rot=0.0):
        """Filled rotated ellipse (rot in radians)."""
        if rx <= 0 or ry <= 0:
            return
        rmax = max(rx, ry)
        co = math.cos(rot)
        si = math.sin(rot)
        invx = 1.0 / (rx * rx)
        invy = 1.0 / (ry * ry)
        A = co * co * invx + si * si * invy
        diff = invx - invy
        cs = co * si
        for y in self._rows(cy - rmax, cy + rmax):
            yl = (y + 0.5) / self.ss
            d = yl - cy
            B = 2.0 * d * cs * diff
            C = d * d * (si * si * invx + co * co * invy) - 1.0
            disc = B * B - 4.0 * A * C
            if disc <= 0.0:
                continue
            sq = math.sqrt(disc)
            xa = cx + (-B - sq) / (2.0 * A)
            xb = cx + (-B + sq) / (2.0 * A)
            self.emit(y, yl, [(xa, xb)], color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def ring(self, cx, cy, r_out, r_in, color):
        """Filled annulus centred on (cx, cy)."""
        r_in = max(0.0, r_in)
        rr_out = r_out * r_out
        rr_in = r_in * r_in
        for y in self._rows(cy - r_out, cy + r_out):
            yl = (y + 0.5) / self.ss
            d = yl - cy
            if d <= -r_out or d >= r_out:
                continue
            xo = math.sqrt(rr_out - d * d)
            if -r_in < d < r_in:
                xi = math.sqrt(max(0.0, rr_in - d * d))
                spans = [(cx - xo, cx - xi), (cx + xi, cx + xo)]
            else:
                spans = [(cx - xo, cx + xo)]
            self.emit(y, yl, spans, color)

    def polygon(self, points, color):
        """Even-odd filled polygon."""
        n = len(points)
        if n < 3:
            return
        ys = [p[1] for p in points]
        y_min, y_max = min(ys), max(ys)
        edges = []
        for i in range(n):
            x0, y0 = points[i]
            x1, y1 = points[(i + 1) % n]
            if y0 != y1:
                edges.append((x0, y0, x1, y1))
        for y in self._rows(y_min, y_max):
            yl = (y + 0.5) / self.ss
            if yl < y_min or yl > y_max:
                continue
            xs = []
            for x0, y0, x1, y1 in edges:
                if (y0 <= yl < y1) or (y1 <= yl < y0):
                    t = (yl - y0) / (y1 - y0)
                    xs.append(x0 + t * (x1 - x0))
            if len(xs) < 2:
                continue
            xs.sort()
            spans = []
            for i in range(0, len(xs) - 1, 2):
                if xs[i + 1] > xs[i]:
                    spans.append((xs[i], xs[i + 1]))
            if spans:
                self.emit(y, yl, spans, color)

    def line(self, x0, y0, x1, y1, width, color):
        """Thick line with round caps (a capsule)."""
        r = width / 2.0
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy)
        if length < 1e-9:
            self.circle(x0, y0, r, color)
            return
        nx, ny = -dy / length * r, dx / length * r
        self.polygon([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
                      (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], color)
        self.circle(x0, y0, r, color)
        self.circle(x1, y1, r, color)

    def polyline(self, points, width, color, closed=False):
        n = len(points)
        if n < 2:
            return
        last = n if closed else n - 1
        for i in range(last):
            x0, y0 = points[i]
            x1, y1 = points[(i + 1) % n]
            self.line(x0, y0, x1, y1, width, color)

    def arc(self, cx, cy, rx, ry, rot, a0, a1, width, color, steps=None):
        """Thick elliptical arc; angles a0..a1 in degrees."""
        if steps is None:
            steps = max(6, int(abs(a1 - a0) / 5.0) + 1)
        co = math.cos(rot)
        si = math.sin(rot)
        pts = []
        for k in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * k / steps)
            ux = rx * math.cos(a)
            uy = ry * math.sin(a)
            pts.append((cx + ux * co - uy * si, cy + ux * si + uy * co))
        self.polyline(pts, width, color)


# --------------------------------------------------------------------------
# Transform and shape helpers
# --------------------------------------------------------------------------

class Xf:
    """2D similarity transform: rotate, scale, then translate."""

    def __init__(self, ox, oy, angle=0.0, scale=1.0):
        self.ox = ox
        self.oy = oy
        self.scale = scale
        self.angle = angle
        self.c = math.cos(angle) * scale
        self.s = math.sin(angle) * scale

    def pt(self, x, y):
        return (self.ox + x * self.c - y * self.s,
                self.oy + x * self.s + y * self.c)

    def pts(self, points):
        return [self.pt(x, y) for x, y in points]

    def rot(self, local_rot=0.0):
        return self.angle + local_rot


def rrect_path(x0, y0, x1, y1, r, steps=5):
    """Clockwise outline of a rounded rectangle as a point list."""
    pts = []
    corners = [((x1 - r, y0 + r), -90.0, 0.0),
               ((x1 - r, y1 - r), 0.0, 90.0),
               ((x0 + r, y1 - r), 90.0, 180.0),
               ((x0 + r, y0 + r), 180.0, 270.0)]
    for (cx, cy), a0, a1 in corners:
        for k in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * k / steps)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def paint_poly(c, pts, fill, outline=INK, width=6.0):
    c.polygon(pts, fill)
    if outline is not None and width > 0:
        c.polyline(pts, width, outline, closed=True)


def t_poly(c, t, local_pts, fill, outline=INK, width=6.0):
    paint_poly(c, t.pts(local_pts), fill, outline, width)


def t_ellipse(c, t, x, y, rx, ry, fill, rot=0.0, outline=INK, width=6.0):
    gx, gy = t.pt(x, y)
    gr = t.rot(rot)
    srx, sry = rx * t.scale, ry * t.scale
    if outline is not None and width > 0:
        c.ellipse(gx, gy, srx + width, sry + width, outline, gr)
    c.ellipse(gx, gy, srx, sry, fill, gr)


def t_line(c, t, x0, y0, x1, y1, width, color):
    p0 = t.pt(x0, y0)
    p1 = t.pt(x1, y1)
    c.line(p0[0], p0[1], p1[0], p1[1], width, color)


def t_arc(c, t, x, y, rx, ry, a0, a1, width, color, steps=None):
    gx, gy = t.pt(x, y)
    c.arc(gx, gy, rx * t.scale, ry * t.scale, t.rot(0.0), a0, a1,
          width, color, steps)


def sparkle(c, cx, cy, r, color, rot=0.0):
    """Four-pointed twinkle."""
    inner = r * 0.26
    pts = []
    for k in range(8):
        a = rot + k * math.pi / 4.0
        rr = r if k % 2 == 0 else inner
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    c.polygon(pts, color)


def outlined_circle(c, cx, cy, r, fill, outline=INK, ow=4.0):
    c.circle(cx, cy, r + ow, outline)
    c.circle(cx, cy, r, fill)


# --------------------------------------------------------------------------
# Background: space-station wall
# --------------------------------------------------------------------------

def draw_background(c):
    c.rect(0, 0, SIZE, SIZE, BG_NAVY)

    # Soft flat halo that lifts the corgi off the wall.
    c.circle(672, 482, 344, HALO_NAVY)

    # Subtle wall panels.
    c.polygon([(560, 48), (1024, 48), (1024, 318), (748, 240)], PANEL_LIGHT)
    c.polygon([(950, 600), (1024, 600), (1024, 984), (884, 984)], PANEL_DARK)
    c.round_rect(46, 690, 436, 956, 28, PANEL_DARK)
    c.round_rect(64, 706, 418, 940, 20, (13, 25, 54))

    # Panel seams.
    c.rect(0, 44, SIZE, 50, SEAM_NAVY)
    c.line(748, 240, 1024, 318, 7, SEAM_NAVY)
    c.line(436, 690, 620, 690, 6, SEAM_NAVY)
    c.rect(944, 50, 951, 984, SEAM_NAVY)

    # Ceiling and floor beams.
    c.rect(0, 0, SIZE, 44, BEAM_NAVY)
    c.rect(0, 984, SIZE, SIZE, BEAM_NAVY)

    # Rivets along beams and seams.
    for x in range(46, SIZE, 84):
        outlined_circle(c, x, 22, 6, RIVET_BLUE, SEAM_NAVY, 3)
        outlined_circle(c, x, 1004, 6, RIVET_BLUE, SEAM_NAVY, 3)
    for y in range(92, 980, 92):
        outlined_circle(c, 947.5, y, 5, RIVET_BLUE, SEAM_NAVY, 3)
    for y in (742, 906):
        outlined_circle(c, 55, y, 5, RIVET_BLUE, SEAM_NAVY, 3)
        outlined_circle(c, 427, y, 5, RIVET_BLUE, SEAM_NAVY, 3)

    # A little handrail high on the right wall.
    c.line(790, 106, 902, 106, 24, SEAM_NAVY)
    c.line(790, 106, 902, 106, 14, RIVET_BLUE)
    c.line(790, 103, 902, 103, 4, (92, 118, 172))
    for x in (790, 902):
        outlined_circle(c, x, 106, 9, (72, 96, 148), SEAM_NAVY, 4)


# --------------------------------------------------------------------------
# Porthole with Earth
# --------------------------------------------------------------------------

WIN_CX, WIN_CY = 264.0, 376.0
RIM_OUTER = 260.0
RIM_INNER = 220.0
GLASS_R = 216.0

EARTH_X, EARTH_Y, EARTH_R = 222.0, 468.0, 204.0


def draw_stars(c, count=30):
    """Deterministic scatter of stars inside the glass (space region)."""
    state = 20261223
    placed = 0
    tries = 0
    while placed < count and tries < 600:
        tries += 1
        state = (state * 1103515245 + 12345) & 0x7FFFFFFF
        a = (state / 0x7FFFFFFF) * math.tau
        state = (state * 1103515245 + 12345) & 0x7FFFFFFF
        rad = (state / 0x7FFFFFFF) ** 0.6 * (GLASS_R - 16)
        sx = WIN_CX + math.cos(a) * rad
        sy = WIN_CY + math.sin(a) * rad
        if math.hypot(sx - EARTH_X, sy - EARTH_Y) < EARTH_R + 26:
            continue
        state = (state * 1103515245 + 12345) & 0x7FFFFFFF
        r = 1.6 + (state / 0x7FFFFFFF) * 1.9
        state = (state * 1103515245 + 12345) & 0x7FFFFFFF
        pick = (state >> 8) % 3
        col = (STAR_WHITE, STAR_BLUE, STAR_WARM)[pick]
        c.circle(sx, sy, r, col)
        placed += 1

    # A few bigger twinkles.
    sparkle(c, WIN_CX + 150, WIN_CY - 144, 14, STAR_WARM)
    sparkle(c, WIN_CX - 24, WIN_CY - 180, 10, STAR_WHITE)
    sparkle(c, WIN_CX + 186, WIN_CY - 48, 8, STAR_BLUE)
    sparkle(c, WIN_CX + 74, WIN_CY - 196, 7, STAR_WHITE)


def draw_earth(c):
    """Earth clipped to both its own disc and the porthole glass."""
    ex, ey, er = EARTH_X, EARTH_Y, EARTH_R

    # Three-step cyan atmosphere glow (Earth disc covers the middle later).
    c.circle(ex, ey, er + 19, ATMO_OUTER)
    c.circle(ex, ey, er + 13, ATMO_MID)
    c.circle(ex, ey, er + 7, ATMO_INNER)

    c.push_clip(ex, ey, er)

    # Ocean base and soft tonal patches.
    c.circle(ex, ey, er, OCEAN)
    c.ellipse(ex - 66, ey + 26, 74, 42, OCEAN_LIGHT, -0.4)
    c.ellipse(ex + 78, ey - 36, 62, 32, OCEAN_LIGHT, 0.5)
    c.ellipse(ex + 28, ey + 104, 86, 46, OCEAN_DARK, 0.1)
    c.ellipse(ex - 118, ey - 78, 44, 26, OCEAN_LIGHT, -0.6)

    # Continents: tan cores first, then green land around them.
    cont_a = [(14, -92), (64, -112), (122, -86), (158, -38), (140, -6),
              (104, 8), (92, 44), (56, 30), (52, -14), (18, -40)]
    c.polygon([(ex + x, ey + y) for x, y in cont_a], LAND_GREEN)
    tan_a = [(70, -84), (116, -64), (128, -28), (100, -10), (78, -34)]
    c.polygon([(ex + x, ey + y) for x, y in tan_a], LAND_TAN)
    c.ellipse(ex + 46, ey - 66, 28, 16, LAND_GREEN_LIGHT, -0.5)
    c.ellipse(ex + 104, ey - 46, 22, 12, LAND_GREEN_LIGHT, 0.3)

    cont_b = [(-164, 6), (-108, -16), (-64, 6), (-26, -2), (-8, 42),
              (-46, 62), (-62, 106), (-114, 100), (-146, 64), (-176, 46)]
    c.polygon([(ex + x, ey + y) for x, y in cont_b], LAND_GREEN)
    tan_b = [(-116, 26), (-74, 24), (-56, 56), (-86, 82), (-116, 64)]
    c.polygon([(ex + x, ey + y) for x, y in tan_b], LAND_TAN)
    c.ellipse(ex - 88, ey + 10, 30, 17, LAND_GREEN_LIGHT, 0.4)
    c.polygon([(ex + x, ey + y) for x, y in
               [(-62, 106), (-46, 62), (-8, 42), (-22, 88)]], LAND_TAN_DARK)

    cont_c = [(56, 106), (112, 92), (148, 120), (136, 158), (96, 168),
              (64, 140)]
    c.polygon([(ex + x, ey + y) for x, y in cont_c], LAND_GREEN)
    tan_c = [(84, 120), (120, 118), (126, 144), (98, 152)]
    c.polygon([(ex + x, ey + y) for x, y in tan_c], LAND_TAN)
    c.ellipse(ex - 50, ey - 126, 22, 13, LAND_GREEN, -0.4)
    c.ellipse(ex + 166, ey + 58, 17, 12, LAND_GREEN_LIGHT, 0.5)
    c.ellipse(ex - 16, ey + 152, 20, 9, LAND_TAN, 0.1)

    # Cloud swirls: shaded ellipses first, white puffs on top.
    puffs = [(-92, -76, 52, 20, -0.55), (-36, -104, 44, 18, -0.25),
             (-132, -28, 34, 16, -0.9), (104, 48, 44, 17, 0.5),
             (126, 74, 30, 13, 0.35), (-14, 80, 46, 15, 0.15),
             (118, -104, 34, 14, 0.5)]
    for dx, dy, rx, ry, rot in puffs:
        c.ellipse(ex + dx + 5, ey + dy + 6, rx, ry, CLOUD_SHADE, rot)
    for dx, dy, rx, ry, rot in puffs:
        c.ellipse(ex + dx, ey + dy, rx, ry, CLOUD, rot)

    # Swirling cloud bands.
    c.arc(ex - 20, ey + 6, 126, 126, 0.0, 170, 262, 15, CLOUD)
    c.arc(ex - 20, ey + 6, 96, 96, 0.0, 190, 250, 9, (229, 242, 255))
    c.arc(ex + 70, ey - 20, 78, 78, 0.0, 255, 338, 11, CLOUD)
    c.arc(ex + 20, ey + 40, 130, 130, 0.0, 55, 118, 10, CLOUD)
    c.arc(ex - 78, ey - 66, 26, 26, 0.0, 130, 340, 7, CLOUD)

    c.pop_clip()


def draw_window(c):
    # Dark seat/shadow behind the whole assembly.
    c.circle(WIN_CX + 4, WIN_CY + 7, RIM_OUTER + 18, RIM_SHADOW)

    # ---- glass interior -------------------------------------------------
    c.push_clip(WIN_CX, WIN_CY, GLASS_R + 2)
    c.circle(WIN_CX, WIN_CY, GLASS_R + 2, GLASS_SPACE)

    # Subtle blue space glow gathered around Earth.
    c.circle(EARTH_X, EARTH_Y, EARTH_R + 86, (8, 18, 42))
    c.circle(EARTH_X, EARTH_Y, EARTH_R + 54, (10, 23, 52))
    c.circle(EARTH_X, EARTH_Y, EARTH_R + 30, (13, 31, 66))

    draw_stars(c)
    draw_earth(c)

    # Bright atmosphere highlight along the visible limb.
    c.arc(EARTH_X, EARTH_Y, EARTH_R + 9, EARTH_R + 9, 0.0, 226, 372, 5,
          (196, 246, 255))
    c.arc(EARTH_X, EARTH_Y, EARTH_R + 16, EARTH_R + 16, 0.0, 246, 338, 3.5,
          (150, 226, 244))

    # Glass reflections.
    c.arc(WIN_CX, WIN_CY, 190, 190, 0.0, 201, 243, 10, (176, 214, 248))
    c.arc(WIN_CX, WIN_CY, 168, 168, 0.0, 206, 224, 5, (140, 190, 236))
    c.arc(WIN_CX, WIN_CY, 184, 184, 0.0, 38, 58, 7, (22, 46, 92))
    c.pop_clip()

    # ---- rim ------------------------------------------------------------
    c.ring(WIN_CX, WIN_CY, RIM_OUTER + 7, GLASS_R - 2, INK)
    c.ring(WIN_CX, WIN_CY, RIM_OUTER, RIM_INNER, RIM_GREY)
    # Bevel highlights.
    c.arc(WIN_CX, WIN_CY, 240, 240, 0.0, 198, 252, 9, RIM_LIGHT)
    c.arc(WIN_CX, WIN_CY, 243, 243, 0.0, 28, 78, 9, RIM_SHADE)
    c.arc(WIN_CX, WIN_CY, 227, 227, 0.0, 200, 250, 4, (228, 235, 243))

    # Rivets around the rim.
    for k in range(12):
        a = math.radians(15.0 + k * 30.0)
        rx = WIN_CX + 240 * math.cos(a)
        ry = WIN_CY + 240 * math.sin(a)
        outlined_circle(c, rx, ry, 7.5, INK, INK, 4)
        c.circle(rx, ry, 6.0, RIVET_GREY)
        c.circle(rx - 1.8, ry - 1.8, 2.2, RIM_LIGHT)
        c.circle(rx + 2.6, ry + 2.6, 1.2, (112, 128, 152))


# --------------------------------------------------------------------------
# Corgi astronaut
# --------------------------------------------------------------------------

# Body transform: rotation, scale and pivot of the floating corgi.
CORGI = Xf(648.0, 490.0, math.radians(15.0), 0.94)


def draw_backpack_and_tail(c, t):
    # Fluffy tail peeking out low on the left.
    t_ellipse(c, t, -112, 160, 42, 34, FUR, rot=-0.50, width=6)
    t_ellipse(c, t, -152, 146, 37, 29, FUR, rot=-0.62, width=6)
    t_ellipse(c, t, -184, 126, 26, 21, CREAM, rot=-0.62, width=6)

    # Life-support backpack box.
    t_poly(c, t, rrect_path(-152, -26, 96, 176, 26), PACK_GREY, INK, 7)
    t_poly(c, t, rrect_path(-130, 2, 70, 148, 18), PACK_PAD, INK, 4)
    t_poly(c, t, [(-152, 34), (96, 34), (96, 54), (-152, 54)],
           TRIM_ORANGE, INK, 4)
    # Status lights on the pack's visible side.
    for k, col in enumerate((BTN_RED, BTN_YELLOW, TRIM_TEAL)):
        t_ellipse(c, t, -138 + k * 0, 84 + k * 20, 7, 7, col, width=3)


def draw_legs(c, t):
    # ---- left leg, kicking out sideways --------------------------------
    t_line(c, t, -46, 178, -108, 232, 70, INK)
    t_line(c, t, -46, 178, -108, 232, 56, SUIT_LEG)
    t_line(c, t, -103.5, 228, -91.7, 217.2, 66, INK)
    t_line(c, t, -103.5, 228, -91.7, 217.2, 52, TRIM_TEAL)
    # Boot with sole peeking out past the toe.
    t_ellipse(c, t, -142, 262, 45, 27, (30, 42, 72), rot=-0.65, width=6)
    t_ellipse(c, t, -126, 246, 48, 33, SUIT_WHITE, rot=-0.65, width=6)
    t_line(c, t, -144, 240, -128, 254, 7, TRIM_ORANGE)

    # ---- right leg, kicking down ---------------------------------------
    t_line(c, t, 48, 180, 106, 258, 70, INK)
    t_line(c, t, 48, 180, 106, 258, 56, SUIT_LEG)
    t_line(c, t, 102.4, 253.2, 92.9, 240.4, 66, INK)
    t_line(c, t, 102.4, 253.2, 92.9, 240.4, 52, TRIM_TEAL)
    t_ellipse(c, t, 132, 297, 46, 27, (30, 42, 72), rot=0.42, width=6)
    t_ellipse(c, t, 120, 280, 48, 33, SUIT_WHITE, rot=0.42, width=6)
    t_line(c, t, 100, 262, 118, 284, 7, TRIM_ORANGE)


def draw_torso(c, t):
    # Main white suit body.
    t_poly(c, t, rrect_path(-98, -30, 98, 206, 64), SUIT_WHITE, INK, 7)
    # Flat shading on one flank.
    t_ellipse(c, t, 48, 140, 46, 58, SUIT_SHADE, rot=0.0, outline=None)

    # Zipper stripe from collar to belt.
    t_poly(c, t, [(-5, -24), (5, -24), (5, 164), (-5, 164)],
           TRIM_ORANGE, None)

    # Belt with teal buckle.
    t_poly(c, t, [(-84, 156), (84, 156), (84, 180), (-84, 180)],
           TRIM_ORANGE, INK, 5)
    t_poly(c, t, rrect_path(-18, 152, 18, 184, 7), TRIM_TEAL, INK, 5)

    # Chest control panel with three coloured buttons.
    t_poly(c, t, rrect_path(-54, 58, 54, 132, 15), PANEL_DARK, INK, 7)
    t_poly(c, t, rrect_path(-34, 67, 34, 77, 4), (127, 227, 240), None)
    buttons = [(-29, 104, BTN_RED), (0, 104, BTN_TEAL), (29, 104, BTN_YELLOW)]
    for bx, by, col in buttons:
        t_ellipse(c, t, bx, by, 12, 12, col, rot=0.0, width=4)
        hx, hy = t.pt(bx - 4, by - 4)
        c.circle(hx, hy, 3.2, (255, 255, 255))

    # Teal collar ring.
    t_ellipse(c, t, 0, -24, 72, 20, TRIM_TEAL, rot=0.0, width=6)

    # Fluffy cream chest tuft.
    fluff = [(0, -8, 48, 26), (-30, -6, 25, 22), (30, -6, 25, 22),
             (0, 9, 26, 20)]
    for fx, fy, rx, ry in fluff:
        t_ellipse(c, t, fx, fy, rx, ry, CREAM, rot=0.0, width=6)
    for fx, fy, rx, ry in fluff:
        t_ellipse(c, t, fx, fy, rx, ry, CREAM, rot=0.0, outline=None)


def draw_ears(c, t):
    # Left ear.
    t_poly(c, t, [(-132, -214), (-46, -262), (-116, -382)], FUR, INK, 7)
    t_poly(c, t, [(-116, -240), (-66, -264), (-108, -350)], EAR_PINK, None)
    # Right ear, a touch taller for a lively silhouette.
    t_poly(c, t, [(132, -214), (46, -262), (120, -374)], FUR, INK, 7)
    t_poly(c, t, [(116, -240), (66, -264), (112, -344)], EAR_PINK, None)


def draw_head(c, t):
    # Head base.
    t_ellipse(c, t, 0, -150, 152, 124, FUR, rot=0.0, width=7)

    # Warm rim light along the upper-left of the head.
    t_arc(c, t, 0, -150, 137, 109, 196, 246, 9, (255, 205, 130))

    # Cream forehead blaze running down into the muzzle.
    t_poly(c, t, [(-28, -264), (28, -264), (18, -196), (42, -128),
                  (-42, -128), (-18, -196)], CREAM, None)

    # Shiny eyes.
    for side in (-1, 1):
        ex = side * 58
        t_ellipse(c, t, ex, -160, 24, 28, EYE_DARK, rot=0.0, outline=None)
        t_ellipse(c, t, ex, -153, 16, 18, IRIS, rot=0.0, outline=None)
        t_ellipse(c, t, ex, -162, 15, 19, EYE_DARK, rot=0.0, outline=None)
        hx, hy = t.pt(ex - 7, -171)
        c.circle(hx, hy, 8.2, (255, 255, 255))
        hx, hy = t.pt(ex + 7, -151)
        c.circle(hx, hy, 4.2, (255, 255, 255))
        hx, hy = t.pt(ex - 1, -150)
        c.circle(hx, hy, 2.4, (150, 226, 250))
        # Cheerful eyebrow.
        t_line(c, t, ex - side * 26, -201, ex + side * 16, -208, 8, BROW)

    # Rosy cheeks.
    for side in (-1, 1):
        t_ellipse(c, t, side * 106, -112, 26, 16, CHEEK, rot=side * 0.15,
                  outline=None)

    # Muzzle: outline pass then cream pass so puffs merge into one shape.
    muzzle = [(0, -92, 80, 55), (-68, -94, 34, 28), (68, -94, 34, 28)]
    for fx, fy, rx, ry in muzzle:
        t_ellipse(c, t, fx, fy, rx, ry, CREAM, rot=0.0, width=6)
    for fx, fy, rx, ry in muzzle:
        t_ellipse(c, t, fx, fy, rx, ry, CREAM, rot=0.0, outline=None)

    # Open happy mouth with tongue.
    t_ellipse(c, t, 0, -74, 36, 28, MOUTH_DARK, rot=0.0, width=7)
    t_line(c, t, -36, -82, -48, -98, 6, INK)
    t_line(c, t, 36, -82, 48, -98, 6, INK)
    t_ellipse(c, t, 2, -60, 22, 13, TONGUE, rot=0.0, outline=None)
    t_line(c, t, 2, -67, 2, -52, 4, TONGUE_LINE)

    # Nose and philtrum.
    t_ellipse(c, t, 0, -128, 24, 17, NOSE_DARK, rot=0.0, width=4)
    t_ellipse(c, t, -7, -134, 8, 4.5, (255, 255, 255), rot=-0.2, outline=None)
    t_line(c, t, 0, -112, 0, -100, 5, INK)

    # Whisker dots.
    for side in (-1, 1):
        for dx, dy in ((62, -106), (70, -96), (56, -92)):
            gx, gy = t.pt(side * dx, dy)
            c.circle(gx, gy, 2.6, WHISKER)


def draw_helmet(c, t):
    # The bubble is sized from the transformed head and ear extremes so
    # that ears stay comfortably inside the glass.
    keys_local = [(-116, -382), (120, -374), (152, -150), (-152, -150),
                  (0, -26), (0, -274)]
    keys = [t.pt(x, y) for x, y in keys_local]
    minx = min(p[0] for p in keys)
    maxx = max(p[0] for p in keys)
    miny = min(p[1] for p in keys)
    maxy = max(p[1] for p in keys)
    hx = (minx + maxx) / 2.0
    hy = (miny + maxy) / 2.0
    hr = max(math.hypot(p[0] - hx, p[1] - hy) for p in keys) + 20.0

    # Rim: dark band with a pale-cyan band laid over it.
    c.ring(hx, hy, hr + 17, hr - 17, INK)
    c.ring(hx, hy, hr + 13, hr - 13, HELMET_CYAN)
    # Thin inner light line for a glassy edge.
    c.arc(hx, hy, hr - 9, hr - 9, 0.0, 212, 318, 4.5, HELMET_LIGHT)

    # Specular highlight arcs (upper-left) and a small one lower-right.
    c.arc(hx, hy, hr + 1, hr + 1, 0.0, 197, 251, 9, (255, 255, 255))
    c.arc(hx, hy, hr + 1, hr + 1, 0.0, 115, 133, 6, (214, 246, 252))
    c.arc(hx, hy, hr - 34, hr - 34, 0.0, 205, 229, 6, (255, 255, 255))
    c.arc(hx, hy, hr - 52, hr - 52, 0.0, 212, 221, 4, (230, 250, 253))

    # Little rivet bolts where the bubble meets the collar.
    for deg in (58, 122):
        a = math.radians(deg)
        bx = hx + hr * math.cos(a)
        by = hy + hr * math.sin(a)
        outlined_circle(c, bx, by, 7, HELMET_LIGHT, INK, 3.5)


def draw_corgi(c):
    t = CORGI
    draw_backpack_and_tail(c, t)
    draw_legs(c, t)
    draw_torso(c, t)
    draw_ears(c, t)
    draw_head(c, t)
    draw_helmet(c, t)


# --------------------------------------------------------------------------
# Arms, ramen cup, noodles and chopsticks
# --------------------------------------------------------------------------

def quad_bezier(p0, p1, p2, t):
    u = 1.0 - t
    return (u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0],
            u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1])


def wavy_strand(p0, p1, p2, amp, cycles, phase, n=84, taper=0.65):
    """Quadratic bezier with a perpendicular sine wave riding on it."""
    pts = []
    for k in range(n + 1):
        t = k / n
        bx, by = quad_bezier(p0, p1, p2, t)
        tx = 2 * (1 - t) * (p1[0] - p0[0]) + 2 * t * (p2[0] - p1[0])
        ty = 2 * (1 - t) * (p1[1] - p0[1]) + 2 * t * (p2[1] - p1[1])
        length = math.hypot(tx, ty)
        nx, ny = -ty / length, tx / length
        env = (1.0 - taper) + taper * math.sin(math.pi * t)
        w = amp * math.sin(2 * math.pi * cycles * t + phase) * env
        pts.append((bx + nx * w, by + ny * w))
    return pts


def draw_left_arm(c, t):
    """Small arm reaching left toward the porthole rim."""
    shoulder = t.pt(-86, 14)
    paw = (497.0, 462.0)
    # Sleeve.
    c.line(shoulder[0], shoulder[1], paw[0] + 6, paw[1], 70, INK)
    c.line(shoulder[0], shoulder[1], paw[0] + 6, paw[1], 54, SUIT_WHITE)
    # Teal cuff.
    dx, dy = paw[0] - shoulder[0], paw[1] - shoulder[1]
    length = math.hypot(dx, dy)
    ux, uy = dx / length, dy / length
    cx, cy = paw[0] - ux * 20, paw[1] - uy * 20
    a = (cx - ux * 9, cy - uy * 9)
    b = (cx + ux * 9, cy + uy * 9)
    c.line(a[0], a[1], b[0], b[1], 66, INK)
    c.line(a[0], a[1], b[0], b[1], 52, TRIM_TEAL)
    # Cream paw with toe creases.
    c.ellipse(paw[0], paw[1], 39, 34, INK, 0.30)
    c.ellipse(paw[0], paw[1], 33, 28, CREAM, 0.30)
    c.line(paw[0] - 20, paw[1] - 12, paw[0] - 6, paw[1] - 12, 4.5, INK)
    c.line(paw[0] - 22, paw[1] + 2, paw[0] - 8, paw[1] + 3, 4.5, INK)


def draw_right_sleeve(c, t):
    """Sleeve of the arm that grips the chopsticks."""
    shoulder = t.pt(86, 14)
    paw = (766.0, 574.0)
    c.line(shoulder[0], shoulder[1], paw[0], paw[1], 70, INK)
    c.line(shoulder[0], shoulder[1], paw[0], paw[1], 54, SUIT_WHITE)
    dx, dy = paw[0] - shoulder[0], paw[1] - shoulder[1]
    length = math.hypot(dx, dy)
    ux, uy = dx / length, dy / length
    cx, cy = paw[0] - ux * 24, paw[1] - uy * 24
    a = (cx - ux * 9, cy - uy * 9)
    b = (cx + ux * 9, cy + uy * 9)
    c.line(a[0], a[1], b[0], b[1], 66, INK)
    c.line(a[0], a[1], b[0], b[1], 52, TRIM_TEAL)


def draw_cup(c):
    """Red instant-ramen cup floating to the right of the corgi."""
    cup = Xf(850.0, 490.0, math.radians(-10.0), 1.0)

    # Cup body, shaded flank, then outline.
    t_poly(c, cup, [(-58, 0), (58, 0), (44, 122), (-44, 122)], CUP_RED,
           outline=None)
    t_poly(c, cup, [(26, 4), (56, 2), (44, 122), (22, 122)], CUP_DARK,
           outline=None)
    # Cream label band.
    t_poly(c, cup, [(-51, 56), (51, 56), (47, 96), (-47, 96)], CUP_CREAM,
           INK, 5)
    # Noodle-swirl emblem on the band.
    t_ellipse(c, cup, 0, 76, 15, 15, NOODLE, rot=0.0, width=4)
    swirl = []
    for k in range(34):
        t = k / 33.0
        ang = t * 2.2 * math.pi
        rr = 2.5 + 9.0 * t
        gx, gy = cup.pt(rr * math.cos(ang), 76 + rr * math.sin(ang))
        swirl.append((gx, gy))
    c.polyline(swirl, 3.6, NOODLE_DARK)
    # Little steam waves on both sides of the emblem.
    for side in (-1, 1):
        wave = []
        for k in range(15):
            t = k / 14.0
            lx = side * (22 + 16 * t)
            ly = 76 + 4.0 * math.sin(t * 2.4 * math.pi)
            wave.append(cup.pt(lx, ly))
        c.polyline(wave, 3.6, CUP_RED)

    # Redraw the cup silhouette so the band never breaks the outline.
    body = cup.pts([(-58, 0), (58, 0), (44, 122), (-44, 122)])
    c.polyline(body, 7, INK, closed=True)

    # Rim: outer dark, cream ring, dark inner, broth hole.
    t_ellipse(c, cup, 0, 0, 64, 20, INK, rot=0.0, outline=None)
    t_ellipse(c, cup, 0, 0, 58, 15, CUP_CREAM, rot=0.0, outline=None)
    t_ellipse(c, cup, 0, 0, 47, 10.5, INK, rot=0.0, outline=None)
    t_ellipse(c, cup, 0, 0, 43, 8, BROTH, rot=0.0, outline=None)


def draw_noodle_bundle(c):
    """Wavy strands lifted from the cup up to the corgi's mouth."""
    specs = [
        # start dx,dy   mouth dx,dy   ctrl dx,dy   amp  cycles phase
        (-20, -3, -14, 4, -8, -4, 9.0, 2.6, 0.2),
        (-12, -5, -8, 5, -4, -2, 11.0, 2.9, 1.4),
        (-4, -6, -3, 5, 0, -1, 9.5, 3.2, 2.2),
        (4, -6, 2, 5, 3, -2, 11.5, 2.7, 3.1),
        (12, -5, 8, 4, 5, -3, 9.0, 3.0, 4.0),
        (20, -3, 13, 3, 8, -4, 10.5, 2.8, 5.0),
    ]
    for i, (sdx, sdy, mdx, mdy, cdx, cdy, amp, cyc, ph) in enumerate(specs):
        p0 = (846 + sdx, 488 + sdy)
        p2 = (670 + mdx, 425 + mdy)
        p1 = (797 + cdx, 405 + cdy)
        pts = wavy_strand(p0, p1, p2, amp, cyc, ph)
        c.polyline(pts, 14.0, INK)
        c.polyline(pts, 8.5, NOODLE)
        if i in (1, 2, 4):
            c.polyline(pts[8:-8], 2.8, NOODLE_LIGHT)

    # Loose strand hanging over the right side of the cup.
    loose1 = [(898, 490), (914, 522), (924, 560), (918, 598), (901, 623),
              (881, 613), (884, 590), (901, 578)]
    c.polyline(loose1, 11.5, INK)
    c.polyline(loose1, 6.2, NOODLE)
    # Loose strand curling beneath the cup.
    loose2 = [(866, 618), (880, 640), (902, 650), (912, 672), (894, 684),
              (880, 668)]
    c.polyline(loose2, 11.5, INK)
    c.polyline(loose2, 6.2, NOODLE)
    # Loose strand drifting between cup and corgi.
    loose3 = [(748, 492), (772, 503), (790, 524), (783, 550), (762, 542),
              (766, 518)]
    c.polyline(loose3, 11.5, INK)
    c.polyline(loose3, 6.2, NOODLE)


def draw_chopsticks_and_paw(c):
    sticks = [((752, 602), (800, 446)), ((766, 606), (811, 454))]
    for (x0, y0), (x1, y1) in sticks:
        c.line(x0, y0, x1, y1, 13, INK)
        c.line(x0, y0, x1, y1, 7.5, WOOD)
        # Light stripe along the wood.
        c.line(x0 - 1.5, y0 + 2, x1 - 1.5, y1 + 2, 2.4, WOOD_LIGHT)

    # Paw wrapped around both chopsticks.
    px, py = 769.0, 580.0
    rot = -0.55
    c.ellipse(px, py, 39, 34, INK, rot)
    c.ellipse(px, py, 33, 28, CREAM, rot)
    c.line(px + 6, py - 16, px + 24, py - 16, 4.5, INK)
    c.line(px + 2, py - 3, px + 20, py - 3, 4.5, INK)
    c.line(px - 2, py + 10, px + 15, py + 11, 4.5, INK)


def draw_ramen(c):
    draw_left_arm(c, CORGI)
    draw_right_sleeve(c, CORGI)
    draw_cup(c)
    draw_noodle_bundle(c)
    draw_chopsticks_and_paw(c)


# --------------------------------------------------------------------------
# Floating food, props, droplets and sparkles
# --------------------------------------------------------------------------

def draw_egg_half(c, cx, cy, rot):
    c.ellipse(cx, cy, 48, 38, INK, rot)
    c.ellipse(cx, cy, 42, 32, EGG_WHITE, rot)
    # Yolk sits slightly toward the middle of the egg half.
    c.ellipse(cx, cy, 29, 26, INK, rot)
    c.ellipse(cx, cy, 23, 19, YOLK, rot)
    c.ellipse(cx - 7, cy - 6, 8, 5.5, YOLK_LIGHT, rot - 0.4)
    c.ellipse(cx - 14, cy - 18, 12, 6, (255, 255, 255), rot - 0.3)


def draw_narutomaki(c, cx, cy, r):
    outlined_circle(c, cx, cy, r, (255, 249, 240), INK, 6)
    pts = []
    for k in range(70):
        t = k / 69.0
        ang = t * 3.4 * math.pi
        rr = 2.5 + 21.0 * t
        pts.append((cx + rr * math.cos(ang), cy + rr * math.sin(ang)))
    c.polyline(pts, 6.5, NARUTO_PINK)
    c.circle(cx, cy, 5.0, NARUTO_PINK)


def draw_spoon(c, cx, cy, rot):
    co = math.cos(rot)
    si = math.sin(rot)

    def p(lx, ly):
        return (cx + lx * co - ly * si, cy + lx * si + ly * co)

    # Handle.
    h0 = p(20, 2)
    h1 = p(98, 26)
    c.line(h0[0], h0[1], h1[0], h1[1], 24, INK)
    c.line(h0[0], h0[1], h1[0], h1[1], 14, SPOON_GREY)
    l0 = p(30, -1)
    l1 = p(88, 19)
    c.line(l0[0], l0[1], l1[0], l1[1], 3, SPOON_LIGHT)
    # Bowl.
    c.ellipse(cx, cy, 44, 33, INK, rot)
    c.ellipse(cx, cy, 37, 26, SPOON_GREY, rot)
    c.ellipse(cx, cy, 27, 17, (186, 202, 222), rot)
    hl = p(-8, -9)
    c.ellipse(hl[0], hl[1], 12, 5, SPOON_LIGHT, rot - 0.2)


def draw_sauce_packet(c, cx, cy, rot):
    p = Xf(cx, cy, rot, 1.0)
    # Packet body with crimped ends.
    t_poly(c, p, rrect_path(-58, -34, 58, 34, 10), CUP_RED, INK, 7)
    t_poly(c, p, [(-52, -14), (-42, -34), (-32, -34), (-42, -14)],
           CUP_DARK, None)
    for k in range(4):
        x = -48 + k * 7
        t_line(c, p, x, -34, x + 8, -34, 3, INK)
        t_line(c, p, x, 34, x + 8, 34, 3, INK)
    # Cream label with a little dashi wave emblem.
    t_poly(c, p, rrect_path(-32, -18, 32, 18, 8), CUP_CREAM, INK, 4.5)
    wave = []
    for k in range(26):
        t = k / 25.0
        lx = -22 + 44 * t
        ly = 1 + 5.5 * math.sin(t * 3.0 * math.pi)
        wave.append(p.pt(lx, ly))
    c.polyline(wave, 4.5, TRIM_ORANGE)
    t_ellipse(c, p, 0, -8, 6, 5, (255, 153, 51), rot=0.0, outline=None)


def droplet(c, cx, cy, r, rot=0.0, stretch=1.0):
    c.ellipse(cx, cy, r + 4, r * stretch + 4, INK, rot)
    c.ellipse(cx, cy, r, r * stretch, DROPLET, rot)
    hx = cx - r * 0.32
    hy = cy - r * 0.34 * stretch
    c.circle(hx, hy, r * 0.26, (255, 233, 178))


def draw_floaters(c):
    # Drifting food.
    draw_egg_half(c, 928, 702, 0.35)
    draw_narutomaki(c, 858, 800, 34)
    draw_spoon(c, 556, 888, -0.42)
    draw_sauce_packet(c, 150, 814, -0.2)

    # Broth droplets flung around the slurp.
    droplets = [(786, 618, 11, 0.4), (752, 632, 6.5, 0.8), (950, 648, 8.5, 0.2),
                (714, 524, 6.5, 0.9), (906, 408, 8.5, 0.5), (866, 386, 5.5, 0.3),
                (604, 640, 7, 0.7), (642, 716, 6, 0.2), (972, 730, 5.5, 0.6)]
    for x, y, r, rot in droplets:
        droplet(c, x, y, r, rot, 1.15)

    # Sparkles for a little zero-g magic.
    for x, y, r, col in ((600, 150, 18, SPARKLE), (956, 252, 13, SPARKLE),
                         (388, 714, 12, SPARKLE), (940, 892, 12, SPARKLE),
                         (618, 892, 14, SPARKLE), (984, 476, 10, SPARKLE)):
        sparkle(c, x, y, r, col)
        c.circle(x, y, r * 0.16, (255, 255, 255))


# --------------------------------------------------------------------------
# Output
# --------------------------------------------------------------------------

def downsample(canvas):
    """Box-filter the supersampled buffer down to the final RGB rows."""
    w, h, ss, out = canvas.W, canvas.H, canvas.ss, canvas.out
    buf = canvas.buf
    stride = w * 3
    n = float(ss * ss)
    rows = []
    if ss == 2:
        for oy in range(out):
            row = bytearray(out * 3)
            base0 = (oy * 2) * stride
            base1 = base0 + stride
            idx = 0
            for ox in range(out):
                x = ox * 6
                r = buf[base0 + x] + buf[base0 + x + 3] + buf[base1 + x] + buf[base1 + x + 3]
                g = buf[base0 + x + 1] + buf[base0 + x + 4] + buf[base1 + x + 1] + buf[base1 + x + 4]
                b = buf[base0 + x + 2] + buf[base0 + x + 5] + buf[base1 + x + 2] + buf[base1 + x + 5]
                row[idx] = int(r / 4 + 0.5)
                row[idx + 1] = int(g / 4 + 0.5)
                row[idx + 2] = int(b / 4 + 0.5)
                idx += 3
            rows.append(row)
        return rows
    for oy in range(out):
        row = bytearray(out * 3)
        idx = 0
        for ox in range(out):
            r = g = b = 0
            for sy in range(ss):
                base = (oy * ss + sy) * stride + ox * ss * 3
                for sx in range(ss):
                    p = base + sx * 3
                    r += buf[p]
                    g += buf[p + 1]
                    b += buf[p + 2]
            row[idx] = int(r / n + 0.5)
            row[idx + 1] = int(g / n + 0.5)
            row[idx + 2] = int(b / n + 0.5)
            idx += 3
        rows.append(row)
    return rows


def _png_chunk(tag, data):
    crc = zlib.crc32(tag + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)


def encode_png(width, height, rows):
    raw = bytearray()
    for row in rows:
        raw.append(0)          # filter type 0 (None)
        raw.extend(row)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n"
            + _png_chunk(b"IHDR", ihdr)
            + _png_chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + _png_chunk(b"IEND", b""))


def render():
    canvas = Canvas(SIZE, SS)
    draw_background(canvas)
    draw_window(canvas)
    draw_corgi(canvas)
    draw_ramen(canvas)
    draw_floaters(canvas)
    rows = downsample(canvas)
    return encode_png(SIZE, SIZE, rows)


def resolve_output_path(argv):
    if len(argv) > 1 and argv[1]:
        return argv[1]
    env_path = os.environ.get("OUTPUT_PATH")
    if env_path:
        return env_path
    return DEFAULT_OUTPUT


def main(argv=None):
    argv = sys.argv if argv is None else argv
    out_path = resolve_output_path(argv)
    parent = os.path.dirname(os.path.abspath(out_path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    png = render()
    with open(out_path, "wb") as fh:
        fh.write(png)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
