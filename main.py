#!/usr/bin/env python3
"""Draw the Cutest Puppy - one procedural PNG, Python stdlib only.

The puppy is painted shape by shape (soft-edged ellipses, capsules,
arcs and an implicit heart) with vertical gradients and gentle
upper-left lighting, then encoded with a hand-written PNG writer.
No image data, fonts, network or third-party code is used.
"""

import math
import os
import struct
import zlib

W = 1024
H = 1024
IMG = bytearray(W * H * 3)


def clamp(v, lo=0.0, hi=1.0):
    return lo if v < lo else hi if v > hi else v


def lerp_color(a, b, t):
    return (a[0] + (b[0] - a[0]) * t,
            a[1] + (b[1] - a[1]) * t,
            a[2] + (b[2] - a[2]) * t)


def blend(x, y, color, alpha):
    if alpha <= 0.0 or x < 0 or x >= W or y < 0 or y >= H:
        return
    if alpha > 1.0:
        alpha = 1.0
    i = (y * W + x) * 3
    inv = 1.0 - alpha
    IMG[i] = max(0, min(255, int(color[0] * alpha + IMG[i] * inv + 0.5)))
    IMG[i + 1] = max(0, min(255, int(color[1] * alpha + IMG[i + 1] * inv + 0.5)))
    IMG[i + 2] = max(0, min(255, int(color[2] * alpha + IMG[i + 2] * inv + 0.5)))


def background():
    top = (255, 233, 209)      # warm peach
    bottom = (190, 235, 214)   # soft mint
    glow = (255, 250, 235)
    cx, cy = 512.0, 440.0
    for y in range(H):
        t = y / (H - 1)
        # gentle S-curve so the middle stays creamy
        base = lerp_color(top, bottom, t * t * (3.0 - 2.0 * t))
        row = y * W * 3
        dy = (y - cy) / 720.0
        for x in range(W):
            dx = (x - cx) / 720.0
            d2 = dx * dx + dy * dy
            g = clamp(1.0 - d2) ** 2 * 0.55          # central glow
            v = clamp((d2 - 0.55) * 0.55) * 0.16     # vignette
            i = row + x * 3
            for c in range(3):
                col = base[c] + (glow[c] - base[c]) * g
                IMG[i + c] = int(col * (1.0 - v) + 0.5)


def ellipse(cx, cy, rx, ry, top, bottom=None, alpha=1.0, rot=0.0,
            feather=3.0, scallop=0.0, phase=0.0, light=0.05):
    """Soft-edged (optionally rotated / fur-scalloped) ellipse."""
    if bottom is None:
        bottom = top
    rad = math.radians(rot)
    cosr, sinr = math.cos(rad), math.sin(rad)
    # alpha reaches zero at d = 1 + edge/2, so the box must cover that
    reach = (max(rx, ry) * (1.0 + feather / (2.0 * min(rx, ry)))
             + scallop * min(rx, ry) + 2)
    x0, x1 = max(0, int(cx - reach)), min(W - 1, int(cx + reach) + 1)
    y0, y1 = max(0, int(cy - reach)), min(H - 1, int(cy + reach) + 1)
    edge = max(feather, 0.5) / min(rx, ry)
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            dx, dy = x - cx, y - cy
            lx = dx * cosr + dy * sinr
            ly = -dx * sinr + dy * cosr
            qx, qy = lx / rx, ly / ry
            d = math.sqrt(qx * qx + qy * qy)
            if scallop:
                d += scallop * math.sin(math.atan2(qy, qx) * 16.0 + phase)
            a = clamp(0.5 + (1.0 - d) / edge) * alpha
            if a <= 0.003:
                continue
            col = lerp_color(top, bottom, clamp(0.5 + qy * 0.5))
            shade = 1.0 + light * clamp(-qx - qy, -1.4, 1.4)
            blend(x, y, (col[0] * shade, col[1] * shade, col[2] * shade), a)


