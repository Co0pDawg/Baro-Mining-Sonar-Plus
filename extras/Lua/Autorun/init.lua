-- Mining Sonar Plus: LuaCs Extras. Four sonar features, each switched on or off with the console
-- command `sonarextras`:
--   biomeColours  sonar blips take the colours of the biome the level is in
--   plantScanner  the Plant Scanner upgrade marks plant clusters on the sonar, like mineral markers
--   oreEchoes     with the Mineral Scanner on, ores give strong echoes on your own pings
--   border        the O'Clock Look overlay is tinted to the biome (pre-rendered in Assets/)
--
-- Lua/Autorun (STANDARDS.md): LuaCs runs this only while the package is enabled. In multiplayer the
-- server's mod list decides, and every player who wants the features needs LuaCs enabled.
-- Everything is client-side drawing, so the server process does nothing with this script.

if not CLIENT then return end

local MOD_DIR = ... -- LuaCs passes this package's directory to each Autorun script

MiningSonarPlusExtras = {}
local M = MiningSonarPlusExtras
M.name = "[MiningSonarPlusExtras]"
M.version = "1.0.0"

function M.Log(message)
    print(M.name .. " " .. message)
end

local SONAR = "Barotrauma.Items.Components.Sonar"
local SONAR_BLIP = "Barotrauma.Items.Components.SonarBlip"
-- Private collections reach Lua as table copies unless their CLR type is registered; edits to a
-- copy do nothing in game. Registered, an array indexes from 0 and a list has Add.
local COLOR_ARRAY = "Microsoft.Xna.Framework.Color[]"
local SONAR_BLIP_LIST = "System.Collections.Generic.List`1[[Barotrauma.Items.Components.SonarBlip, Barotrauma]]"
local PLANT_SCANNER_UPGRADE = "enableplantscanner"
local FEATURES = { "biomeColours", "plantScanner", "oreEchoes", "border" }
local POLL_FRAMES = 20 -- check the loaded level every 20 frames (3 times a second at 60 fps)
local ECHO_SCALE = 2.0 -- blip size of an ore echo (vanilla items: SonarSize * 0.1)
local ECHO_JITTER = 20.0 -- world units an ore echo is scattered by, as vanilla scatters item echoes

-- Biome ramps, faint to strong echo: {r, g, b} or {r, g, b, a}. They fill the Default blip ramp
-- from index 1 (index 0 stays transparent black). tools/overlay.py renders the border variants
-- from a copy of these (tests/verify.py fails if the two differ).
local DEFAULT_RAMPS = {
    coldcaverns = { { 0, 60, 170 }, { 0, 150, 205 }, { 120, 220, 245 }, { 235, 250, 255 } },
    europanridge = { { 10, 70, 35 }, { 30, 135, 60 }, { 115, 205, 95 }, { 228, 250, 215 } },
    theaphoticplateau = { { 68, 48, 20 }, { 118, 94, 42 }, { 165, 148, 88 }, { 226, 218, 182 } },
    thegreatsea = { { 0, 70, 95 }, { 0, 140, 135 }, { 45, 195, 115 }, { 230, 255, 240 } },
    hydrothermalwastes = { { 105, 35, 8 }, { 180, 88, 22 }, { 238, 160, 60 }, { 255, 238, 200 } },
    endzone = { { 45, 20, 115 }, { 100, 60, 185 }, { 175, 135, 238 }, { 242, 230, 255 } },
}

-- Settings ----------------------------------------------------------------------------------------

local function default_settings()
    local ramps = {}
    for biome, ramp in pairs(DEFAULT_RAMPS) do
        local copy = {}
        for i, colour in ipairs(ramp) do
            copy[i] = { colour[1], colour[2], colour[3] }
        end
        ramps[biome] = copy
    end
    return { biomeColours = true, plantScanner = true, oreEchoes = true, border = true, ramps = ramps }
end

function M.SettingsPath()
    return Game.SaveFolder .. "/MiningSonarPlusExtras.json"
end

local function write_settings()
    local path = M.SettingsPath()
    local ok, err = pcall(function() File.Write(path, json.serialize(M.Settings)) end)
    if not ok then
        M.Log("could not write " .. path .. ": " .. tostring(err))
    end
    return ok
end

