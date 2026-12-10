# Load order

## The order

In the game, open **Mods** and arrange the list like this. **Higher in the list wins.**

| Position | Package | Does its position matter? |
|---|---|---|
| Top | Mining Sonar Plus LuaCs Extras | No. This is just a tidy place for it |
| Middle | Mining Sonar Plus O'Clock Look | **Yes. It must be above the base** |
| Bottom | Mining Sonar Plus | **Yes. It must be below the Look** |

You only need the packages you want. The base on its own can sit anywhere.

## Why

When two packages replace the same item, the game uses the copy from the **higher** package and
ignores the other one. It does not blend them.

- The base and the Look both replace the same four items: the nav terminal, shuttle nav terminal,
  sonar monitor and handheld sonar.
- The Look's copies already include the base's range changes. They differ only in the overlay,
  blip and ping sounds.
- So with the Look on top you get everything: the new look **and** the base's changes.
- With the base on top, its plain copies win. The Look then does nothing.

The base also changes things the Look does not: artifacts, sonar transducers and the Mineral
Scanner upgrade. That is why the Look needs the base enabled with it.

The Extras replace no items at all, so no package can hide them and they hide nothing.

## If something looks wrong

| What you see | Likely cause | Fix |
|---|---|---|
| Vanilla overlay and ping sounds, although the Look is enabled | The Look is below the base | Move the Look above the base |
| The overlay is never tinted, and the console says `border unavailable` | The Look is not enabled, or its name was changed | Enable the Look. Keep its name `Mining Sonar Plus O'Clock Look` |
| The overlay is never tinted, but the console says `border on` | The Look is below the base | Move the Look above the base |
| The Look works, but artifacts and transducers are vanilla, and not every sub can buy the Mineral Scanner | The base is not enabled | Enable the base, below the Look |
| None of the Extras' features | Lua For Barotrauma is not enabled | Enable it. In multiplayer, the server must list the Extras |
| The Plant Scanner is on sale but marks nothing | LuaCs is not running the Extras, or `plantScanner` is off | See [LuaCs Extras](LuaCs-Extras.md) |
| Another mod's sonar shows instead | That mod replaces the same items and is higher | Disable it |

---

*Sources: `tools/build.py` (which items each package replaces), `extras/Lua/Autorun/init.lua`
(how the border finds the Look).*
