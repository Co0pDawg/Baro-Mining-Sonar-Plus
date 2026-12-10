# Mining Sonar Plus O'Clock Look

An optional add-on that changes how the sonar looks and sounds. It does not change how it plays.

![The O'Clock Look preview](../workshop/previews/oclock-look.png)

## Setup

Enable it **together with** Mining Sonar Plus, and place it **above** the base. See
[Load order](Load-Order.md). There are no keys, commands or settings.

## What changes

It applies to the nav terminal, shuttle nav terminal, sonar monitor and handheld sonar,
including their wrecked and transducer-linked versions.

### Overlay

The twelve hour numerals sit around the sonar ring. There is a longer tick at each half hour and
a short tick on each side of every numeral. Use them to call out directions: "contact at three
o'clock". The ring and edge glow line up with the vanilla frame.

### Blips

A soft-edged disc, between vanilla's soft glow and a hard dot. The game still colours each blip by
echo strength, so the vanilla blue-to-green colours stay.

### Ping sounds

- The nav terminals and sonar monitor get one new ping sound. The near ping plays at 0.3 volume,
  because the new sound file is louder.
- The handheld sonar gets its own new ping. It drops vanilla's raised pitch.

**Other players hear your pings from no farther than in vanilla.** Monsters are a different
matter: the range changes from the [base mod](Mining-Sonar-Plus.md) still apply.

## With the LuaCs Extras

The [LuaCs Extras](LuaCs-Extras.md) can tint the o'clock ring, ticks, numerals and glow to match
the biome you are in.

## Limits

The legacy nav terminal and sonar monitor keep the vanilla look.

## Credits

- The o'clock overlay idea follows Triiodine's
  [o'Clock Radar](https://steamcommunity.com/sharedfiles/filedetails/?id=2651474931). No files
  from it are included.
- Both ping sounds were used before in LeDoux's
  [Super Mining Sonar](https://steamcommunity.com/sharedfiles/filedetails/?id=2151428187).
- Full sound and font credits: [CREDITS.md](../../CREDITS.md).

---

*Sources: `tools/build.py`, `tools/overlay.py`, `tools/blip.py`; the game's `Content/Items`.*
