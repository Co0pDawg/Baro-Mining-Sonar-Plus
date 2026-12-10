# Mining Sonar Plus

A Barotrauma mod that makes sonar more useful for mining and scavenging, without handing a
fresh crew every ore on the map:

| Change | Value | Vanilla |
|---|---|---|
| Mineral Scanner upgrade (Monitors, 2000 mk) | buyable on every submarine class | Scout and Transport only |
| Artifacts (5) show larger on sonar | `sonarsize="50"` | 30 |
| Nav terminal, shuttle nav terminal, sonar monitor range | 15000 (1.5x) | 10000 |
| How far monsters hear those terminals' and sonar transducers' active pings | 12000 (1.5x) | 8000 |
| Handheld sonar range | 9000 (1.5x) | 6000 |
| How far monsters hear the handheld sonar's pings (it follows the handheld's range) | 9000 | 6000 |

Ranges are 1.5x the installed game's own values, read at build time. Variants of these items
(the wrecked nav terminals and transducer, the transducer-linked sonar monitor, the psychosis
artifact variants) inherit the changes.

Ores and plants are **not** given always-on sonar blips. You find ores with the vanilla mineral
scanner: buy the upgrade for your sub's sonar, or carry a handheld sonar. The mineral scanner does
not mark plants; the LuaCs Extras add a Plant Scanner for that. Ore and plant items are not
overridden at all, so the mod stays clear of the Home & Harbor economy.

Nothing else changes. Works with or without the Home & Harbor DLC.

## Documentation

The player wiki is in [docs/wiki/](docs/wiki/Home.md): [load order](docs/wiki/Load-Order.md),
[the base mod](docs/wiki/Mining-Sonar-Plus.md), [the O'Clock Look](docs/wiki/OClock-Look.md),
[the LuaCs Extras](docs/wiki/LuaCs-Extras.md) and [balance against vanilla](docs/wiki/Balance.md).

## Limits

- The legacy nav terminal and sonar monitor (`Content/Items/Legacy/legacycommand.xml`) have no
  identifier, so they cannot be overridden: they keep vanilla behaviour and the vanilla look.

## Load order

The top of the game's Mods list wins. From the top:

1. **Mining Sonar Plus LuaCs Extras**: optional, any position. Needs Lua For Barotrauma.
2. **Mining Sonar Plus O'Clock Look**: optional, must sit above Mining Sonar Plus.
3. **Mining Sonar Plus**: the base. The O'Clock Look needs it.

The Steam Workshop pages and publishing steps are in [docs/workshop/](docs/workshop/PUBLISHING.md).

## Why it is generated

Barotrauma's `<override>` replaces a whole item, so an override copied by hand goes stale with
every game update. Old mining-sonar mods built for 1.0.x drop the biome ore tags
(`cavernsore`, `ridgeore`, ...) that the Home & Harbor economy uses, which logs
`Failed to modify resource "goods_mining"` and stops outposts stocking ores. They also drop newer
artifact behaviour and the handheld sonar's break effect.

This repo ships no item data. `tools/build.py` reads the installed game's current vanilla items
and applies only the changes above, so it stays correct after an update: rebuild and republish.

## Build

Requires Python 3.9+.

```
python -I tools/build.py "<Barotrauma install dir>"
python -I tests/verify.py "<Barotrauma install dir>"
python -I tests/test_build.py                      # unit tests on fake game folders, no install needed
```

The package is written to `MiningSonarPlus/`. Copy that folder to `<Barotrauma>/LocalMods/` and
enable it in the Mods menu. Disable any other mod that overrides the same items.

`--out DIR` writes the package somewhere else. To keep publishing to the same Workshop item, build
straight into the published folder (for example `--out "<Barotrauma>/LocalMods/MiningSonarPlus"`):
the build keeps every attribute of an existing `filelist.xml` that it does not set itself, such as
`steamworkshopid`. Other paths inside the game folder are refused. The `--look` and `--extras`
builds below follow the same rules.

The build reads every input first, writes the package into a staging folder next to the output,
and replaces the output only when it succeeds. A failed build leaves the previous package as it
was, and a rebuild leaves no stale files. An existing output folder must be empty or hold the same
package (its `filelist.xml` has the same name), since it is replaced as a whole; building the base
mod into the Look's folder, or the other way round, is refused. If the output is a link (a
junction or symlink), the link is kept and the folder it points to is replaced.

