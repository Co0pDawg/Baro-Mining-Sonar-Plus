# Publishing to the Steam Workshop

The in-game steps for Barotrauma 1.15.34.1. Three packages, published in this order:

| Package (filelist `name` = Workshop title) | LocalMods folder | Page | Preview |
|---|---|---|---|
| `Mining Sonar Plus` | `MiningSonarPlus` | `mining-sonar-plus.bbcode` | `previews/mining-sonar-plus.png` |
| `Mining Sonar Plus O'Clock Look` | `MiningSonarPlusLook` | `oclock-look.bbcode` | `previews/oclock-look.png` |
| `Mining Sonar Plus LuaCs Extras` | `MiningSonarPlusExtras` | `luacs-extras.bbcode` | `previews/luacs-extras.png` |

All three were `modversion` 1.0.0 at the first release. UI names in quotes are the game's English texts, cited as
`EnglishVanilla.xml:<line>` (in `<Barotrauma>/Content/Texts/English/`). Names marked *(Steam)* are Steam's
own web pages, not game texts. Steps that name no line number name a UI element only.

## Load order (the same on every page)

The top of the game's Mods list wins. From the top:

1. `Mining Sonar Plus LuaCs Extras`: optional, any position (it overrides no items). Needs Lua For
   Barotrauma (Workshop id 2559634234) enabled.
2. `Mining Sonar Plus O'Clock Look`: optional, must sit above Mining Sonar Plus. It overrides the same four
   sonar items as the base, so below it the Look does nothing.
3. `Mining Sonar Plus`: the base. The Look needs it.

## Before you start

- [ ] Cooper's in-game test of all three passes (done in daily play). Don't upload before it does.
- [x] Fill in the two credit links in all three `.bbcode` files: replace `<super mining sonar link>` with the
  Workshop URL of LeDoux's Super Mining Sonar and `<oclock radar link>` with Triiodine's o'Clock Radar
  (`https://steamcommunity.com/sharedfiles/filedetails/?id=<id>`). Their ids were not in the repo, the
  handoffs or the installed Workshop mods when this was written, so look them up rather than guess.
- [ ] The preview images are 512x512 and under 1 MB (the game refuses a larger file:
  `EnglishVanilla.xml:230`). `python tools/preview.py "<Barotrauma install dir>"` redraws them (needs Pillow).
- [ ] Build each package straight into its LocalMods folder (this replaces any old copy completely):

  ```
  python -I tools/build.py "<Barotrauma install dir>" --out "<Barotrauma install dir>/LocalMods/MiningSonarPlus"
  python -I tools/build.py "<Barotrauma install dir>" --look --out "<Barotrauma install dir>/LocalMods/MiningSonarPlusLook"
  python -I tools/build.py "<Barotrauma install dir>" --extras --out "<Barotrauma install dir>/LocalMods/MiningSonarPlusExtras"
  ```

  On 2026-12-08 a fresh build of all three was identical to the LocalMods copies. After the rename to the
  published titles, a rebuild also adds `altnames` (the old colon name) to the Look and Extras filelists and
  brings the Extras' new `init.lua`.

### Two things the publish button does to the filelist

- **The Title becomes the package name.** The Title box starts with the package name, and the published
  copy's filelist gets `name` = the Title, without any `:` (the game strips it: the first publish turned
  `Mining Sonar Plus: O'Clock Look` into `Mining Sonar Plus O'Clock Look`). The package names in the table
  above are those published titles, so leave each Title as it is. This matters more here than usual:
  - The LuaCs Extras find the O'Clock Look by its exact name, `Mining Sonar Plus O'Clock Look`, or its old
    name `Mining Sonar Plus: O'Clock Look` (`extras/Lua/Autorun/init.lua`, `LOOK_PACKAGE` and
    `LOOK_PACKAGE_LEGACY`). With any other title, the biome border is silently unavailable.
  - The Look and Extras filelists carry the old colon names in `altnames`.
  - `tools/build.py` refuses to rebuild into a folder whose filelist has a different `name`.
- **The LocalMods filelist is rewritten.** After a publish the game saves the LocalMods filelist again with
  the new `steamworkshopid`. The rewrite can drop XML comments and set `gameversion` to the running game.

### Where the Workshop ids live

The base and the Look have no filelist in the repo (they are generated), so the ids stay in the LocalMods
filelists. The Extras' repo filelist (`extras/filelist.xml`) has no `steamworkshopid` either, on purpose: an
id set there would replace the one in LocalMods on every build. Every later build with `--out "<Barotrauma>/LocalMods/<folder>"` keeps an existing
`steamworkshopid` (`kept_filelist_attributes` in `tools/build.py`; tested in `tests/test_build.py`). Don't
build into the repo's default output and copy it over LocalMods: that copy has no id, and the game would
publish a new Workshop item instead of updating this one. Write the three ids in the table at the end of
this file, so a lost LocalMods folder can get its id back.

## 1. Publish the base first, as Hidden

1. Main menu: "Mods" (`settingstab.mods`, `EnglishVanilla.xml:177`).
2. The "Publish" tab (`workshopmenutab.publish`, `EnglishVanilla.xml:277`).
3. Under "Not published" (`EnglishVanilla.xml:285`), select **Mining Sonar Plus**.

## 2. Fill in the form

