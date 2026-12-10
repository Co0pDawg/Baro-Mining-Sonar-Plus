"""Generate the Mining Sonar Plus content package from the installed game's vanilla items.

Barotrauma's <override> replaces a whole item, so each overridden item is copied from the
current vanilla definition and only the changes in CHANGES are applied. Rerun after every
game update so the overrides never go stale.

Usage: python -I tools/build.py "<Barotrauma install dir>" [--out DIR] [--look | --extras]
"""
import argparse
import os
import shutil
import tempfile
import xml.etree.ElementTree as ET

MOD_NAME = "Mining Sonar Plus"
MOD_VERSION = "1.0.0"

ARTIFACTS = ["skyholderartifact", "thermalartifact", "faradayartifact", "nasonovartifact", "psychosisartifact"]
TERMINALS = ["navterminal", "shuttlenavterminal", "sonarmonitor"]

# Ores and plants get no sonarsize: always-on blips let a fresh crew find everything without
# paying for the scanner. Ores show through vanilla's mineral scanner instead (the
# enablemineralscanner upgrade, or the handheld sonar), and that upgrade is opened to every
# submarine class below. The scanner marks ores only; the LuaCs Extras' Plant Scanner marks plants.
MINERAL_SCANNER_UPGRADE = "enablemineralscanner"

# Sonars reach 1.5x their vanilla range (a <Sonar> without a range uses the game's default,
# Sonar.DefaultSonarRange = 10000). Monsters hear an active terminal ping up to the terminal's
# <AITarget soundrange>, or the sonar transducer's when the terminal pings through transducers, so
# those grow by the same 1.5x: more reach costs proportionally more noise. The handheld's AITarget
# has no soundrange, so monsters hear it as far as its sonar reaches (6000 -> 9000).
DEFAULT_SONAR_RANGE = 10000
RANGE_SCALE = 1.5

# identifier -> {"item": {attr: value}, "sonar_range_scale": float, "aitarget_soundrange_scale": float}
CHANGES = {}
for i in ARTIFACTS:
    CHANGES[i] = {"item": {"sonarsize": "50"}}
for i in TERMINALS:
    CHANGES[i] = {"sonar_range_scale": RANGE_SCALE, "aitarget_soundrange_scale": RANGE_SCALE}
CHANGES["sonartransducer"] = {"aitarget_soundrange_scale": RANGE_SCALE}
CHANGES["handheldsonar"] = {"sonar_range_scale": RANGE_SCALE}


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


def parse_xml(path):
    """The root element of an XML file, or SystemExit naming the file."""
    try:
        return ET.parse(path).getroot()
    except (OSError, ET.ParseError) as e:
        raise SystemExit(f"Cannot read {path}: {e}")


def vanilla_manifest(game_dir):
    return os.path.join(game_dir, "Content", "ContentPackages", "Vanilla.xml")


def registered_files(game_dir, kind):
    """Yield (path relative to Content, absolute path) of each vanilla file of one kind (e.g. "item")
    registered in Vanilla.xml. Stray copies next to them are never read."""
    content = os.path.join(game_dir, "Content")
    for entry in parse_xml(vanilla_manifest(game_dir)):
        key = lower_attrs(entry).get("file")
        if entry.tag.lower() == kind and key:
            path = os.path.normpath(os.path.join(game_dir, entry.get(key)))
            yield os.path.relpath(path, content), path


def find_vanilla(game_dir):
    """Map every wanted identifier to (path relative to Content, element)."""
    found = {}
    for rel, path in registered_files(game_dir, "item"):
        for ident, el in top_level_items(parse_xml(path)):
            if ident not in CHANGES:
                continue
            if ident in found:
                raise SystemExit(f"{ident} is defined twice in vanilla: {found[ident][0]} and {rel}")
            found[ident] = (rel, el)
    return found


def apply_changes(ident, el):
    change = CHANGES[ident]
    for name, value in change.get("item", {}).items():
        set_attr(el, name, value)
    if "sonar_range_scale" in change:
        sonars = [c for c in el.iter() if c.tag.lower() == "sonar"]
        if len(sonars) != 1:
            raise SystemExit(f"{ident}: expected one <Sonar> component, found {len(sonars)}")
        key = lower_attrs(sonars[0]).get("range")
        vanilla_range = float(sonars[0].get(key)) if key else DEFAULT_SONAR_RANGE
        set_attr(sonars[0], "range", f"{vanilla_range * change['sonar_range_scale']:.1f}")
    if "aitarget_soundrange_scale" in change:
        targets = [c for c in el if c.tag.lower() == "aitarget"]
        key = lower_attrs(targets[0]).get("soundrange") if len(targets) == 1 else None
        if not key:
            raise SystemExit(f"{ident}: expected one <AITarget soundrange=...>, found {len(targets)} AITargets")
        scaled = float(targets[0].get(key)) * change["aitarget_soundrange_scale"]
        targets[0].set(key, f"{scaled:g}")


