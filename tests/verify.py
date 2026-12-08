"""Check the built package against the installed game: every overridden item must equal its
vanilla definition except for the planned changes in tools/build.py.

The LuaCs Extras package is checked against extras/ and the vanilla mineral scanner upgrade.

Usage: python -I tests/verify.py "<Barotrauma install dir>" [built dir, default ./MiningSonarPlus]
"""
import ast
import copy
import filecmp
import math
import os
import re
import sys
import xml.etree.ElementTree as ET
import zlib

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import build  # noqa: E402

# The planned package, written out here rather than read from build.py, so a wrong value or a lost
# item in build.py cannot also become the expectation.
ARTIFACTS = {"skyholderartifact", "thermalartifact", "faradayartifact", "nasonovartifact", "psychosisartifact"}
TERMINALS = {"navterminal", "shuttlenavterminal", "sonarmonitor"}
BASE_ITEMS = ARTIFACTS | TERMINALS | {"sonartransducer", "handheldsonar"}
LOOK_ITEMS = TERMINALS | {"handheldsonar"}
TERMINAL_RANGE = "15000.0"
HANDHELD_RANGE = "9000.0"
PING_SOUNDRANGE = "12000"  # terminals' and the sonar transducer's <AITarget soundrange>
ARTIFACT_SONARSIZE = "50"
LOOK_OVERLAY = "%ModDir%/Assets/sonarOverlay.png"
LOOK_BLIP = "%ModDir%/Assets/sonarBlip.png"
LOOK_NAV_PING = "%ModDir%/Assets/navping.ogg"
LOOK_HANDHELD_PING = "%ModDir%/Assets/handheldping.ogg"
LOOK_NEAR_VOLUME = "0.3"  # terminals' near ping only


def attr(el, name):
    """An attribute by case-insensitive name, or None."""
    return next((v for k, v in el.attrib.items() if k.lower() == name), None)


def overridden(path, failures):
    """(identifier, element) for each definition in a generated file. Each must sit directly under an
    <override> child of the root: anywhere else it would add a duplicate instead of replacing vanilla."""
    found = []
    for child in ET.parse(path).getroot():
        if child.tag.lower() != "override":
            failures.append(f"{path}: <{child.tag} identifier={attr(child, 'identifier')}> is not inside an <override>")
            continue
        for el in child:
            ident = attr(el, "identifier")
            if ident:
                found.append((ident.lower(), el))
            else:
                failures.append(f"{path}: <{el.tag}> in <override> has no identifier")
    return found


def check_values(ident, el):
    """The planned values, as literals."""
    failures = []
    sonars = [c for c in el.iter() if c.tag.lower() == "sonar"]
    targets = [c for c in el if c.tag.lower() == "aitarget"]
    wanted = []
    if ident in ARTIFACTS:
        wanted.append(("sonarsize", attr(el, "sonarsize"), ARTIFACT_SONARSIZE))
    if ident in TERMINALS or ident == "handheldsonar":
        got = attr(sonars[0], "range") if len(sonars) == 1 else f"{len(sonars)} <Sonar> components"
        wanted.append(("Sonar range", got, TERMINAL_RANGE if ident in TERMINALS else HANDHELD_RANGE))
    if ident in TERMINALS or ident == "sonartransducer":
        got = attr(targets[0], "soundrange") if len(targets) == 1 else f"{len(targets)} <AITarget>s"
        wanted.append(("AITarget soundrange", got, PING_SOUNDRANGE))
    for what, got, want in wanted:
        if got != want:
            failures.append(f"{ident}: {what} is {got}, planned {want}")
    return failures


def sonar_roles(el):
    """The look-relevant children of an item's <Sonar>, by role."""
    sonar = next((c for c in el.iter() if c.tag.lower() == "sonar"), ET.Element("Sonar"))
    children = list(sonar)
    return {
        "ScreenOverlay": [c for c in children if c.tag.lower() == "screenoverlay"],
        "Blip": [c for c in children if c.tag.lower() == "blip"],
        "near ping": [c for c in children if c.tag.lower() == "sound"],
        "far ping": [s for c in children
                     if c.tag.lower() == "statuseffect" and (attr(c, "type") or "").lower() == "onuse"
                     for s in c if s.tag.lower() == "sound"],
    }