-- Missing keys (and missing biomes under `ramps`) are filled from the defaults. An unreadable file
-- gives the defaults for this session and is never written over, so a typo does not lose the ramps.
function M.LoadSettings()
    local defaults = default_settings()
    local path = M.SettingsPath()
    local exists_ok, exists = pcall(function() return File.Exists(path) end)
    if exists_ok and exists then
        local ok, loaded = pcall(function() return json.parse(File.Read(path)) end)
        if not ok or type(loaded) ~= "table" then
            M.Log("could not read " .. path .. ", using the defaults for this session (the file is left as it is).")
            M.Settings = defaults
            M.SettingsReadable = false
            return
        end
        for key, value in pairs(defaults) do
            if type(loaded[key]) ~= type(value) then
                loaded[key] = value
            end
        end
        for biome, ramp in pairs(defaults.ramps) do
            if loaded.ramps[biome] == nil then
                loaded.ramps[biome] = ramp
            end
        end
        M.Settings = loaded
        M.SettingsReadable = true
        return
    end
    M.Settings = defaults
    M.SettingsReadable = true
    write_settings() -- first run; a failed write leaves the defaults in memory
end

M.LoadSettings()

-- Features ----------------------------------------------------------------------------------------

-- name -> { ready = prerequisites passed, reason = why not, failed = stopped after a runtime error }
local features = {}

local function is_active(name)
    local feature = features[name]
    return feature ~= nil and feature.ready and not feature.failed and M.Settings[name] == true
end

local function describe(name)
    local feature = features[name]
    if not feature.ready then return name .. " unavailable (" .. feature.reason .. ")" end
    if feature.failed then return name .. " stopped after an error" end
    return name .. (M.Settings[name] == true and " on" or " off")
end

