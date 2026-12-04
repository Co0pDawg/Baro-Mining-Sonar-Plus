"""Check the built package against the installed game: every overridden item must equal its
vanilla definition except for the planned changes in tools/build.py.

The LuaCs Extras package is checked against extras/ and the vanilla mineral scanner upgrade.

Usage: python -I tests/verify.py "<Barotrauma install dir>" [built dir, default ./MiningSonarPlus]
"""
import ast
import copy
import os
import re
import sys
import xml.etree.ElementTree as ET
import zlib

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import build  # noqa: E402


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
    """A literal constant from tools/overlay.py, read without importing it (it needs Pillow)."""
    tree = ast.parse(open(os.path.join(build.REPO_DIR, "tools", "overlay.py"), encoding="utf-8").read())
    for node in tree.body:
        if isinstance(node, ast.Assign) and [getattr(t, "id", None) for t in node.targets] == [name]:
            return ast.literal_eval(node.value)
    return None


def python_ramps():
    ramps = overlay_constant("RAMPS") or {}
    return {biome: [tuple(c) for c in ramp] for biome, ramp in ramps.items()}


def lua_ramps(path):
    """DEFAULT_RAMPS from the extras init.lua: one `biome = { { r, g, b }, ... },` line per biome."""
    text = open(path, encoding="utf-8").read()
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
    """The first `count` rows of an 8-bit RGBA, non-interlaced PNG, each a bytearray of r, g, b, a."""
    data = open(path, "rb").read()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"{path} is not a PNG")
    pos, idat, width = 8, [], 0
    while pos < len(data):
        length = int.from_bytes(data[pos:pos + 4], "big")
        kind, body = data[pos + 4:pos + 8], data[pos + 8:pos + 8 + length]
        if kind == b"IHDR":
            width = int.from_bytes(body[0:4], "big")
            if body[8:13] != bytes([8, 6, 0, 0, 0]):
                raise ValueError(f"{path} is not 8-bit RGBA, non-interlaced")
        elif kind == b"IDAT":
            idat.append(body)
        pos += 12 + length
    stride = width * 4
    raw = zlib.decompressobj().decompress(b"".join(idat), (stride + 1) * count)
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


def check_ring_tint(path, biome, ramps, base_rows):
    """Each opaque ring pixel at the top of the variant must be the untinted overlay's pixel with the
    ring colour mixed toward the ramp's third colour, so the PNG was rendered from the current ramps."""
    ring, tint = overlay_constant("RING_RGB"), overlay_constant("TINT")
    target = ramps[biome][2]
    tinted = [round(c * (1 - tint) + t * tint) for c, t in zip(ring, target)]
    rows = png_top_rows(path, RING_ROWS)
    samples = 0
    for y in range(RING_ROWS):
        for x in range(0, len(base_rows[y]), 4):
            if base_rows[y][x + 3] != 255:
                continue
            samples += 1
            want = [base_rows[y][x + k] * tinted[k] / ring[k] for k in range(3)]
            got = rows[y][x:x + 4]
            if got[3] != 255 or any(abs(got[k] - want[k]) > 2 for k in range(3)):
                expected = tuple(round(w) for w in want)
                return (f"{os.path.basename(path)}: ring pixel ({x // 4}, {y}) is {tuple(got)}, expected about "
                        f"{expected} from the {biome} ramp (re-render with --biomes)")
    return None if samples else "no opaque ring pixels found at the top of assets/sonarOverlay.png"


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
    base_rows = png_top_rows(base_path, RING_ROWS)
    for biome in ramps:
        rel = f"Assets/sonarOverlay_{biome}.png"
        path = os.path.join(built_dir, rel)
        if not os.path.isfile(path):
            continue
        if png_size(path) != look_size:
            failures.append(f"{rel} is {png_size(path)}, not the Look overlay's {look_size}")
            continue
        problem = check_ring_tint(path, biome, ramps, base_rows)
        if problem:
            failures.append(problem)
    return failures


