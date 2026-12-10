# Mining Sonar Plus wiki

Mining Sonar Plus makes sonar more useful for mining and scavenging in Barotrauma. It does not
hand a fresh crew every ore on the map.

## The three packages

| Package | What you get | Needs |
|---|---|---|
| [Mining Sonar Plus](https://steamcommunity.com/sharedfiles/filedetails/?id=3852996696) (the base) | Longer sonar range, a Mineral Scanner upgrade for every submarine class, bigger artifact echoes | Nothing |
| [Mining Sonar Plus O'Clock Look](https://steamcommunity.com/sharedfiles/filedetails/?id=3852997151) | An o'clock sonar overlay, new blips and new ping sounds | The base, placed below the Look |
| [Mining Sonar Plus LuaCs Extras](https://steamcommunity.com/sharedfiles/filedetails/?id=3852997685) | Biome colours, a Plant Scanner upgrade, ore echoes, a biome-tinted border | [Lua For Barotrauma](https://steamcommunity.com/sharedfiles/filedetails/?id=2559634234) |

## Load order, in short

In the game's Mods list, the **top wins**. Put them in this order, from the top:

1. Mining Sonar Plus LuaCs Extras
2. Mining Sonar Plus O'Clock Look
3. Mining Sonar Plus

The one rule that matters: **the Look goes above the base.** [Load order](Load-Order.md) says why.

## Pages

- [Load order](Load-Order.md): the order, why, and what goes wrong otherwise
- [Mining Sonar Plus](Mining-Sonar-Plus.md): the base mod
- [O'Clock Look](OClock-Look.md): the overlay, blips and sounds
- [LuaCs Extras](LuaCs-Extras.md): the four extra features, their settings and commands
- [Balance](Balance.md): every change beside the vanilla value

## Multiplayer and compatibility

- Base and Look: the server and every player need the same mods in the same order. The game offers
  to download them when you join.
- Extras: the server's mod list decides. Each player who wants the features also needs Lua For
  Barotrauma enabled.
- Home & Harbor works with the mod but is not required.
- Disable other mods that change the same things: the nav terminal, shuttle nav terminal, sonar
  monitor, sonar transducer, handheld sonar, the five alien artifacts or the Mineral Scanner
  upgrade.
- Ore and plant items are not changed, so the Home & Harbor ore economy is left alone.

## Credits

- The sonar range and mining-sonar ideas follow LeDoux's
  [Super Mining Sonar](https://steamcommunity.com/sharedfiles/filedetails/?id=2151428187).
- The o'clock overlay idea follows Triiodine's
  [o'Clock Radar](https://steamcommunity.com/sharedfiles/filedetails/?id=2651474931).
- No files from either mod are included.

This is not an updated copy of either mod, so these pages compare with vanilla only. Sound and
font credits are in [CREDITS.md](../../CREDITS.md).