| Field | Text key | Value |
|---|---|---|
| "Preview Image", "Browse..." | `EnglishVanilla.xml:205-206` | `docs/workshop/previews/mining-sonar-plus.png` |
| "Title" | `EnglishVanilla.xml:201` | Leave it: `Mining Sonar Plus` |
| "Description" | `EnglishVanilla.xml:202` | Paste all of `docs/workshop/mining-sonar-plus.bbcode` |
| "Mod version" | `EnglishVanilla.xml:283` | Check it reads `1.0.0`, the filelist's `modversion` |
| "Change note" | `EnglishVanilla.xml:211` | `First release.` (the repo has no CHANGELOG.md yet) |
| "Tags" | `EnglishVanilla.xml:203`, `240`, `9474-9475` | "Item", "Gameplay mechanics", "QOL" |
| "Visibility" | `EnglishVanilla.xml:259`, `263` | "Hidden" |

Tags must come from the game's list (`EnglishVanilla.xml:239-248`, `9467-9480`). Leave "Client-side" off:
the base and the Look override items, so the server and every player need them, and the Extras follow the
server's mod list.

Then press "Publish item" (`EnglishVanilla.xml:215`). On success the game says "... is now available in the
Steam Workshop!" (`EnglishVanilla.xml:227`). If the item needs the Workshop legal agreement, the game opens
it in the Steam overlay; accept it.

## 3. Record the Workshop id

Open `<Barotrauma>/LocalMods/MiningSonarPlus/filelist.xml`, check it now has a `steamworkshopid="..."`
attribute, and write the id in the table at the end of this file. Change nothing else.

## 4. Publish the add-ons

1. In `oclock-look.bbcode` and `luacs-extras.bbcode`, replace `<base link>` with the base page's URL
   (`https://steamcommunity.com/sharedfiles/filedetails/?id=<base id>`).
2. Publish **Mining Sonar Plus O'Clock Look** as in steps 1 and 2, with its own preview and description,
   "Hidden", Change note `First release.`, Tags "Art", "Item" (`EnglishVanilla.xml:240-241`). Leave the
   Title exactly `Mining Sonar Plus O'Clock Look`.
3. Replace `<look link>` in `luacs-extras.bbcode` with the Look's URL. Publish
   **Mining Sonar Plus LuaCs Extras** the same way, "Hidden", Change note `First release.`, Tags
   "Gameplay mechanics", "QOL" (`EnglishVanilla.xml:9474-9475`).
4. Record both ids as in step 3 (`MiningSonarPlusLook/filelist.xml`, `MiningSonarPlusExtras/filelist.xml`).
5. On each add-on's Steam page, use "Add/Remove Required Items" *(Steam)*:
   - **O'Clock Look**: add **Mining Sonar Plus** (the base). Below or without it the Look does nothing.
   - **LuaCs Extras**: add **Lua For Barotrauma** (Workshop id 2559634234). Don't add the base: the Extras
     work without it.

## 5. Commit the filled-in links

Pages only link to packages published before them (the base and the Look name the later add-ons in bold,
without a link), so no page needs editing after it is published. Check that no `<... link>` placeholder is
left in any of the three files, then commit the filled-in links and the Workshop ids table, so a later update
pastes the finished pages.

## 6. Subscribe test

1. "Mods", then "Installed mods" (`EnglishVanilla.xml:275`). Disable the three LocalMods copies first.
2. The game downloads and installs each Workshop copy right after its publish, so the three should already
   be listed. Subscribe to a Hidden item on Steam only if it is missing (the owner can see Hidden items).
3. Enable, from the top: the Extras, the Look, the base. Enable Lua For Barotrauma too.
4. Start a round and open the console (F3). Check:
   - the load line `[MiningSonarPlusExtras] loaded (v1.0.3): biomeColours on, plantScanner on, oreEchoes on, border on`
     (`border on` proves the Look's title matched);
   - the nav terminal shows the o'clock overlay, tinted to the biome;
   - the Monitors upgrades list both **Mineral Scanner** and **Plant Scanner**.
5. Disable the Workshop copies and enable the LocalMods copies again for development.

## 7. Switch to Public

Set each item's visibility to Public on its Steam page *(Steam)*, or in the game: "Publish" tab, select the
item under "Published" (`EnglishVanilla.xml:284`), "Visibility" "Public" (`EnglishVanilla.xml:261`), then
"Update" (`EnglishVanilla.xml:314`). Publish the base first, so the add-ons' required item is visible.

Then, the same day, send the two notes in [notify-authors.md](notify-authors.md).

## 8. Mod Support Bot

Give Mod Support Bot the three Workshop links.

## 9. Updating later

1. After a game update, or a change to the repo, rebuild each package into its LocalMods folder with the
   commands under "Before you start". The `steamworkshopid` stays. Check it with the table below.
2. For a code change, bump the version in all three places to the same number: `MOD_VERSION` in
   `tools/build.py`, `modversion` in `extras/filelist.xml` and `M.version` in
   `extras/Lua/Autorun/init.lua` (`tests/verify.py` fails if they differ). Keep it above every published
   version: the published Look and Extras were at 1.0.2 while the repo still built 1.0.0, so a rebuild would
   have lowered them. The repo is now at 1.0.3.
3. "Mods", "Publish" tab, select the item under "Published". Check "Mod version": the game adds 1 to the last
   number when the version equals the Workshop copy's. Write a change note and press "Update"
   (`EnglishVanilla.xml:314`).

## Workshop ids

| Package | `steamworkshopid` |
|---|---|
| Mining Sonar Plus | 3852996696 |
| Mining Sonar Plus O'Clock Look | 3852997151 |
| Mining Sonar Plus LuaCs Extras | 3852997685 |