def find_upgrade(game_dir, identifier=MINERAL_SCANNER_UPGRADE):
    """Return (path relative to Content, element) of a vanilla UpgradeModule."""
    found = []
    for rel, path in registered_files(game_dir, "upgrademodules"):
        for el in parse_xml(path).iter():
            key = lower_attrs(el).get("identifier")
            if el.tag.lower() == "upgrademodule" and key and el.get(key).lower() == identifier:
                found.append((rel, el))
    if len(found) > 1:
        raise SystemExit(f"UpgradeModule {identifier} is defined twice in vanilla: {found[0][0]} and {found[1][0]}")
    if not found:
        raise SystemExit(f"UpgradeModule {identifier} not found in the UpgradeModules files Vanilla.xml registers")
    return found[0]


def open_upgrade_to_all_classes(el):
    """Make a one-level upgrade buyable on every submarine: maxlevel 1, no per-class limits."""
    set_attr(el, "maxlevel", "1")
    for child in list(el):
        if child.tag.lower() == "maxlevel" and "class" in lower_attrs(child):
            el.remove(child)


def game_version(game_dir):
    manifest = parse_xml(vanilla_manifest(game_dir))
    version = manifest.get(lower_attrs(manifest).get("gameversion", "gameversion"), "").strip()
    if not version:
        raise SystemExit(f"No gameversion in {vanilla_manifest(game_dir)}")
    return version


# The look add-on: only the sonar items, with the base gameplay changes plus the new look. It
# overrides the same items as the base package, so it must sit ABOVE Mining Sonar Plus in the mod
# list (the higher package wins). Artifacts and the scanner upgrade stay in the base package.
# The name is the Workshop title, which the Workshop publishes without ':'. The old name stays in
# altnames for local copies built before publishing.
VISUALS_NAME = "Mining Sonar Plus O'Clock Look"
VISUALS_LEGACY_NAME = "Mining Sonar Plus: O'Clock Look"
REPO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Visual assets committed in this repo: packaged name -> path in this repo. The overlay and blip
# are drawn by tools/overlay.py and tools/blip.py; the ping sounds are credited in CREDITS.md.
OWN_ASSETS = {
    "Assets/sonarOverlay.png": "assets/sonarOverlay.png",
    "Assets/sonarBlip.png": "assets/sonarBlip.png",
    "Assets/navping.ogg": "assets/navping.ogg",
    "Assets/handheldping.ogg": "assets/handheldping.ogg",
}
VISUAL_ITEMS = TERMINALS + ["handheldsonar"]


def apply_visuals(ident, el):
    """Swap in the o'clock overlay, blip and ping sound files on an item's <Sonar> component.

    Only the files change: every ping keeps its vanilla range, so other crews hear it no farther
    than in vanilla. The terminals' near ping plays at 0.3 volume to match the louder file, and the
    handheld's pitch shift is dropped because its new sound has its own pitch."""
    sonar = next(c for c in el.iter() if c.tag.lower() == "sonar")
    handheld = ident == "handheldsonar"
    ping = "%ModDir%/Assets/" + ("handheldping.ogg" if handheld else "navping.ogg")
    replaced = {"ScreenOverlay": 0, "Blip": 0, "near ping": 0}
    if not handheld:
        replaced["far ping"] = 0
    for child in sonar:
        tag = child.tag.lower()
        if tag == "screenoverlay":
            set_attr(child, "texture", "%ModDir%/Assets/sonarOverlay.png")
            replaced["ScreenOverlay"] += 1
        elif tag == "blip":
            set_attr(child, "texture", "%ModDir%/Assets/sonarBlip.png")
            replaced["Blip"] += 1
        elif tag == "sound":
            set_attr(child, "file", ping)
            for name in [k for k in child.attrib if k.lower() == "frequencymultiplier"]:
                del child.attrib[name]
            if not handheld:
                set_attr(child, "volume", "0.3")
            replaced["near ping"] += 1
        elif tag == "statuseffect" and not handheld and \
                child.get(lower_attrs(child).get("type", "type"), "").lower() == "onuse":
            for sound in (s for s in child if s.tag.lower() == "sound"):
                set_attr(sound, "file", ping)
                replaced["far ping"] += 1
    missing = [role for role, count in replaced.items() if not count]
    if missing:
        raise SystemExit(f"{ident}: no {', '.join(missing)} to replace in its <Sonar>")