def check_extras(game_dir, built_dir, filelist):
    failures = []
    if filelist.get("modversion") != build.MOD_VERSION or filelist.get("corepackage") != "false":
        failures.append(f"extras filelist: modversion {filelist.get('modversion')}, corepackage {filelist.get('corepackage')}")
    entries = sorted((e.tag.lower(), e.get("file")) for e in filelist)
    if entries != [("text", "%ModDir%/Texts/English.xml"), ("upgrademodules", "%ModDir%/Upgrades/PlantScanner.xml")]:
        failures.append(f"extras filelist entries: {entries}")

    built_files = []
    for dirpath, _, names in os.walk(built_dir):
        for name in names:
            built_files.append(os.path.relpath(os.path.join(dirpath, name), built_dir).replace("\\", "/"))
    if sorted(built_files) != build.extras_files():
        failures.append(f"extras files differ from extras/: {sorted(built_files)}")
    for rel in build.extras_files():
        path = os.path.join(built_dir, rel)
        if rel == "filelist.xml" or not os.path.isfile(path):
            continue
        if open(path, "rb").read() != open(os.path.join(build.EXTRAS_DIR, rel), "rb").read():
            failures.append(f"{rel} is not a copy of extras/{rel}")
    if "Lua/Autorun/init.lua" not in built_files or any(f.startswith("Lua/ForcedAutorun/") for f in built_files):
        failures.append("the extras Lua must be in Lua/Autorun (runs only while enabled), not ForcedAutorun")
    else:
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
    expected_items = {i for i in build.CHANGES if i in build.VISUAL_ITEMS} if visuals else set(build.CHANGES)
    upgrades = [e for e in filelist if e.tag.lower() == "upgrademodules"]
    if visuals:
        if upgrades:
            failures.append("the look add-on must not override upgrades (the base package does)")
    elif len(upgrades) != 1:
        failures.append(f"expected one UpgradeModules file, found {len(upgrades)}")
    else:
        path = os.path.join(built_dir, upgrades[0].get("file").replace("%ModDir%/", ""))
        modules = [(i, el) for i, el in build.top_level_items(ET.parse(path).getroot())]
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
        for ident, el in build.top_level_items(ET.parse(path).getroot()):
            if ident in built:
                failures.append(f"{ident}: defined twice")
            built[ident] = el

    if set(built) != expected_items:
        failures.append(f"item set differs: extra {sorted(set(built) - expected_items)}, "
                        f"missing {sorted(expected_items - set(built))}")

    if visuals:
        for packaged in build.VISUAL_ASSETS:
            if not os.path.isfile(os.path.join(built_dir, packaged)):
                failures.append(f"visual asset missing: {packaged}")
        for packaged, source in build.OWN_ASSETS.items():
            built_file = os.path.join(built_dir, packaged)
            if os.path.isfile(built_file) and open(built_file, "rb").read() != \
                    open(os.path.join(build.REPO_DIR, source), "rb").read():
                failures.append(f"{packaged} is not this repo's {source}")
    elif os.path.isdir(os.path.join(built_dir, "Assets")):
        failures.append("base package must not contain third-party Assets/")

    for ident in sorted(set(built) & set(vanilla)):
        expected = copy.deepcopy(vanilla[ident][1])
        build.apply_changes(ident, expected)
        if visuals and ident in build.VISUAL_ITEMS:
            build.apply_visuals(ident, expected)
            refs = [v for e in built[ident].iter() for v in e.attrib.values() if "%ModDir%" in v]
            if not refs or any(r.replace("%ModDir%/", "") not in build.VISUAL_ASSETS for r in refs):
                failures.append(f"{ident}: bad or missing %ModDir% asset refs {refs}")
        if canon(expected) != canon(built[ident]):
            failures.append(f"{ident}: differs from vanilla plus planned changes")
        if canon(vanilla[ident][1]) == canon(built[ident]):
            failures.append(f"{ident}: no change applied")

    for f in failures:
        print("FAIL", f)
    print(f"{len(built)} items checked, {len(failures)} failures")
    return 1 if failures else 0


if __name__ == "__main__":
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sys.exit(main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else os.path.join(here, "MiningSonarPlus")))