def check_look(ident, built_el, vanilla_el):
    """The look's files on every role, and pings that other crews hear exactly as far as in vanilla."""
    failures = []
    handheld = ident == "handheldsonar"
    ping = LOOK_HANDHELD_PING if handheld else LOOK_NAV_PING
    built, vanilla = sonar_roles(built_el), sonar_roles(vanilla_el)
    wanted = {"ScreenOverlay": ("texture", LOOK_OVERLAY), "Blip": ("texture", LOOK_BLIP),
              "near ping": ("file", ping), "far ping": ("file", ping)}
    for role, (name, value) in wanted.items():
        if not built[role] and not (handheld and role == "far ping"):
            failures.append(f"{ident}: no {role} in the built <Sonar>")
        bad = [attr(e, name) for e in built[role] if attr(e, name) != value]
        if bad:
            failures.append(f"{ident}: {role} {name} {bad}, expected {value}")
    for role in ("near ping", "far ping"):
        ranges = [attr(e, "range") for e in built[role]]
        vanilla_ranges = [attr(e, "range") for e in vanilla[role]]
        if ranges != vanilla_ranges:
            failures.append(f"{ident}: {role} ranges {ranges} differ from vanilla {vanilla_ranges}")
    near_volumes = [attr(e, "volume") for e in built["near ping"]]
    if near_volumes != ([attr(e, "volume") for e in vanilla["near ping"]] if handheld
                        else [LOOK_NEAR_VOLUME] * len(near_volumes)):
        failures.append(f"{ident}: near ping volumes {near_volumes}")
    far_volumes = [attr(e, "volume") for e in built["far ping"]]
    vanilla_far = [attr(e, "volume") for e in vanilla["far ping"]]
    if far_volumes != vanilla_far:
        failures.append(f"{ident}: far ping volumes {far_volumes} differ from vanilla {vanilla_far}")
    refs = [v for e in built_el.iter() for v in e.attrib.values() if "%ModDir%" in v]
    if any(r.replace("%ModDir%/", "") not in build.OWN_ASSETS for r in refs):
        failures.append(f"{ident}: %ModDir% refs outside the packaged assets: {refs}")
    planned = {id(e) for role in built.values() for e in role}
    stray = [e.tag for e in built_el.iter() if id(e) not in planned and any("%ModDir%" in v for v in e.attrib.values())]
    if stray:
        failures.append(f"{ident}: look files swapped in outside the planned roles: {stray}")
    return failures


def canon(el):
    attrs = sorted((k.lower(), v) for k, v in el.attrib.items())
    return (el.tag.lower(), attrs, [canon(c) for c in el])


def expected_plant_scanner(game_dir):
    """The Plant Scanner as planned: vanilla's mineral scanner with its own identifier, open to every
    class, price 1500 with the same increases, the same sprite, and no component (a flag)."""
    el = copy.deepcopy(build.find_upgrade(game_dir)[1])
    build.set_attr(el, "identifier", "enableplantscanner")
    build.open_upgrade_to_all_classes(el)
    for child in list(el):
        if child.tag.lower() not in ("price", "sprite"):
            el.remove(child)
    for price in (c for c in el if c.tag.lower() == "price"):
        build.set_attr(price, "baseprice", "1500")
    return el


def overlay_constant(name):
    """A literal constant from tools/overlay.py, read without importing it (it needs Pillow). It may be
    one name of a tuple assignment such as `GLOW_FROM, GLOW_TO, GLOW_ALPHA = 384.0, 426.0, 30`."""
    with open(os.path.join(build.REPO_DIR, "tools", "overlay.py"), encoding="utf-8") as f:
        tree = ast.parse(f.read())
    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        for target in node.targets:
            if getattr(target, "id", None) == name:
                return ast.literal_eval(node.value)
            if isinstance(target, ast.Tuple) and isinstance(node.value, ast.Tuple):
                for t, value in zip(target.elts, node.value.elts):
                    if getattr(t, "id", None) == name:
                        return ast.literal_eval(value)
    return None


