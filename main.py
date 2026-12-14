#!/usr/bin/env python3
"""Loaf Achieved: a flour-dusted robot proudly hoists its first sourdough.

Pure standard library. Draws a 1024x1024 PNG (rendered at 2x and
box-downscaled for smooth edges) and writes it to /output/entry.png,
falling back to ./entry.png when /output is not available locally.
Deterministic: no randomness, no clock, no network.
"""
import math
import os
import struct
import zlib

SS = 2
W = H = 1024


def C(hexstr):
    h = hexstr.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


# Warm kitchen palette
CREAM = C("fff3d9")
PEACH = C("ffd9a8")
WALL_TOP = C("ffe9c4")
WALL_BOT = C("f6b183")
WOOD = C("a9663a")
WOOD_D = C("7e4a28")
WOOD_L = C("c98a52")
TEAL = C("2e8b8b")
TEAL_D = C("1f5f63")
TEAL_L = C("57b8ad")
METAL = C("f2e7d3")
FACE = C("173f42")
GLOW = C("ffc94d")
PINK = C("ff9d9d")
CRUST = C("b96a2e")
CRUST_L = C("e29a4b")
CRUST_XL = C("f0b96a")
DOUGH = C("ffe3ae")
WHITE = C("ffffff")
INK = C("4a2c17")
RED = C("d95f4b")
GREEN = C("6da85c")