## O'Clock Look add-on

`--look` builds `MiningSonarPlusLook/`, an optional add-on that changes how the nav terminal,
shuttle nav terminal, sonar monitor and handheld sonar look and sound. Gameplay is identical to
the base mod: only the overlay, blip and ping sound files change. Every ping keeps its vanilla
range, so other crews hear it no farther than in vanilla. The terminals' near ping plays at 0.3
volume to match the louder file, and the handheld ping drops vanilla's pitch shift, since the new
sound has its own pitch.

- **O'clock overlay:** `assets/sonarOverlay.png`, drawn by `tools/overlay.py` (numerals in Oswald
  Bold read from the game's `Content/Fonts`).
- **Blips:** `assets/sonarBlip.png`, a soft-edged disc drawn by
  `tools/blip.py` (a flat core with a feathered edge, between vanilla's soft glow and a hard disc). The game still colours each blip by echo strength, so the vanilla blue-to-green
  colours stay.
- **Ping sounds:** `assets/navping.ogg` and `assets/handheldping.ogg` (see `CREDITS.md`).

Enable it **together with** Mining Sonar Plus and place it **above** Mining Sonar Plus in the
mod list. Both override the same sonar items and the higher package wins, so below the base mod
the add-on does nothing.

```
python tools/overlay.py "<Barotrauma install dir>"   # redraw the overlay (needs Pillow)
python tools/blip.py                                 # redraw the blip (needs Pillow)
python -I tools/build.py "<Barotrauma install dir>" --look
python -I tests/verify.py "<Barotrauma install dir>" MiningSonarPlusLook
```

## LuaCs Extras

`--extras` builds `MiningSonarPlusExtras/`, an optional package with four sonar features. It
needs [Lua For Barotrauma](https://steamcommunity.com/sharedfiles/filedetails/?id=2559634234)
(LuaCs) enabled on **each player's** game. It works with or without Mining Sonar Plus and the
O'Clock Look, in any order: it overrides no items and no vanilla upgrade.

- **Biome colours:** sonar blips take the colours of the biome you are in (blue-white in Cold
  Caverns, green in Europan Ridge, sand in the Aphotic Plateau, teal in the Great Sea, orange in
  the Hydrothermal Wastes, violet in the end zone). Only ordinary echoes change; doors,
  disruption and long-range echoes keep vanilla colours, and so does a biome with no ramp. The
  colours return to vanilla when a round ends, when the feature is turned off and when LuaCs
  stops.
- **Plant Scanner:** a new upgrade in the Monitors store (1500 mk, any submarine class). A sonar
  with it marks plant clusters in active mode, the way the Mineral Scanner marks ore: within
  sonar range, inside the cone when pinging directionally, labelled with the plant's name. It
  does not need the Mineral Scanner. The markers are drawn by the extras' Lua, so the upgrade
  works only while LuaCs runs the extras and the `plantScanner` feature is on; the store still
  sells it otherwise, and then it marks nothing (its store text says so).
- **Ore echoes:** while the Mineral Scanner switch is on, your own active pings make ores
  outside the sub (mining-mission deposits too) flash as strong blips when the ring passes
  them. Ore in a hold or in someone's hands gives no echo. With the scanner off nothing changes.
- **Biome border:** with the O'Clock Look add-on enabled (above Mining Sonar Plus), the o'clock
  ring, ticks, numerals and edge glow take on the biome's colour: each is mixed 55% toward the
  third colour of the biome's default ramp. The tinted overlays are pre-rendered
  (`extras/Assets/sonarOverlay_<biome>.png`), so a custom ramp in the settings does not change
  them. Vanilla's and other mods' overlays are never touched: without the O'Clock Look nothing
  changes and the load line reports the border unavailable. A biome with no variant keeps the
  plain overlay. The overlay returns to the
  O'Clock Look's own when a round ends, when the feature is turned off and when LuaCs stops.

The Lua is in `Lua/Autorun`, so LuaCs runs it only while the package is enabled. In
multiplayer the server's mod list decides: it runs when you host with the package enabled or
join a server that lists it. The features are client-side drawing, and each player's own
settings apply.

If a feature cannot start in your game or LuaCs version, the console names it once and the
others still work. The load line lists which are active. A feature that hits an error while
playing stops for the rest of the session with one console line, puts back what it changed
(vanilla colours, the plain overlay), and `sonarextras` then shows it as stopped.

Biome colours register the CLR type `Microsoft.Xna.Framework.Color[]` with LuaCs, and ore
echoes register `List<SonarBlip>`. That is process-wide: while the extras run, any other LuaCs
mod that reads a `Color[]` or a `List<SonarBlip>` gets the game's own object as userdata
(0-based, and a list it can `Add` to) instead of a 1-based table copy.

### Limits

- Plant markers have no per-sonar on/off switch like the Mineral Scanner's: every sonar with the
  Plant Scanner upgrade shows them in active mode. The only switch is the global
  `sonarextras plantScanner off`.

### Settings

Each player's settings are in `MiningSonarPlusExtras.json` in the game's save folder, written
on first run. They hold the four toggles and the blip colour ramps; the border tints are
pre-rendered from the default ramps, so a custom ramp changes the blips but does not re-tint the
border. Change the toggles with the console command; each `on`/`off` takes effect at once and
saves the file:

```
sonarextras                                  # show the four states
sonarextras <biomeColours|plantScanner|oreEchoes|border> <on|off>   # apply at once and save
sonarextras reload                           # re-read the file after editing it, and reapply
```

The file holds only the ramps you change, under `ramps`: per biome id (any case), colours from
faint to strong echo, each `[r, g, b]` or `[r, g, b, a]` from 0 to 255 (out-of-range values are
clamped). A biome without an entry uses the built-in default ramp, so an update to the defaults
reaches you unless you changed that biome (the defaults are `DEFAULT_RAMPS` in
`extras/Lua/Autorun/init.lua`). To change one, add it, save and run `sonarextras reload`:

```json
{
  "biomeColours": true, "plantScanner": true, "oreEchoes": true, "border": true,
  "ramps": {
    "coldcaverns": [[255, 0, 0], [0, 150, 205], [120, 220, 245], [235, 250, 255]]
  }
}
```

A ramp equal to its biome's default is dropped when the file is read, and the file is then
rewritten once without it: settings files written before this change, which saved every
default ramp, follow the defaults from then on. If a biome id appears in more than one
spelling (e.g. `coldcaverns` and `ColdCaverns`), the ramp that differs from the default is
kept, and each other spelling is dropped with one console line.
An empty list (`[]`) keeps vanilla colours in that biome, and a ramp for another biome id (e.g.
a mod's) adds it. A ramp that is not a list of colours is replaced by the default ramp (vanilla
for a biome with none), and a toggle that is not `true` or `false` by its default, each with one
console line. If the file cannot be read, the console says why, the defaults are used for the
session and the file is left alone (commands then do not save until you fix it and run
`sonarextras reload`).

```
python tools/overlay.py "<Barotrauma install dir>" --biomes   # redraw the border variants (needs Pillow)
python -I tools/build.py "<Barotrauma install dir>" --extras
python -I tests/verify.py "<Barotrauma install dir>" MiningSonarPlusExtras
lua tests/run_extras_tests.lua
```

In-game checks: `TESTING-extras.md`.

## Credits

See `CREDITS.md`.

## License

The code and the overlay and blip art are MIT licensed, see [LICENSE](LICENSE). The ping sounds are third-party recordings with their own terms, listed in [CREDITS.md](CREDITS.md). The generated packages contain item data copied from the installed game and are not part of this repository.
