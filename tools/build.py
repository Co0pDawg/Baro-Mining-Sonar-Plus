"""Generate the Mining Sonar Plus content package from the installed game's vanilla items.

Barotrauma's <override> replaces a whole item, so each overridden item is copied from the
current vanilla definition and only the changes in CHANGES are applied. Rerun after every
game update so the overrides never go stale.

Usage: python -I tools/build.py "<Barotrauma install dir>" [--out DIR] [--look | --extras]
"""
import argparse
import os
import shutil
import xml.etree.ElementTree as ET

MOD_NAME = "Mining Sonar Plus"
MOD_VERSION = "1.0.0"

ARTIFACTS = ["skyholderartifact", "thermalartifact", "faradayartifact", "nasonovartifact", "psychosisartifact"]
TERMINALS = ["navterminal", "shuttlenavterminal", "sonarmonitor"]

# Ores and plants get no sonarsize: always-on blips let a fresh crew find everything without
# paying for the scanner. They show through vanilla's mineral scanner instead (the
# enablemineralscanner upgrade, or the handheld sonar), and that upgrade is opened to every
# submarine class below.
MINERAL_SCANNER_UPGRADE = "enablemineralscanner"

# Terminal sonars reach 1.5x the game's default range (Sonar.DefaultSonarRange = 10000). Monsters
# hear an active ping up to the terminal's <AITarget soundrange>, so that grows by the same 1.5x:
# more reach costs proportionally more noise.
RANGE_SCALE = 1.5

# identifier -> {"item": {attr: value}, "sonar": {attr: value}, "aitarget_soundrange_scale": float}
CHANGES = {}
for i in ARTIFACTS:
    CHANGES[i] = {"item": {"sonarsize": "50"}}
for i in TERMINALS:
    CHANGES[i] = {"sonar": {"range": f"{10000 * RANGE_SCALE:.1f}"}, "aitarget_soundrange_scale": RANGE_SCALE}
CHANGES["handheldsonar"] = {"sonar": {"range": "9000.0"}}


def lower_attrs(el):
    return {k.lower(): k for k in el.attrib}


def set_attr(el, name, value):
    """Set an attribute, reusing the element's existing spelling of the name if it has one."""
    el.set(lower_attrs(el).get(name.lower(), name), value)


def top_level_items(root):
    """Yield (identifier, element) for item definitions directly under the root or an <override>."""
    for child in root:
        if child.tag.lower() == "override":
            yield from top_level_items(child)
            continue
        key = lower_attrs(child).get("identifier")
        if key:
            yield child.get(key).lower(), child


def find_vanilla(game_dir):
    """Map every wanted identifier to (path relative to Content/Items, element)."""
    items_dir = os.path.join(game_dir, "Content", "Items")
    found = {}
    for dirpath, _, files in os.walk(items_dir):
        for name in sorted(files):
            if not name.lower().endswith(".xml"):
                continue
            path = os.path.join(dirpath, name)
            try:
                root = ET.parse(path).getroot()
            except ET.ParseError:
                continue
            for ident, el in top_level_items(root):
                if ident in CHANGES and ident not in found:
                    found[ident] = (os.path.relpath(path, items_dir), el)
    return found


def apply_changes(ident, el):
    change = CHANGES[ident]
    for name, value in change.get("item", {}).items():
        set_attr(el, name, value)
    if "sonar" in change:
        sonars = [c for c in el.iter() if c.tag.lower() == "sonar"]
        if len(sonars) != 1:
            raise SystemExit(f"{ident}: expected one <Sonar> component, found {len(sonars)}")
        for name, value in change["sonar"].items():
            set_attr(sonars[0], name, value)
    if "aitarget_soundrange_scale" in change:
        targets = [c for c in el if c.tag.lower() == "aitarget"]
        key = lower_attrs(targets[0]).get("soundrange") if len(targets) == 1 else None
        if not key:
            raise SystemExit(f"{ident}: expected one <AITarget soundrange=...>, found {len(targets)} AITargets")
        scaled = float(targets[0].get(key)) * change["aitarget_soundrange_scale"]
        targets[0].set(key, f"{scaled:g}")


