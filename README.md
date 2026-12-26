# Mining Sonar Plus

Sonar that is more useful for mining and scavenging, without handing a fresh crew every ore on the map. Longer sonar range, a Mineral Scanner upgrade for every submarine class, and bigger artifact echoes.

<!-- screenshot: docs/images/mining-sonar-plus.png (in-game, added later) -->

## Get it

Three packages, all on the Steam Workshop:

- [Mining Sonar Plus](https://steamcommunity.com/sharedfiles/filedetails/?id=3852996696): the base mod.
- [Mining Sonar Plus O'Clock Look](https://steamcommunity.com/sharedfiles/filedetails/?id=3852997151): optional add-on, a new sonar look and sound. Needs the base mod.
- [Mining Sonar Plus LuaCs Extras](https://steamcommunity.com/sharedfiles/filedetails/?id=3852997685): optional add-on with four extra sonar features. Needs Lua For Barotrauma.

Requirements:

- Barotrauma 1.15.34.1.
- The Home & Harbor DLC is not required; the mod works with or without it.
- The LuaCs Extras need [Lua For Barotrauma](https://steamcommunity.com/sharedfiles/filedetails/?id=2559634234) enabled on each player's game.

To install from this repo instead, build the package (see [For developers](#for-developers)) and copy the package folder to `<Barotrauma>/LocalMods/`, then enable it in the Mods menu. Disable any other mod that overrides the same items.

### Load order

The top of the game's Mods list wins. From the top:

1. **Mining Sonar Plus LuaCs Extras**: optional, any position. Needs Lua For Barotrauma.
2. **Mining Sonar Plus O'Clock Look**: optional, must sit above Mining Sonar Plus.
3. **Mining Sonar Plus**: the base. The O'Clock Look needs it.

## What it does

Base mod:

- The Mineral Scanner upgrade (Monitors, 2000 mk) can be bought on every submarine class, not only Scout and Transport.
- The five alien artifacts show larger on sonar.
- The nav terminal, shuttle nav terminal and sonar monitor reach 1.5x as far, and the handheld sonar reaches 1.5x as far. Monsters hear those pings 1.5x as far too.
- Ores and plants are not given always-on sonar blips. You find ores with the Mineral Scanner (buy the upgrade for your sub's sonar, or carry a handheld sonar). The Mineral Scanner does not mark plants; the LuaCs Extras add a Plant Scanner for that.
- Ore and plant items are not changed, so the Home & Harbor economy is left alone. Nothing else changes.

O'Clock Look add-on (optional): the sonar gets an o'clock overlay, new soft-edged blips and new ping sounds. Gameplay is identical to the base mod.

LuaCs Extras (optional), four features you can each turn on or off:

- **Biome colours:** sonar blips take the colours of the biome you are in.
- **Plant Scanner:** a new upgrade in the Monitors store (1500 mk, any submarine class) that marks plant clusters in active mode, the way the Mineral Scanner marks ore.
- **Ore echoes:** with the Mineral Scanner switch on, your own active pings make ores outside the sub flash as strong blips when the ring passes them.
- **Biome border:** with the O'Clock Look enabled, the overlay's ring, ticks and numerals take on the biome's colour.

Settings and the `sonarextras` console command are in [docs/wiki/LuaCs-Extras.md](docs/wiki/LuaCs-Extras.md) and [docs/development.md](docs/development.md). The full player wiki is in [docs/wiki/](docs/wiki/Home.md): [load order](docs/wiki/Load-Order.md), [the base mod](docs/wiki/Mining-Sonar-Plus.md), [the O'Clock Look](docs/wiki/OClock-Look.md), [the LuaCs Extras](docs/wiki/LuaCs-Extras.md) and [balance against vanilla](docs/wiki/Balance.md).

## Testing status

- The Lua logic of the LuaCs Extras has offline tests that run on a plain Lua interpreter against stubbed game objects that follow LuaCs; they do not run under MoonSharp, the Lua engine LuaCs uses.
- The packages were boot-tested before they went on the Workshop. They have not been play-tested in game; the in-game checks for the Extras are in [TESTING-extras.md](TESTING-extras.md).
- Multiplayer has not been tested. In multiplayer the Extras follow the server's mod list; see the [wiki](docs/wiki/Home.md).

## Known issues

- The legacy nav terminal and sonar monitor (`Content/Items/Legacy/legacycommand.xml`) have no identifier, so they cannot be overridden: they keep vanilla behaviour and the vanilla look.

## Credits

See [CREDITS.md](CREDITS.md).

## For developers

The repo ships no item data: `tools/build.py` reads the installed game's current vanilla items and writes the packages. Build instructions, how the O'Clock Look and the LuaCs Extras are built, and the Extras' settings file are in [docs/development.md](docs/development.md). Workshop publishing steps are in [docs/workshop/](docs/workshop/PUBLISHING.md).

```
python -I tools/build.py "<Barotrauma install dir>"
python -I tests/verify.py "<Barotrauma install dir>"
python -I tests/test_build.py
lua tests/run_extras_tests.lua
```

## License

The code and the overlay and blip art are MIT licensed, see [LICENSE](LICENSE). The ping sounds are third-party recordings with their own terms, listed in [CREDITS.md](CREDITS.md). The generated packages contain item data copied from the installed game and are not part of this repository.

<sub>🤖 Generated with [Claude Code](https://claude.com/claude-code), built with [Orc-istration](https://github.com/Co0pDawg/Orc-istration) 🧌 in [Orca ADE](https://github.com/stablyai/orca) 🐋</sub>