local function states()
    local parts = {}
    for _, name in ipairs(FEATURES) do
        parts[#parts + 1] = describe(name)
    end
    return table.concat(parts, ", ")
end

-- Runs a feature's prerequisites; a failure disables only that feature, with one line naming it.
local function setup(name, prerequisites)
    local ok, err = pcall(prerequisites)
    if ok then
        features[name] = { ready = true }
    else
        features[name] = { ready = false, reason = tostring(err) }
        M.Log(name .. " unavailable: " .. tostring(err))
    end
end

local on_feature_failed = {}

-- The first runtime error in a feature logs once and stops that feature for the session.
local function fail(name, err)
    local feature = features[name]
    if feature.failed then return end
    feature.failed = true
    M.Log(name .. " stopped after an error: " .. tostring(err))
    if on_feature_failed[name] then pcall(on_feature_failed[name]) end
end

-- Wraps a per-frame or per-ping callback. It returns nothing, so a patch never replaces a result.
local function guarded(name, callback)
    return function(instance, ptable)
        if not is_active(name) then return end
        local ok, err = pcall(callback, instance, ptable)
        if not ok then fail(name, err) end
    end
end

local function sonar_descriptor()
    return Descriptors[SONAR]
end

-- The loaded level ----------------------------------------------------------------------------------

M.LevelKey = nil -- biome and seed of the loaded level, nil without a level
M.Biome = nil
local round_over = false -- set at round end: colours stay vanilla until a round starts or the level changes
local caches = {} -- per-level lists, rebuilt when the level changes and at each round start and end
local level_warned = false

local function read_level()
    local level = Level.Loaded
    if level == nil or level.Generating then return nil, nil end
    local data = level.LevelData
    local biome = string.lower(data.Biome.Identifier.Value)
    return biome .. "|" .. tostring(data.Seed), biome
end

local function update_level()
    local ok, key, biome = pcall(read_level)
    if not ok then
        if not level_warned then
            level_warned = true
            M.Log("could not read the loaded level: " .. tostring(key))
        end
        key, biome = nil, nil
    end
    if key ~= M.LevelKey then
        M.LevelKey, M.Biome = key, biome
        caches = {}
        round_over = false
    end
end

-- Returns this level's list for `kind`, building it once per level.
local function level_cache(kind, build)
    if M.LevelKey == nil then return nil end
    local cache = caches[kind]
    if cache == nil then
        cache = build()
        caches[kind] = cache
    end
    return cache
end

-- Resource clusters with at least one item tagged `tag`, as vanilla gathers mineral clusters
-- (sonar_client.cs, MineralClusters).
local function find_clusters(tag)
    local level = Level.Loaded
    local clusters = {}
    local function add(cluster)
        local resources = cluster.Resources
        if resources == nil then return end
        local entries, has_tag = {}, false
        local sum_x, sum_y = 0, 0
        for _, item in ipairs(resources) do
            local pos = item.WorldPosition
            sum_x, sum_y = sum_x + pos.X, sum_y + pos.Y
            entries[#entries + 1] = { item = item, holdable = item.GetComponentString("Holdable") }
            if not item.Removed and item.HasTag(tag) then has_tag = true end
        end
        if not has_tag then return end
        clusters[#clusters + 1] = {
            entries = entries,
            center = Vector2(sum_x / #entries, sum_y / #entries),
            marker_id = "mspextras.cluster" .. (#clusters + 1),
        }
    end
    for _, point in ipairs(level.PathPoints) do
        for _, cluster in ipairs(point.ClusterLocations) do
            add(cluster)
        end
    end
    for _, cluster in ipairs(level.AbyssResources) do
        add(cluster)
    end
    return clusters
end

-- Biome colours -----------------------------------------------------------------------------------

local default_ramp -- the live Color[] for BlipType.Default
local original_colours = {} -- its vanilla colours, saved once at load
local applied_biome = nil -- biome whose ramp is in the array, nil while vanilla
local ramp_warned = {}

local function restore_colours()
    if applied_biome == nil then return end
    for i = 0, default_ramp.Length - 1 do
        default_ramp[i] = original_colours[i]
    end
    applied_biome = nil
end

-- A ramp is a list of colours {r, g, b} or {r, g, b, a}, 0 to 255. An empty list keeps vanilla.
local function parse_ramp(ramp)
    if type(ramp) ~= "table" then return nil end
    local colours = {}
    for i, colour in ipairs(ramp) do
        if type(colour) ~= "table" then return nil end
        local rgba = {}
        for j = 1, 4 do
            local value = colour[j]
            if value == nil and j == 4 then value = 255 end
            if type(value) ~= "number" then return nil end
            rgba[j] = math.max(0, math.min(255, math.floor(value + 0.5)))
        end
        colours[i] = rgba
    end
    return colours
end

local function ramp_for(biome)
    local ramp = M.Settings.ramps[biome]
    if ramp == nil then return nil end
    local colours = parse_ramp(ramp)
    if colours ~= nil then return colours end
    if not ramp_warned[biome] then
        ramp_warned[biome] = true
        M.Log("the " .. biome .. " ramp in " .. M.SettingsPath() .. " is not a list of [r, g, b] colours; "
            .. (DEFAULT_RAMPS[biome] and "using the default ramp." or "using vanilla colours."))
    end
    return parse_ramp(DEFAULT_RAMPS[biome])
end

local function apply_colours(biome)
    if applied_biome == biome then return end
    local colours = ramp_for(biome)
    if colours == nil or #colours == 0 then
        restore_colours()
        return
    end
    for i = 1, default_ramp.Length - 1 do
        local c = colours[i]
        if c ~= nil then
            default_ramp[i] = Color(c[1], c[2], c[3], c[4])
        else
            default_ramp[i] = original_colours[i]
        end
    end
    applied_biome = biome
end

local function refresh_colours()
    if not is_active("biomeColours") or M.Biome == nil or round_over then
        restore_colours()
    else
        apply_colours(M.Biome)
    end
end

local function refresh_colours_guarded()
    if not features.biomeColours.ready or features.biomeColours.failed then return end
    local ok, err = pcall(refresh_colours)
    if not ok then fail("biomeColours", err) end
end

on_feature_failed.biomeColours = function()
    for i = 0, default_ramp.Length - 1 do
        default_ramp[i] = original_colours[i]
    end
    applied_biome = nil
end

setup("biomeColours", function()
    LuaUserData.MakeFieldAccessible(sonar_descriptor(), "blipColorGradient")
    LuaUserData.RegisterType(COLOR_ARRAY)
    local blip_type = LuaUserData.CreateEnumTable("Barotrauma.Items.Components.Sonar+BlipType")
    local ramp = Components.Sonar.blipColorGradient[blip_type.Default]
    -- A table copy has no Length: the array type did not register, so edits would do nothing.
    if ramp == nil or type(ramp.Length) ~= "number" then
        error("the blip colours are a copy, not the game's array (Color[] did not register)")
    end
    for i = 0, ramp.Length - 1 do
        original_colours[i] = ramp[i]
    end
    default_ramp = ramp
end)

-- Plant Scanner -----------------------------------------------------------------------------------

local sonar_mode, plant_upgrade, plant_tag, mineral_icon
local disruption_warned = false

-- Vanilla hides a mineral marker in a disrupted direction. The list holds value tuples, which may
-- not be readable from Lua; then markers ignore disruption (logged once) rather than stopping.
local function is_disrupted(sonar, pos, transducer)
    local ok, result = pcall(function()
        local dx, dy = pos.X - transducer.X, pos.Y - transducer.Y
        local length = math.sqrt(dx * dx + dy * dy)
        if length == 0 then return false end
        dx, dy = dx / length, dy / length
        for _, disruption in ipairs(sonar.disruptedDirections) do
            local dir = disruption.Item1
            if dx * dir.X + dy * dir.Y > 1.0 - disruption.Item2 then return true end
        end
        return false
    end)
    if ok then return result end
    if not disruption_warned then
        disruption_warned = true
        M.Log("plantScanner: could not read sonar disruption, plant markers ignore it: " .. tostring(result))
    end
    return false
end

-- The first plant of a cluster still there: not removed, attached to the wall or without a Holdable.
local function first_present(cluster)
    for _, entry in ipairs(cluster.entries) do
        local item = entry.item
        if not item.Removed and (entry.holdable == nil or entry.holdable.Attached) then
            return item
        end
    end
    return nil
end

-- After Sonar.DrawSonar: the same gate, visibility check and marker drawing as vanilla's mineral
-- markers (sonar_client.cs, DrawSonar), with the plant scanner upgrade in place of the mineral scanner.
local function draw_plant_markers(sonar, ptable)
    if Game.GameSession == nil then return end
    local item = sonar.Item
    if not item.HasUpgrade(plant_upgrade) then return end
    if sonar.CurrentMode ~= sonar_mode.Active or not sonar.HasPower then return end
    if item.CurrentHull ~= nil and sonar.DetectSubmarineWalls then return end
    local warning = sonar.signalWarningText
    if warning ~= nil and warning.Visible then return end -- weak signal: vanilla draws no markers
    local clusters = level_cache("plants", function() return find_clusters(plant_tag) end)
    if clusters == nil or #clusters == 0 then return end

    local transducer = sonar.GetTransducerPos()
    if item.Submarine ~= nil and not sonar.DetectSubmarineWalls then
        local offset = sonar.DisplayOffset
        transducer = Vector2(transducer.X + offset.X, transducer.Y + offset.Y)
    end
    local sprite_batch = ptable["spriteBatch"]
    local scale, center, radius = sonar.DisplayScale, sonar.center, sonar.DisplayRadius * 0.95
    for _, cluster in ipairs(clusters) do
        local plant = first_present(cluster)
        if plant ~= nil and sonar.CheckResourceMarkerVisibility(cluster.center, transducer)
            and not is_disrupted(sonar, cluster.center, transducer) then
            sonar.DrawMarker(sprite_batch, plant.Name, mineral_icon, cluster.marker_id,
                cluster.center, transducer, scale, center, radius, true)
        end
    end
end

setup("plantScanner", function()
    local descriptor = sonar_descriptor()
    LuaUserData.MakeFieldAccessible(descriptor, "center")
    LuaUserData.MakeFieldAccessible(descriptor, "signalWarningText")
    LuaUserData.MakeMethodAccessible(descriptor, "GetTransducerPos")
    LuaUserData.MakeMethodAccessible(descriptor, "CheckResourceMarkerVisibility")
    LuaUserData.MakeMethodAccessible(descriptor, "DrawMarker")
    pcall(function() LuaUserData.MakeFieldAccessible(descriptor, "disruptedDirections") end)
    sonar_mode = LuaUserData.CreateEnumTable("Barotrauma.Items.Components.Sonar+Mode")
    plant_upgrade = Identifier(PLANT_SCANNER_UPGRADE)
    plant_tag = Identifier("plant")
    mineral_icon = Identifier("mineral")
    Hook.Patch("MiningSonarPlusExtras.plantMarkers", SONAR, "DrawSonar",
        { "Microsoft.Xna.Framework.Graphics.SpriteBatch", "Microsoft.Xna.Framework.Rectangle" },
        guarded("plantScanner", draw_plant_markers), Hook.HookMethodType.After)
end)

-- Ore echoes ----------------------------------------------------------------------------------------

local SonarBlip, blip_type_default, ore_tag
local mission_ores_warned = false

-- A CLR collection read from Lua: an IList arrives as a 1-based table copy, any other IEnumerable
-- (such as a dictionary's ValueCollection) as MoonSharp's iterator, called until it returns nil.
local function each_value(collection, fn)
    if type(collection) == "table" then
        for _, value in ipairs(collection) do fn(value) end
    else
        for value in collection do fn(value) end
    end
end

-- Mining-mission ores are placed outside the level's cluster lists; vanilla adds them from each
-- MineralMission's SpawnedResources (sonar_client.cs, MineralClusters).
local function add_mission_ores(ores)
    local session = Game.GameSession
    if session == nil then return end
    each_value(session.Missions, function(mission)
        if not LuaUserData.IsTargetType(mission, "Barotrauma.MineralMission") then return end
        each_value(mission.SpawnedResources, function(resources)
            each_value(resources, function(item)
                if item.HasTag(ore_tag) then ores[#ores + 1] = item end
            end)
        end)
    end)
end

local function find_ores()
    local ores = {}
    for _, cluster in ipairs(find_clusters(ore_tag)) do
        for _, entry in ipairs(cluster.entries) do
            if entry.item.HasTag(ore_tag) then ores[#ores + 1] = entry.item end
        end
    end
    -- A failure here skips only the mission ores; the level's own ores still echo.
    local level_count = #ores
    local ok, err = pcall(add_mission_ores, ores)
    if not ok then
        for i = #ores, level_count + 1, -1 do ores[i] = nil end
        if not mission_ores_warned then
            mission_ores_warned = true
            M.Log("oreEchoes: could not read the mining missions' ores, they give no echo: " .. tostring(err))
        end
    end
    return ores
end

-- After Sonar.Ping: on the sonar's own pings (not the passive sound-source pings), ores inside this
-- ping's ring echo like vanilla's sonar-visible items (sonar_client.cs, Ping), as strong blips.
local function add_ore_echoes(sonar, ptable)
    if ptable["passive"] then return end
    if not (sonar.HasMineralScanner and sonar.UseMineralScanner) then return end
    if sonar.Item.CurrentHull ~= nil and sonar.DetectSubmarineWalls then return end -- vanilla shows only the hull
    local ores = level_cache("ores", find_ores)
    if ores == nil or #ores == 0 then return end

    local source, transducer = ptable["pingSource"], ptable["transducerPos"]
    local scale, strength = ptable["displayScale"], ptable["pingStrength"]
    local prev_sq = ptable["prevPingRadius"] * ptable["prevPingRadius"]
    local radius_sq = ptable["pingRadius"] * ptable["pingRadius"]
    local blips = nil
    for _, ore in ipairs(ores) do
        local pos = ore.WorldPosition
        local dx, dy = (pos.X - source.X) * scale, (pos.Y - source.Y) * scale
        local dist_sq = dx * dx + dy * dy
        if dist_sq > prev_sq and dist_sq < radius_sq
            and not ore.Removed and ore.CurrentHull == nil and ore.ParentInventory == nil then
            local angle = math.random() * 2 * math.pi
            local jitter = math.random() * ECHO_JITTER
            local blip = SonarBlip(Vector2(pos.X + math.cos(angle) * jitter, pos.Y + math.sin(angle) * jitter),
                strength, ECHO_SCALE, blip_type_default)
            if sonar.CheckBlipVisibility(blip, transducer) then
                blips = blips or sonar.sonarBlips
                blips.Add(blip)
            end
        end
    end
end

setup("oreEchoes", function()
    local descriptor = sonar_descriptor()
    LuaUserData.RegisterType(SONAR_BLIP_LIST)
    if not LuaUserData.IsRegistered(SONAR_BLIP_LIST) then
        error("List<SonarBlip> did not register, so echoes could not be added")
    end
    LuaUserData.MakeFieldAccessible(descriptor, "sonarBlips")
    LuaUserData.MakeMethodAccessible(descriptor, "CheckBlipVisibility")
    SonarBlip = LuaUserData.CreateStatic(SONAR_BLIP, true)
    blip_type_default = LuaUserData.CreateEnumTable("Barotrauma.Items.Components.Sonar+BlipType").Default
    ore_tag = Identifier("ore")
    Hook.Patch("MiningSonarPlusExtras.oreEchoes", SONAR, "Ping",
        { "Microsoft.Xna.Framework.Vector2", "Microsoft.Xna.Framework.Vector2", "System.Single", "System.Single",
            "System.Single", "System.Single", "System.Boolean", "System.Single", "Barotrauma.AITarget" },
        guarded("oreEchoes", add_ore_echoes), Hook.HookMethodType.After)
end)

-- Biome border ------------------------------------------------------------------------------------

-- With the O'Clock Look add-on, each sonar's overlay sprite is swapped for this package's copy
-- tinted to the biome (Assets/sonarOverlay_<biome>.png, one per default ramp). Sonar draws its
-- private screenOverlay each frame with no colour (sonar_client.cs:979), so tinting needs another
-- sprite. Vanilla's and other mods' overlays are left alone.
-- Each swapped sonar gets its own Sprite: the game Remove()s a sonar's screenOverlay when its item
-- is removed (sonar_shared.cs:385-392), which would leave a shared sprite without a texture on
-- every other sonar. Sprites of one file still share one reference-counted texture (Sprite.cs).
local LOOK_PACKAGE = "Mining Sonar Plus: O'Clock Look"
local SpriteType, ItemType
local look_overlay = nil -- normalised path of the Look overlay; without the add-on the border is unavailable
local swapped = {} -- { item, sonar, original, sprite } for every sonar showing a variant
local border_biome = nil -- biome whose variant the sonars show, nil while original
local created = {} -- items created while the border shows, looked at by the next poll

local function normalise_path(path)
    return string.lower((string.gsub(path, "\\", "/")))
end

local function is_look_overlay(sprite)
    if sprite == nil then return false end
    local path = normalise_path(sprite.FullPath)
    return path == look_overlay or string.sub(path, -(#look_overlay + 1)) == "/" .. look_overlay
end

-- Sprite(file, origin) takes a relative origin (Sprite.cs Init: RelativeOrigin = newOrigin) and
-- sizes itself to the texture. A file it cannot load gives a sprite without a texture, not an error.
local function new_border_sprite(biome)
    local path = MOD_DIR .. "/Assets/sonarOverlay_" .. biome .. ".png"
    local sprite = SpriteType(path, Vector2(0.5, 0.5))
    if sprite == nil or sprite.Texture == nil then error("could not load " .. path) end
    return sprite
end

-- Puts every original back and Remove()s each variant, each on its own so one failure does not
-- leave the others tinted. When the item was removed, the game has already Remove()d the variant
-- it showed (a second Remove() does nothing), so the original gets that Remove() instead.
local function restore_border()
    for _, entry in ipairs(swapped) do
        pcall(function()
            if entry.item.Removed then
                entry.original.Remove()
            else
                entry.sonar.screenOverlay = entry.original
            end
        end)
        pcall(function() entry.sprite.Remove() end)
    end
    swapped = {}
    created = {}
    border_biome = nil
end

local function swap_border(item, biome)
    local sonar = item.GetComponentString("Sonar")
    if sonar == nil then return end
    local original = sonar.screenOverlay
    if not is_look_overlay(original) then return end -- vanilla, another mod's, or already a variant
    local sprite = new_border_sprite(biome)
    swapped[#swapped + 1] = { item = item, sonar = sonar, original = original, sprite = sprite }
    sprite.RelativeOrigin = original.RelativeOrigin
    sprite.size = original.size
    sprite.Depth = original.Depth
    sonar.screenOverlay = sprite
end

-- The whole item list is scanned only at round start and when the biome changes (or the border
-- comes on); a poll only looks at the items created since the last one, so its cost does not grow
-- with the level. A biome change puts the originals back first, then swaps them again.
local function refresh_border(full_scan)
    local biome = M.Biome
    if not is_active("border") or biome == nil or round_over or DEFAULT_RAMPS[biome] == nil then
        restore_border()
        return
    end
    if border_biome ~= biome then
        restore_border()
        full_scan = true
    end
    border_biome = biome
    local queue = created
    created = {}
    if full_scan then
        each_value(ItemType.ItemList, function(item) swap_border(item, biome) end)
        return
    end
    for _, item in ipairs(queue) do
        if not item.Removed then swap_border(item, biome) end
    end
end

local function refresh_border_guarded(full_scan)
    if not features.border.ready or features.border.failed then return end
    local ok, err = pcall(refresh_border, full_scan)
    if not ok then fail("border", err) end
end

on_feature_failed.border = restore_border

setup("border", function()
    LuaUserData.MakeFieldAccessible(sonar_descriptor(), "screenOverlay")
    if type(MOD_DIR) ~= "string" then error("no package directory was passed to the script") end
    SpriteType = LuaUserData.CreateStatic("Barotrauma.Sprite", true)
    ItemType = LuaUserData.CreateStatic("Barotrauma.Item", true)
    local packages = LuaUserData.CreateStatic("Barotrauma.ContentPackageManager").EnabledPackages.All
    each_value(packages, function(package)
        if package.Name == LOOK_PACKAGE then
            look_overlay = normalise_path(package.Dir .. "/Assets/sonarOverlay.png")
        end
    end)
    if look_overlay == nil then error("the O'Clock Look add-on is not enabled") end
end)

-- Hooks -----------------------------------------------------------------------------------------------

local frames = 0

-- A biome change is found by roundStart and by this cheap poll, so neither hook alone is relied on.
Hook.Add("think", "MiningSonarPlusExtras.think", function()
    frames = frames + 1
    if frames < POLL_FRAMES then return end
    frames = 0
    update_level()
    refresh_colours_guarded()
    refresh_border_guarded()
end)

Hook.Add("roundStart", "MiningSonarPlusExtras.roundStart", function()
    caches = {} -- a retried level can have the same biome and seed but new items
    update_level()
    round_over = false
    refresh_colours_guarded()
    refresh_border_guarded(true)
end)

-- The colour table is static and shared by the whole game: restore it whenever a round ends.
Hook.Add("roundEnd", "MiningSonarPlusExtras.roundEnd", function()
    caches = {}
    round_over = true
    refresh_colours_guarded()
    refresh_border_guarded()
end)

Hook.Add("stop", "MiningSonarPlusExtras.stop", function()
    if features.biomeColours.ready then
        pcall(on_feature_failed.biomeColours)
    end
    if features.border.ready then
        pcall(restore_border)
    end
end)

-- Only queued here, with no call into the game; the next poll looks for a Sonar.
Hook.Add("item.created", "MiningSonarPlusExtras.itemCreated", function(item)
    if border_biome ~= nil then created[#created + 1] = item end
end)

-- Console command -------------------------------------------------------------------------------------

local feature_by_lower = {}
for _, name in ipairs(FEATURES) do
    feature_by_lower[string.lower(name)] = name
end

local USAGE = "usage: sonarextras | sonarextras <biomeColours|plantScanner|oreEchoes|border> <on|off>"
    .. " | sonarextras reload"

local function save_after_command()
    if not M.SettingsReadable then
        M.Log("not saved: " .. M.SettingsPath() .. " could not be read. Fix or delete it, then run sonarextras reload.")
        return
    end
    write_settings()
end

local function on_command(args)
    local first = args ~= nil and args[1] ~= nil and string.lower(tostring(args[1])) or nil
    if first == nil then
        M.Log(states())
        return
    end
    if first == "reload" then
        M.LoadSettings()
        ramp_warned = {}
        if features.biomeColours.ready and not features.biomeColours.failed then
            pcall(restore_colours)
        end
        refresh_colours_guarded()
        refresh_border_guarded()
        M.Log("reloaded " .. M.SettingsPath() .. ": " .. states())
        return
    end
    local name = feature_by_lower[first]
    local value = args[2] ~= nil and string.lower(tostring(args[2])) or nil
    if name == nil or (value ~= "on" and value ~= "off") then
        M.Log(USAGE)
        return
    end
    M.Settings[name] = value == "on"
    if name == "biomeColours" then refresh_colours_guarded() end
    if name == "border" then refresh_border_guarded() end
    save_after_command()
    M.Log(describe(name))
end

Game.AddCommand("sonarextras", "Mining Sonar Plus extras: " .. USAGE, on_command)

update_level()
refresh_colours_guarded()
refresh_border_guarded()
M.Log("loaded (v" .. M.version .. "): " .. states())
