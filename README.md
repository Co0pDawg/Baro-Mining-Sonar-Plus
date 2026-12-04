# Mining Sonar Plus

A Barotrauma mod that makes sonar more useful for mining and scavenging, without handing a
fresh crew every ore on the map:

| Change | Value | Vanilla |
|---|---|---|
| Mineral Scanner upgrade (Monitors, 2000 mk) | buyable on every submarine class | Scout and Transport only |
| Artifacts (5) show larger on sonar | `sonarsize="50"` | 30 |
| Nav terminal, shuttle nav terminal, sonar monitor range | 15000 (1.5x) | 10000 |
| How far monsters hear those terminals' active pings | 12000 (1.5x) | 8000 |
| Handheld sonar range | 9000 | 6000 |

Ores and plants are **not** given always-on sonar blips. You find them with the vanilla mineral
scanner: buy the upgrade for your sub's sonar, or carry a handheld sonar. Ore and plant items are
not overridden at all, so the mod stays clear of the Home & Harbor economy.

Nothing else changes. Works with or without the Home & Harbor DLC.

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
```

The package is written to `MiningSonarPlus/`. Copy that folder to `<Barotrauma>/LocalMods/` and
enable it in the Mods menu. Disable any other mod that overrides the same items.

## O'Clock Look add-on

`--look` builds `MiningSonarPlusLook/`, an optional add-on that changes how the nav terminal,
shuttle nav terminal, sonar monitor and handheld sonar look and sound. Gameplay is identical to
the base mod.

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
  does not need the Mineral Scanner.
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
others still work. The load line lists which are active.

Biome colours register the CLR type `Microsoft.Xna.Framework.Color[]` with LuaCs. That is
process-wide: while the extras run, any other LuaCs mod that reads a `Color[]` gets 0-based
userdata instead of a 1-based table.

### Settings

Each player's settings are in `MiningSonarPlusExtras.json` in the game's save folder, written
on first run. Change them with the console command:

```
sonarextras                                  # show the four states
sonarextras <biomeColours|plantScanner|oreEchoes|border> <on|off>   # apply at once and save
sonarextras reload                           # re-read the file and reapply the colours
```

The file also holds the biome ramps: per biome id, four colours from faint to strong echo, each
`[r, g, b]` or `[r, g, b, a]` from 0 to 255.

```json
{
  "biomeColours": true, "plantScanner": true, "oreEchoes": true, "border": true,
  "ramps": {
    "coldcaverns": [[0, 60, 170], [0, 150, 205], [120, 220, 245], [235, 250, 255]],
    "...": "europanridge, theaphoticplateau, thegreatsea, hydrothermalwastes, endzone"
  }
}
```

Missing keys and biomes are filled from the defaults. An empty list (`[]`) keeps vanilla
colours in that biome, and a ramp for another biome id (e.g. a mod's) adds it. If the file
cannot be read, the defaults are used for the session and the file is left alone (commands
then do not save until you fix it and run `sonarextras reload`).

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
