"""Draw the Mining Sonar Plus o'clock sonar overlay (a 1024x1024 RGBA PNG).

The ring, wash and edge glow match the vanilla overlay's geometry and colours so the sonar frame
still lines up. Marks: the twelve hour numerals, a short tick either side of each, and a long tick
at each half hour. Numerals are set in Oswald Bold, read from the game's own Content/Fonts (SIL Open Font License; only the
rendered image ships, never the font file). Drawn at SS x scale and downsampled.

Usage: python tools/overlay.py "<Barotrauma install dir>" [out.png, default assets/sonarOverlay.png]
(needs Pillow)
"""
import math
import os
import sys

from PIL import Image, ImageDraw, ImageFont

SIZE = 1024
SS = 4  # supersampling factor
C = SIZE / 2

RING_R = 428.75          # centre of the 3.5 px vanilla ring (427..430.5)
RING_W = 3.5
RING_RGB = (199, 173, 140)
WASH = (56, 56, 60, 10)  # faint tint over the whole display, as vanilla
GLOW_RGB = (221, 179, 129)
GLOW_FROM, GLOW_TO, GLOW_ALPHA = 384.0, 426.0, 30  # ends just inside the numerals

TICK_RGB = (214, 196, 160)
TICK_OUTER = 424.0
HALF = dict(length=20.0, width=1.8, alpha=175)      # half past each hour
FLANK = dict(length=9.0, width=1.3, alpha=125)      # either side of each numeral
FLANK_OFFSET = 7.5       # degrees: halfway between a numeral and the half-hour tick

FONT = os.path.join("Content", "Fonts", "Oswald-Bold.ttf")
NUM_RGB = (226, 210, 176)
NUM_ALPHA = 220
NUM_HEIGHT = 20.0        # digit height in final pixels
NUM_EDGE = 6.0           # clearance between a numeral's outer edge and TICK_OUTER


def radial_tick(draw, angle, r_out, length, width, fill):
    a = math.radians(angle)
    dx, dy = math.sin(a), -math.cos(a)  # 0 degrees = 12 o'clock, clockwise
    p0 = (C * SS + dx * (r_out - length) * SS, C * SS + dy * (r_out - length) * SS)
    p1 = (C * SS + dx * r_out * SS, C * SS + dy * r_out * SS)
    w = width * SS
    draw.line([p0, p1], fill=fill, width=max(1, round(w)))
    for x, y in (p0, p1):  # round caps
        draw.ellipse((x - w / 2, y - w / 2, x + w / 2, y + w / 2), fill=fill)


def background():
    """Wash plus warm edge glow, computed per pixel at final size."""
    img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    px = img.load()
    for y in range(SIZE):
        for x in range(SIZE):
            r = math.hypot(x + 0.5 - C, y + 0.5 - C)
            if r > RING_R:
                continue
            t = min(1.0, max(0.0, (r - GLOW_FROM) / (GLOW_TO - GLOW_FROM)))
            g = GLOW_ALPHA * t * t * (3 - 2 * t)
            a = WASH[3] + g * (1 - WASH[3] / 255)
            mix = g / a if a else 0
            rgb = tuple(round(WASH[i] * (1 - mix) + GLOW_RGB[i] * mix) for i in range(3))
            px[x, y] = rgb + (round(a),)
    return img


def digit_font(game_dir):
    path = os.path.join(game_dir, FONT)
    probe = ImageFont.truetype(path, 100)
    l, t, r, b = probe.getbbox("0123456789")
    return ImageFont.truetype(path, round(100 * NUM_HEIGHT * SS / (b - t)))


def overlay(game_dir):
    base = background()
    big = Image.new("RGBA", (SIZE * SS, SIZE * SS), (0, 0, 0, 0))
    draw = ImageDraw.Draw(big)

    r = RING_R * SS
    w = RING_W * SS
    draw.ellipse((C * SS - r - w / 2, C * SS - r - w / 2, C * SS + r + w / 2, C * SS + r + w / 2),
                 outline=RING_RGB + (255,), width=round(w))

    for hour in range(12):
        radial_tick(draw, hour * 30 + 15, TICK_OUTER, HALF["length"], HALF["width"], TICK_RGB + (HALF["alpha"],))
        for side in (-1, 1):
            radial_tick(draw, hour * 30 + side * FLANK_OFFSET, TICK_OUTER, FLANK["length"], FLANK["width"],
                        TICK_RGB + (FLANK["alpha"],))

    font = digit_font(game_dir)
    for hour in range(12):
        text = str(hour or 12)
        l, t, rgt, b = font.getbbox(text)
        tw, th = (rgt - l) / SS, (b - t) / SS
        a = math.radians(hour * 30)
        dx, dy = math.sin(a), -math.cos(a)
        # Same clearance from the rim for every numeral: how far its upright ink box reaches outward.
        reach = abs(tw / 2 * dx) + abs(th / 2 * dy)
        rr = TICK_OUTER - NUM_EDGE - reach
        cx, cy = (C + dx * rr) * SS, (C + dy * rr) * SS
        draw.text((cx - (l + rgt) / 2, cy - (t + b) / 2), text, font=font, fill=NUM_RGB + (NUM_ALPHA,))

    marks = big.resize((SIZE, SIZE), Image.LANCZOS)
    base.alpha_composite(marks)
    return base


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(here, "assets", "sonarOverlay.png")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    overlay(sys.argv[1]).save(out, optimize=True)
    print("Wrote", out)