def find_upgrade(game_dir, identifier=MINERAL_SCANNER_UPGRADE):
    """Return (path relative to Content, element) of a vanilla UpgradeModule."""
    upgrades_dir = os.path.join(game_dir, "Content", "Upgrades")
    for dirpath, _, files in os.walk(upgrades_dir):
        for name in sorted(files):
            if not name.lower().endswith(".xml"):
                continue
            path = os.path.join(dirpath, name)
            for el in ET.parse(path).getroot().iter():
                key = lower_attrs(el).get("identifier")
                if el.tag.lower() == "upgrademodule" and key and el.get(key).lower() == identifier:
                    return os.path.relpath(path, os.path.join(game_dir, "Content")), el
    raise SystemExit(f"UpgradeModule {identifier} not found in vanilla Content/Upgrades")


def open_upgrade_to_all_classes(el):
    """Make a one-level upgrade buyable on every submarine: maxlevel 1, no per-class limits."""
    set_attr(el, "maxlevel", "1")
    for child in list(el):
        if child.tag.lower() == "maxlevel" and "class" in lower_attrs(child):
            el.remove(child)


def game_version(game_dir):
    vanilla = ET.parse(os.path.join(game_dir, "Content", "ContentPackages", "Vanilla.xml")).getroot()
    return vanilla.get("gameversion", "")


# The look add-on: only the sonar items, with the base gameplay changes plus the new look. It
# overrides the same items as the base package, so it must sit ABOVE Mining Sonar Plus in the mod
# list (the higher package wins). Artifacts and the scanner upgrade stay in the base package.
VISUALS_NAME = "Mining Sonar Plus: O'Clock Look"
REPO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Visual assets committed in this repo: packaged name -> path in this repo. The overlay and blip
# are drawn by tools/overlay.py and tools/blip.py; the ping sounds are credited in CREDITS.md.
OWN_ASSETS = {
    "Assets/sonarOverlay.png": "assets/sonarOverlay.png",
    "Assets/sonarBlip.png": "assets/sonarBlip.png",
    "Assets/navping.ogg": "assets/navping.ogg",
    "Assets/handheldping.ogg": "assets/handheldping.ogg",
}
VISUAL_ASSETS = OWN_ASSETS
VISUAL_ITEMS = TERMINALS + ["handheldsonar"]


def apply_visuals(ident, el):
    """Swap in the o'clock overlay, blip and ping sounds on an item's <Sonar> component."""
    sonar = next(c for c in el.iter() if c.tag.lower() == "sonar")
    ping = "%ModDir%/Assets/" + ("handheldping.ogg" if ident == "handheldsonar" else "navping.ogg")
    for child in sonar:
        tag = child.tag.lower()
        if tag == "screenoverlay":
            set_attr(child, "texture", "%ModDir%/Assets/sonarOverlay.png")
        elif tag == "blip":
            set_attr(child, "texture", "%ModDir%/Assets/sonarBlip.png")
        elif tag == "sound":
            set_attr(child, "file", ping)
            for name in [k for k in child.attrib if k.lower() == "frequencymultiplier"]:
                del child.attrib[name]
            if ident != "handheldsonar":
                set_attr(child, "range", "2000.0")
                set_attr(child, "volume", "0.3")
        elif tag == "statuseffect" and ident != "handheldsonar":
            for sound in (s for s in child if s.tag.lower() == "sound"):
                set_attr(sound, "file", ping)
                set_attr(sound, "range", "10000.0")
                set_attr(sound, "volume", "0.8")


