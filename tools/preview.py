"""Draw the three Steam Workshop preview images (512x512 PNG, under 1 MB each).

Every picture is built from sprites that ship: the game's own sonar art and item sprites for the
base mod, this repo's assets/ for the O'Clock Look, and extras/Assets/ for the LuaCs Extras. Text
is set in Oswald Bold read from the game's Content/Fonts (SIL Open Font License; only the rendered
image is written). The blip colours are illustrative, except the Extras' biome blips, which use
RAMPS from tools/overlay.py (a copy of DEFAULT_RAMPS in extras/Lua/Autorun/init.lua).

Usage: python tools/preview.py "<Barotrauma install dir>" [out dir, default docs/workshop/previews]
(needs Pillow)
"""
import math
import os
import sys

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from overlay import RAMPS  # noqa: E402

SIZE = 512
REPO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BG_TOP, BG_BOTTOM = (8, 22, 30), (16, 44, 52)
TEXT = (236, 228, 208)
SUBTEXT = (150, 205, 200)

# Blips on a disc: (angle in degrees clockwise from 12 o'clock, distance as a share of the radius,
# size as a share of the radius, strength 0..1).
BLIPS = [(35, 0.62, 0.10, 0.9), (48, 0.55, 0.07, 0.6), (122, 0.40, 0.08, 0.8), (205, 0.70, 0.09, 1.0),
         (214, 0.64, 0.06, 0.5), (290, 0.30, 0.07, 0.7), (318, 0.78, 0.08, 0.6)]
# Illustrative blue-to-green echo colours for the base mod and the Look (faint to strong).
SEA_RAMP = [(0, 60, 150), (0, 130, 160), (20, 170, 90), (230, 255, 240)]


def game_path(game_dir, *parts):
    path = os.path.join(game_dir, *parts)
    if not os.path.isfile(path):
        raise SystemExit(f"Missing {path}")
    return path


def font(game_dir, px):
    return ImageFont.truetype(game_path(game_dir, "Content", "Fonts", "Oswald-Bold.ttf"), px)


def background():
    img = Image.new("RGB", (SIZE, SIZE))
    draw = ImageDraw.Draw(img)
    for y in range(SIZE):
        t = y / (SIZE - 1)
        draw.line([(0, y), (SIZE, y)], fill=tuple(round(a + (b - a) * t) for a, b in zip(BG_TOP, BG_BOTTOM)))
    return img


def crop(path, rect):
    x, y, w, h = rect
    return Image.open(path).convert("RGBA").crop((x, y, x + w, y + h))


def fit(sprite, box):
    """Scale a sprite to fit a box x box square, keeping its aspect ratio."""
    scale = box / max(sprite.size)
    return sprite.resize((max(1, round(sprite.width * scale)), max(1, round(sprite.height * scale))), Image.LANCZOS)


def paste_centered(img, sprite, cx, cy):
    img.paste(sprite, (round(cx - sprite.width / 2), round(cy - sprite.height / 2)), sprite)


def ramp_colour(ramp, t):
    """Linear interpolation along a ramp (a list of RGB triples), t from 0 to 1."""
    pos = t * (len(ramp) - 1)
    i = min(int(pos), len(ramp) - 2)
    f = pos - i
    return tuple(round(a + (b - a) * f) for a, b in zip(ramp[i], ramp[i + 1]))


def tinted(blip, rgb, alpha=1.0):
    """The blip sprite multiplied by a colour (as the game tints it), its alpha scaled."""
    r, g, b, a = blip.split()
    lum = Image.merge("RGB", (r, g, b)).convert("L")
    out = Image.new("RGBA", blip.size, rgb + (0,))
    out.putalpha(Image.eval(Image.composite(a, Image.new("L", blip.size, 0), lum), lambda v: round(v * alpha)))
    return out


def sonar_disc(diameter, overlay_path, blip_path, ramp, background_path=None, blips=BLIPS, big=None):
    """A sonar display: dark disc, the overlay sprite on top, blips tinted along the ramp. big is an
    optional (angle, distance, size) blip drawn larger, white-hot, like an artifact echo."""
    ss = 2
    d = diameter * ss
    disc = Image.new("RGBA", (d, d), (0, 0, 0, 0))
    mask = Image.new("L", (d, d), 0)
    ImageDraw.Draw(mask).ellipse((d * 0.08, d * 0.08, d * 0.92, d * 0.92), fill=235)
    disc.paste(Image.new("RGBA", (d, d), (4, 16, 18, 255)), (0, 0), mask)
    if background_path:
        bg = Image.open(background_path).convert("RGBA").resize((d, d), Image.LANCZOS)
        disc.alpha_composite(bg)
    blip = Image.open(blip_path).convert("RGBA")
    radius = d * 0.42
    for angle, dist, size, strength in blips + ([big + (1.0,)] if big else []):
        px = max(4, round(radius * size * 2))
        sprite = tinted(blip.resize((px, px), Image.LANCZOS), ramp_colour(ramp, strength))
        a = math.radians(angle)
        cx, cy = d / 2 + math.sin(a) * radius * dist, d / 2 - math.cos(a) * radius * dist
        for _ in range(2):  # twice for a brighter echo
            disc.alpha_composite(sprite, (round(cx - px / 2), round(cy - px / 2)))
    disc.alpha_composite(Image.open(overlay_path).convert("RGBA").resize((d, d), Image.LANCZOS))
    return disc.resize((diameter, diameter), Image.LANCZOS)


