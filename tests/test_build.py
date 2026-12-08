"""Unit tests for tools/build.py and tests/verify.py against small fake game trees (no game install).

Usage: python -I tests/test_build.py -v   (isolated mode cannot import it with -m unittest)
"""
import contextlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import xml.etree.ElementTree as ET
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tools"))
sys.path.insert(0, HERE)
import build  # noqa: E402
import verify  # noqa: E402

MANIFEST = """<?xml version="1.0" encoding="utf-8"?>
<contentpackage name="Vanilla" corepackage="true" gameversion="1.2.3.4">
  <Item file="Content/Items/Command/command.xml" />
  <Item file="Content/Items/Tools/tools.xml" />
  <Item file="Content/Items/Alien/alienitems.xml" />
  <UpgradeModules file="Content/Upgrades/UpgradeModules.xml" />
  <StartItems file="Content/Items/StartItems.xml" />
</contentpackage>
"""

TERMINAL = """  <Item name="" identifier="{ident}" tags="command">
    <aitarget sightrange="200" soundrange="8000" staticsight="true" />
    <Sonar canbeselected="true" powerconsumption="100">
      <sound file="Content/Items/Command/SonarPing.ogg" type="OnUse" range="1000.0" />
      <sound file="Content/Items/Command/SonarPing2.ogg" type="OnUse" range="1000.0" />
      <StatusEffect type="OnUse" target="This">
        <sound file="Content/Items/Command/SonarPingFar.ogg" range="6000.0" volume="0.8" />
        <sound file="Content/Items/Command/SonarPingFar2.ogg" range="6000.0" volume="0.8" />
      </StatusEffect>
      <ScreenOverlay texture="Content/Items/Command/sonarOverlay.png" origin="0.5,0.5" />
      <Blip texture="Content/Items/Command/sonarBlip.png" origin="0.5,0.5" />
    </Sonar>
  </Item>
"""

COMMAND = ("<Items>\n" + "".join(TERMINAL.format(ident=i) for i in build.TERMINALS)
           + """  <Item name="" identifier="sonartransducer" tags="command">
    <SonarTransducer canbeselected="true" />
    <aitarget soundrange="8000" fadeouttime="5" />
  </Item>
</Items>
""")

TOOLS = """<Items>
  <Item name="" identifier="handheldsonar" Tags="smallitem,sonar">
    <AiTarget sight="500" staticsight="true"/>
    <Sonar range="6000.0" powerconsumption="10" hasmineralscanner="true">
      <StatusEffect type="OnUse" targettype="Contained" Condition="-1.0" />
      <sound file="Content/Items/Command/SonarPing.ogg" type="OnUse" range="1000.0" frequencymultiplier="1.5" />
      <ScreenOverlay texture="Content/Items/Command/sonarOverlay.png" origin="0.5,0.5" />
      <Blip texture="Content/Items/Command/sonarBlip.png" origin="0.5,0.5" />
      <StatusEffect type="OnBroken" targettype="This">
        <Sound file="Content/Sounds/Damage/HitMetal5.ogg" range="500" />
      </StatusEffect>
    </Sonar>
  </Item>
</Items>
"""

ALIEN = ("<Items>\n" + "".join(f'  <Item name="" identifier="{i}" sonarsize="30" />\n' for i in build.ARTIFACTS)
         + "</Items>\n")

UPGRADES = """<UpgradeModules>
  <UpgradeModule identifier="enablemineralscanner" maxlevel="0" categories="monitors" increaseontooltip="100">
    <MaxLevel class="scout" level="+1"/>
    <MaxLevel class="transport" level="+1"/>
    <Price baseprice="2000" increaselow="+0%" increasehigh="+200%"/>
    <Sonar hasmineralscanner="True" />
    <Sprite texture="Content/UI/CampaignUIAtlas2.png" sourcerect="896,896,128,128" origin="0.5,0.5"/>
  </UpgradeModule>
</UpgradeModules>
"""

# Registered, but not as an item file: its handheldsonar must never be read as an item definition.
START_ITEMS = """<StartItems>
  <Item identifier="handheldsonar" amount="1" />
</StartItems>
"""