def capsule(xa, ya, xb, yb, width, color, alpha=1.0, feather=2.5):
    """Rounded line segment, for mouth, lashes, toe lines, fur strokes."""
    reach = width + feather + 2
    x0 = max(0, int(min(xa, xb) - reach)); x1 = min(W - 1, int(max(xa, xb) + reach) + 1)
    y0 = max(0, int(min(ya, yb) - reach)); y1 = min(H - 1, int(max(ya, yb) + reach) + 1)
    vx, vy = xb - xa, yb - ya
    length2 = vx * vx + vy * vy or 1.0
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            t = clamp(((x - xa) * vx + (y - ya) * vy) / length2)
            px, py = xa + vx * t, ya + vy * t
            dist = math.hypot(x - px, y - py)
            a = clamp(0.5 + (width - dist) / max(feather, 0.5)) * alpha
            if a > 0.003:
                blend(x, y, color, a)


def arc(cx, cy, radius, start_deg, end_deg, width, color, alpha=1.0):
    """Thick circular arc (angles in degrees, 0 = east, clockwise)."""
    reach = radius + width + 4
    x0 = max(0, int(cx - reach)); x1 = min(W - 1, int(cx + reach) + 1)
    y0 = max(0, int(cy - reach)); y1 = min(H - 1, int(cy + reach) + 1)
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            dx, dy = x - cx, y - cy
            dist = math.hypot(dx, dy)
            if abs(dist - radius) > width + 3:
                continue
            ang = math.degrees(math.atan2(dy, dx)) % 360.0
            if start_deg <= ang <= end_deg:
                a = clamp(0.5 + (width - abs(dist - radius)) / 2.5) * alpha
                if a > 0.003:
                    blend(x, y, color, a)


def heart(cx, cy, size, top, bottom, alpha=1.0):
    """Heart as a signed-distance union: two round lobes over a kite body,
    so the silhouette (dip, lobes, point) reads clearly even when small."""
    lobes = [(cx - size * 0.44, cy - size * 0.30, size * 0.52),
              (cx + size * 0.44, cy - size * 0.30, size * 0.52)]
    kite = [(cx, cy - size * 0.42), (cx + size * 0.94, cy - size * 0.02),
            (cx, cy + size * 1.08), (cx - size * 0.94, cy - size * 0.02)]
    reach = size * 1.3
    x0 = max(0, int(cx - reach)); x1 = min(W - 1, int(cx + reach) + 1)
    y0 = max(0, int(cy - reach)); y1 = min(H - 1, int(cy + reach) + 1)
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            dist = min(math.hypot(x - lx, y - ly) - r for lx, ly, r in lobes)
            # signed distance to the kite polygon
            inside = False
            edge_dist = 1e9
            for i in range(4):
                ax, ay = kite[i]
                bx, by = kite[(i + 1) % 4]
                vx, vy = bx - ax, by - ay
                t = clamp(((x - ax) * vx + (y - ay) * vy) / (vx * vx + vy * vy))
                edge_dist = min(edge_dist,
                                math.hypot(x - (ax + vx * t), y - (ay + vy * t)))
                if (ay > y) != (by > y) and x < ax + (y - ay) * vx / vy:
                    inside = not inside
            dist = min(dist, -edge_dist if inside else edge_dist)
            a = clamp(0.5 - dist / 3.0) * alpha
            if a <= 0.003:
                continue
            t = clamp(0.5 + (y - cy) / (size * 2.2))
            col = lerp_color(top, bottom, t)
            shine = clamp(1.0 - math.hypot(x - cx + size * 0.42,
                                           y - cy + size * 0.42) / (size * 0.75))
            col = lerp_color(col, (255, 255, 255), shine * shine * 0.38)
            blend(x, y, col, a)


def sparkle(cx, cy, size, color=(255, 255, 255), alpha=0.9):
    ellipse(cx, cy, size * 0.16, size, color, alpha=alpha, feather=3.0, light=0.0)
    ellipse(cx, cy, size, size * 0.16, color, alpha=alpha, feather=3.0, light=0.0)
    ellipse(cx, cy, size * 0.2, size * 0.2, color, alpha=alpha, feather=2.0, light=0.0)


def flower(cx, cy, size, petal, centre):
    for k in range(5):
        ang = math.radians(-90 + k * 72)
        ellipse(cx + math.cos(ang) * size * 0.62, cy + math.sin(ang) * size * 0.62,
                size * 0.52, size * 0.52, petal, alpha=0.95, feather=2.5)
    ellipse(cx, cy, size * 0.34, size * 0.34, centre, feather=2.0)


