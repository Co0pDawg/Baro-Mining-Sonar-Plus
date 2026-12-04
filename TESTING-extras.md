# In-game test script: LuaCs Extras

Agents can't launch the game, so a person runs these checks. Mark each line **pass** or **fail** from your own run.

## Setup

1. Build and install: `python -I tools/build.py "<Barotrauma install dir>" --extras`, then copy `MiningSonarPlusExtras` into `<Barotrauma install>\LocalMods\MiningSonarPlusExtras`. In **Settings → Mods**, enable **Lua For Barotrauma**; enable **Mining Sonar Plus: LuaCs Extras** after the probes (with or without Mining Sonar Plus and the O'Clock Look).
2. Use a copy of a campaign save, or a new single-player campaign, on a sub with a navigation terminal. For checks 9 to 12 you need a sonar with a mineral scanner (buy **Mineral Scanner** in the Monitors upgrades, or in the sub editor set the sonar's **Has Mineral Scanner**). For checks 15 to 19 enable **Mining Sonar Plus** and **Mining Sonar Plus: O'Clock Look** (build it with `--look`), the Look **above** Mining Sonar Plus.
3. Open the console with **F3**. Useful commands: `sonarextras`, `cl_reloadlua` (reloads the Lua), `cl_lua <code>` (runs one line of Lua on the client).
4. Write down your save folder (Settings → Game → save path; by default `%LocalAppData%\Daedalic Entertainment GmbH\Barotrauma`).

## Probes (one minute, first)

These decide whether the features can work in your LuaCs version at all. Run them **before** enabling the extras: with **Lua For Barotrauma** enabled and **Mining Sonar Plus: LuaCs Extras disabled** (the extras register these types at load, which would hide the "before" results). Start a single-player round, stand at the navigation terminal, open the console.

| # | Do | Expect |
|---|---|---|
| P1 | ``cl_lua LuaUserData.MakeFieldAccessible(Descriptors["Barotrauma.Items.Components.Sonar"], "blipColorGradient") print(type(Components.Sonar.blipColorGradient[0]))`` | `table` (a copy: Color[] not registered yet). |
| P2 | ``cl_lua LuaUserData.RegisterType("Microsoft.Xna.Framework.Color[]") local a = Components.Sonar.blipColorGradient[0] print(type(a), a.Length)`` | No error; `userdata 5` (the game's own array). If RegisterType throws, biome colours cannot work. |
| P3 | ``cl_lua LuaUserData.MakeFieldAccessible(Descriptors["Barotrauma.Items.Components.Sonar"], "sonarBlips") print(type(Character.Controlled.SelectedItem.GetComponentString("Sonar").sonarBlips))`` | `table` (a copy: the list type not registered yet). |
| P4 | ``cl_lua LuaUserData.RegisterType("System.Collections.Generic.List`1[[Barotrauma.Items.Components.SonarBlip, Barotrauma]]") print(type(Character.Controlled.SelectedItem.GetComponentString("Sonar").sonarBlips))`` | No error; `userdata` (the live list). If RegisterType throws or this still prints `table`, ore echoes cannot work. |

Then quit to the main menu, enable **Mining Sonar Plus: LuaCs Extras** and restart the game before the checks below.

## Checks

| # | AC | Do | Expect |
|---|---|---|---|
| 0 | AC1, AC6 | Delete `MiningSonarPlusExtras.json` from the save folder if it exists. Start a round. Scroll through the console. | One line `[MiningSonarPlusExtras] loaded (v1.0.0): biomeColours on, plantScanner on, oreEchoes on, border on` with the O'Clock Look enabled; without it the line ends `border unavailable (... the O'Clock Look add-on is not enabled)`, after one `border unavailable:` line. No red lines mentioning `MiningSonarPlusExtras`. `MiningSonarPlusExtras.json` now exists in the save folder, and nothing new is in the mod's folder. |
| 1 | AC2 | Run `sonarextras`. | One line with the four states, as in the load line. |
| 2 | AC3 | Ping actively in each biome you can reach: Cold Caverns, Europan Ridge, The Aphotic Plateau, The Great Sea, Hydrothermal Wastes, and the end-game zone (biome id `endzone`). | Blips take that biome's colours: blue-white (Cold Caverns), green (Europan Ridge), sand-brown (Aphotic Plateau), teal-green (Great Sea), orange (Hydrothermal Wastes), violet (End zone). Doors, disruption and long-range echoes keep their vanilla colours. |
| 3 | AC3 | In an outpost, and in a level whose biome is not in the ramps (e.g. a mod biome). | An outpost uses its location's biome colours; an unlisted biome shows vanilla blue-to-green blips. |
| 4 | AC3 | End a round with biome colours showing. Then open the **Submarine Editor**, test a sub with a nav terminal and ping. Then start the next round in another biome. | The editor shows vanilla blue-to-green blips (the colours were restored at round end). The next round shows its own biome's colours. |
| 5 | AC2, AC3 | In a level, run `sonarextras biomeColours off`, ping, then `sonarextras biomeColours on`, ping. | Off: vanilla colours at once. On: biome colours again. `MiningSonarPlusExtras.json` shows `"biomeColours": false`, then `true`. |
| 6 | AC2 | Edit the current biome's ramp in `MiningSonarPlusExtras.json` (e.g. make the first colour `[255, 0, 0]`), save, run `sonarextras reload`, ping. | The faintest blips are red. Put the ramp back and reload. |
| 7 | AC3 | With biome colours showing, run `cl_reloadlua`, then `sonarextras biomeColours off`. | Blips return to true vanilla colours (the reload restored them first; the mod did not save its own ramp as "vanilla"). |
| 8 | AC4 | In an outpost, open the upgrade store's **Monitors** category. | **Plant Scanner** is listed, 1500 mk, one level, with the Mineral Scanner icon, on any submarine class. Buy it. |
| 9 | AC4 | Next level, at the nav terminal with the Plant Scanner, switch the sonar to **Active**. | Mineral-style markers at plant clusters within sonar range (label = the plant's name on mouse-over). With directional ping, only clusters inside the cone. In **Passive** mode or with the terminal unpowered: no plant markers. A sub **without** the upgrade shows none. |
| 10 | AC4 | Harvest every plant of one marked cluster. Run `sonarextras plantScanner off`, then `on`. | The harvested cluster's marker disappears. Off: no plant markers; on: they return. The Mineral Scanner switch is not needed for any of this. |
| 11 | AC5 | Mineral Scanner on, sonar Active, ping near ore. | Ores outside the sub flash as strong blips as the ping ring passes them. Ore in your cargo hold or carried by someone gives no echo. With directional ping, only ores in the cone. In a mining mission, the target deposit echoes too. |
| 12 | AC5 | Turn the Mineral Scanner switch off, ping; then `sonarextras oreEchoes off` with the scanner on, ping. | Scanner off: no ore echoes (vanilla). oreEchoes off: no ore echoes, mineral markers still shown. Passive mode (sound pings around monsters) never adds ore echoes. |
| 13 | AC6 | Only if a probe failed: start a round. | The console names the unavailable feature with a reason, once; the other features still work. No repeated error lines while playing. |
| 14 | AC1, AC7 | Host a server with LuaCs and the extras enabled; a second player joins with LuaCs. Both ping. Then join a server that does not list the extras. | Both players see the features (each player's own settings apply). On the server without it: no `[MiningSonarPlusExtras]` load line and vanilla sonar. |
| 15 | BT4 | With the O'Clock Look above Mining Sonar Plus, look at the nav terminal's sonar (and a handheld sonar) in each biome you can reach. | The o'clock ring, ticks, numerals and edge glow are tinted: pale cyan (Cold Caverns), green (Europan Ridge), sand (Aphotic Plateau), sea-green (Great Sea), amber (Hydrothermal Wastes), lilac (End zone). The overlay sits exactly where the untinted one did (same size, centred, numerals on the same spots). An outpost takes its location's biome tint (as check 3); a level whose biome has no variant (e.g. a mod biome): the plain brass overlay. |
| 16 | BT4 | End a round with the tinted border showing, then open the **Submarine Editor** and test a sub with a nav terminal. Start the next round in another biome. | Editor: the plain brass O'Clock overlay. Next round: that biome's tint. |
| 17 | BT4 | In a level, run `sonarextras border off`, then `sonarextras border on`. | Off: the plain brass overlay at once, and `MiningSonarPlusExtras.json` shows `"border": false`. On: the biome tint again. |
| 18 | BT4 | Disable the O'Clock Look (keep Mining Sonar Plus and the extras), restart, start a round. Then run `cl_reloadlua` with the Look enabled and the tint showing. | Without the Look: the vanilla sonar overlay, untinted; the console has one `border unavailable: ... the O'Clock Look add-on is not enabled` line, and the load line says so; the other three features are on. After `cl_reloadlua`: the tint comes back once the round's poll runs, with no `[LUA ERROR]`. |
| 19 | BT4 | With the tint showing, deconstruct or sell a tinted handheld sonar (or spawn one mid-round with `spawnitem handheldsonar` and remove it). Keep watching the nav terminal, then play the next round in the same biome. | The new handheld sonar gets the tint within a moment. The nav terminal keeps its tinted overlay when the handheld sonar is removed, and next round as well. No `[LUA ERROR]` and no `border stopped` line. |

Report the results in the PR, or to the orchestrator, as `# pass/fail note`.
