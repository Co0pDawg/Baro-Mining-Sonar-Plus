"""Draw the Mining Sonar Plus sonar blip (a 64x64 RGBA PNG): a soft-edged disc.

The game tints each blip by echo strength (blue, teal, green, white) and draws it additively,
so the texture stays neutral grey and the vanilla colours come through. Only the shape changes:
between vanilla's all-soft glow and a hard-edged disc, it keeps a flat core for definition and
feathers the edge so contacts still blend like vanilla's.

Usage: python tools/blip.py [out.png, default assets/sonarBlip.png]   (needs Pillow)
"""
import math
import os
import sys

from PIL import Image

SIZE = 64        # same canvas as vanilla sonarBlip.png
CORE_R = 13.0    # flat core radius in pixels
EDGE_R = 30.0    # brightness reaches zero here, about where vanilla's glow fades out (31)
PEAK = 185       # core grey: between vanilla's 238 centre and the crisp disc's 135


def brightness(r):
    if r <= CORE_R:
        return PEAK
    if r >= EDGE_R:
        return 0
    t = (r - CORE_R) / (EDGE_R - CORE_R)
    return PEAK * (1 - t * t * (3 - 2 * t))  # smoothstep fade


def blip():
    img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    px = img.load()
    c = SIZE / 2
    for y in range(SIZE):
        for x in range(SIZE):
            # average 4x4 samples per pixel for a clean edge
            total = 0.0
            for sy in range(4):
                for sx in range(4):
                    total += brightness(math.hypot(x + (sx + 0.5) / 4 - c, y + (sy + 0.5) / 4 - c))
            v = total / 16
            if v > 0:
                px[x, y] = (PEAK, PEAK, PEAK, round(255 * v / PEAK))
    return img


if __name__ == "__main__":
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "assets", "sonarBlip.png")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    blip().save(out, optimize=True)
    print("Wrote", out)
