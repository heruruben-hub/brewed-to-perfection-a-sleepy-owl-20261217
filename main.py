#!/usr/bin/env python3
"""Brewed to Perfection: a sleepy owl barista's first latte art.

Pure-stdlib storybook illustration rendered with scanline shapes at 2x
and box-downsampled for soft edges. Writes /output/entry.png (1024x1024).
"""
import math
import os
import struct
import zlib

S = 2                 # supersampling factor
W = H = 1024
CW, CH = W * S, H * S


def C(hexstr):
    h = hexstr.lstrip('#')
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


class Canvas:
    def __init__(self):
        self.px = bytearray(CW * CH * 3)

    def set(self, x, y, col):
        if 0 <= x < CW and 0 <= y < CH:
            i = (y * CW + x) * 3
            self.px[i:i + 3] = bytes(col)

    def blend(self, x, y, col, a):
        if 0 <= x < CW and 0 <= y < CH:
            i = (y * CW + x) * 3
            for k in range(3):
                self.px[i + k] = int(self.px[i + k] * (1 - a) + col[k] * a)

    def hline(self, x0, x1, y, col, a=1.0):
        if y < 0 or y >= CH:
            return
        x0 = max(0, int(x0)); x1 = min(CW - 1, int(x1))
        if x1 < x0:
            return
        if a >= 1.0:
            i = (y * CW + x0) * 3
            self.px[i:i + (x1 - x0 + 1) * 3] = bytes(col) * (x1 - x0 + 1)
        else:
            for x in range(x0, x1 + 1):
                self.blend(x, y, col, a)

    def rect(self, x0, y0, x1, y1, col, a=1.0):
        for y in range(int(y0 * S), int(y1 * S)):
            self.hline(x0 * S, x1 * S - 1, y, col, a)

    def ellipse(self, cx, cy, rx, ry, col, a=1.0):
        cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
        for y in range(int(cy - ry), int(cy + ry) + 1):
            t = (y - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self.hline(cx - dx, cx + dx, y, col, a)

    def circle(self, cx, cy, r, col, a=1.0):
        self.ellipse(cx, cy, r, r, col, a)

    def ring(self, cx, cy, r, thick, col, a=1.0, a0=0.0, a1=360.0):
        steps = max(24, int(r * S * 2))
        for i in range(steps + 1):
            ang = math.radians(a0 + (a1 - a0) * i / steps)
            self.circle(cx + r * math.cos(ang), cy + r * math.sin(ang),
                        thick / 2, col, a)

    def poly(self, pts, col, a=1.0):
        pts = [(x * S, y * S) for x, y in pts]
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            xs = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if y0 == y1:
                    continue
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.hline(xs[i], xs[i + 1], y, col, a)

    def line(self, x0, y0, x1, y1, thick, col, a=1.0):
        dist = math.hypot(x1 - x0, y1 - y0)
        steps = max(2, int(dist * S))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
                        thick / 2, col, a)

    def curve(self, pts, thick, col, a=1.0):
        # Catmull-Rom through pts
        p = [pts[0]] + list(pts) + [pts[-1]]
        for i in range(len(p) - 3):
            p0, p1, p2, p3 = p[i], p[i + 1], p[i + 2], p[i + 3]
            for j in range(24):
                t = j / 24
                t2, t3 = t * t, t * t * t
                x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t +
                           (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 +
                           (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
                y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t +
                           (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 +
                           (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
                self.circle(x, y, thick / 2, col, a)

    def heart(self, cx, cy, size, col, a=1.0, tilt=0.0, squash=1.0):
        # parametric heart, optionally tilted / squashed for the crooked gag
        pts = []
        ca, sa = math.cos(tilt), math.sin(tilt)
        for i in range(90):
            t = 2 * math.pi * i / 90
            x = 16 * math.sin(t) ** 3
            y = (13 * math.cos(t) - 5 * math.cos(2 * t)
                 - 2 * math.cos(3 * t) - math.cos(4 * t))
            x, y = x * size / 17, -y * size / 17 * squash
            pts.append((cx + x * ca - y * sa, cy + x * sa + y * ca))
        self.poly(pts, col, a)


def save_png(cv, path):
    raw = bytearray()
    src = cv.px
    for y in range(H):
        raw.append(0)
        row0 = (2 * y) * CW * 3
        row1 = (2 * y + 1) * CW * 3
        for x in range(W):
            i0 = row0 + 2 * x * 3
            i1 = row1 + 2 * x * 3
            raw.append((src[i0] + src[i0 + 3] + src[i1] + src[i1 + 3]) >> 2)
            raw.append((src[i0 + 1] + src[i0 + 4] + src[i1 + 1] + src[i1 + 4]) >> 2)
            raw.append((src[i0 + 2] + src[i0 + 5] + src[i1 + 2] + src[i1 + 5]) >> 2)

    def chunk(tag, data):
        c = struct.pack('>I', len(data)) + tag + data
        return c + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)

    png = (b'\x89PNG\r\n\x1a\n'
           + chunk(b'IHDR', struct.pack('>IIBBBBB', W, H, 8, 2, 0, 0, 0))
           + chunk(b'IDAT', zlib.compress(bytes(raw), 9))
           + chunk(b'IEND', b''))
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    with open(path, 'wb') as f:
        f.write(png)
    return len(png)


# ---------------------------------------------------------------- background
def background(cv):
    # warm morning wall, vertical gradient
    top, bot = C('f7dfba'), C('eebd8d')
    for y in range(CH):
        t = y / CH
        col = tuple(int(top[k] + (bot[k] - top[k]) * t) for k in range(3))
        cv.hline(0, CW - 1, y, col)
    # soft sun glow upper left
    for r, a in ((430, 0.10), (330, 0.12), (235, 0.14)):
        cv.circle(150, 130, r, C('fff3d0'), a)
    # arched window, left, with morning sky + sun + rooftops
    cv.poly([(70, 470), (70, 210), (110, 120), (185, 78), (260, 120),
             (300, 210), (300, 470)], C('8a5a3b'))
    cv.poly([(88, 452), (88, 214), (122, 136), (185, 98), (248, 136),
             (282, 214), (282, 452)], C('bfe3ea'))
    cv.circle(140, 185, 42, C('ffd66e'))
    cv.circle(140, 185, 58, C('ffd66e'), 0.35)
    cv.ellipse(228, 168, 46, 17, C('ffffff'), 0.9)
    cv.ellipse(120, 268, 40, 14, C('ffffff'), 0.8)
    cv.poly([(88, 452), (88, 392), (150, 352), (205, 392), (205, 452)],
            C('7fa8a0'))
    cv.poly([(205, 452), (205, 405), (248, 372), (282, 398), (282, 452)],
            C('67928a'))
    cv.rect(178, 98, 192, 452, C('8a5a3b'))
    cv.rect(88, 278, 282, 292, C('8a5a3b'))
    # hanging plant by the window
    cv.line(330, 0, 330, 92, 4, C('8a5a3b'))
    cv.poly([(296, 92), (364, 92), (350, 142), (310, 142)], C('c96f4a'))
    for dx, dy, r in ((-34, 78, 24), (0, 62, 28), (34, 78, 24),
                      (-18, 96, 20), (20, 98, 20)):
        cv.circle(330 + dx, dy, r, C('5d9464'))
    # bunting across the top
    cv.curve([(330, 30), (560, 86), (800, 70), (1024, 18)], 4, C('a9714b'))
    flag_cols = ['e2725b', 'f2b879', '7fb069', '5b8e7d', 'e9c46a', 'd98cb3']
    for i in range(9):
        t = i / 8
        x = 360 + t * 620
        y = 44 + 42 * math.sin(t * math.pi) - t * 14
        cv.poly([(x - 26, y), (x + 26, y - 4), (x + 2, y + 52)],
                C(flag_cols[i % len(flag_cols)]))
    # shelf with cups + jars, right
    cv.rect(716, 238, 996, 256, C('8a5a3b'))
    cv.rect(716, 256, 996, 264, C('74482c'))
    for i, col in enumerate(['e2725b', '5b8e7d', 'e9c46a', 'd98cb3']):
        x = 748 + i * 62
        cv.poly([(x - 20, 196), (x + 20, 196), (x + 15, 238), (x - 15, 238)],
                C(col))
        cv.ring(x + 24, 216, 11, 6, C(col), a0=-80, a1=80)
    # coffee-bean jar
    cv.rect(936, 168, 986, 238, C('cfe4e2'), 0.85)
    cv.rect(932, 156, 990, 170, C('a9714b'))
    for bx, by in ((950, 216), (968, 204), (956, 192), (972, 226), (948, 232)):
        cv.ellipse(bx, by, 9, 6, C('6f4527'))
    # menu board
    cv.rect(770, 300, 972, 452, C('4a4e57'))
    cv.rect(770, 300, 972, 452, C('4a4e57'))
    for x0, y0, x1, y1 in ((770, 300, 972, 312), (770, 440, 972, 452),
                           (770, 300, 782, 452), (960, 300, 972, 452)):
        cv.rect(x0, y0, x1, y1, C('8a5a3b'))
    cv.heart(871, 352, 34, C('f4ead5'), tilt=0.28, squash=0.92)
    for i, wdt in enumerate((120, 92, 132)):
        cv.rect(871 - wdt // 2, 398 + i * 20, 871 + wdt // 2, 406 + i * 20,
                C('d8d2c2'), 0.85)
    # pendant lamps
    for lx in (470, 660):
        cv.line(lx, 0, lx, 96, 4, C('6b4a2f'))
        cv.poly([(lx - 46, 150), (lx + 46, 150), (lx + 18, 96),
                 (lx - 18, 96)], C('e2725b'))
        cv.circle(lx, 158, 15, C('ffe9a8'))
        cv.circle(lx, 158, 44, C('ffe9a8'), 0.22)
    # counter
    cv.rect(0, 768, 1024, 1024, C('9c6642'))
    cv.rect(0, 748, 1024, 786, C('b57e52'))
    cv.rect(0, 748, 1024, 758, C('c98f5f'))
    for x in range(60, 1024, 128):
        cv.rect(x, 800, x + 6, 1024, C('8a5836'), 0.7)
    # warm runner strip along the counter front
    cv.rect(0, 972, 1024, 986, C('e2725b'), 0.5)



# ------------------------------------------------------------------- the owl
BROWN = C('9a6a44')
DARK = C('6f4527')
CREAM = C('f7e8c9')
INK = C('3a2a1e')


def ruffled_ring(cv, cx, cy, rx, ry, col):
    """Spiky feather fringe around an ellipse — the just-woke-up look."""
    for i in range(44):
        a = 2 * math.pi * i / 44
        if math.sin(a) > 0.72:      # leave the bottom smooth
            continue
        x, y = cx + rx * math.cos(a), cy + ry * math.sin(a)
        tip = 15 + (13 if i % 3 == 0 else 0)
        tx, ty = cx + (rx + tip) * math.cos(a), cy + (ry + tip) * math.sin(a)
        px, py = -math.sin(a) * 14, math.cos(a) * 14
        cv.poly([(x + px, y + py), (x - px, y - py), (tx, ty)], col)


def owl(cv):
    # soft shadow on the counter
    cv.ellipse(400, 772, 235, 30, C('7a4e2c'), 0.45)
    # ear tufts, sticking up at odd angles
    cv.poly([(252, 268), (196, 128), (268, 196), (244, 110), (322, 216)],
            DARK)
    cv.poly([(528, 262), (592, 140), (520, 198), (548, 118), (462, 212)],
            DARK)
    cv.poly([(262, 252), (228, 162), (292, 214)], BROWN)
    cv.poly([(518, 246), (556, 168), (490, 210)], BROWN)
    # body + head as one round sleepy blob
    ruffled_ring(cv, 392, 392, 196, 196, DARK)
    cv.ellipse(392, 560, 202, 228, BROWN)
    cv.circle(392, 392, 198, BROWN)
    # belly speckles peeking at the sides of the apron
    for sx, sy in ((228, 560), (248, 640), (556, 560), (540, 648),
                   (262, 706), (524, 712)):
        cv.ellipse(sx, sy, 13, 8, DARK, 0.55)
    # facial discs
    cv.circle(322, 386, 88, CREAM)
    cv.circle(466, 380, 88, CREAM)
    cv.ellipse(394, 452, 74, 56, CREAM)
    # sleepy brow feathers
    cv.curve([(258, 322), (310, 296), (366, 314)], 15, DARK)
    cv.curve([(414, 300), (472, 282), (528, 308)], 15, DARK)
    # left eye: half-shut, heavy lid, lashes drooping
    cv.ellipse(322, 392, 40, 40, C('ffffff'))
    cv.ellipse(330, 402, 21, 21, INK)
    cv.circle(338, 394, 7, C('ffffff'))
    cv.poly([(278, 392), (282, 348), (322, 332), (362, 348), (366, 392),
             (344, 380), (322, 386), (300, 380)], BROWN)
    cv.curve([(280, 390), (322, 404), (364, 390)], 9, INK)
    for lx, ly in ((292, 398), (322, 406), (352, 398)):
        cv.line(lx, ly, lx - 4, ly + 16, 6, INK)
    # right eye: wide open, staring down at the mug in concentration
    cv.ellipse(466, 384, 44, 46, C('ffffff'))
    cv.ellipse(484, 402, 23, 24, INK)
    cv.circle(492, 392, 8, C('ffffff'))
    cv.curve([(424, 366), (466, 338), (510, 362)], 9, INK)
    # under-eye sleepy bags
    cv.curve([(288, 448), (322, 462), (356, 448)], 6, C('c9a06b'))
    cv.curve([(432, 444), (466, 458), (500, 444)], 6, C('c9a06b'))
    # tiny beak, slightly open with effort
    cv.poly([(368, 438), (420, 438), (394, 478)], C('f2994a'))
    cv.poly([(380, 452), (408, 452), (394, 478)], C('d97b2f'))
    # blush
    cv.ellipse(262, 452, 34, 18, C('f2a49a'), 0.75)
    cv.ellipse(528, 444, 34, 18, C('f2a49a'), 0.75)
    # stray ruffled feathers on top
    cv.curve([(392, 196), (378, 150), (340, 132)], 13, DARK)
    cv.curve([(420, 200), (436, 152), (478, 140)], 13, DARK)
    cv.curve([(362, 202), (330, 168), (292, 168)], 11, BROWN)
    # ---- apron (teal cafe apron over the belly)
    cv.poly([(300, 520), (484, 520), (540, 792), (244, 792)], C('2f7f7a'))
    cv.poly([(300, 520), (484, 520), (498, 610), (286, 610)], C('35938c'))
    cv.line(326, 524, 356, 474, 17, C('2f7f7a'))   # neck straps
    cv.line(458, 524, 430, 474, 17, C('2f7f7a'))
    cv.rect(244, 618, 540, 642, C('256661'))        # waist tie band
    cv.poly([(244, 630), (196, 606), (200, 664)], C('256661'))  # bow
    cv.poly([(244, 630), (198, 668), (236, 690)], C('2f7f7a'))
    # pocket with a (straight, hopeful) heart + name tag
    cv.poly([(336, 676), (448, 676), (438, 762), (346, 762)], C('256661'))
    cv.heart(392, 718, 30, C('f7e8c9'))
    cv.rect(452, 552, 512, 584, C('f7e8c9'))
    cv.heart(482, 568, 13, C('e2725b'), tilt=0.3)
    # buttons
    for bx in (330, 454):
        cv.circle(bx, 548, 9, C('f2b879'))
    # left wing resting on the counter, droopy
    cv.line(238, 552, 196, 724, 96, DARK)
    cv.line(240, 560, 204, 712, 68, BROWN)
    for fx in (182, 206, 230):
        cv.line(fx, 712, fx - 8, 754, 9, DARK)
    # right wing reaching out, holding the pitcher with great care
    cv.poly([(548, 540), (664, 492), (706, 540), (620, 624), (540, 626)],
            DARK)
    cv.poly([(556, 556), (652, 516), (682, 546), (612, 606), (552, 606)],
            BROWN)
    for fx, fy in ((664, 522), (682, 544), (688, 570)):
        cv.line(fx, fy, fx + 26, fy + 8, 9, DARK)
    # floating Zzz — still half asleep on the job
    for zx, zy, zs, col in ((150, 300, 26, '7a9bb5'), (104, 238, 36, '7a9bb5'),
                            (48, 158, 48, '5b84a3')):
        cv.line(zx, zy, zx + zs, zy, 9, C(col))
        cv.line(zx + zs, zy, zx, zy + zs, 9, C(col))
        cv.line(zx, zy + zs, zx + zs, zy + zs, 9, C(col))
    # one escaped feather drifting down
    cv.ellipse(626, 300, 34, 15, CREAM)
    cv.curve([(596, 310), (626, 300), (658, 288)], 5, C('c9a06b'))


# ------------------------------------------------------- pitcher, mug, heart
def pitcher_and_mug(cv):
    # mug shadow + saucer
    cv.ellipse(786, 944, 196, 30, C('7a4e2c'), 0.45)
    cv.ellipse(786, 928, 188, 34, C('f4ead5'))
    cv.ellipse(786, 922, 188, 34, C('fffaf0'))
    cv.ellipse(786, 922, 128, 22, C('e8dcc2'))
    # mug body (big, foreground, ceramic red)
    cv.poly([(640, 724), (932, 724), (906, 912), (666, 912)], C('d95f4b'))
    cv.poly([(640, 724), (716, 724), (700, 912), (666, 912)], C('e2725b'))
    cv.poly([(856, 724), (932, 724), (906, 912), (846, 912)], C('c24e3a'))
    # handle
    cv.ring(948, 812, 58, 30, C('c24e3a'), a0=-95, a1=95)
    cv.ring(948, 812, 58, 18, C('d95f4b'), a0=-95, a1=95)
    # a hopeful straight heart printed on the mug — the goal
    cv.heart(786, 836, 44, C('fff3e0'), a=0.92)
    # coffee surface
    cv.ellipse(786, 724, 146, 44, C('fffaf0'))
    cv.ellipse(786, 724, 134, 38, C('6f4527'))
    cv.ellipse(786, 724, 120, 32, C('8a5a33'))
    # steam curls first, so the milk stream stays readable in front
    for sx, ph in ((692, 0), (800, 2), (878, 4)):
        pts = [(sx + 18 * math.sin(ph + i * 1.15), 676 - i * 32)
               for i in range(5)]
        cv.curve(pts, 8, C('ffffff'), 0.45)
    # THE crooked heart: clearly a heart, but tilted hard, squashed by
    # the surface, one lobe swollen, tail sliding toward the rim
    cv.heart(778, 722, 66, C('e8d9bd'), tilt=0.40, squash=0.58)
    cv.heart(776, 718, 62, C('fff8ec'), tilt=0.40, squash=0.58)
    cv.ellipse(728, 702, 26, 12, C('fff8ec'))        # oversized left lobe
    cv.ellipse(856, 748, 13, 6, C('fff8ec'), 0.95)  # escaping drip
    cv.circle(706, 742, 8, C('fff8ec'), 0.9)         # stray foam dots
    cv.circle(726, 752, 5, C('fff8ec'), 0.85)
    # milk stream, wobbling as it falls
    cv.curve([(724, 584), (748, 640), (736, 682), (762, 714)], 15,
             C('fff8ec'))
    cv.curve([(724, 584), (748, 640), (736, 682), (762, 714)], 7,
             C('ffffff'))
    for dx, dy, r in ((716, 640, 6), (762, 664, 5), (730, 700, 5)):
        cv.circle(dx, dy, r, C('fff8ec'))
    # steel milk pitcher, tilted hard, spout over the mug
    cv.poly([(606, 478), (726, 540), (700, 628), (596, 584)], C('b9c4c9'))
    cv.poly([(606, 478), (652, 500), (636, 606), (596, 584)], C('d5dde0'))
    cv.poly([(690, 522), (726, 540), (700, 628), (672, 612)], C('97a6ad'))
    cv.poly([(700, 528), (748, 566), (724, 590), (696, 562)], C('d5dde0'))
    cv.poly([(606, 478), (726, 540), (706, 556), (592, 498)],
            C('8fa0a8'))                              # slanted pitcher mouth
    cv.poly([(622, 492), (706, 538), (694, 548), (614, 506)],
            C('fff8ec'))                              # milk inside, sloshing
    cv.ring(600, 528, 34, 13, C('97a6ad'), a0=95, a1=275)   # handle
    # wing-tip feathers gripping the handle
    for fx, fy in ((580, 500), (568, 528), (578, 556)):
        cv.ellipse(fx, fy, 20, 11, DARK)
    # scattered beans + a spoon + spilt milk on the counter
    for bx, by in ((560, 902), (596, 928), (540, 946), (952, 956)):
        cv.ellipse(bx, by, 16, 11, C('6f4527'))
        cv.curve([(bx - 12, by), (bx, by - 4), (bx + 12, by)], 4, C('4e2f1a'))
    cv.ellipse(612, 866, 44, 13, C('fff8ec'), 0.9)
    cv.circle(566, 878, 9, C('fff8ec'), 0.9)
    cv.line(884, 962, 972, 930, 10, C('b9c4c9'))
    cv.ellipse(976, 928, 26, 15, C('d5dde0'))


def main():
    cv = Canvas()
    background(cv)
    owl(cv)
    pitcher_and_mug(cv)
    out = os.environ.get('ENTRY_OUT', '/output/entry.png')
    size = save_png(cv, out)
    print(f'wrote {out}: {W}x{H}, {size} bytes')


if __name__ == '__main__':
    main()
