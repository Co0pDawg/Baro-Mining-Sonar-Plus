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

## Credits

See `CREDITS.md`.

## License

The code and the overlay and blip art are MIT licensed, see [LICENSE](LICENSE). The ping sounds are third-party recordings with their own terms, listed in [CREDITS.md](CREDITS.md). The generated packages contain item data copied from the installed game and are not part of this repository.