def build(game_dir, out_dir, visuals=False):
    found = find_vanilla(game_dir)
    missing = sorted(set(CHANGES) - set(found))
    if missing:
        raise SystemExit("Not found in vanilla Content/Items: " + ", ".join(missing))

    by_file = {}
    idents = [i for i in CHANGES if i in VISUAL_ITEMS] if visuals else list(CHANGES)
    for ident in idents:  # keep CHANGES order within each file
        rel, el = found[ident]
        apply_changes(ident, el)
        if visuals:
            apply_visuals(ident, el)
        by_file.setdefault(rel, []).append(el)

    if visuals:
        for packaged, source in OWN_ASSETS.items():
            src = os.path.join(REPO_DIR, source)
            if not os.path.isfile(src):
                raise SystemExit(f"Missing visual asset: {src}")
            dst = os.path.join(out_dir, packaged)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copyfile(src, dst)

    os.makedirs(out_dir, exist_ok=True)
    item_files = []
    for rel in sorted(by_file):
        rel_out = os.path.join("Items", rel).replace("\\", "/")
        root = ET.Element("Items")
        override = ET.SubElement(root, "override")
        override.extend(by_file[rel])
        ET.indent(root, space="  ")
        path = os.path.join(out_dir, rel_out)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)
        item_files.append(rel_out)

    upgrade_out = None
    if not visuals:
        upgrade_rel, upgrade = find_upgrade(game_dir)
        open_upgrade_to_all_classes(upgrade)
        upgrade_out = upgrade_rel.replace("\\", "/")
        root = ET.Element("UpgradeModules")
        ET.SubElement(root, "override").append(upgrade)
        ET.indent(root, space="  ")
        path = os.path.join(out_dir, upgrade_out)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)

    package = ET.Element("contentpackage", {
        "name": VISUALS_NAME if visuals else MOD_NAME,
        "modversion": MOD_VERSION,
        "gameversion": game_version(game_dir),
        "corepackage": "false",
    })
    for rel_out in item_files:
        ET.SubElement(package, "Item", {"file": f"%ModDir%/{rel_out}"})
    if upgrade_out:
        ET.SubElement(package, "UpgradeModules", {"file": f"%ModDir%/{upgrade_out}"})
    ET.indent(package, space="  ")
    ET.ElementTree(package).write(os.path.join(out_dir, "filelist.xml"), encoding="utf-8", xml_declaration=True)
    print(f"Wrote {len(idents)} items in {len(item_files)} files to {out_dir}")


# The LuaCs extras package: hand-written files in extras/ (Lua, the Plant Scanner upgrade, English
# texts), copied as they are. Only filelist.xml is a template, stamped with the game version.
EXTRAS_NAME = "Mining Sonar Plus: LuaCs Extras"
EXTRAS_DIR = os.path.join(REPO_DIR, "extras")
GAMEVERSION_PLACEHOLDER = "@GAMEVERSION@"


def extras_files():
    """Return the paths of every file in extras/, relative to it, with forward slashes."""
    files = []
    for dirpath, _, names in os.walk(EXTRAS_DIR):
        for name in names:
            files.append(os.path.relpath(os.path.join(dirpath, name), EXTRAS_DIR).replace("\\", "/"))
    return sorted(files)


def build_extras(game_dir, out_dir):
    files = extras_files()
    if "filelist.xml" not in files:
        raise SystemExit(f"Missing {os.path.join(EXTRAS_DIR, 'filelist.xml')}")
    for rel in files:
        src = os.path.join(EXTRAS_DIR, rel)
        dst = os.path.join(out_dir, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if rel != "filelist.xml":
            shutil.copyfile(src, dst)
            continue
        with open(src, encoding="utf-8", newline="") as f:
            text = f.read()
        if GAMEVERSION_PLACEHOLDER not in text:
            raise SystemExit(f"extras/filelist.xml has no {GAMEVERSION_PLACEHOLDER} to stamp")
        with open(dst, "w", encoding="utf-8", newline="") as f:
            f.write(text.replace(GAMEVERSION_PLACEHOLDER, game_version(game_dir)))
    print(f"Wrote {len(files)} extras files to {out_dir}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("game_dir", help="Barotrauma install directory")
    parser.add_argument("--out", help="output directory (default ./MiningSonarPlus, ./MiningSonarPlusLook "
                                      "or ./MiningSonarPlusExtras)")
    package = parser.add_mutually_exclusive_group()
    package.add_argument("--look", action="store_true",
                         help="build the O'Clock Look add-on (our overlay, blip and ping sounds)")
    package.add_argument("--extras", action="store_true",
                         help="build the LuaCs Extras package from extras/ (needs LuaCs in game)")
    args = parser.parse_args()
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if args.extras:
        build_extras(args.game_dir, args.out or os.path.join(here, "MiningSonarPlusExtras"))
    else:
        default_out = "MiningSonarPlusLook" if args.look else "MiningSonarPlus"
        build(args.game_dir, args.out or os.path.join(here, default_out), args.look)
