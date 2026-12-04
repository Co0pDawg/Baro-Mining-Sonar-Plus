"""Draw the Mining Sonar Plus o'clock sonar overlay (a 1024x1024 RGBA PNG).

The ring, wash and edge glow match the vanilla overlay's geometry and colours so the sonar frame
still lines up. Marks: the twelve hour numerals, a short tick either side of each, and a long tick
at each half hour. Numerals are set in Oswald Bold, read from the game's own Content/Fonts (SIL Open Font License; only the
rendered image ships, never the font file). Drawn at SS x scale and downsampled.

With --biomes it writes the LuaCs Extras border variants instead, one per biome ramp, to
extras/Assets/sonarOverlay_<biome>.png: each mark keeps its own colour, mixed 55% toward the ramp's
third colour (the wash stays as it is). The ramps must match DEFAULT_RAMPS in
extras/Lua/Autorun/init.lua (tests/verify.py checks).

Usage: python tools/overlay.py "<Barotrauma install dir>" [out.png, default assets/sonarOverlay.png]
       python tools/overlay.py "<Barotrauma install dir>" --biomes [out dir, default extras/Assets]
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

# The biome ramps of the LuaCs Extras, faint to strong echo (a copy of DEFAULT_RAMPS in
# extras/Lua/Autorun/init.lua; tests/verify.py fails if they differ).
RAMPS = {
    "coldcaverns": [(0, 60, 170), (0, 150, 205), (120, 220, 245), (235, 250, 255)],
    "europanridge": [(10, 70, 35), (30, 135, 60), (115, 205, 95), (228, 250, 215)],
    "theaphoticplateau": [(68, 48, 20), (118, 94, 42), (165, 148, 88), (226, 218, 182)],
    "thegreatsea": [(0, 70, 95), (0, 140, 135), (45, 195, 115), (230, 255, 240)],
    "hydrothermalwastes": [(105, 35, 8), (180, 88, 22), (238, 160, 60), (255, 238, 200)],
    "endzone": [(45, 20, 115), (100, 60, 185), (175, 135, 238), (242, 230, 255)],
}
TINT = 0.55              # share of the ramp's third colour in each tinted mark
PALETTE = dict(ring=RING_RGB, tick=TICK_RGB, num=NUM_RGB, glow=GLOW_RGB)


def biome_palette(biome):
    """Each mark's colour mixed toward the biome ramp's third colour: round(c * 0.45 + target * 0.55)."""
    target = RAMPS[biome][2]
    return {name: tuple(round(c * (1 - TINT) + t * TINT) for c, t in zip(rgb, target))
            for name, rgb in PALETTE.items()}


def radial_tick(draw, angle, r_out, length, width, fill):
    a = math.radians(angle)
    dx, dy = math.sin(a), -math.cos(a)  # 0 degrees = 12 o'clock, clockwise
    p0 = (C * SS + dx * (r_out - length) * SS, C * SS + dy * (r_out - length) * SS)
    p1 = (C * SS + dx * r_out * SS, C * SS + dy * r_out * SS)
    w = width * SS
    draw.line([p0, p1], fill=fill, width=max(1, round(w)))
    for x, y in (p0, p1):  # round caps
        draw.ellipse((x - w / 2, y - w / 2, x + w / 2, y + w / 2), fill=fill)


def background(glow_rgb=GLOW_RGB):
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
            rgb = tuple(round(WASH[i] * (1 - mix) + glow_rgb[i] * mix) for i in range(3))
            px[x, y] = rgb + (round(a),)
    return img


def digit_font(game_dir):
    path = os.path.join(game_dir, FONT)
    probe = ImageFont.truetype(path, 100)
    l, t, r, b = probe.getbbox("0123456789")
    return ImageFont.truetype(path, round(100 * NUM_HEIGHT * SS / (b - t)))


def overlay(game_dir, palette=PALETTE):
    base = background(palette["glow"])
    big = Image.new("RGBA", (SIZE * SS, SIZE * SS), (0, 0, 0, 0))
    draw = ImageDraw.Draw(big)

    r = RING_R * SS
    w = RING_W * SS
    draw.ellipse((C * SS - r - w / 2, C * SS - r - w / 2, C * SS + r + w / 2, C * SS + r + w / 2),
                 outline=palette["ring"] + (255,), width=round(w))

    for hour in range(12):
        radial_tick(draw, hour * 30 + 15, TICK_OUTER, HALF["length"], HALF["width"], palette["tick"] + (HALF["alpha"],))
        for side in (-1, 1):
            radial_tick(draw, hour * 30 + side * FLANK_OFFSET, TICK_OUTER, FLANK["length"], FLANK["width"],
                        palette["tick"] + (FLANK["alpha"],))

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
        draw.text((cx - (l + rgt) / 2, cy - (t + b) / 2), text, font=font, fill=palette["num"] + (NUM_ALPHA,))

    marks = big.resize((SIZE, SIZE), Image.LANCZOS)
    base.alpha_composite(marks)
    return base


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if len(sys.argv) > 2 and sys.argv[2] == "--biomes":
        out_dir = sys.argv[3] if len(sys.argv) > 3 else os.path.join(here, "extras", "Assets")
        os.makedirs(out_dir, exist_ok=True)
        for biome in RAMPS:
            out = os.path.join(out_dir, f"sonarOverlay_{biome}.png")
            overlay(sys.argv[1], biome_palette(biome)).save(out, optimize=True)
            print("Wrote", out)
        raise SystemExit(0)
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(here, "assets", "sonarOverlay.png")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    overlay(sys.argv[1]).save(out, optimize=True)
    print("Wrote", out)