def check_out_dir(game_dir, out_dir):
    """Refuse an output in or above the game folder, except a mod folder under <game>/LocalMods/, and
    an existing output that is not a package (the build replaces the whole output folder)."""
    def real(path):
        return os.path.normcase(os.path.realpath(path))

    def within(path, folder):
        try:
            return os.path.commonpath([path, folder]) == folder
        except ValueError:  # different drives
            return False

    game, out, local_mods = real(game_dir), real(out_dir), real(os.path.join(game_dir, "LocalMods"))
    in_local_mods = within(out, local_mods) and out != local_mods
    if within(game, out) or (within(out, game) and not in_local_mods):
        raise SystemExit(f"Refusing --out {out_dir}: it is in or above the game folder. Build outside the "
                         f"game, or into a mod folder under {os.path.join(game_dir, 'LocalMods')}")
    if os.path.exists(out_dir) and not os.path.isdir(out_dir):
        raise SystemExit(f"Refusing --out {out_dir}: it is a file")
    if os.path.isdir(out_dir) and os.listdir(out_dir) and not os.path.isfile(os.path.join(out_dir, "filelist.xml")):
        raise SystemExit(f"Refusing to replace {out_dir}: it is not empty and has no filelist.xml")


def kept_filelist_attributes(out_dir, package_attrs):
    """Attributes of an existing <out>/filelist.xml that the build does not set, such as the
    steamworkshopid that makes a republish update the same Workshop item. The existing package must
    be the one being built, or its Workshop id would end up on the other package."""
    path = os.path.join(out_dir, "filelist.xml")
    if not os.path.isfile(path):
        return {}
    old = parse_xml(path)
    if old.get("name") != package_attrs["name"]:
        raise SystemExit(f"Refusing to replace {out_dir}: it holds the package {old.get('name')!r}, "
                         f"not {package_attrs['name']!r}")
    set_names = {k.lower() for k in package_attrs}
    return {k: v for k, v in old.attrib.items() if k.lower() not in set_names}


def write_package(out_dir, write):
    """Call write(folder) on a staging folder next to out_dir, then swap it in for out_dir. The output
    is only ever a complete package: a failed build leaves the old one, a rebuild leaves no stale files.
    A link (junction or symlink) as out_dir is kept: the folder it points to is the one replaced."""
    out_dir = os.path.realpath(out_dir)
    parent, name = os.path.split(out_dir)
    os.makedirs(parent, exist_ok=True)
    staging = tempfile.mkdtemp(prefix=f".{name}.staging-", dir=parent)
    try:
        write(staging)
        if not os.path.isdir(out_dir):
            os.rename(staging, out_dir)
            return
        old = staging + ".old"
        try:
            os.rename(out_dir, old)
        except OSError as e:
            raise SystemExit(f"Cannot replace {out_dir} (is a file in it open?): {e}")
        try:
            os.rename(staging, out_dir)
        except OSError as e:
            try:
                os.rename(old, out_dir)
            except OSError:
                raise SystemExit(f"Cannot move the new package to {out_dir} ({e}), nor the old one back: "
                                 f"the old package is at {old}")
            raise SystemExit(f"Cannot move the new package to {out_dir}, the old one is unchanged: {e}")
        try:
            # Without its filelist.xml, a partly removed old copy can never show up as a second package.
            if os.path.isfile(os.path.join(old, "filelist.xml")):
                os.remove(os.path.join(old, "filelist.xml"))
            shutil.rmtree(old)
        except OSError as e:
            print(f"Warning: the new package is in place, but the old one at {old} was not fully removed: {e}")
    finally:
        if os.path.isdir(staging):
            shutil.rmtree(staging)


