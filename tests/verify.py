"""Check the built package against the installed game: every overridden item must equal its
vanilla definition except for the planned changes in tools/build.py.

Usage: python -I tests/verify.py "<Barotrauma install dir>" [built dir, default ./MiningSonarPlus]
"""
import copy
import filecmp
import os
import sys
import xml.etree.ElementTree as ET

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


def main(game_dir, built_dir):
    failures = []
    vanilla = build.find_vanilla(game_dir)
    built = {}
    filelist = ET.parse(os.path.join(built_dir, "filelist.xml")).getroot()
    if filelist.get("gameversion") != build.game_version(game_dir):
        failures.append(f"filelist gameversion {filelist.get('gameversion')} != game {build.game_version(game_dir)}")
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
