# Mining Sonar Plus (the base mod)

No new items, keys or commands. You use sonar as you always have. These things are different.
For the numbers side by side, see [Balance](Balance.md).

## Longer sonar range

The nav terminal, shuttle nav terminal, sonar monitor and handheld sonar all reach **1.5 times**
as far as in vanilla.

What that means in play:

- The sonar screen is the same size but covers more water, so things on it look smaller. Zoom in
  as usual.
- Mineral Scanner markers reach the new range too.
- **Monsters hear you from farther away.** More reach costs more noise. This covers the nav
  terminals, sonar monitor, sonar transducers and handheld sonar when pinging actively.

## Mineral Scanner for every submarine

In vanilla only Scout and Transport class subs can buy the **Mineral Scanner**. Now every class
can.

**Get it:** in a campaign, at an outpost, open the upgrade store and choose **Monitors**. The base
price is 2000 mk. There is one level.

**It applies to:** nav terminals, shuttle nav terminals and sonar monitors. The handheld sonar
already has a mineral scanner built in, in vanilla too.

**Use it:** turn on the **Mineral scanner** switch on the sonar and set the sonar to active.

- It marks ore that is still attached to the rock, within sonar range.
- With directional ping, it marks only ore inside the cone.
- Hover over a marker to see the ore's name.
- It marks **ore only, never plants**. For plants, see the Plant Scanner in the
  [LuaCs Extras](LuaCs-Extras.md).

Ores and plants get **no** always-on sonar blips. You pay for the scanner or carry a handheld
sonar.

## Handheld sonar

The item itself is vanilla's, apart from its range.

| | |
|---|---|
| Buy | At outpost stores. Base price 150 mk; the price varies by store |
| Craft | Fabricator, Mechanical 30: 1 FPGA Circuit and 1 Plastic |
| Power | 1 Battery Cell or Fulgurium Battery Cell |
| Deconstruct | 1 Copper and 2 Plastic |
| Use | Hold or equip it. It has the same active and passive modes, and its own mineral scanner |

While you are inside a sub, wreck or ruin, it shows no ore markers.

## Bigger artifact echoes

These five artifacts are drawn with a bigger blip on sonar:

- Sky Alien Artifact
- Thermal Alien Artifact
- Faraday Alien Artifact
- Nasonov Alien Artifact
- Psychosis Alien Artifact

An artifact gives a sonar echo only when it is **out in open water**. Inside a sub, wreck or ruin
it gives none. That is vanilla's rule and the mod keeps it. The blip is not brighter, only bigger
and scattered a little wider.

Artifacts are found in alien ruins, as before. Their value and what they deconstruct into are
unchanged.

## Other versions of these items

These get the same changes:

- wrecked nav terminals and wrecked sonar transducers
- the transducer-linked sonar monitor
- the special psychosis artifact variants

## Limits

The legacy nav terminal and sonar monitor have no identifier, so no mod can replace them. They
keep vanilla range.

## After a game update

The mod's items are copied from the current game's own files, with only these changes applied. It
needs rebuilding after a game update. Until then, its copies may lack the game's newest fixes to
these items.

---

*Sources: `tools/build.py`; the game's `Content/Items`, `Content/Upgrades/UpgradeModules.xml` and
`Content/Texts/English`. How markers and echoes behave comes from the game's published source,
[`Sonar.cs`](https://github.com/FakeFishGames/Barotrauma), which can differ from your installed
version.*