def build(game_dir, out_dir, visuals=False):
    # Resolve every input before writing anything.
    check_out_dir(game_dir, out_dir)
    found = find_vanilla(game_dir)
    missing = sorted(set(CHANGES) - set(found))
    if missing:
        raise SystemExit("Not found in the item files Vanilla.xml registers: " + ", ".join(missing))
    upgrade_rel, upgrade = (None, None) if visuals else find_upgrade(game_dir)
    if visuals:
        for source in OWN_ASSETS.values():
            if not os.path.isfile(os.path.join(REPO_DIR, source)):
                raise SystemExit(f"Missing visual asset: {os.path.join(REPO_DIR, source)}")
    package_attrs = {
        "name": VISUALS_NAME if visuals else MOD_NAME,
        "modversion": MOD_VERSION,
        "gameversion": game_version(game_dir),
        "corepackage": "false",
    }
    if visuals:
        package_attrs["altnames"] = VISUALS_LEGACY_NAME
    package_attrs.update(kept_filelist_attributes(out_dir, package_attrs))

    by_file = {}
    idents = [i for i in CHANGES if i in VISUAL_ITEMS] if visuals else list(CHANGES)
    for ident in idents:  # keep CHANGES order within each file
        rel, el = found[ident]
        apply_changes(ident, el)
        if visuals:
            apply_visuals(ident, el)
        by_file.setdefault(rel, []).append(el)
    if upgrade is not None:
        open_upgrade_to_all_classes(upgrade)

    def write(staging):
        if visuals:
            for packaged, source in OWN_ASSETS.items():
                dst = os.path.join(staging, packaged)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copyfile(os.path.join(REPO_DIR, source), dst)

        item_files = []
        for rel in sorted(by_file):
            rel_out = rel.replace("\\", "/")
            root = ET.Element("Items")
            override = ET.SubElement(root, "override")
            override.extend(by_file[rel])
            ET.indent(root, space="  ")
            path = os.path.join(staging, rel_out)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)
            item_files.append(rel_out)

        upgrade_out = None
        if upgrade is not None:
            upgrade_out = upgrade_rel.replace("\\", "/")
            root = ET.Element("UpgradeModules")
            ET.SubElement(root, "override").append(upgrade)
            ET.indent(root, space="  ")
            path = os.path.join(staging, upgrade_out)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)

        package = ET.Element("contentpackage", package_attrs)
        for rel_out in item_files:
            ET.SubElement(package, "Item", {"file": f"%ModDir%/{rel_out}"})
        if upgrade_out:
            ET.SubElement(package, "UpgradeModules", {"file": f"%ModDir%/{upgrade_out}"})
        ET.indent(package, space="  ")
        ET.ElementTree(package).write(os.path.join(staging, "filelist.xml"), encoding="utf-8", xml_declaration=True)

    write_package(out_dir, write)
    print(f"Wrote {len(idents)} items in {len(by_file)} files to {out_dir}")


# The LuaCs extras package: hand-written files in extras/ (Lua, the Plant Scanner upgrade, English
# texts), copied as they are. Only filelist.xml is a template, stamped with the game version.
EXTRAS_NAME = "Mining Sonar Plus LuaCs Extras"
EXTRAS_DIR = os.path.join(REPO_DIR, "extras")
GAMEVERSION_PLACEHOLDER = "@GAMEVERSION@"


def extras_files(root=None):
    """Return the paths of every file under root (default EXTRAS_DIR, extras/), relative to it, with
    forward slashes."""
    root = root or EXTRAS_DIR
    files = []
    for dirpath, _, names in os.walk(root):
        for name in names:
            files.append(os.path.relpath(os.path.join(dirpath, name), root).replace("\\", "/"))
    return sorted(files)


def build_extras(game_dir, out_dir):
    """Copy extras/ as it is, with filelist.xml stamped with the game version. Same guards as build():
    every input is read first, the output is swapped in whole, and unset filelist attributes such as
    steamworkshopid are kept."""
    check_out_dir(game_dir, out_dir)
    files = extras_files()
    if "filelist.xml" not in files:
        raise SystemExit(f"Missing {os.path.join(EXTRAS_DIR, 'filelist.xml')}")
    package = parse_xml(os.path.join(EXTRAS_DIR, "filelist.xml"))
    if package.get("gameversion") != GAMEVERSION_PLACEHOLDER:
        raise SystemExit(f"extras/filelist.xml has no gameversion=\"{GAMEVERSION_PLACEHOLDER}\" to stamp")
    package.set("gameversion", game_version(game_dir))
    package.attrib.update(kept_filelist_attributes(out_dir, package.attrib))

    def write(staging):
        for rel in files:
            dst = os.path.join(staging, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            if rel != "filelist.xml":
                shutil.copyfile(os.path.join(EXTRAS_DIR, rel), dst)
        ET.indent(package, space="  ")
        ET.ElementTree(package).write(os.path.join(staging, "filelist.xml"), encoding="utf-8", xml_declaration=True)

    write_package(out_dir, write)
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
    if args.extras:
        build_extras(args.game_dir, args.out or os.path.join(REPO_DIR, "MiningSonarPlusExtras"))
    else:
        default_out = "MiningSonarPlusLook" if args.look else "MiningSonarPlus"
        build(args.game_dir, args.out or os.path.join(REPO_DIR, default_out), args.look)
