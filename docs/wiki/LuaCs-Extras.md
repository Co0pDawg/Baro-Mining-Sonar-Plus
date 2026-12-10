# Mining Sonar Plus LuaCs Extras

Four extra sonar features. Each can be turned on or off. All are on by default.

## Setup

1. Each player needs
   [Lua For Barotrauma](https://steamcommunity.com/sharedfiles/filedetails/?id=2559634234)
   installed and enabled.
2. Enable this package. Its place in the Mods list does not matter.

It works with or without the base mod and the O'Clock Look. Only the border needs the Look.

In multiplayer, the server's mod list decides: the Extras run when you host with them enabled, or
join a server that lists them. The features are drawing on your own screen, so each player's own
settings apply.

## Biome colours

Sonar blips take the colours of the biome you are in. In an outpost, that is the biome of its
location. This works on every sonar, including the handheld.

| Biome | Blip colours | Biome id |
|---|---|---|
| Cold Caverns | blue-white | `coldcaverns` |
| Europan Ridge | green | `europanridge` |
| The Aphotic Plateau | sand | `theaphoticplateau` |
| The Great Sea | teal | `thegreatsea` |
| Hydrothermal Wastes | orange | `hydrothermalwastes` |
| The end zone | violet | `endzone` |

Only ordinary echoes change. Doors, disruption and long-range echoes keep vanilla colours. A biome
from another mod keeps vanilla colours unless you add a ramp for it (see [Settings](#settings)).

## Plant Scanner

A new upgrade that marks plant clusters on sonar, the way the Mineral Scanner marks ore.

**Get it:** in a campaign, at an outpost, upgrade store, **Monitors**. Base price 1500 mk. One
level, any submarine class.

**It applies to:** nav terminals, shuttle nav terminals and sonar monitors. Not the handheld
sonar.

**Use it:** set the sonar to active. There is no switch, and you do not need the Mineral Scanner.

- It finds Fiber Plant, Elastin Plant, Aquatic Poppy, Sea Yeast Shroom and Slime Bacteria.
- Markers appear within sonar range, and only inside the cone with directional ping.
- Hover over a marker to see the plant's name.
- A marker disappears when the whole cluster is harvested.
- No markers in passive mode, without power, or where vanilla would hide mineral markers (weak
  signal or disruption).

The upgrade works only while LuaCs runs the Extras and `plantScanner` is on. The store still sells
it otherwise, and then it marks nothing. Its store text says so.

## Ore echoes

While the **Mineral scanner** switch is on, your own active pings make ore flash as a strong blip
when the ping ring passes it. This includes mining-mission deposits.

- Works on any sonar with a mineral scanner, including the handheld. The handheld gives none while
  you are inside a sub, wreck or ruin.
- With directional ping, only ore inside the cone.
- Ore in a cargo hold or in someone's hands gives no echo.
- Passive mode never adds ore echoes.
- Scanner switch off: nothing changes.

## Biome border

With the [O'Clock Look](OClock-Look.md) enabled above the base, its ring, ticks, numerals and edge
glow take on the biome's colour. The six tinted overlays are drawn in advance from the default
colours, so your own blip colours do not change the border.

Without the Look, nothing changes. The vanilla overlay and other mods' overlays are never touched.

## Console commands

Open the console with **F3**.

| Command | What it does |
|---|---|
| `sonarextras` | Shows the state of all four features |
| `sonarextras <name> on` or `off` | Turns one feature on or off at once, and saves |
| `sonarextras reload` | Re-reads the settings file after you edit it |

The names are `biomeColours`, `plantScanner`, `oreEchoes` and `border`.

## Settings

Your settings are in `MiningSonarPlusExtras.json` in the game's save folder. By default that is
`%LocalAppData%\Daedalic Entertainment GmbH\Barotrauma`. The file is written on first run.

You can set your own blip colours under `ramps`. Use the biome id, then a list of colours from
faint echo to strong echo. Each colour is `[red, green, blue]`, 0 to 255, with an optional fourth
number for opacity.

```json
{
  "biomeColours": true, "plantScanner": true, "oreEchoes": true, "border": true,
  "ramps": {
    "coldcaverns": [[255, 0, 0], [0, 150, 205], [120, 220, 245], [235, 250, 255]]
  }
}
```

Save, then run `sonarextras reload`.

- Only add the biomes you change. The others follow the mod's defaults, including future updates.
- An empty list (`[]`) keeps vanilla colours in that biome.
- A ramp equal to the default is removed from the file.
- If the file cannot be read, the console says why, the defaults are used, and the file is left
  alone until you fix it.

The default ramps:

| Biome id | Faint | | | Strong |
|---|---|---|---|---|
| `coldcaverns` | 0, 60, 170 | 0, 150, 205 | 120, 220, 245 | 235, 250, 255 |
| `europanridge` | 10, 70, 35 | 30, 135, 60 | 115, 205, 95 | 228, 250, 215 |
| `theaphoticplateau` | 68, 48, 20 | 118, 94, 42 | 165, 148, 88 | 226, 218, 182 |
| `thegreatsea` | 0, 70, 95 | 0, 140, 135 | 45, 195, 115 | 230, 255, 240 |
| `hydrothermalwastes` | 105, 35, 8 | 180, 88, 22 | 238, 160, 60 | 255, 238, 200 |
| `endzone` | 45, 20, 115 | 100, 60, 185 | 175, 135, 238 | 242, 230, 255 |

## If a feature stops

- If a feature cannot start in your game or LuaCs version, the console names it once. The others
  still work.
- If a feature hits an error while you play, it stops for that session, puts back what it changed,
  and shows as stopped in `sonarextras`.

## Other Lua mods

Biome colours and ore echoes open two of the game's internal lists to Lua for the whole game
(`Color[]` and `List<SonarBlip>`). While the Extras run, another Lua mod reading one of those gets
the game's own object, counted from 0, instead of a table copy.

---

*Sources: `extras/Lua/Autorun/init.lua`, `extras/Upgrades/PlantScanner.xml`,
`extras/Texts/English.xml`, `tools/overlay.py`; plant and biome names from the game's files.*