class Canvas:
    def __init__(self, w=W, h=H, ss=SS):
        self.w, self.h, self.ss = w, h, ss
        self.W, self.H = w * ss, h * ss
        self.buf = bytearray(self.W * self.H * 3)

    def span(self, y, x0, x1, color, alpha=255):
        if y < 0 or y >= self.H:
            return
        x0 = max(0, int(x0))
        x1 = min(self.W - 1, int(x1))
        if x1 < x0:
            return
        row = y * self.W * 3
        if alpha >= 255:
            self.buf[row + x0 * 3: row + (x1 + 1) * 3] = bytes(color) * (x1 - x0 + 1)
        else:
            a = alpha / 255.0
            ia = 1.0 - a
            r, g, b = color
            for x in range(x0, x1 + 1):
                i = row + x * 3
                self.buf[i] = int(self.buf[i] * ia + r * a)
                self.buf[i + 1] = int(self.buf[i + 1] * ia + g * a)
                self.buf[i + 2] = int(self.buf[i + 2] * ia + b * a)

    def rect(self, x, y, w, h, color, alpha=255):
        s = self.ss
        for yy in range(int(y * s), int((y + h) * s)):
            self.span(yy, x * s, (x + w) * s - 1, color, alpha)

    def rrect(self, x, y, w, h, rad, color, alpha=255):
        s = self.ss
        rad = min(rad, w / 2, h / 2)
        for yy in range(int(y * s), int((y + h) * s)):
            ly = yy / s - y
            dy = 0.0
            if ly < rad:
                dy = rad - ly
            elif ly > h - rad:
                dy = ly - (h - rad)
            inset = rad - math.sqrt(max(0.0, rad * rad - dy * dy)) if dy else 0.0
            self.span(yy, (x + inset) * s, (x + w - inset) * s - 1, color, alpha)

    def ellipse(self, cx, cy, rx, ry, color, alpha=255):
        s = self.ss
        for yy in range(int((cy - ry) * s), int((cy + ry) * s) + 1):
            t = (yy / s - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self.span(yy, (cx - dx) * s, (cx + dx) * s - 1, color, alpha)

    def circle(self, cx, cy, r, color, alpha=255):
        self.ellipse(cx, cy, r, r, color, alpha)

    def poly(self, pts, color, alpha=255):
        s = self.ss
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys) * s), int(max(ys) * s) + 1):
            y = yy / s
            xs = []
            n = len(pts)
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(yy, xs[i] * s, xs[i + 1] * s - 1, color, alpha)

    def line(self, p1, p2, width, color, alpha=255):
        dist = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
        steps = max(2, int(dist / max(1.0, width * 0.35)))
        for i in range(steps + 1):
            t = i / steps
            self.circle(p1[0] + (p2[0] - p1[0]) * t,
                        p1[1] + (p2[1] - p1[1]) * t, width / 2, color, alpha)

    def polyline(self, pts, width, color, alpha=255):
        for a, b in zip(pts, pts[1:]):
            self.line(a, b, width, color, alpha)

    def blob(self, cx, cy, rx, ry, wobble, phase, color, alpha=255):
        pts = []
        for i in range(48):
            a = 2 * math.pi * i / 48
            k = 1 + wobble * math.sin(3 * a + phase) + 0.5 * wobble * math.sin(5 * a + phase * 2)
            pts.append((cx + rx * k * math.cos(a), cy + ry * k * math.sin(a)))
        self.poly(pts, color, alpha)

    def star(self, cx, cy, r, color, alpha=255):
        pts = []
        for i in range(8):
            a = math.pi / 2 + i * math.pi / 4
            rr = r if i % 2 == 0 else r * 0.32
            pts.append((cx + rr * math.cos(a), cy - rr * math.sin(a)))
        self.poly(pts, color, alpha)

    def gradient(self, top, bottom):
        for y in range(self.H):
            t = y / max(1, self.H - 1)
            col = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
            self.span(y, 0, self.W - 1, col)

    def to_png(self):
        # Box-downscale SS x SS -> final pixels, then encode PNG.
        s, Wd, Hd = self.ss, self.W, self.H
        raw = bytearray()
        n = s * s
        for y in range(self.h):
            raw.append(0)
            for x in range(self.w):
                r = g = b = 0
                base = (y * s * Wd + x * s) * 3
                for dy in range(s):
                    i = base + dy * Wd * 3
                    for dx in range(s):
                        j = i + dx * 3
                        r += self.buf[j]
                        g += self.buf[j + 1]
                        b += self.buf[j + 2]
                raw += bytes((r // n, g // n, b // n))

        def chunk(tag, data):
            c = struct.pack(">I", len(data)) + tag + data
            return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

        ihdr = struct.pack(">IIBBBBB", self.w, self.h, 8, 2, 0, 0, 0)
        return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
                + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
                + chunk(b"IEND", b""))


FONT = {
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["11111", "00100", "00100", "00100", "00100", "00100", "11111"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    "D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    "!": ["00100", "00100", "00100", "00100", "00100", "00000", "00100"],
    " ": ["00000"] * 7,
}


def draw_text(cv, text, cx, y, scale, color):
    width = len(text) * 6 * scale - scale
    x = cx - width / 2
    for ch in text:
        glyph = FONT[ch]
        for row, line in enumerate(glyph):
            for col, bit in enumerate(line):
                if bit == "1":
                    cv.rrect(x + col * scale, y + row * scale,
                             scale, scale, scale * 0.32, color)
        x += 6 * scale


def flour_puff(cv, cx, cy, r, alpha=190):
    cv.circle(cx, cy, r, WHITE, alpha)
    cv.circle(cx - r * 0.75, cy + r * 0.25, r * 0.62, WHITE, alpha)
    cv.circle(cx + r * 0.78, cy + r * 0.28, r * 0.58, WHITE, alpha)
    cv.circle(cx + r * 0.1, cy - r * 0.55, r * 0.55, WHITE, alpha)


def draw():
    cv = Canvas()
    cv.gradient(WALL_TOP, WALL_BOT)

    # Soft halo arch behind the hero, plus faint wall tiles.
    cv.ellipse(512, 520, 405, 455, C("fff7df"), 150)
    cv.ellipse(512, 520, 345, 400, C("ffedb8"), 130)
    for y in range(150, 830, 86):
        cv.rect(0, y, 1024, 3, WHITE, 42)
    for x in range(64, 1024, 128):
        cv.rect(x, 120, 3, 700, WHITE, 30)

    # Side shelves: jars on the left, a plant on the right (kept light).
    cv.rrect(52, 330, 168, 16, 7, WOOD)
    for jx, jc, jh in [(78, RED, 58), (122, TEAL_L, 74), (168, GLOW, 50)]:
        cv.rrect(jx, 330 - jh, 36, jh, 9, jc)
        cv.rrect(jx + 4, 330 - jh - 12, 28, 14, 5, WOOD_D)
        cv.rrect(jx + 7, 330 - jh + 12, 9, jh - 26, 4, WHITE, 90)
    cv.rrect(806, 322, 168, 16, 7, WOOD)
    cv.poly([(862, 322), (918, 322), (906, 268), (874, 268)], RED)
    for ang, ln in [(-0.9, 62), (-0.45, 78), (0.0, 88), (0.45, 76), (0.9, 60)]:
        ex = 890 + ln * math.sin(ang)
        ey = 268 - ln * math.cos(ang)
        cv.line((890, 272), (ex, ey), 9, GREEN)
        cv.ellipse(ex, ey, 17, 10, GREEN)
    # Hanging utensils, right edge.
    cv.line((958, 150), (958, 238), 7, WOOD_D)
    cv.ellipse(958, 262, 20, 30, C("c9ced6"))
    cv.line((72, 150), (72, 226), 7, WOOD_D)
    cv.circle(72, 248, 24, C("c9ced6"))
    cv.circle(72, 248, 15, C("e8ecf1"))

    # Counter the robot stands on.
    cv.rect(0, 842, 1024, 182, WOOD)
    cv.rect(0, 842, 1024, 20, WOOD_L)
    for y in (896, 950):
        cv.rect(0, y, 1024, 5, WOOD_D, 120)
    for x in (150, 430, 720):
        cv.rect(x, 862, 5, 162, WOOD_D, 80)
    cv.ellipse(512, 922, 255, 34, C("5d3418"), 110)

    # Title plaque.
    cv.rrect(202, 34, 620, 86, 24, WOOD_D)
    cv.rrect(214, 44, 596, 66, 18, CREAM)
    cv.star(252, 77, 17, GLOW)
    cv.star(772, 77, 17, GLOW)
    draw_text(cv, "LOAF ACHIEVED!", 512, 55, 6, INK)

    # ---- Arms (behind head/body), raised to hoist the board ----
    for sx, hx, hy in [(405, 322, 352), (620, 706, 402)]:
        cv.line((sx, 668), ((sx + hx) / 2 - 26, 510), 46, TEAL_D)
        cv.line(((sx + hx) / 2 - 26, 510), (hx, hy + 18), 42, TEAL)
        cv.circle((sx + hx) / 2 - 26, 510, 27, TEAL_L)
        cv.circle((sx + hx) / 2 - 26, 510, 12, GLOW)

    # ---- Body, apron, boots ----
    cv.rrect(392, 622, 240, 248, 62, TEAL)
    cv.rrect(392, 622, 240, 248, 62, TEAL_D, 0)  # no-op keeps shape order clear
    cv.ellipse(512, 700, 112, 118, TEAL_L, 120)
    cv.poly([(452, 640), (572, 640), (606, 852), (418, 852)], CREAM)
    cv.line((452, 640), (430, 596), 15, CREAM)
    cv.line((572, 640), (594, 596), 15, CREAM)
    cv.rrect(462, 762, 100, 66, 14, C("f3dfba"))
    cv.rrect(462, 762, 100, 20, 9, C("e8cfa0"))
    # Wheat emblem on the apron.
    cv.line((512, 748), (512, 688), 7, CRUST)
    for i in range(4):
        yy = 700 + i * 13
        cv.ellipse(496, yy, 15, 8, CRUST_L)
        cv.ellipse(528, yy, 15, 8, CRUST_L)
    # Flour splats + a proud handprint on the apron.
    cv.blob(455, 820, 26, 17, 0.22, 1.0, WHITE, 215)
    cv.blob(578, 706, 20, 14, 0.25, 3.0, WHITE, 200)
    cv.circle(566, 806, 15, WHITE, 220)
    for fx, fy in [(548, 786), (560, 780), (573, 780), (584, 788)]:
        cv.circle(fx, fy, 6, WHITE, 220)
    # Boots.
    for bx in (418, 548):
        cv.rrect(bx, 852, 74, 48, 18, RED)
        cv.rrect(bx - 6, 888, 92, 22, 11, C("b8483a"))
        cv.blob(bx + 24, 872, 17, 10, 0.2, 2.0, WHITE, 190)

    # ---- Head ----
    cv.line((512, 408), (512, 366), 12, TEAL_D)
    cv.star(512, 348, 24, GLOW)
    cv.circle(512, 348, 9, C("fff0b8"))
    cv.rrect(348, 398, 328, 252, 76, METAL)
    cv.rrect(348, 398, 328, 252, 76, TEAL, 0)
    cv.ellipse(430, 452, 105, 42, WHITE, 110)
    # Ear dials.
    for ex in (348, 676):
        cv.circle(ex, 532, 30, TEAL)
        cv.circle(ex, 532, 17, TEAL_L)
        cv.circle(ex, 532, 7, GLOW)
    # Face screen.
    cv.rrect(384, 434, 256, 180, 58, FACE)
    cv.ellipse(462, 472, 92, 30, WHITE, 36)
    # Left eye: big, hopeful, glowing.
    cv.circle(462, 512, 34, GLOW)
    cv.circle(462, 512, 34, C("ffe9a3"), 90)
    cv.circle(462, 516, 17, INK)
    cv.circle(453, 503, 8, WHITE)
    cv.circle(472, 526, 4, WHITE, 200)
    # Right eye: squinting with pride (happy arc).
    cv.polyline([(548, 520), (566, 498), (590, 492), (612, 506), (616, 524)],
                15, GLOW)
    cv.circle(616, 524, 8, GLOW)
    # Brows raised in triumph.
    cv.polyline([(428, 466), (462, 452), (496, 464)], 10, GLOW, 220)
    cv.polyline([(548, 462), (582, 450), (614, 464)], 10, GLOW, 220)
    # Open delighted mouth with tongue.
    cv.ellipse(514, 572, 34, 27, C("7c2d22"))
    cv.ellipse(514, 586, 22, 13, PINK)
    cv.rrect(492, 548, 44, 13, 6, WHITE)
    # Rosy cheeks.
    cv.ellipse(420, 566, 24, 14, PINK, 190)
    cv.ellipse(612, 566, 24, 14, PINK, 190)
    # Flour dusted over face and head: the lost fight with the bag.
    cv.blob(402, 428, 44, 24, 0.3, 0.5, WHITE, 225)
    cv.blob(628, 440, 38, 22, 0.3, 2.4, WHITE, 215)
    cv.blob(596, 602, 30, 17, 0.28, 4.0, WHITE, 205)
    cv.blob(398, 612, 24, 14, 0.28, 1.4, WHITE, 195)
    for fx, fy, fr in [(500, 420, 9), (552, 414, 7), (372, 500, 8),
                       (656, 540, 9), (470, 636, 8)]:
        cv.circle(fx, fy, fr, WHITE, 210)

    # ---- The board, tilted, and the hilariously lopsided loaf ----
    cv.poly([(238, 352), (798, 404), (806, 434), (246, 382)], WOOD)
    cv.poly([(238, 352), (798, 404), (800, 418), (240, 366)], WOOD_L)
    for t in (0.18, 0.45, 0.72):
        x = 250 + 540 * t
        y = 366 + 50 * t
        cv.line((x, y), (x + 70, y + 7), 5, WOOD_D, 110)

    loaf = [(308, 340), (292, 272), (348, 212), (462, 178), (588, 186),
            (688, 224), (768, 284), (802, 352), (748, 394), (624, 378),
            (472, 356), (362, 350)]
    cv.poly(loaf, CRUST)
    inner = [(512 + (x - 512) * 0.93, 292 + (y - 292) * 0.90) for x, y in loaf]
    cv.poly(inner, CRUST_L)
    cv.ellipse(470, 232, 165, 52, CRUST_XL, 150)
    cv.ellipse(700, 330, 92, 46, CRUST, 130)   # sagging right shoulder
    cv.ellipse(782, 386, 34, 30, CRUST_L)     # droop spilling past the board
    cv.ellipse(782, 404, 20, 20, CRUST)
    # Scoring slashes, pale and proud.
    for x0, y0, x1, y1 in [(380, 268, 452, 222), (478, 252, 556, 208),
                           (578, 262, 652, 226), (664, 300, 722, 272)]:
        cv.polyline([(x0, y0), ((x0 + x1) / 2, (y0 + y1) / 2 - 12), (x1, y1)],
                    17, DOUGH)
        cv.polyline([(x0, y0), ((x0 + x1) / 2, (y0 + y1) / 2 - 12), (x1, y1)],
                    7, CREAM)
    # Flour dusting on the crust.
    cv.blob(430, 206, 62, 22, 0.25, 0.8, WHITE, 175)
    cv.blob(612, 222, 48, 18, 0.25, 2.8, WHITE, 155)
    cv.blob(338, 292, 30, 20, 0.3, 4.4, WHITE, 150)
    # Steam curls of fresh-baked triumph.
    for sx in (392, 640):
        pts = [(sx + 16 * math.sin(i / 2.2), 176 - i * 9) for i in range(7)]
        cv.polyline(pts, 9, WHITE, 150)

    # Hands gripping the board from below.
    for hx, hy in [(322, 368), (706, 418)]:
        cv.circle(hx, hy, 30, TEAL_L)
        cv.circle(hx, hy, 30, WHITE, 60)
        for a in (-0.7, -0.25, 0.25, 0.7):
            cv.circle(hx + 26 * math.sin(a), hy - 22 * math.cos(a), 10, TEAL_L)
        cv.blob(hx - 8, hy + 8, 16, 11, 0.25, 1.0, WHITE, 200)

    # ---- Props: the defeated flour bag, rolling pin, dough bowl ----
    cv.poly([(108, 902), (120, 756), (228, 748), (244, 902)], C("e8d9b8"))
    cv.poly([(120, 756), (228, 748), (220, 786), (128, 792)], C("d9c49a"))
    cv.blob(174, 752, 46, 20, 0.3, 0.4, WHITE, 235)
    cv.rrect(138, 812, 76, 52, 10, RED)
    cv.line((176, 856), (176, 822), 6, CREAM)
    for i in range(3):
        yy = 830 + i * 10
        cv.ellipse(164, yy, 11, 6, CREAM)
        cv.ellipse(188, yy, 11, 6, CREAM)
    cv.ellipse(258, 908, 74, 18, WHITE, 225)   # spilled flour
    cv.ellipse(300, 920, 44, 12, WHITE, 200)
    # Rolling pin, dusted.
    cv.line((742, 884), (902, 828), 34, WOOD_L)
    cv.line((716, 894), (756, 880), 17, WOOD_D)
    cv.line((890, 834), (930, 820), 17, WOOD_D)
    cv.blob(822, 852, 42, 15, 0.25, 2.0, WHITE, 180)
    # Bowl of spare dough.
    cv.poly([(768, 760), (912, 760), (884, 826), (796, 826)], TEAL)
    cv.ellipse(840, 760, 72, 18, TEAL_L)
    cv.blob(840, 748, 52, 26, 0.18, 1.2, DOUGH)
    cv.blob(828, 736, 26, 12, 0.25, 3.0, WHITE, 180)

    # Flour puffs and sparkles sell the punchline.
    flour_puff(cv, 262, 330, 30, 175)
    flour_puff(cv, 806, 452, 26, 165)
    flour_puff(cv, 330, 918, 24, 180)
    flour_puff(cv, 700, 928, 20, 160)
    for fx, fy, fr in [(238, 470, 8), (796, 560, 7), (286, 640, 6),
                       (748, 676, 8), (180, 560, 6), (862, 430, 6)]:
        cv.circle(fx, fy, fr, WHITE, 190)
    for sx, sy, sr in [(212, 208, 22), (838, 196, 26), (884, 620, 18),
                       (150, 660, 16), (700, 140, 15)]:
        cv.star(sx, sy, sr, GLOW, 235)
        cv.circle(sx, sy, sr * 0.22, CREAM)

    # Floury footprints trailing from the bag to the hero's boots, and a
    # glossy highlight on the loaf's drooping edge so the sag reads first.
    for fx, fy, fa in [(300, 952, 0), (352, 972, 1), (404, 950, 0)]:
        cv.ellipse(fx, fy, 17, 9, WHITE, 165)
        for toe in (-11, 0, 11):
            cv.circle(fx + toe, fy - 11 - (4 if fa else 0), 4, WHITE, 165)
    cv.ellipse(768, 372, 22, 13, CRUST_XL, 170)
    cv.polyline([(742, 402), (766, 416), (792, 410)], 8, DOUGH, 200)

    # Gentle vignette to keep the eye on robot + loaf.
    for i in range(26):
        a = int(70 * (1 - i / 26))
        cv.rect(0, i * 2, 1024, 2, INK, a // 3)
        cv.rect(0, 1022 - i * 2, 1024, 2, INK, a // 2)
        cv.rect(i * 2, 0, 2, 1024, INK, a // 3)
        cv.rect(1022 - i * 2, 0, 2, 1024, INK, a // 3)

    return cv


def main():
    png = draw().to_png()
    assert len(png) <= 1024 * 1024, len(png)
    try:
        os.makedirs("/output", exist_ok=True)
        with open("/output/entry.png", "wb") as f:
            f.write(png)
        print("/output/entry.png", len(png))
    except OSError:
        with open("entry.png", "wb") as f:
            f.write(png)
        print("entry.png", len(png))


if __name__ == "__main__":
    main()