def draw():
    background()

    # --- background confetti: hearts, sparkles, flowers (kept to edges) ---
    heart(120, 150, 34, (255, 150, 170), (244, 96, 128), alpha=0.75)
    heart(905, 205, 28, (255, 170, 150), (248, 116, 110), alpha=0.7)
    heart(880, 760, 38, (255, 150, 170), (244, 96, 128), alpha=0.65)
    heart(135, 800, 26, (255, 185, 160), (250, 130, 115), alpha=0.65)
    sparkle(215, 95, 30, (255, 240, 190), 0.95)
    sparkle(830, 95, 24, (255, 255, 255), 0.9)
    sparkle(945, 470, 26, (255, 240, 190), 0.85)
    sparkle(80, 480, 22, (255, 255, 255), 0.85)
    sparkle(760, 880, 20, (255, 255, 255), 0.8)
    sparkle(255, 905, 18, (255, 240, 190), 0.8)
    flower(95, 300, 34, (255, 205, 220), (255, 205, 90))
    flower(935, 330, 30, (210, 190, 255), (255, 220, 110))
    flower(905, 615, 26, (255, 220, 190), (255, 180, 80))
    flower(110, 630, 26, (190, 230, 255), (255, 220, 110))

    cream_top, cream_bot = (255, 244, 222), (243, 205, 156)
    caramel_top, caramel_bot = (196, 122, 63), (138, 76, 36)
    dark = (43, 22, 12)

    # --- soft ground shadow ---
    ellipse(512, 925, 330, 54, (120, 80, 55), alpha=0.16, feather=46.0, light=0.0)

    # --- tiny body peeking below the huge head ---
    ellipse(512, 935, 238, 175, cream_top, (238, 192, 138),
            feather=4.0, scallop=0.010)
    ellipse(512, 955, 138, 112, (255, 250, 238), (250, 230, 198), feather=5.0)
    # feet
    for side in (-1, 1):
        ellipse(512 + side * 205, 965, 86, 52, cream_top, (240, 198, 145),
                rot=side * 10, feather=4.0)
        for t in (-1, 0, 1):
            capsule(512 + side * 205 + t * 30, 942,
                    512 + side * 205 + t * 30, 960, 3.5, (190, 140, 95), alpha=0.45)

    # --- huge head ---
    ellipse(512, 492, 352, 318, (214, 160, 105), alpha=0.35, feather=26.0, light=0.0)
    ellipse(512, 468, 352, 318, cream_top, cream_bot,
            feather=4.0, scallop=0.011, phase=0.7)
    # head tuft, sunk into the head so it reads as fur, not eggs
    ellipse(460, 192, 54, 34, cream_top, cream_bot, rot=-24, feather=4.0)
    ellipse(522, 178, 58, 38, cream_top, cream_bot, rot=4, feather=4.0)
    ellipse(580, 194, 50, 32, cream_top, cream_bot, rot=26, feather=4.0)
    # caramel patch over the viewer's right eye (the original touch)
    ellipse(662, 408, 152, 142, (205, 132, 70), (160, 92, 44),
            rot=-12, feather=10.0, scallop=0.008, phase=2.0)

    # --- floppy ears draped over the sides of the head ---
    for side in (-1, 1):
        ex = 512 + side * 308
        ellipse(ex, 462, 104, 238, caramel_top, caramel_bot,
                rot=side * -13, feather=4.0, scallop=0.012, phase=side)
        ellipse(ex - side * 12, 500, 38, 142, (240, 178, 146), (224, 140, 112),
                rot=side * -13, alpha=0.85, feather=6.0)
        # ear fur strokes, kept on the caramel rim outside the inner ear
        for i in range(3):
            yy = 360 + i * 96
            capsule(ex + side * 58, yy, ex + side * 74, yy + 42, 5,
                    (110, 58, 28), alpha=0.25)
            capsule(ex - side * 66, yy + 30, ex - side * 52, yy + 66, 5,
                    (226, 156, 96), alpha=0.25)

    # --- muzzle, blush ---
    ellipse(512, 618, 192, 128, (255, 250, 240), (252, 232, 204), feather=6.0)
    for side in (-1, 1):
        ellipse(512 + side * 218, 596, 82, 44, (255, 150, 160),
                alpha=0.52, feather=34.0, light=0.0)
        ellipse(512 + side * 218, 590, 46, 24, (255, 130, 150),
                alpha=0.35, feather=22.0, light=0.0)

    # --- brows ---
    arc(388, 372, 62, 205, 320, 7, (150, 96, 52), alpha=0.8)
    arc(636, 372, 62, 220, 335, 7, (120, 70, 34), alpha=0.85)

    # --- oversized glossy eyes ---
    for side in (-1, 1):
        ex, ey = 512 + side * 128, 472
        ellipse(ex, ey, 64, 82, (74, 40, 20), (26, 13, 7), feather=3.0, light=0.0)
        ellipse(ex, ey + 34, 48, 42, (112, 62, 30), alpha=0.55, feather=16.0, light=0.0)
        ellipse(ex - 20, ey - 30, 23, 27, (255, 255, 255), feather=2.0, light=0.0)
        ellipse(ex + 20, ey + 22, 10, 12, (255, 255, 255), alpha=0.95, feather=2.0, light=0.0)
        sparkle(ex + 26, ey - 42, 13, (255, 255, 255), 0.95)
        # eyelashes at the outer corner
        for i, ang in enumerate((-38, -14, 10)):
            rad = math.radians(ang if side > 0 else 180 - ang)
            x1 = ex + side * 56
            y1 = ey - 52 + i * 26
            capsule(x1, y1, x1 + math.cos(rad) * 30, y1 + math.sin(rad) * 30 - 8,
                    6, dark, alpha=0.9)

    # --- tiny glossy nose, smile, tongue ---
    ellipse(512, 578, 44, 31, (66, 36, 24), (34, 18, 12), feather=3.0, light=0.0)
    ellipse(496, 565, 15, 8, (255, 255, 255), alpha=0.85, rot=-18, feather=3.0, light=0.0)
    capsule(512, 606, 512, 624, 5, (120, 72, 44), alpha=0.9)
    # open smiling mouth with the tongue inside it
    ellipse(512, 650, 62, 44, (122, 52, 44), (88, 34, 34), feather=3.0, light=0.0)
    ellipse(512, 674, 42, 40, (255, 150, 165), (244, 105, 130), feather=3.0)
    capsule(512, 650, 512, 698, 4, (214, 84, 108), alpha=0.65)
    ellipse(494, 666, 11, 17, (255, 255, 255), alpha=0.35, rot=-14, feather=6.0, light=0.0)

    # --- paws holding a heart ---
    heart(512, 878, 92, (255, 128, 152), (232, 62, 98))
    for side in (-1, 1):
        ellipse(512 + side * 112, 878, 64, 50, cream_top, (240, 198, 145),
                rot=side * -18, feather=4.0)
        for t in (-1, 0, 1):
            capsule(512 + side * 112 + t * 26, 852,
                    512 + side * 112 + t * 26, 870, 3.5, (190, 140, 95), alpha=0.45)

    # --- bow on the left ear ---
    bx, by = 252, 234
    ellipse(bx - 52, by - 6, 56, 36, (255, 120, 150), (238, 78, 116),
            rot=-26, feather=3.0)
    ellipse(bx + 52, by - 6, 56, 36, (255, 120, 150), (238, 78, 116),
            rot=26, feather=3.0)
    ellipse(bx - 30, by + 44, 20, 38, (244, 96, 128), (226, 66, 104),
            rot=18, feather=3.0)
    ellipse(bx + 30, by + 44, 20, 38, (244, 96, 128), (226, 66, 104),
            rot=-18, feather=3.0)
    ellipse(bx, by, 24, 24, (255, 150, 170), (240, 92, 124), feather=3.0)
    ellipse(bx - 7, by - 8, 8, 8, (255, 255, 255), alpha=0.7, feather=3.0, light=0.0)

    # a few foreground sparkles for the aww
    sparkle(330, 300, 16, (255, 255, 255), 0.85)
    sparkle(712, 262, 14, (255, 240, 190), 0.85)


def write_png(path):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)  # filter: none
        raw.extend(IMG[y * stride:(y + 1) * stride])

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)


def main():
    draw()
    os.makedirs("/output", exist_ok=True)
    write_png("/output/entry.png")


if __name__ == "__main__":
    main()