def python_ramps():
    ramps = overlay_constant("RAMPS") or {}
    return {biome: [tuple(c) for c in ramp] for biome, ramp in ramps.items()}


def lua_ramps(path):
    """DEFAULT_RAMPS from the extras init.lua: one `biome = { { r, g, b }, ... },` line per biome."""
    with open(path, encoding="utf-8") as f:
        text = f.read()
    block = re.search(r"^local DEFAULT_RAMPS = \{\n(.*?)^\}", text, re.M | re.S)
    ramps = {}
    for biome, body in re.findall(r"^\s*(\w+) = \{(.*)\},\s*$", block.group(1) if block else "", re.M):
        ramps[biome] = [tuple(int(n) for n in c.split(",")) for c in re.findall(r"\{([^{}]*)\}", body)]
    return ramps


def png_size(path):
    with open(path, "rb") as f:
        head = f.read(24)
    return int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")


def png_top_rows(path, count):
    """The first `count` rows of an 8-bit RGBA, non-interlaced PNG, each a bytearray of r, g, b, a.

    The whole file is checked first, so a damaged file the game could not load fails here: IHDR
    first, every chunk's CRC, IEND last with nothing after it, and one complete zlib stream holding
    every row with a valid filter byte. Raises ValueError naming the problem."""
    name = os.path.basename(path)
    with open(path, "rb") as f:
        data = f.read()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"{name} is not a PNG")
    pos, idat, header, ended = 8, [], None, False
    while pos < len(data):
        length = int.from_bytes(data[pos:pos + 4], "big")
        end = pos + 12 + length
        if end > len(data):
            raise ValueError(f"{name}: chunk at byte {pos} runs past the end of the file")
        kind, body = data[pos + 4:pos + 8], data[pos + 8:pos + 8 + length]
        if zlib.crc32(kind + body) != int.from_bytes(data[end - 4:end], "big"):
            raise ValueError(f"{name}: {kind.decode('latin-1')} chunk at byte {pos} has a bad CRC")
        if header is None and kind != b"IHDR":
            raise ValueError(f"{name}: the first chunk is {kind.decode('latin-1')}, not IHDR")
        if kind == b"IHDR":
            header = body
        elif kind == b"IDAT":
            idat.append(body)
        pos = end
        if kind == b"IEND":
            ended = True
            break
    if not ended:
        raise ValueError(f"{name}: no IEND chunk")
    if pos != len(data):
        raise ValueError(f"{name}: {len(data) - pos} bytes after IEND")
    if header[8:13] != bytes([8, 6, 0, 0, 0]):
        raise ValueError(f"{name} is not 8-bit RGBA, non-interlaced")
    width, height = int.from_bytes(header[0:4], "big"), int.from_bytes(header[4:8], "big")
    stride = width * 4
    stream = zlib.decompressobj()
    try:
        raw = stream.decompress(b"".join(idat))
    except zlib.error as e:
        raise ValueError(f"{name}: the image data does not decompress: {e}")
    if not stream.eof:
        raise ValueError(f"{name}: the image data stream is incomplete")
    if stream.unused_data:
        raise ValueError(f"{name}: {len(stream.unused_data)} bytes after the end of the image data stream")
    if len(raw) != (stride + 1) * height:
        raise ValueError(f"{name}: the image data holds {len(raw)} bytes, {height} rows need {(stride + 1) * height}")
    bad = [y for y in range(height) if raw[y * (stride + 1)] > 4]
    if bad:
        raise ValueError(f"{name}: row {bad[0]} has an unknown filter type {raw[bad[0] * (stride + 1)]}")
    rows, prev = [], bytearray(stride)
    for y in range(count):
        start = y * (stride + 1)
        kind, line = raw[start], bytearray(raw[start + 1:start + 1 + stride])
        for i in range(stride):  # undo the PNG row filter (bytes per pixel 4)
            left = line[i - 4] if i >= 4 else 0
            if kind == 1:
                line[i] = (line[i] + left) & 255
            elif kind == 2:
                line[i] = (line[i] + prev[i]) & 255
            elif kind == 3:
                line[i] = (line[i] + (left + prev[i]) // 2) & 255
            elif kind == 4:
                up_left = prev[i - 4] if i >= 4 else 0
                p = left + prev[i] - up_left
                pa, pb, pc = abs(p - left), abs(p - prev[i]), abs(p - up_left)
                pred = left if pa <= pb and pa <= pc else prev[i] if pb <= pc else up_left
                line[i] = (line[i] + pred) & 255
        rows.append(line)
        prev = line
    return rows


# The top of the ring (rows above the numerals and ticks), where the overlay's ring is opaque.
RING_ROWS = 89
# Rows decoded for the samples: the ring, and the ticks and edge glow next to 12 o'clock.
SAMPLE_ROWS = 130


def tinted(rgb, biome, ramps):
    """A colour mixed toward the biome ramp's third colour, as tools/overlay.py biome_palette()."""
    tint = overlay_constant("TINT")
    return tuple(round(c * (1 - tint) + t * tint) for c, t in zip(rgb, ramps[biome][2]))


def check_ring_tint(path, biome, ramps, base_rows, rows):
    """Each opaque ring pixel at the top of the variant must be the untinted overlay's pixel with the
    ring colour mixed toward the ramp's third colour, so the PNG was rendered from the current ramps."""
    ring, tint = overlay_constant("RING_RGB"), overlay_constant("TINT")
    target = ramps[biome][2]
    tinted_ring = [round(c * (1 - tint) + t * tint) for c, t in zip(ring, target)]
    samples = 0
    for y in range(RING_ROWS):
        for x in range(0, len(base_rows[y]), 4):
            if base_rows[y][x + 3] != 255:
                continue
            samples += 1
            want = [base_rows[y][x + k] * tinted_ring[k] / ring[k] for k in range(3)]
            got = rows[y][x:x + 4]
            if got[3] != 255 or any(abs(got[k] - want[k]) > 2 for k in range(3)):
                expected = tuple(round(w) for w in want)
                return (f"{os.path.basename(path)}: ring pixel ({x // 4}, {y}) is {tuple(got)}, expected about "
                        f"{expected} from the {biome} ramp (re-render with --biomes)")
    return None if samples else "no opaque ring pixels found at the top of assets/sonarOverlay.png"


def background_pixel(x, y, glow_rgb):
    """The wash plus edge glow of tools/overlay.py background() at one pixel: (r, g, b, a)."""
    size = overlay_constant("SIZE")
    wash = overlay_constant("WASH")
    glow_from, glow_to, glow_alpha = (overlay_constant(n) for n in ("GLOW_FROM", "GLOW_TO", "GLOW_ALPHA"))
    r = math.hypot(x + 0.5 - size / 2, y + 0.5 - size / 2)
    if r > overlay_constant("RING_R"):
        return (0, 0, 0, 0)
    t = min(1.0, max(0.0, (r - glow_from) / (glow_to - glow_from)))
    g = glow_alpha * t * t * (3 - 2 * t)
    a = wash[3] + g * (1 - wash[3] / 255)
    mix = g / a if a else 0
    return tuple(round(wash[i] * (1 - mix) + glow_rgb[i] * mix) for i in range(3)) + (round(a),)


def arc_pixel(angle, radius):
    """(x, y) of the pixel at a clock angle (degrees clockwise from 12 o'clock) and a radius."""
    centre = overlay_constant("SIZE") / 2
    a = math.radians(angle)
    return int(centre + math.sin(a) * radius), int(centre - math.cos(a) * radius)


def pixel(rows, x, y):
    return tuple(rows[y][4 * x:4 * x + 4])


def check_mark_samples(path, biome, ramps, base_rows, rows):
    """One edge-glow pixel and one tick pixel of the variant against the tint, worked out from the
    untinted overlay's same pixel: the glow from background()'s formula with the tinted glow colour,
    the tick as the base pixel's tick coverage over that background, in the tinted tick colour."""
    name = os.path.basename(path)
    glow_rgb, tick_rgb = overlay_constant("GLOW_RGB"), overlay_constant("TICK_RGB")
    glow_t, tick_t = tinted(glow_rgb, biome, ramps), tinted(tick_rgb, biome, ramps)
    failures = []

    # Edge glow between the 12 o'clock flank tick (7.5 deg) and the 12:30 tick (15 deg): the first
    # pixel along r=420 from 9 to 13.5 deg that is pure background.
    glow_at = None
    for step in range(10):
        x, y = arc_pixel(9 + step * 0.5, 420)
        if pixel(base_rows, x, y) == background_pixel(x, y, glow_rgb) and background_pixel(x, y, glow_rgb)[3] > 30:
            glow_at = (x, y)
            break
    if glow_at is None:
        failures.append(f"{name}: no edge-glow pixel to sample in assets/sonarOverlay.png")
    else:
        want, got = background_pixel(*glow_at, glow_t), pixel(rows, *glow_at)
        if any(abs(g - w) > 1 for g, w in zip(got, want)):
            failures.append(f"{name}: edge-glow pixel {glow_at} is {got}, expected {want} from the {biome} ramp "
                            f"(re-render with --biomes)")

    # The 12:30 half-hour tick: its most opaque pixel along the centre line.
    tick_at = max((arc_pixel(15, r) for r in range(406, 423)), key=lambda p: pixel(base_rows, *p)[3])
    base, got = pixel(base_rows, *tick_at), pixel(rows, *tick_at)
    bg_base, bg_tint = background_pixel(*tick_at, glow_rgb), background_pixel(*tick_at, glow_t)
    a_out, a_bg = base[3] / 255, bg_base[3] / 255
    a_mark = (a_out - a_bg) / (1 - a_bg) if a_out else 0

    def composite(mark, bg):
        return tuple(round((mark[k] * a_mark + bg[k] * a_bg * (1 - a_mark)) / a_out) for k in range(3))

    if a_mark < 0.5 or any(abs(b - w) > 3 for b, w in zip(base[:3], composite(tick_rgb, bg_base))):
        failures.append(f"{name}: no tick pixel to sample in assets/sonarOverlay.png at {tick_at} ({base})")
    else:
        want = composite(tick_t, bg_tint)
        if got[3] != base[3] or any(abs(g - w) > 3 for g, w in zip(got[:3], want)):
            failures.append(f"{name}: tick pixel {tick_at} is {got}, expected about {want + (base[3],)} from the "
                            f"{biome} ramp (re-render with --biomes)")
    return failures


def check_border(built_dir, built_files):
    """The tinted overlays: rendered from the same ramps as the Lua, one per biome, the Look overlay's size."""
    failures = []
    ramps = python_ramps()
    if not ramps or ramps != lua_ramps(os.path.join(built_dir, "Lua", "Autorun", "init.lua")):
        failures.append("tools/overlay.py RAMPS differ from DEFAULT_RAMPS in the extras init.lua")
    expected = sorted(f"Assets/sonarOverlay_{biome}.png" for biome in ramps)
    for source, files in (("extras/", build.extras_files()), ("the build", built_files)):
        found = sorted(f for f in files if f.startswith("Assets/"))
        if found != expected:
            failures.append(f"border variants in {source}: {found}, expected {expected}")
    base_path = os.path.join(build.REPO_DIR, "assets", "sonarOverlay.png")
    look_size = png_size(base_path)
    try:
        base_rows = png_top_rows(base_path, SAMPLE_ROWS)
    except ValueError as e:
        return failures + [str(e)]
    for biome in ramps:
        rel = f"Assets/sonarOverlay_{biome}.png"
        path = os.path.join(built_dir, rel)
        if not os.path.isfile(path):
            continue
        if png_size(path) != look_size:
            failures.append(f"{rel} is {png_size(path)}, not the Look overlay's {look_size}")
            continue
        try:
            rows = png_top_rows(path, SAMPLE_ROWS)
        except ValueError as e:
            failures.append(str(e))
            continue
        problem = check_ring_tint(path, biome, ramps, base_rows, rows)
        if problem:
            failures.append(problem)
        failures += check_mark_samples(path, biome, ramps, base_rows, rows)
    return failures


def check_lua_constants(init_lua):
    """Values init.lua repeats from tools/build.py: the Look's package name and its name before
    publishing, the Look overlay's path in that package, and the version."""
    with open(init_lua, encoding="utf-8") as f:
        text = f.read()
    failures = []
    found = {
        "LOOK_PACKAGE": (re.findall(r'^local LOOK_PACKAGE = "([^"]*)"', text, re.M), build.VISUALS_NAME),
        "LOOK_PACKAGE_LEGACY": (re.findall(r'^local LOOK_PACKAGE_LEGACY = "([^"]*)"', text, re.M),
                                build.VISUALS_LEGACY_NAME),
        "M.version": (re.findall(r'^M\.version = "([^"]*)"', text, re.M), build.MOD_VERSION),
        "the Look overlay path": (re.findall(r'package\.Dir \.\. "/([^"]*)"', text),
                                  next(k for k in build.OWN_ASSETS if k.endswith("/sonarOverlay.png"))),
    }
    for what, (values, want) in found.items():
        if values != [want]:
            failures.append(f"init.lua {what} is {values}, tools/build.py has {want!r}")
    if LOOK_OVERLAY != "%ModDir%/" + found["the Look overlay path"][1]:
        failures.append(f"the Look's ScreenOverlay {LOOK_OVERLAY} is not its packaged overlay")
    return failures


def check_extras(game_dir, built_dir, filelist):
    failures = []
    if filelist.get("modversion") != build.MOD_VERSION or filelist.get("corepackage") != "false":
        failures.append(f"extras filelist: modversion {filelist.get('modversion')}, corepackage {filelist.get('corepackage')}")
    entries = sorted((e.tag.lower(), e.get("file")) for e in filelist)
    if entries != [("text", "%ModDir%/Texts/English.xml"), ("upgrademodules", "%ModDir%/Upgrades/PlantScanner.xml")]:
        failures.append(f"extras filelist entries: {entries}")

    built_files = build.extras_files(built_dir)
    if built_files != build.extras_files():
        failures.append(f"extras files differ from extras/: {built_files}")
    for rel in build.extras_files():
        path = os.path.join(built_dir, rel)
        if rel == "filelist.xml" or not os.path.isfile(path):
            continue
        if not filecmp.cmp(path, os.path.join(build.EXTRAS_DIR, rel), shallow=False):
            failures.append(f"{rel} is not a copy of extras/{rel}")
    if "Lua/Autorun/init.lua" not in built_files or any(f.startswith("Lua/ForcedAutorun/") for f in built_files):
        failures.append("the extras Lua must be in Lua/Autorun (runs only while enabled), not ForcedAutorun")
    else:
        failures += check_lua_constants(os.path.join(built_dir, "Lua", "Autorun", "init.lua"))
        failures += check_border(built_dir, built_files)

    upgrade_root = ET.parse(os.path.join(built_dir, "Upgrades", "PlantScanner.xml")).getroot()
    if any(el.tag.lower() == "override" for el in upgrade_root.iter()):
        failures.append("the extras package must not override anything")
    modules = list(build.top_level_items(upgrade_root))
    if [i for i, _ in modules] != ["enableplantscanner"]:
        failures.append(f"upgrade file should add only enableplantscanner: {[i for i, _ in modules]}")
    elif canon(modules[0][1]) != canon(expected_plant_scanner(game_dir)):
        failures.append("enableplantscanner differs from the planned flag upgrade (vanilla mineral scanner pattern)")
    elif modules[0][1].get("categories") != "monitors":
        failures.append("enableplantscanner is not in the monitors category")

    texts = ET.parse(os.path.join(built_dir, "Texts", "English.xml")).getroot()
    if texts.get("language") != "English":
        failures.append("Texts/English.xml is not an English infotexts file")
    for key in ("upgradename.enableplantscanner", "upgradedescription.enableplantscanner"):
        if not any(el.tag.lower() == key and (el.text or "").strip() for el in texts):
            failures.append(f"missing text {key}")
    return failures


def main(game_dir, built_dir):
    failures = []
    vanilla = build.find_vanilla(game_dir)
    built = {}
    filelist = ET.parse(os.path.join(built_dir, "filelist.xml")).getroot()
    if filelist.get("gameversion") != build.game_version(game_dir):
        failures.append(f"filelist gameversion {filelist.get('gameversion')} != game {build.game_version(game_dir)}")
    if filelist.get("name") == build.EXTRAS_NAME:
        failures += check_extras(game_dir, built_dir, filelist)
        for f in failures:
            print("FAIL", f)
        print(f"extras package checked, {len(failures)} failures")
        return 1 if failures else 0
    visuals = filelist.get("name") == build.VISUALS_NAME
    expected_items = LOOK_ITEMS if visuals else BASE_ITEMS
    if set(build.CHANGES) != BASE_ITEMS:
        failures.append(f"build.CHANGES covers {sorted(build.CHANGES)}, planned {sorted(BASE_ITEMS)}")
    missing_vanilla = sorted(expected_items - set(vanilla))
    if missing_vanilla:
        failures.append(f"not found in vanilla, so not compared: {missing_vanilla}")
    upgrades = [e for e in filelist if e.tag.lower() == "upgrademodules"]
    if visuals:
        if upgrades:
            failures.append("the look add-on must not override upgrades (the base package does)")
    elif len(upgrades) != 1:
        failures.append(f"expected one UpgradeModules file, found {len(upgrades)}")
    else:
        path = os.path.join(built_dir, upgrades[0].get("file").replace("%ModDir%/", ""))
        modules = overridden(path, failures)
        expected = copy.deepcopy(build.find_upgrade(game_dir)[1])
        build.open_upgrade_to_all_classes(expected)
        if [i for i, _ in modules] != [build.MINERAL_SCANNER_UPGRADE]:
            failures.append(f"upgrade file should override only {build.MINERAL_SCANNER_UPGRADE}: {[i for i, _ in modules]}")
        elif canon(modules[0][1]) != canon(expected):
            failures.append("mineral scanner upgrade differs from vanilla plus planned changes")
        elif modules[0][1].get("maxlevel") != "1" or any(
                c.tag.lower() == "maxlevel" and "class" in build.lower_attrs(c) for c in modules[0][1]):
            failures.append("mineral scanner upgrade is not open to every class")

    ore_like = {"ironore", "titanite", "fiberplant", "aquaticpoppy"}
    if ore_like & set(build.CHANGES):
        failures.append(f"ores/plants must not be overridden (scanner-only): {sorted(ore_like & set(build.CHANGES))}")

    for entry in filelist:
        if entry.tag.lower() != "item":
            continue
        path = os.path.join(built_dir, entry.get("file").replace("%ModDir%/", ""))
        for ident, el in overridden(path, failures):
            if ident in built:
                failures.append(f"{ident}: defined twice")
            built[ident] = el

    if set(built) != expected_items:
        failures.append(f"item set differs: extra {sorted(set(built) - expected_items)}, "
                        f"missing {sorted(expected_items - set(built))}")

    if visuals:
        for packaged, source in build.OWN_ASSETS.items():
            built_file = os.path.join(built_dir, packaged)
            if not os.path.isfile(built_file):
                failures.append(f"visual asset missing: {packaged}")
            elif not filecmp.cmp(built_file, os.path.join(build.REPO_DIR, source), shallow=False):
                failures.append(f"{packaged} is not this repo's {source}")
    elif os.path.isdir(os.path.join(built_dir, "Assets")):
        failures.append("base package must not contain third-party Assets/")

    compared = 0
    for ident in sorted(set(built) & set(vanilla)):
        compared += 1
        failures += check_values(ident, built[ident])
        expected = copy.deepcopy(vanilla[ident][1])
        try:
            build.apply_changes(ident, expected)
            if visuals and ident in build.VISUAL_ITEMS:
                build.apply_visuals(ident, expected)
        except SystemExit as e:
            failures.append(f"{ident}: build.py cannot apply its changes to vanilla: {e}")
        if visuals and ident in LOOK_ITEMS:
            failures += check_look(ident, built[ident], vanilla[ident][1])
        if canon(expected) != canon(built[ident]):
            failures.append(f"{ident}: differs from vanilla plus planned changes")
        if canon(vanilla[ident][1]) == canon(built[ident]):
            failures.append(f"{ident}: no change applied")

    for f in failures:
        print("FAIL", f)
    print(f"{len(built)} items built, {compared} compared with vanilla, {len(failures)} failures")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else os.path.join(build.REPO_DIR, "MiningSonarPlus")))