FILES = {
    "Content/ContentPackages/Vanilla.xml": MANIFEST,
    "Content/Items/Command/command.xml": COMMAND,
    "Content/Items/Tools/tools.xml": TOOLS,
    "Content/Items/Alien/alienitems.xml": ALIEN,
    "Content/Upgrades/UpgradeModules.xml": UPGRADES,
    "Content/Items/StartItems.xml": START_ITEMS,
}


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def attr(el, name):
    return next((v for k, v in el.attrib.items() if k.lower() == name), None)


def item(path, ident):
    return next(el for el in ET.parse(path).getroot().iter() if attr(el, "identifier") == ident)


def child(el, tag):
    return next(c for c in el.iter() if c.tag.lower() == tag)


def png_chunks(data):
    """(type, body) of each chunk of a PNG file's bytes."""
    pos, chunks = 8, []
    while pos < len(data):
        length = int.from_bytes(data[pos:pos + 4], "big")
        chunks.append((data[pos + 4:pos + 8], data[pos + 8:pos + 8 + length]))
        pos += 12 + length
    return chunks


def png_chunk(kind, body):
    return len(body).to_bytes(4, "big") + kind + body + zlib.crc32(kind + body).to_bytes(4, "big")


def make_link(link, target):
    """A directory junction (Windows) or symlink at link pointing to target; skip the test if neither works."""
    os.makedirs(os.path.dirname(link), exist_ok=True)
    if os.name == "nt":
        subprocess.run(["cmd", "/c", "mklink", "/J", link, target], capture_output=True)
    else:
        try:
            os.symlink(target, link, target_is_directory=True)
        except OSError:
            pass
    if os.path.realpath(link) != os.path.realpath(target) or os.path.realpath(link) == os.path.abspath(link):
        raise unittest.SkipTest("cannot make a directory link here")


