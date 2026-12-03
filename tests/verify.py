"""Check the built package against the installed game: every overridden item must equal its
vanilla definition except for the planned changes in tools/build.py.

Usage: python -I tests/verify.py "<Barotrauma install dir>" [built dir, default ./MiningSonarPlus]
"""
import copy
import os
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import build  # noqa: E402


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