def text_centered(draw, cx, y, text, fnt, fill):
    w = draw.textlength(text, font=fnt)
    draw.text((cx - w / 2, y), text, font=fnt, fill=fill)


def base_preview(game_dir):
    img = background()
    draw = ImageDraw.Draw(img)
    text_centered(draw, SIZE / 2, 10, "MINING SONAR PLUS", font(game_dir, 52), TEXT)
    command = ("Content", "Items", "Command")
    disc = sonar_disc(300, game_path(game_dir, *command, "sonarOverlay.png"),
                      game_path(game_dir, *command, "sonarBlip.png"), SEA_RAMP,
                      game_path(game_dir, *command, "sonarBackground.png"), big=(150, 0.58, 0.22))
    paste_centered(img, disc, 160, 250)
    terminal = fit(crop(game_path(game_dir, *command, "CommandDevices.png"), (0, 0, 384, 304)), 96)
    handheld = fit(crop(game_path(game_dir, "Content", "Items", "InventoryIconAtlas.png"), (64, 0, 64, 64)), 64)
    artifact = fit(crop(game_path(game_dir, "Content", "Items", "Alien", "AlienRuins_Items.png"),
                        (645, 108, 93, 103)), 72)
    scanner = fit(crop(game_path(game_dir, "Content", "UI", "CampaignUIAtlas2.png"), (896, 896, 128, 128)), 72)
    label = font(game_dir, 21)
    paste_centered(img, terminal, 362, 128)
    paste_centered(img, handheld, 462, 128)
    text_centered(draw, 410, 178, "1.5x SONAR RANGE", label, SUBTEXT)
    paste_centered(img, artifact, 410, 246)
    text_centered(draw, 410, 288, "BIGGER", label, SUBTEXT)
    text_centered(draw, 410, 312, "ARTIFACT BLIPS", label, SUBTEXT)
    paste_centered(img, scanner, 410, 366)
    text_centered(draw, 410, 404, "MINERAL SCANNER", label, SUBTEXT)
    text_centered(draw, 410, 428, "ON EVERY SUB", label, SUBTEXT)
    text_centered(draw, SIZE / 2, 462, "Rebuilt from the current game's own items", font(game_dir, 24), TEXT)
    return img


def look_preview(game_dir):
    img = background()
    draw = ImageDraw.Draw(img)
    text_centered(draw, SIZE / 2, 6, "MINING SONAR PLUS", font(game_dir, 34), SUBTEXT)
    text_centered(draw, SIZE / 2, 40, "O'CLOCK LOOK", font(game_dir, 58), TEXT)
    command = ("Content", "Items", "Command")
    disc = sonar_disc(390, os.path.join(REPO_DIR, "assets", "sonarOverlay.png"),
                      os.path.join(REPO_DIR, "assets", "sonarBlip.png"), SEA_RAMP,
                      game_path(game_dir, *command, "sonarBackground.png"))
    paste_centered(img, disc, SIZE / 2, 304)
    return img


def extras_preview(game_dir):
    img = background()
    draw = ImageDraw.Draw(img)
    text_centered(draw, SIZE / 2, 6, "MINING SONAR PLUS", font(game_dir, 34), SUBTEXT)
    text_centered(draw, SIZE / 2, 40, "LUACS EXTRAS", font(game_dir, 52), TEXT)
    blip = os.path.join(REPO_DIR, "assets", "sonarBlip.png")
    background_path = game_path(game_dir, "Content", "Items", "Command", "sonarBackground.png")
    biomes = ["coldcaverns", "europanridge", "theaphoticplateau", "thegreatsea", "hydrothermalwastes", "endzone"]
    for i, biome in enumerate(biomes):
        overlay = os.path.join(REPO_DIR, "extras", "Assets", f"sonarOverlay_{biome}.png")
        if not os.path.isfile(overlay):
            raise SystemExit(f"Missing {overlay}")
        disc = sonar_disc(158, overlay, blip, [tuple(c) for c in RAMPS[biome]], background_path)
        paste_centered(img, disc, 90 + (i % 3) * 166, 190 + (i // 3) * 158)
    scanner = fit(crop(game_path(game_dir, "Content", "UI", "CampaignUIAtlas2.png"), (896, 896, 128, 128)), 52)
    paste_centered(img, scanner, 40, 476)
    draw.text((72, 448), "PLANT SCANNER  ·  ORE ECHOES", font=font(game_dir, 24), fill=TEXT)
    draw.text((72, 476), "BIOME COLOURS  ·  BIOME BORDER", font=font(game_dir, 24), fill=TEXT)
    return img


def main():
    if len(sys.argv) not in (2, 3):
        raise SystemExit(__doc__)
    game_dir = sys.argv[1]
    out_dir = sys.argv[2] if len(sys.argv) == 3 else os.path.join(REPO_DIR, "docs", "workshop", "previews")
    os.makedirs(out_dir, exist_ok=True)
    for name, draw in (("mining-sonar-plus.png", base_preview), ("oclock-look.png", look_preview),
                       ("luacs-extras.png", extras_preview)):
        path = os.path.join(out_dir, name)
        draw(game_dir).save(path, optimize=True)
        print(f"Wrote {path} ({os.path.getsize(path)} bytes)")


if __name__ == "__main__":
    main()