class GameTest(unittest.TestCase):
    """A fake game folder and an output folder under a temp dir, with build and verify helpers."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.game = os.path.join(self.tmp, "game")
        self.out_parent = os.path.join(self.tmp, "mods")
        self.out = os.path.join(self.out_parent, "MiningSonarPlus")
        self.saved = {name: getattr(build, name) for name in ("OWN_ASSETS", "RANGE_SCALE", "CHANGES", "EXTRAS_DIR")}
        self.make_game()

    def tearDown(self):
        for name, value in self.saved.items():
            setattr(build, name, value)
        shutil.rmtree(self.tmp)

    def make_game(self, **edits):
        """Write the fake game; edits maps a FILES path (with / replaced by _ and . dropped) to (old, new)."""
        for rel, text in FILES.items():
            key = rel.replace("/", "_").replace(".", "")
            if key in edits:
                old, new = edits[key]
                self.assertIn(old, text)
                text = text.replace(old, new)
            write(os.path.join(self.game, rel), text)

    def build(self, out=None, visuals=False):
        with contextlib.redirect_stdout(io.StringIO()):
            build.build(self.game, out or self.out, visuals)

    def verify(self, out=None):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = verify.main(self.game, out or self.out)
        return code, output.getvalue()

    def assert_exits(self, text, out=None, visuals=False):
        with self.assertRaises(SystemExit) as cm:
            self.build(out, visuals)
        self.assertIn(text, str(cm.exception))
        self.assertFalse(os.path.exists(out or self.out), "nothing may be written when the build fails")


class BuildTest(GameTest):
    # Happy paths: the literal planned values.

    def test_base_package_has_the_planned_values(self):
        self.build()
        command = os.path.join(self.out, "Items/Command/command.xml")
        for ident in build.TERMINALS:
            el = item(command, ident)
            self.assertEqual(attr(child(el, "sonar"), "range"), "15000.0")
            self.assertEqual(attr(child(el, "aitarget"), "soundrange"), "12000")
        self.assertEqual(attr(child(item(command, "sonartransducer"), "aitarget"), "soundrange"), "12000")
        handheld = item(os.path.join(self.out, "Items/Tools/tools.xml"), "handheldsonar")
        self.assertEqual(attr(child(handheld, "sonar"), "range"), "9000.0")
        for ident in build.ARTIFACTS:
            self.assertEqual(attr(item(os.path.join(self.out, "Items/Alien/alienitems.xml"), ident), "sonarsize"), "50")
        upgrade = item(os.path.join(self.out, "Upgrades/UpgradeModules.xml"), "enablemineralscanner")
        self.assertEqual(attr(upgrade, "maxlevel"), "1")
        self.assertFalse([c for c in upgrade if c.tag.lower() == "maxlevel"])
        filelist = ET.parse(os.path.join(self.out, "filelist.xml")).getroot()
        self.assertEqual(filelist.get("gameversion"), "1.2.3.4")
        code, output = self.verify()
        self.assertEqual(code, 0, output)
        self.assertIn("10 compared with vanilla", output)

    def test_look_swaps_only_files_and_keeps_vanilla_ranges(self):
        self.build(visuals=True)
        nav = item(os.path.join(self.out, "Items/Command/command.xml"), "navterminal")
        sonar = child(nav, "sonar")
        self.assertEqual(attr(sonar, "range"), "15000.0")
        self.assertEqual(attr(child(sonar, "screenoverlay"), "texture"), "%ModDir%/Assets/sonarOverlay.png")
        self.assertEqual(attr(child(sonar, "blip"), "texture"), "%ModDir%/Assets/sonarBlip.png")
        near = [c for c in sonar if c.tag.lower() == "sound"]
        far = [s for s in child(sonar, "statuseffect") if s.tag.lower() == "sound"]
        self.assertEqual([(attr(s, "file"), attr(s, "range"), attr(s, "volume")) for s in near],
                         [("%ModDir%/Assets/navping.ogg", "1000.0", "0.3")] * 2)
        self.assertEqual([(attr(s, "file"), attr(s, "range"), attr(s, "volume")) for s in far],
                         [("%ModDir%/Assets/navping.ogg", "6000.0", "0.8")] * 2)
        handheld = child(item(os.path.join(self.out, "Items/Tools/tools.xml"), "handheldsonar"), "sonar")
        ping = child(handheld, "sound")
        self.assertEqual(dict(ping.attrib),
                         {"file": "%ModDir%/Assets/handheldping.ogg", "type": "OnUse", "range": "1000.0"})
        self.assertEqual(attr(handheld.findall("StatusEffect")[1][0], "file"), "Content/Sounds/Damage/HitMetal5.ogg")
        for packaged in build.OWN_ASSETS:
            self.assertTrue(os.path.isfile(os.path.join(self.out, packaged)), packaged)
        code, output = self.verify()
        self.assertEqual(code, 0, output)
        self.assertIn("4 compared with vanilla", output)

    def test_rebuild_keeps_filelist_attributes_and_drops_stale_files(self):
        self.build()
        path = os.path.join(self.out, "filelist.xml")
        filelist = ET.parse(path).getroot()
        filelist.set("steamworkshopid", "3141592653")
        filelist.set("altnames", "Old Name")
        filelist.set("gameversion", "0.0.0.1")
        ET.ElementTree(filelist).write(path, encoding="utf-8", xml_declaration=True)
        write(os.path.join(self.out, "Items/stale.xml"), "<Items />")
        self.build()
        filelist = ET.parse(path).getroot()
        self.assertEqual(filelist.get("steamworkshopid"), "3141592653")
        self.assertEqual(filelist.get("altnames"), "Old Name")
        self.assertEqual(filelist.get("gameversion"), "1.2.3.4")
        self.assertFalse(os.path.exists(os.path.join(self.out, "Items/stale.xml")))
        self.assertEqual(os.listdir(self.out_parent), ["MiningSonarPlus"], "no staging folder may be left")

    def test_failed_rebuild_leaves_the_old_package(self):
        self.build()
        before = sorted(os.path.relpath(os.path.join(d, f), self.out) for d, _, fs in os.walk(self.out) for f in fs)
        self.make_game(Content_Upgrades_UpgradeModulesxml=('"enablemineralscanner"', '"other"'))
        with self.assertRaises(SystemExit):
            self.build()
        after = sorted(os.path.relpath(os.path.join(d, f), self.out) for d, _, fs in os.walk(self.out) for f in fs)
        self.assertEqual(before, after)
        self.assertEqual(os.listdir(self.out_parent), ["MiningSonarPlus"])

    def test_out_under_localmods_is_allowed(self):
        out = os.path.join(self.game, "LocalMods", "MiningSonarPlus")
        self.build(out)
        self.assertTrue(os.path.isfile(os.path.join(out, "filelist.xml")))

    # Every SystemExit guard.

    def test_two_sonars(self):
        self.make_game(Content_Items_Tools_toolsxml=("    </Sonar>\n", "    </Sonar>\n    <Sonar />\n"))
        self.assert_exits("handheldsonar: expected one <Sonar> component, found 2")

    def test_missing_aitarget_soundrange(self):
        self.make_game(Content_Items_Command_commandxml=('<aitarget soundrange="8000" fadeouttime="5" />',
                                                         '<aitarget fadeouttime="5" />'))
        self.assert_exits("sonartransducer: expected one <AITarget soundrange=...>")

    def test_missing_identifier(self):
        self.make_game(Content_Items_Command_commandxml=('identifier="sonarmonitor"', 'identifier="othermonitor"'))
        self.assert_exits("Not found in the item files Vanilla.xml registers: sonarmonitor")

    def test_missing_upgrade(self):
        self.make_game(Content_Upgrades_UpgradeModulesxml=('"enablemineralscanner"', '"other"'))
        self.assert_exits("UpgradeModule enablemineralscanner not found")

    def test_duplicate_upgrade(self):
        self.make_game(Content_Upgrades_UpgradeModulesxml=(
            "</UpgradeModules>", '<UpgradeModule identifier="enablemineralscanner" /></UpgradeModules>'))
        self.assert_exits("UpgradeModule enablemineralscanner is defined twice")

    def test_missing_asset(self):
        build.OWN_ASSETS = dict(build.OWN_ASSETS, **{"Assets/gone.png": "assets/gone.png"})
        self.assert_exits("Missing visual asset", visuals=True)

    def test_renamed_blip(self):
        self.make_game(Content_Items_Tools_toolsxml=("<Blip ", "<SonarBlip "))
        self.assert_exits("handheldsonar: no Blip to replace", visuals=True)

    def test_missing_far_ping(self):
        self.make_game(Content_Items_Command_commandxml=('<StatusEffect type="OnUse" target="This">',
                                                        '<StatusEffect type="OnActive" target="This">'))
        self.assert_exits("navterminal: no far ping to replace", visuals=True)

    def test_unregistered_copy_is_ignored(self):
        stray = COMMAND.replace('soundrange="8000"', 'soundrange="1"')
        write(os.path.join(self.game, "Content/Items/Command/command - Copy.xml"), stray)
        write(os.path.join(self.game, "Content/Items/Command/broken.xml"), "<Items")
        self.build()
        el = item(os.path.join(self.out, "Items/Command/command.xml"), "navterminal")
        self.assertEqual(attr(child(el, "aitarget"), "soundrange"), "12000")

    def test_identifier_only_in_an_unregistered_file(self):
        self.make_game(Content_ContentPackages_Vanillaxml=('  <Item file="Content/Items/Tools/tools.xml" />\n', ""))
        self.assert_exits("Not found in the item files Vanilla.xml registers: handheldsonar")

    def test_unparseable_registered_file(self):
        write(os.path.join(self.game, "Content/Items/Alien/alienitems.xml"), "<Items><Item></Items>")
        self.assert_exits("alienitems.xml")

    def test_missing_registered_file(self):
        os.remove(os.path.join(self.game, "Content/Items/Alien/alienitems.xml"))
        self.assert_exits("Cannot read")

    def test_duplicate_identifier(self):
        self.make_game(Content_Items_Alien_alienitemsxml=(
            "</Items>", '  <Item name="" identifier="navterminal" />\n</Items>'))
        self.assert_exits("navterminal is defined twice in vanilla")

    def test_empty_gameversion(self):
        self.make_game(Content_ContentPackages_Vanillaxml=('gameversion="1.2.3.4"', 'gameversion=" "'))
        self.assert_exits("No gameversion")

    def test_missing_gameversion(self):
        self.make_game(Content_ContentPackages_Vanillaxml=('gameversion="1.2.3.4"', ""))
        self.assert_exits("No gameversion")

    def test_out_inside_game_folder(self):
        for out in (os.path.join(self.game, "Content", "Items"), self.game, self.tmp,
                    os.path.join(self.game, "LocalMods"), os.path.join(self.game, "LocalMods", "..", "Content")):
            with self.subTest(out=out):
                with self.assertRaises(SystemExit) as cm:
                    self.build(out)
                self.assertIn("in or above the game folder", str(cm.exception))
        self.assertEqual(sorted(os.listdir(self.game)), ["Content"], "nothing may be written into the game")

    def build_through_link(self, link, target):
        """Build into target, give it a Workshop id, link to it, then rebuild through the link."""
        self.build(target)
        path = os.path.join(target, "filelist.xml")
        filelist = ET.parse(path).getroot()
        filelist.set("steamworkshopid", "3141592653")
        ET.ElementTree(filelist).write(path, encoding="utf-8", xml_declaration=True)
        write(os.path.join(target, "Items/stale.xml"), "<Items />")
        make_link(link, target)
        self.make_game(Content_ContentPackages_Vanillaxml=('gameversion="1.2.3.4"', 'gameversion="1.2.3.5"'))
        self.build(link)
        self.assertEqual(os.path.realpath(link), os.path.realpath(target), "the link must stay a link")
        filelist = ET.parse(path).getroot()
        self.assertEqual((filelist.get("gameversion"), filelist.get("steamworkshopid")), ("1.2.3.5", "3141592653"))
        self.assertFalse(os.path.exists(os.path.join(target, "Items/stale.xml")))
        self.assertEqual(os.listdir(os.path.dirname(link)), [os.path.basename(link)])
        self.assertEqual(os.listdir(os.path.dirname(target)), [os.path.basename(target)])

    def test_build_through_a_link_in_localmods(self):
        self.build_through_link(os.path.join(self.game, "LocalMods", "MiningSonarPlus"),
                                os.path.join(self.tmp, "repo", "MiningSonarPlus"))

    def test_build_through_a_link_into_localmods(self):
        self.build_through_link(os.path.join(self.tmp, "repo", "MiningSonarPlus"),
                                os.path.join(self.game, "LocalMods", "MiningSonarPlus"))

    def test_out_holding_the_other_package(self):
        self.build()
        with self.assertRaises(SystemExit) as cm:
            self.build(visuals=True)
        self.assertIn(f"it holds the package 'Mining Sonar Plus', not {build.VISUALS_NAME!r}", str(cm.exception))
        self.assertEqual(ET.parse(os.path.join(self.out, "filelist.xml")).getroot().get("name"), "Mining Sonar Plus")

    def test_look_is_named_as_published_with_its_old_name_in_altnames(self):
        # The Workshop publishes the title without ':', and the game renames the package to it.
        self.build(visuals=True)
        filelist = ET.parse(os.path.join(self.out, "filelist.xml")).getroot()
        self.assertEqual((filelist.get("name"), filelist.get("altnames")),
                         ("Mining Sonar Plus O'Clock Look", "Mining Sonar Plus: O'Clock Look"))

    def test_old_package_that_cannot_be_removed_loses_its_filelist(self):
        self.build()
        output = io.StringIO()
        with mock.patch.object(build.shutil, "rmtree", side_effect=OSError("locked")), \
                contextlib.redirect_stdout(output):
            build.build(self.game, self.out)
        self.assertIn("was not fully removed: locked", output.getvalue())
        leftovers = [n for n in os.listdir(self.out_parent) if n != "MiningSonarPlus"]
        self.assertEqual(len(leftovers), 1, leftovers)
        self.assertTrue(leftovers[0].endswith(".old"), leftovers)
        self.assertEqual(sorted(os.listdir(os.path.join(self.out_parent, leftovers[0]))), ["Items", "Upgrades"])
        self.assertTrue(os.path.isfile(os.path.join(self.out, "filelist.xml")))

    def test_stranded_old_package_is_reported(self):
        self.build()
        real_rename = os.rename

        def rename(src, dst):
            if src.endswith(".old") or os.path.basename(src).startswith(".MiningSonarPlus.staging-"):
                if dst == os.path.realpath(self.out):
                    raise OSError("denied")
            return real_rename(src, dst)

        with mock.patch.object(build.os, "rename", side_effect=rename), self.assertRaises(SystemExit) as cm:
            self.build()
        self.assertIn("nor the old one back: the old package is at", str(cm.exception))
        self.assertIn(".old", str(cm.exception))

    def test_out_that_is_not_a_package(self):
        write(os.path.join(self.out, "notes.txt"), "keep me")
        with self.assertRaises(SystemExit) as cm:
            self.build()
        self.assertIn("has no filelist.xml", str(cm.exception))
        self.assertEqual(os.listdir(self.out), ["notes.txt"])

    # verify.py can fail.

    def test_verify_fails_on_wrong_planned_values(self):
        build.RANGE_SCALE = 3.0
        build.CHANGES = {k: {n: (3.0 if n.endswith("_scale") else v) for n, v in c.items()}
                         for k, c in self.saved["CHANGES"].items()}
        self.build()
        code, output = self.verify()
        self.assertEqual(code, 1)
        self.assertIn("navterminal: Sonar range is 30000.0, planned 15000.0", output)
        self.assertIn("sonartransducer: AITarget soundrange is 24000, planned 12000", output)

    def test_verify_fails_without_the_override_wrapper(self):
        self.build()
        path = os.path.join(self.out, "Items/Command/command.xml")
        root = ET.parse(path).getroot()
        override = root[0]
        root.remove(override)
        root.extend(list(override))
        ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)
        code, output = self.verify()
        self.assertEqual(code, 1)
        self.assertIn("is not inside an <override>", output)

    def test_verify_fails_on_louder_look_pings(self):
        self.build(visuals=True)
        path = os.path.join(self.out, "Items/Command/command.xml")
        with open(path, encoding="utf-8") as f:
            text = f.read()
        write(path, text.replace('range="6000.0"', 'range="10000.0"'))
        code, output = self.verify()
        self.assertEqual(code, 1)
        self.assertIn("far ping ranges ['10000.0', '10000.0'] differ from vanilla ['6000.0', '6000.0']", output)

    def test_verify_fails_on_a_look_file_outside_the_planned_roles(self):
        self.build(visuals=True)
        path = os.path.join(self.out, "Items/Tools/tools.xml")
        with open(path, encoding="utf-8") as f:
            text = f.read()
        write(path, text.replace("Content/Sounds/Damage/HitMetal5.ogg", "%ModDir%/Assets/handheldping.ogg"))
        code, output = self.verify()
        self.assertEqual(code, 1)
        self.assertIn("handheldsonar: look files swapped in outside the planned roles: ['Sound']", output)


class ExtrasBuildTest(GameTest):
    """--extras: extras/ copied as it is, through the same guards and staging swap as the base build."""

    def setUp(self):
        super().setUp()
        self.out = os.path.join(self.out_parent, "MiningSonarPlusExtras")

    def build(self, out=None, visuals=False):
        with contextlib.redirect_stdout(io.StringIO()):
            build.build_extras(self.game, out or self.out)

    def files(self, folder=None):
        return build.extras_files(folder or self.out)

    def test_extras_package_is_extras_with_a_stamped_filelist(self):
        self.build()
        self.assertEqual(self.files(), build.extras_files())
        for rel in self.files():
            if rel != "filelist.xml":
                with open(os.path.join(self.out, rel), "rb") as a, open(os.path.join(build.EXTRAS_DIR, rel), "rb") as b:
                    self.assertEqual(a.read(), b.read(), rel)
        filelist = ET.parse(os.path.join(self.out, "filelist.xml")).getroot()
        self.assertEqual((filelist.get("name"), filelist.get("altnames"), filelist.get("gameversion")),
                         ("Mining Sonar Plus LuaCs Extras", "Mining Sonar Plus: LuaCs Extras", "1.2.3.4"))
        self.assertEqual(os.listdir(self.out_parent), ["MiningSonarPlusExtras"], "no staging folder may be left")
        code, output = self.verify()
        self.assertEqual(code, 0, output)
        self.assertIn("extras package checked, 0 failures", output)

    def test_extras_rebuild_keeps_steamworkshopid_and_drops_stale_files(self):
        self.build()
        path = os.path.join(self.out, "filelist.xml")
        filelist = ET.parse(path).getroot()
        filelist.set("steamworkshopid", "2718281828")
        filelist.set("gameversion", "0.0.0.1")
        ET.ElementTree(filelist).write(path, encoding="utf-8", xml_declaration=True)
        write(os.path.join(self.out, "Lua/stale.lua"), "-- old")
        self.build()
        filelist = ET.parse(path).getroot()
        self.assertEqual((filelist.get("steamworkshopid"), filelist.get("gameversion")), ("2718281828", "1.2.3.4"))
        self.assertEqual(self.files(), build.extras_files())
        self.assertEqual(os.listdir(self.out_parent), ["MiningSonarPlusExtras"])

    def test_extras_failed_build_leaves_the_old_filelist(self):
        self.build()
        self.make_game(Content_ContentPackages_Vanillaxml=('gameversion="1.2.3.4"', 'gameversion=""'))
        with self.assertRaises(SystemExit) as cm:
            self.build()
        self.assertIn("No gameversion", str(cm.exception))
        filelist = ET.parse(os.path.join(self.out, "filelist.xml")).getroot()
        self.assertEqual(filelist.get("gameversion"), "1.2.3.4")
        self.assertEqual(self.files(), build.extras_files())
        self.assertEqual(os.listdir(self.out_parent), ["MiningSonarPlusExtras"])

    def test_extras_missing_gameversion_writes_nothing(self):
        self.make_game(Content_ContentPackages_Vanillaxml=('gameversion="1.2.3.4"', ""))
        self.assert_exits("No gameversion")

    def test_extras_out_inside_game_folder(self):
        for out in (os.path.join(self.game, "Content"), self.game, os.path.join(self.game, "LocalMods")):
            with self.subTest(out=out):
                with self.assertRaises(SystemExit) as cm:
                    self.build(out)
                self.assertIn("in or above the game folder", str(cm.exception))
        self.assertEqual(sorted(os.listdir(self.game)), ["Content"], "nothing may be written into the game")
        out = os.path.join(self.game, "LocalMods", "MiningSonarPlusExtras")
        self.build(out)
        self.assertTrue(os.path.isfile(os.path.join(out, "filelist.xml")))

    def test_extras_out_holding_another_package(self):
        base_out = os.path.join(self.out_parent, "MiningSonarPlus")
        with contextlib.redirect_stdout(io.StringIO()):
            build.build(self.game, base_out)
        with self.assertRaises(SystemExit) as cm:
            self.build(base_out)
        self.assertIn(f"it holds the package 'Mining Sonar Plus', not {build.EXTRAS_NAME!r}", str(cm.exception))
        self.assertEqual(ET.parse(os.path.join(base_out, "filelist.xml")).getroot().get("name"), "Mining Sonar Plus")

    def test_extras_out_that_is_not_a_package(self):
        write(os.path.join(self.out, "notes.txt"), "keep me")
        with self.assertRaises(SystemExit) as cm:
            self.build()
        self.assertIn("has no filelist.xml", str(cm.exception))
        self.assertEqual(os.listdir(self.out), ["notes.txt"])

    # verify.py on the extras can fail.

    def corrupt(self, rel, edit):
        path = os.path.join(self.out, rel)
        with open(path, "rb") as f:
            data = bytearray(f.read())
        edit(data)
        with open(path, "wb") as f:
            f.write(bytes(data))

    def assert_verify_fails(self, text):
        code, output = self.verify()
        self.assertEqual(code, 1, output)
        self.assertIn(text, output)

    def build_from_changed_extras(self, rel, edit):
        """Build from a copy of extras/ whose file rel is edit(bytes), as if committed that way: the
        build copies it faithfully, so only verify's own checks of that file can catch it."""
        extras = os.path.join(self.tmp, "extras")
        shutil.copytree(build.EXTRAS_DIR, extras)
        build.EXTRAS_DIR = extras
        path = os.path.join(extras, rel)
        with open(path, "rb") as f:
            data = f.read()
        with open(path, "wb") as f:
            f.write(edit(data))
        self.build()
        return self.verify()

    def test_extras_verify_fails_on_a_bad_png_crc(self):
        def flip_ihdr_crc(data):
            data = bytearray(data)
            data[29] ^= 0xFF  # IHDR: length 8..11, type 12..15, data 16..28, CRC 29..32
            return bytes(data)
        code, output = self.build_from_changed_extras("Assets/sonarOverlay_endzone.png", flip_ihdr_crc)
        self.assertEqual(code, 1, output)
        self.assertEqual(output.splitlines(), ["FAIL sonarOverlay_endzone.png: IHDR chunk at byte 8 has a bad CRC",
                                               "extras package checked, 1 failures"])

    def test_extras_verify_fails_on_an_image_stream_without_its_end(self):
        def drop_zlib_trailer(data):
            chunks = png_chunks(data)
            idat = b"".join(body for kind, body in chunks if kind == b"IDAT")[:-4]  # no Adler-32: every row, no end
            return (data[:8] + png_chunk(b"IHDR", chunks[0][1]) + png_chunk(b"IDAT", idat)
                    + png_chunk(b"IEND", b""))
        code, output = self.build_from_changed_extras("Assets/sonarOverlay_endzone.png", drop_zlib_trailer)
        self.assertEqual(code, 1, output)
        self.assertEqual(output.splitlines(), ["FAIL sonarOverlay_endzone.png: the image data stream is incomplete",
                                               "extras package checked, 1 failures"])

    def test_extras_verify_fails_on_a_drifted_version_end_to_end(self):
        code, output = self.build_from_changed_extras(
            "Lua/Autorun/init.lua", lambda data: data.replace(b'M.version = "1.0.0"', b'M.version = "1.0.1"'))
        self.assertEqual(code, 1, output)
        self.assertEqual(output.splitlines(), ["FAIL init.lua M.version is ['1.0.1'], tools/build.py has '1.0.0'",
                                               "extras package checked, 1 failures"])

    def test_extras_verify_fails_without_iend(self):
        self.build()
        self.corrupt("Assets/sonarOverlay_endzone.png", lambda data: data.__delitem__(slice(-12, None)))
        self.assert_verify_fails("sonarOverlay_endzone.png: no IEND chunk")

    def test_extras_verify_fails_on_a_short_image_stream(self):
        self.build()
        path = os.path.join(self.out, "Assets/sonarOverlay_endzone.png")
        with open(path, "rb") as f:
            data = f.read()
        chunks = png_chunks(data)
        idat = b"".join(body for kind, body in chunks if kind == b"IDAT")
        width = int.from_bytes(chunks[0][1][0:4], "big")
        rows = zlib.decompress(idat)[:(width * 4 + 1) * 1000]  # 1000 of 1024 rows, a complete stream
        out = (data[:8] + png_chunk(b"IHDR", chunks[0][1]) + png_chunk(b"IDAT", zlib.compress(rows))
               + png_chunk(b"IEND", b""))
        with open(path, "wb") as f:
            f.write(out)
        self.assert_verify_fails("sonarOverlay_endzone.png: the image data holds")

    def test_extras_verify_fails_on_an_untinted_variant(self):
        self.build()
        shutil.copyfile(os.path.join(build.REPO_DIR, "assets", "sonarOverlay.png"),
                        os.path.join(self.out, "Assets/sonarOverlay_endzone.png"))
        code, output = self.verify()
        self.assertEqual(code, 1, output)
        self.assertIn("sonarOverlay_endzone.png: ring pixel", output)
        self.assertIn("sonarOverlay_endzone.png: edge-glow pixel", output)
        self.assertIn("sonarOverlay_endzone.png: tick pixel", output)
        ramps = verify.python_ramps()
        base = verify.png_top_rows(os.path.join(build.REPO_DIR, "assets", "sonarOverlay.png"), verify.SAMPLE_ROWS)
        other = verify.png_top_rows(os.path.join(build.EXTRAS_DIR, "Assets", "sonarOverlay_coldcaverns.png"),
                                    verify.SAMPLE_ROWS)
        for rows in (base, other):
            failures = verify.check_mark_samples("sonarOverlay_endzone.png", "endzone", ramps, base, rows)
            self.assertTrue(any("edge-glow pixel" in f for f in failures), failures)
            self.assertTrue(any("tick pixel" in f for f in failures), failures)

    def test_extras_verify_fails_on_lua_constants_that_drifted(self):
        self.build()
        path = os.path.join(self.out, "Lua/Autorun/init.lua")
        with open(path, encoding="utf-8", newline="") as f:
            text = f.read()
        for old, new, message in (
                ('M.version = "1.0.0"', 'M.version = "1.0.1"', "init.lua M.version is ['1.0.1']"),
                ('local LOOK_PACKAGE = "Mining Sonar Plus O\'Clock Look"', 'local LOOK_PACKAGE = "Look"',
                 "init.lua LOOK_PACKAGE is ['Look']"),
                ('local LOOK_PACKAGE_LEGACY = "Mining Sonar Plus: O\'Clock Look"',
                 'local LOOK_PACKAGE_LEGACY = "Look"', "init.lua LOOK_PACKAGE_LEGACY is ['Look']"),
                ('package.Dir .. "/Assets/sonarOverlay.png"', 'package.Dir .. "/Assets/overlay.png"',
                 "init.lua the Look overlay path is ['Assets/overlay.png']")):
            with self.subTest(old=old):
                self.assertIn(old, text)
                write(path, text.replace(old, new))
                failures = verify.check_lua_constants(path)
                self.assertTrue(any(message in f for f in failures), failures)
        write(path, text)
        self.assertEqual(verify.check_lua_constants(path), [])


if __name__ == "__main__":
    unittest.main()
