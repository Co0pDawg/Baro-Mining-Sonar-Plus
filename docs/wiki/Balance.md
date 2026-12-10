# Balance: what changes compared with vanilla

Vanilla values are from Barotrauma 1.15.38.1. Distances are in game units, as the game's files
write them.

## Mining Sonar Plus (the base)

| What | Stat | Vanilla | This mod | Why |
|---|---|---|---|---|
| Nav terminal, shuttle nav terminal, sonar monitor | Sonar range | 10000 | 15000 (1.5x) | More reach for mining and scavenging |
| Same, and sonar transducer | How far monsters hear active pings | 8000 | 12000 (1.5x) | More reach costs more noise, in the same proportion |
| Handheld sonar | Sonar range | 6000 | 9000 (1.5x) | Same step as the terminals |
| Handheld sonar | How far monsters hear active pings | 6000 | 9000 (1.5x) | The noise follows its range |
| Five alien artifacts | Sonar size | 30 | 50 | A loose artifact is easier to see |
| Five alien artifacts | Blip size drawn from that | 3.0 | 5.0 | Follows from sonar size |
| Mineral Scanner upgrade | Submarine classes | Scout, Transport | All | So any crew can buy a way to find ore |
| Mineral Scanner upgrade | Base price | 2000 mk | 2000 mk | Unchanged |

**Why no free ore blips:** if ores and plants always showed on sonar, a fresh crew could find
everything without paying for a scanner.

## O'Clock Look

Looks and sounds only. Sonar ranges are the base mod's.

| What | Stat | Vanilla | This mod | Why |
|---|---|---|---|---|
| Sonar overlay | Image | Ring with small tick marks | Ring with hour numerals and new ticks | Easier to call out directions |
| Sonar blip | Shape | Soft glow | Soft-edged disc | Clearer contacts that still blend |
| Terminal and monitor ping | Sound | Vanilla pings | One new sound | The sound choice follows Super Mining Sonar |
| Terminal and monitor near ping | Volume | 1.0 (not set, the game default) | 0.3 | The new file is louder |
| Terminal and monitor far ping | Volume | 0.8 | 0.8 | Unchanged |
| Handheld ping | Sound and pitch | Vanilla ping, pitch x1.5 | New sound, no pitch change | The new sound has its own pitch |
| All pings | How far other players hear them | 1000 near, 6000 far (terminals); 1000 (handheld) | Same | Other crews hear you no farther than before |

## LuaCs Extras

These are new features. Vanilla has no equal, except where noted.

| Feature | Vanilla | This mod | Cost or limit |
|---|---|---|---|
| Plant Scanner upgrade | Nothing marks plants on sonar | Marks plant clusters in active mode | 1500 mk (the Mineral Scanner is 2000 mk), nav terminals (shuttle ones too) and sonar monitors only |
| Ore echoes | Ore gives no sonar echo; the Mineral Scanner shows markers only | Ore also flashes as a blip on your own pings | Needs a mineral scanner, switched on |
| Biome colours | Blue to green everywhere | One colour set per biome | Looks only |
| Biome border | No tint | O'Clock overlay tinted per biome | Looks only; needs the O'Clock Look |

## What does not change

- Ore and plant items, so mining, crafting and the economy are as in vanilla (or Home & Harbor).
- The handheld sonar's price, recipe, deconstruction and battery.
- Artifact value and deconstruction.
- Sonar power draw.
- Monsters themselves. Only how far they hear active pings from these sonars changes.

---

*Sources: `tools/build.py`, `extras/Lua/Autorun/init.lua`, `extras/Upgrades/PlantScanner.xml`; the
game's `Content/Items` and `Content/Upgrades/UpgradeModules.xml`. The default range of 10000,
the blip sizes, the default sound volume and which terminals take upgrades follow the game's
published [source code](https://github.com/FakeFishGames/Barotrauma).*
