-- Unit tests for the LuaCs Extras package, run on a plain Lua interpreter from the repo root:
--   lua tests/run_extras_tests.lua
-- Loads the real extras/Lua/Autorun/init.lua against stub game globals. The stubs follow LuaCs:
-- a private member raises unless unlocked, and a CLR collection reads as a Lua table copy unless
-- its type is registered, so a missing unlock or RegisterType turns a test red.

local script_dir = (arg and arg[0] or ""):match("^(.*)[/\\][^/\\]*$") or "."
local init_path = script_dir .. "/../extras/Lua/Autorun/init.lua"
local SAVE_FOLDER = "C:/Saves"
-- MoonSharp parses a JSON null to a sentinel that is neither nil nor a table.
local JSON_NULL = function() end
local SETTINGS_PATH = SAVE_FOLDER .. "/MiningSonarPlusExtras.json"
local SONAR = "Barotrauma.Items.Components.Sonar"
local COLOR_ARRAY = "Microsoft.Xna.Framework.Color[]"
local BLIP_LIST = "System.Collections.Generic.List`1[[Barotrauma.Items.Components.SonarBlip, Barotrauma]]"
local POLL = 20 -- frames between level checks in the mod
local MOD_DIR = "LocalMods/MiningSonarPlusExtras" -- what LuaCs passes to an Autorun script
local GAME_DIR = "C:/Barotrauma/" -- a sprite's FullPath is absolute, with forward slashes
local LOOK_NAME = "Mining Sonar Plus O'Clock Look" -- the published name
local LOOK_OVERLAY = GAME_DIR .. "LocalMods/MiningSonarPlusLook/Assets/sonarOverlay.png"

local passed, failed = 0, 0
local world -- per-scenario state

local function check(name, condition, detail)
    if condition then
        passed = passed + 1
    else
        failed = failed + 1
        print("FAIL " .. name .. (detail and (": " .. detail) or ""))
    end
end

local function eq(name, got, want)
    check(name, got == want, "got " .. tostring(got) .. ", want " .. tostring(want))
end

-- JSON stand-in: objects (sorted keys), arrays, numbers, strings and booleans. An empty table is
-- written as {}, as MoonSharp's JsonTableConverter does; [] and {} both parse to an empty table. -----

local function is_array(t)
    local n = 0
    for _ in pairs(t) do n = n + 1 end
    for i = 1, n do
        if t[i] == nil then return false end
    end
    return n > 0 or next(t) == nil
end

local function serialize(value)
    local kind = type(value)
    if kind == "table" then
        local parts = {}
        if is_array(value) and next(value) ~= nil then
            for _, v in ipairs(value) do parts[#parts + 1] = serialize(v) end
            return "[" .. table.concat(parts, ",") .. "]"
        end
        if next(value) == nil then return "{}" end
        local keys = {}
        for k in pairs(value) do keys[#keys + 1] = k end
        table.sort(keys)
        for _, k in ipairs(keys) do parts[#parts + 1] = '"' .. k .. '":' .. serialize(value[k]) end
        return "{" .. table.concat(parts, ",") .. "}"
    elseif kind == "string" then
        return '"' .. value .. '"'
    elseif kind == "number" then
        return value == math.floor(value) and string.format("%d", value) or tostring(value)
    end
    return tostring(value)
end

local function parse(text)
    if type(text) ~= "string" then error("bad json") end
    local pos = 1
    local function skip() pos = text:find("[^%s]", pos) or #text + 1 end
    local value
    local function expect(char)
        skip()
        if text:sub(pos, pos) ~= char then error("bad json at " .. pos) end
        pos = pos + 1
    end
    value = function()
        skip()
        local c = text:sub(pos, pos)
        if c == "{" then
            pos = pos + 1
            local obj = {}
            skip()
            if text:sub(pos, pos) == "}" then pos = pos + 1; return obj end
            while true do
                skip()
                local key = text:match('^"([^"]*)"', pos)
                if not key then error("bad json key at " .. pos) end
                pos = pos + #key + 2
                expect(":")
                obj[key] = value()
                skip()
                local sep = text:sub(pos, pos)
                pos = pos + 1
                if sep == "}" then return obj end
                if sep ~= "," then error("bad json at " .. pos) end
            end
        elseif c == "[" then
            pos = pos + 1
            local arr = {}
            skip()
            if text:sub(pos, pos) == "]" then pos = pos + 1; return arr end
            while true do
                arr[#arr + 1] = value()
                skip()
                local sep = text:sub(pos, pos)
                pos = pos + 1
                if sep == "]" then return arr end
                if sep ~= "," then error("bad json at " .. pos) end
            end
        elseif c == '"' then
            local s = text:match('^"([^"]*)"', pos)
            pos = pos + #s + 2
            return s
        elseif text:sub(pos, pos + 3) == "null" then
            pos = pos + 4
            return JSON_NULL
        elseif text:sub(pos, pos + 3) == "true" then
            pos = pos + 4
            return true
        elseif text:sub(pos, pos + 4) == "false" then
            pos = pos + 5
            return false
        end
        local num = text:match("^-?%d+%.?%d*", pos)
        if not num then error("bad json at " .. pos) end
        pos = pos + #num
        return tonumber(num)
    end
    local result = value()
    skip()
    if pos <= #text then error("trailing json") end
    return result
end

-- Stub world ----------------------------------------------------------------------------------------

local BLIP_TYPE = { Default = 0, Disruption = 1, Destructible = 2, Door = 3, LongRange = 4 }
local MODE = { Active = 0, Passive = 1 }

local function colour(r, g, b, a)
    return { R = r, G = g, B = b, A = a == nil and 255 or a }
end

local function colour_text(c)
    return string.format("%d,%d,%d,%d", c.R, c.G, c.B, c.A)
end

-- A CLR Color[]: 0-based, Length, element reads return copies (Color is a struct).
local function clr_array(colours)
    local store = {}
    for i, c in ipairs(colours) do store[i - 1] = c end
    local array = { store = store, Length = #colours }
    return setmetatable(array, {
        __index = function(_, i)
            if type(i) ~= "number" or store[i] == nil then error("index out of range: " .. tostring(i)) end
            local c = store[i]
            return colour(c.R, c.G, c.B, c.A)
        end,
        __newindex = function(_, i, c)
            if type(i) ~= "number" or store[i] == nil then error("index out of range: " .. tostring(i)) end
            if world and world.fail_colour_write == i then -- one write throws, as a CLR exception would
                world.fail_colour_write = nil
                error("colour write failed at " .. i)
            end
            store[i] = colour(c.R, c.G, c.B, c.A)
        end,
    })
end

-- Vanilla's blipColorGradient (sonar_client.cs).
local VANILLA = {
    [BLIP_TYPE.Default] = { colour(0, 0, 0, 0), colour(0, 50, 160), colour(0, 133, 166), colour(2, 159, 30), colour(255, 255, 255) },
    [BLIP_TYPE.Disruption] = { colour(0, 0, 0, 0), colour(254, 68, 19), colour(255, 220, 62), colour(255, 255, 255) },
    [BLIP_TYPE.Destructible] = { colour(0, 0, 0, 0), colour(75, 91, 58, 204), colour(204, 189, 121, 204), colour(194, 194, 155, 204) },
    [BLIP_TYPE.Door] = { colour(0, 0, 0, 0), colour(73, 78, 86), colour(66, 94, 100), colour(47, 115, 58), colour(255, 255, 255) },
    [BLIP_TYPE.LongRange] = { colour(0, 0, 0, 0), colour(0, 0, 0, 0), colour(203, 54, 15, 204), colour(0, 0, 0, 0) },
}

local function new_gradient()
    local gradient = {}
    for key, colours in pairs(VANILLA) do gradient[key] = clr_array(colours) end
    return gradient
end

-- The game's arrays as text, to compare with expected ramps.
local function ramp_text(key)
    local array = world.gradient[key]
    local parts = {}
    for i = 0, array.Length - 1 do parts[#parts + 1] = colour_text(array.store[i]) end
    return table.concat(parts, " ")
end

local function vanilla_text(key)
    local parts = {}
    for _, c in ipairs(VANILLA[key]) do parts[#parts + 1] = colour_text(c) end
    return table.concat(parts, " ")
end

local function expected_ramp_text(rgb_list)
    local parts = { "0,0,0,0" }
    for _, c in ipairs(rgb_list) do parts[#parts + 1] = string.format("%d,%d,%d,%d", c[1], c[2], c[3], c[4] or 255) end
    return table.concat(parts, " ")
end

local RAMPS = {
    coldcaverns = { { 0, 60, 170 }, { 0, 150, 205 }, { 120, 220, 245 }, { 235, 250, 255 } },
    europanridge = { { 10, 70, 35 }, { 30, 135, 60 }, { 115, 205, 95 }, { 228, 250, 215 } },
    theaphoticplateau = { { 68, 48, 20 }, { 118, 94, 42 }, { 165, 148, 88 }, { 226, 218, 182 } },
    thegreatsea = { { 0, 70, 95 }, { 0, 140, 135 }, { 45, 195, 115 }, { 230, 255, 240 } },
    hydrothermalwastes = { { 105, 35, 8 }, { 180, 88, 22 }, { 238, 160, 60 }, { 255, 238, 200 } },
    endzone = { { 45, 20, 115 }, { 100, 60, 185 }, { 175, 135, 238 }, { 242, 230, 255 } },
}

-- Non-public Sonar members (sonar_client.cs). Methods carry "()".
local PRIVATE = {
    sonarBlips = "", center = "", signalWarningText = "", disruptedDirections = "", blipColorGradient = "",
    screenOverlay = "",
    GetTransducerPos = "()", CheckResourceMarkerVisibility = "()", DrawMarker = "()", CheckBlipVisibility = "()",
}

local function check_access(key)
    local suffix = PRIVATE[key]
    if suffix ~= nil and not world.accessible["Sonar." .. key .. suffix] then
        error("Cannot access field " .. key .. " of Sonar", 3)
    end
end

-- A copy of a CLR list as LuaCs gives it for an unregistered type: a 1-based table.
local function copy_list(list)
    local copy = {}
    for i, v in ipairs(list) do copy[i] = v end
    return copy
end

local function new_sonar(opts)
    opts = opts or {}
    local blips = {}
    local live_blips = { items = blips }
    live_blips.Add = function(blip) blips[#blips + 1] = blip end
    local state = {
        Item = {
            HasUpgrade = function(id) return id.Value == "enableplantscanner" and opts.upgrade ~= false end,
            CurrentHull = opts.hull,
            Submarine = opts.submarine,
        },
        CurrentMode = opts.mode or MODE.Active,
        HasPower = opts.power ~= false,
        DetectSubmarineWalls = opts.detect_walls == true,
        HasMineralScanner = opts.scanner ~= false,
        UseMineralScanner = opts.use_scanner ~= false,
        DisplayScale = 1.0,
        DisplayRadius = 100,
        DisplayOffset = { X = 7, Y = -3 },
        Range = 10000,
        center = { X = 500, Y = 400 },
        signalWarningText = { Visible = opts.weak_signal == true },
        disruptedDirections = opts.disrupted or {},
        screenOverlay = opts.overlay,
        markers = {},
    }
    state.GetTransducerPos = function() return { X = 0, Y = 0 } end
    -- In range and, for these tests, the cone is "x >= 0".
    state.CheckResourceMarkerVisibility = function(pos, transducer)
        local dx, dy = pos.X - transducer.X, pos.Y - transducer.Y
        return dx * dx + dy * dy <= state.Range * state.Range and pos.X >= 0
    end
    state.DrawMarker = function(...)
        local args = table.pack(...)
        state.markers[#state.markers + 1] = { batch = args[1], label = args[2], icon = args[3], id = args[4], pos = args[5],
            transducer = args[6], scale = args[7], center = args[8], radius = args[9], mouse_only = args[10],
            count = args.n }
    end
    state.CheckBlipVisibility = function(blip) return blip.Position.X >= -100 end
    local sonar = setmetatable({ blips = blips }, {
        __index = function(_, key)
            check_access(key)
            if key == "sonarBlips" then
                if world.registered[BLIP_LIST] then return live_blips end
                return copy_list(blips)
            end
            if key == "disruptedDirections" then
                world.disruption_reads = world.disruption_reads + 1
                if opts.disruption_unreadable then error("cannot convert ValueTuple") end
            end
            return state[key]
        end,
        __newindex = function(_, key, value) check_access(key); state[key] = value end,
    })
    return sonar, state
end

-- Textures by full path, as the game's client Sprite keeps them: LoadTexture adds a reference per
-- sprite, Remove() -> DisposeTexture drops the sprite's reference and clears its Texture, and the
-- texture is freed when none are left. Sprite.Draw does nothing without a texture.
local textures = {}

-- A Sprite: FullPath, relative origin, size in pixels, depth. A file the game cannot load gives a
-- sprite with no Texture (Sprite.cs: LoadTexture returns null, no exception).
local function new_sprite(full_path, opts)
    opts = opts or {}
    local texture = nil
    if not opts.no_texture then
        local key = string.lower(full_path)
        texture = textures[key]
        if texture == nil or texture.refs <= 0 then
            texture = { refs = 0, disposed = false }
            textures[key] = texture
        end
        texture.refs = texture.refs + 1
    end
    local sprite = {
        FullPath = full_path,
        RelativeOrigin = opts.origin or { X = 0.5, Y = 0.5 },
        size = opts.size or { X = 1024, Y = 1024 },
        Depth = opts.depth or 0.001,
        Texture = texture,
        removed = 0,
    }
    sprite.Remove = function()
        sprite.removed = sprite.removed + 1
        local t = sprite.Texture
        if t == nil then return end
        t.refs = t.refs - 1
        if t.refs <= 0 then t.disposed = true end
        sprite.Texture = nil
    end
    return sprite
end

-- Whether Sprite.Draw would draw anything.
local function draws(sprite)
    return sprite ~= nil and sprite.Texture ~= nil and not sprite.Texture.disposed
end

-- An item with a Sonar component whose overlay is `overlay`.
local function sonar_item(overlay)
    local sonar, state = new_sonar({ overlay = overlay })
    rawset(sonar, "state", state) -- lets a test read the field without the unlock
    local item = state.Item
    item.Removed = false
    item.GetComponentString = function(name) return name == "Sonar" and sonar or nil end
    return item, sonar
end

local function new_resource(opts)
    local tags = {}
    for _, tag in ipairs(opts.tags or {}) do tags[tag] = true end
    local holdable = opts.holdable
    if holdable == nil then holdable = { Attached = true } end
    return {
        Name = opts.name or "Fiber Plant",
        WorldPosition = { X = opts.x or 0, Y = opts.y or 0 },
        Removed = opts.removed == true,
        CurrentHull = opts.hull,
        ParentInventory = opts.inventory,
        HasTag = function(id) return tags[id.Value] == true end,
        GetComponentString = function(name)
            if name == "Holdable" and holdable ~= false then return holdable end
            return nil
        end,
    }
end

local function new_level(opts)
    opts = opts or {}
    return {
        Generating = opts.generating == true,
        LevelData = { Seed = opts.seed or "seed1", Biome = { Identifier = { Value = opts.biome or "coldcaverns" } } },
        PathPoints = { { ClusterLocations = opts.clusters or {} } },
        AbyssResources = opts.abyss or {},
    }
end

local function install_stubs(opts)
    opts = opts or {}
    local gradient = opts.gradient or new_gradient()
    world = {
        files = opts.files or {},
        writes = {},
        hooks = {},
        patches = {},
        commands = {},
        printed = {},
        accessible = {},
        registered = {},
        gradient = gradient,
        items = opts.items or {},
        item_list_reads = 0,
        disruption_reads = 0,
        fail_colour_write = opts.fail_colour_write,
        sprites = {},
        missing_textures = opts.missing_textures or {},
    }
    local packages = opts.packages or {
        { Name = "Mining Sonar Plus", Dir = "LocalMods\\MiningSonarPlus" },
        { Name = LOOK_NAME, Dir = "LocalMods\\MiningSonarPlusLook" },
    }
    CLIENT = opts.client ~= false
    Game = {
        SaveFolder = SAVE_FOLDER,
        GameSession = not opts.no_session and { Missions = {} } or nil,
        AddCommand = function(name, help, fn)
            check("command help is a string", type(help) == "string")
            world.commands[name] = fn
        end,
    }
    File = {
        Exists = function(path) return world.files[path] ~= nil end,
        Read = function(path) return world.files[path] end,
        Write = function(path, text)
            if opts.write_fails then error("access denied: " .. path) end
            world.writes[#world.writes + 1] = path
            world.files[path] = text
        end,
    }
    json = { serialize = serialize, parse = parse, isnull = function(v) return v == JSON_NULL end }
    local fails = opts.fails or {}
    Hook = {
        HookMethodType = { Before = "Before", After = "After" },
        Add = function(event, id, fn) world.hooks[event .. "/" .. id] = fn end,
        Patch = function(id, class, method, params, fn, hook_type)
            if fails["Patch." .. method] then error("could not patch " .. method) end
            world.patches[id] = { class = class, method = method, params = params, fn = fn, hook_type = hook_type }
        end,
    }
    Descriptors = setmetatable({}, {
        __index = function(_, name)
            if name == SONAR then return { type_name = "Sonar" } end
            error("no descriptor " .. tostring(name))
        end,
    })
    LuaUserData = {
        RegisterType = function(name)
            if fails[name] then error("could not register " .. name) end
            if opts.register_noop then return {} end -- "succeeds" but registers nothing
            world.registered[name] = true
            return {}
        end,
        IsRegistered = function(name) return world.registered[name] == true end, -- a bool, as LuaCs
        IsTargetType = function(obj, name)
            if obj == nil then error("userdata is nil") end
            return obj.type_name == name
        end,
        MakeFieldAccessible = function(d, name)
            if fails[d.type_name .. "." .. name] then error("Cannot find field " .. name) end
            world.accessible[d.type_name .. "." .. name] = true
        end,
        MakeMethodAccessible = function(d, name)
            if fails[d.type_name .. "." .. name .. "()"] then error("Cannot find method " .. name) end
            world.accessible[d.type_name .. "." .. name .. "()"] = true
        end,
        CreateEnumTable = function(name)
            if name == SONAR .. "+BlipType" then return BLIP_TYPE end
            if name == SONAR .. "+Mode" then return MODE end
            error("no enum " .. name)
        end,
        CreateStatic = function(name)
            if fails[name] then error("no type " .. name) end
            if name == "Barotrauma.Items.Components.SonarBlip" then
                return function(pos, fade, scale, blip_type)
                    return { Position = pos, FadeTimer = fade, Scale = scale, BlipType = blip_type }
                end
            end
            if name == "Barotrauma.Sprite" then
                -- Sprite(string newFile, Vector2 newOrigin): a relative origin, sized to the texture.
                return function(file, origin)
                    local sprite = new_sprite(GAME_DIR .. file, { origin = origin, size = { X = 1024, Y = 1024 },
                        depth = 0, no_texture = world.missing_textures[file] })
                    sprite.file = file
                    world.sprites[#world.sprites + 1] = sprite
                    return sprite
                end
            end
            -- Item.ItemList is a List<Item>: a table copy. EnabledPackages.All arrives as an iterator.
            if name == "Barotrauma.Item" then
                return setmetatable({}, { __index = function(_, key)
                    if key == "ItemList" then
                        world.item_list_reads = world.item_list_reads + 1
                        return copy_list(world.items)
                    end
                end })
            end
            if name == "Barotrauma.ContentPackageManager" then
                local all = function()
                    local i = 0
                    return function()
                        i = i + 1
                        return packages[i]
                    end
                end
                return setmetatable({}, { __index = function(_, key)
                    if key == "EnabledPackages" then
                        return setmetatable({}, { __index = function(_, k) if k == "All" then return all() end end })
                    end
                end })
            end
            error("no static " .. name)
        end,
    }
    -- The static Sonar: blipColorGradient is private; its values are copies unless Color[] is registered.
    Components = {
        Sonar = setmetatable({}, {
            __index = function(_, key)
                check_access(key)
                if key ~= "blipColorGradient" then return nil end
                local copy = {}
                for k, array in pairs(world.gradient) do
                    if world.registered[COLOR_ARRAY] then
                        copy[k] = array
                    else
                        local list = {}
                        for i = 0, array.Length - 1 do list[i + 1] = array[i] end
                        copy[k] = list
                    end
                end
                return copy
            end,
        }),
    }
    Color = colour
    Vector2 = function(x, y) return { X = x, Y = y } end
    Identifier = function(value) return { Value = value } end
    Level = { Loaded = opts.level }
end

local real_print = print
local function capture(fn, ...)
    print = function(line) world.printed[#world.printed + 1] = tostring(line) end
    local results = table.pack(pcall(fn, ...))
    print = real_print
    if not results[1] then error(results[2], 0) end
    return table.unpack(results, 2, results.n)
end

local function load_mod(opts)
    install_stubs(opts)
    local chunk = assert(loadfile(init_path))
    local mod_dir = MOD_DIR
    if opts and opts.mod_dir == false then mod_dir = nil end
    local ok, err = pcall(capture, chunk, mod_dir)
    check("init.lua loads without error", ok, tostring(err))
end

local function hook(name) return world.hooks[name .. "/MiningSonarPlusExtras." .. name] end

local function think(frames)
    for _ = 1, frames or POLL do capture(hook("think")) end
end

local function command(...)
    capture(world.commands.sonarextras, { ... })
end

local function count_prints(fragment)
    local n = 0
    for _, line in ipairs(world.printed) do
        if string.find(line, fragment, 1, true) then n = n + 1 end
    end
    return n
end

local function last_print()
    return world.printed[#world.printed] or ""
end

local function draw(sonar)
    capture(world.patches["MiningSonarPlusExtras.plantMarkers"].fn, sonar,
        { spriteBatch = "batch", rect = { X = 0, Y = 0, Width = 1000, Height = 800 } })
end

-- An active ping ring from 0 to 1000 display units around (0, 0).
local function ping(sonar, overrides)
    local p = { pingSource = { X = 0, Y = 0 }, transducerPos = { X = 0, Y = 0 }, pingRadius = 1000, prevPingRadius = 0,
        displayScale = 1.0, range = 10000, passive = false, pingStrength = 2.0, needsToBeInSector = nil }
    for k, v in pairs(overrides or {}) do p[k] = v end
    capture(world.patches["MiningSonarPlusExtras.oreEchoes"].fn, sonar, p)
end

-- Load: one global, hooks, patches, unlocks ------------------------------------------------------------

local before = {}
for key in pairs(_G) do before[key] = true end
for _, name in ipairs({ "CLIENT", "Game", "File", "json", "Hook", "Descriptors", "LuaUserData", "Components",
    "Color", "Vector2", "Identifier", "Level" }) do
    before[name] = true
end

load_mod()
local added = {}
for key in pairs(_G) do
    if not before[key] then added[#added + 1] = key end
end
table.sort(added)
eq("only the MiningSonarPlusExtras global is created", table.concat(added, ","), "MiningSonarPlusExtras")
for _, name in ipairs({ "think", "roundStart", "roundEnd", "stop" }) do
    check("hook " .. name .. " registered with a mod-unique id", hook(name) ~= nil)
end
check("console command sonarextras", world.commands.sonarextras ~= nil)
eq("one load line listing the features",
    count_prints("loaded (v1.0.0): biomeColours on, plantScanner on, oreEchoes on, border on"), 1)
eq("load prints nothing else", #world.printed, 1)
for _, member in ipairs({ "blipColorGradient", "center", "signalWarningText", "GetTransducerPos()",
    "CheckResourceMarkerVisibility()", "DrawMarker()", "sonarBlips", "CheckBlipVisibility()", "screenOverlay" }) do
    check("made accessible: Sonar." .. member, world.accessible["Sonar." .. member])
end
check("registered Color[]", world.registered[COLOR_ARRAY])
check("registered List<SonarBlip>", world.registered[BLIP_LIST])

local draw_patch = world.patches["MiningSonarPlusExtras.plantMarkers"] or {}
eq("plant patch: class", draw_patch.class, SONAR)
eq("plant patch: method", draw_patch.method, "DrawSonar")
eq("plant patch: parameter types", table.concat(draw_patch.params or {}, ","),
    "Microsoft.Xna.Framework.Graphics.SpriteBatch,Microsoft.Xna.Framework.Rectangle")
eq("plant patch: After", draw_patch.hook_type, "After")
local ping_patch = world.patches["MiningSonarPlusExtras.oreEchoes"] or {}
eq("ore patch: method", ping_patch.method, "Ping")
eq("ore patch: parameter types", table.concat(ping_patch.params or {}, ","),
    "Microsoft.Xna.Framework.Vector2,Microsoft.Xna.Framework.Vector2,System.Single,System.Single,System.Single,"
    .. "System.Single,System.Boolean,System.Single,Barotrauma.AITarget")
eq("ore patch: After", ping_patch.hook_type, "After")

-- AC2: settings -------------------------------------------------------------------------------------------

eq("first run writes one file", table.concat(world.writes, ","), SETTINGS_PATH)
local written = parse(world.files[SETTINGS_PATH])
eq("defaults: biomeColours", written.biomeColours, true)
eq("defaults: plantScanner", written.plantScanner, true)
eq("defaults: oreEchoes", written.oreEchoes, true)
eq("defaults: border", written.border, true)
eq("defaults: no ramps written (only changed ramps are saved)", written.ramps, nil)
eq("defaults: no ramps in memory", next(MiningSonarPlusExtras.Settings.ramps), nil)

load_mod({ write_fails = true })
eq("failed first write: one log line", count_prints("could not write " .. SETTINGS_PATH), 1)
eq("failed first write: defaults in memory", MiningSonarPlusExtras.Settings.oreEchoes, true)
check("failed first write: still loads its hooks", hook("think") ~= nil and world.commands.sonarextras ~= nil)

local custom = '{"biomeColours":false,"ramps":{"endzone":[[1,2,3],[4,5,6]]}}'
load_mod({ files = { [SETTINGS_PATH] = custom } })
eq("existing file: false kept", MiningSonarPlusExtras.Settings.biomeColours, false)
eq("existing file: missing key filled", MiningSonarPlusExtras.Settings.plantScanner, true)
eq("existing file: custom ramp kept", serialize(MiningSonarPlusExtras.Settings.ramps.endzone), "[[1,2,3],[4,5,6]]")
eq("existing file: a missing biome is not added", MiningSonarPlusExtras.Settings.ramps.coldcaverns, nil)
eq("existing file: not rewritten on load", #world.writes, 0)
command("oreEchoes", "off")
eq("existing file: a command saves", #world.writes, 1)
eq("existing file: saved with the toggle and the custom ramp, nothing else",
    world.files[SETTINGS_PATH], '{"biomeColours":false,"border":true,"oreEchoes":false,"plantScanner":true,'
    .. '"ramps":{"endzone":[[1,2,3],[4,5,6]]}}')

-- A file written before only changed ramps were saved held every default ramp: they are dropped, so the
-- defaults apply (and can change).
local old_ramps = {}
for biome, ramp in pairs(RAMPS) do old_ramps[biome] = ramp end
old_ramps.coldcaverns = { { 0, 60, 170 }, { 0, 150, 205 }, { 120, 220, 245 }, { 235, 250, 255, 255 } }
old_ramps.endzone = { { 9, 9, 9 } }
local old_file = serialize({ biomeColours = true, plantScanner = true, oreEchoes = true, border = true,
    ramps = old_ramps })
load_mod({ files = { [SETTINGS_PATH] = old_file }, level = new_level({ biome = "europanridge" }) })
local kept = {}
for biome in pairs(MiningSonarPlusExtras.Settings.ramps) do kept[#kept + 1] = biome end
eq("old file: ramps equal to the default dropped, the changed one kept", table.concat(kept, ","), "endzone")
eq("old file: rewritten once on load", #world.writes, 1)
eq("old file: rewritten without the default ramps", world.files[SETTINGS_PATH],
    '{"biomeColours":true,"border":true,"oreEchoes":true,"plantScanner":true,"ramps":{"endzone":[[9,9,9]]}}')
eq("old file: the default ramp applies", ramp_text(BLIP_TYPE.Default), expected_ramp_text(RAMPS.europanridge))
load_mod({ files = { [SETTINGS_PATH] = world.files[SETTINGS_PATH] } })
eq("old file: the rewritten file is not rewritten again", #world.writes, 0)

-- Ramp keys are case-insensitive.
load_mod({ files = { [SETTINGS_PATH] = '{"ramps":{"ColdCaverns":[[1,2,3]]}}' }, level = new_level({ biome = "coldcaverns" }) })
eq("mixed-case ramp key: not rewritten on load", #world.writes, 0)
eq("mixed-case ramp key: applied", ramp_text(BLIP_TYPE.Default),
    "0,0,0,0 1,2,3,255 " .. table.concat({ colour_text(VANILLA[0][3]), colour_text(VANILLA[0][4]),
        colour_text(VANILLA[0][5]) }, " "))
command("oreEchoes", "on")
eq("mixed-case ramp key: saved lowercase", serialize(parse(world.files[SETTINGS_PATH]).ramps), '{"coldcaverns":[[1,2,3]]}')

-- An old file holds every default ramp under its lowercase key; a player who typed a mixed-case key
-- also has that spelling. The ramp that differs from the default is kept (on disk too), and every
-- other spelling of the biome is dropped with a line.
local collided = {}
for biome, ramp in pairs(RAMPS) do collided[biome] = ramp end
collided.ColdCaverns = { { 255, 0, 0 } }
load_mod({ files = { [SETTINGS_PATH] = serialize({ ramps = collided }) }, level = new_level({ biome = "coldcaverns" }) })
eq("spelling collision: the custom ramp is applied", ramp_text(BLIP_TYPE.Default), "0,0,0,0 255,0,0,255 "
    .. table.concat({ colour_text(VANILLA[0][3]), colour_text(VANILLA[0][4]), colour_text(VANILLA[0][5]) }, " "))
eq("spelling collision: rewritten once", #world.writes, 1)
eq("spelling collision: the custom ramp kept on disk, lowercase", serialize(parse(world.files[SETTINGS_PATH]).ramps),
    '{"coldcaverns":[[255,0,0]]}')
eq("spelling collision: the dropped spelling logged",
    count_prints('settings: ramps has "coldcaverns" and "ColdCaverns" for the biome coldcaverns; using "ColdCaverns".'), 1)
eq("spelling collision: no other settings line", count_prints("settings:"), 1)

-- Two spellings that both differ from the default: the one the player typed (not all lowercase) is
-- kept, and of several such, the first in sort order; each other spelling is logged.
load_mod({ files = { [SETTINGS_PATH] = '{"ramps":{"EndZone":[[4,5,6]],"endzone":[[7,8,9]],"ENDZONE":[[1,1,1]]}}' },
    level = new_level({ biome = "endzone" }) })
eq("two custom spellings: the typed one kept", serialize(MiningSonarPlusExtras.Settings.ramps.endzone), "[[1,1,1]]")
eq("two custom spellings: applied", ramp_text(BLIP_TYPE.Default), "0,0,0,0 1,1,1,255 "
    .. table.concat({ colour_text(VANILLA[0][3]), colour_text(VANILLA[0][4]), colour_text(VANILLA[0][5]) }, " "))
eq("two custom spellings: each dropped one logged", count_prints('for the biome endzone; using "ENDZONE".'), 2)
check("two custom spellings: names EndZone", count_prints('ramps has "EndZone" and "ENDZONE"') == 1)
check("two custom spellings: names endzone", count_prints('ramps has "endzone" and "ENDZONE"') == 1)
eq("two custom spellings: kept on disk", serialize(parse(world.files[SETTINGS_PATH]).ramps), '{"endzone":[[1,1,1]]}')

-- Wrong-typed keys load with the defaults, one line per key.
load_mod({ files = { [SETTINGS_PATH] = '{"ramps":5,"border":"yes"}' }, level = new_level({ biome = "endzone" }) })
eq("wrong types: border default", MiningSonarPlusExtras.Settings.border, true)
eq("wrong types: no ramps", next(MiningSonarPlusExtras.Settings.ramps), nil)
eq("wrong types: default ramp applied", ramp_text(BLIP_TYPE.Default), expected_ramp_text(RAMPS.endzone))
eq("wrong types: border reset logged", count_prints("settings: border is not true or false, using true."), 1)
eq("wrong types: ramps reset logged", count_prints("settings: ramps is not an object"), 1)
check("wrong types: loads its hooks", hook("think") ~= nil and world.commands.sonarextras ~= nil)

-- A 1.0.0 file saved "ramps":null when no ramp was changed: it means no custom ramps, loads silently and
-- is rewritten once without the key.
load_mod({ files = { [SETTINGS_PATH] = '{"ramps":null,"biomeColours":true,"plantScanner":false,"oreEchoes":true,"border":true}' },
    level = new_level({ biome = "endzone" }) })
eq("null ramps: no warning", count_prints("ramps is not an object"), 0)
eq("null ramps: no custom ramps", next(MiningSonarPlusExtras.Settings.ramps), nil)
eq("null ramps: default ramp applied", ramp_text(BLIP_TYPE.Default), expected_ramp_text(RAMPS.endzone))
eq("null ramps: other settings kept", MiningSonarPlusExtras.Settings.plantScanner, false)
eq("null ramps: rewritten without the key", serialize(parse(world.files[SETTINGS_PATH])),
    '{"biomeColours":true,"border":true,"oreEchoes":true,"plantScanner":false}')
load_mod({ files = { [SETTINGS_PATH] = world.files[SETTINGS_PATH] }, level = new_level({ biome = "endzone" }) })
eq("null ramps: next load writes nothing", #world.writes, 0)

load_mod({ files = { [SETTINGS_PATH] = "not json" } })
eq("unreadable file: defaults used", MiningSonarPlusExtras.Settings.biomeColours, true)
eq("unreadable file: one log line", count_prints("could not read " .. SETTINGS_PATH), 1)
eq("unreadable file: the cause is logged", count_prints("(not valid JSON: "), 1)
eq("unreadable file: left as it is", world.files[SETTINGS_PATH], "not json")
command("oreEchoes", "off")
eq("unreadable file: a command applies in memory", MiningSonarPlusExtras.Settings.oreEchoes, false)
eq("unreadable file: a command does not write over it", world.files[SETTINGS_PATH], "not json")
eq("unreadable file: says why it was not saved", count_prints("not saved"), 1)
world.files[SETTINGS_PATH] = '{"plantScanner":false}'
command("reload")
command("border", "off")
eq("fixed file after reload: a command saves", serialize(parse(world.files[SETTINGS_PATH])),
    '{"biomeColours":true,"border":false,"oreEchoes":true,"plantScanner":false}')

load_mod({ files = { [SETTINGS_PATH] = "5" } })
eq("a JSON number: cause logged", count_prints("(not a JSON object)"), 1)
load_mod({ files = { [SETTINGS_PATH] = '[{"biomeColours":false}]' } })
eq("a JSON array: one line with the cause", count_prints("could not read " .. SETTINGS_PATH .. " (not a JSON object)"), 1)
eq("a JSON array: defaults for the session", MiningSonarPlusExtras.Settings.biomeColours, true)
command("oreEchoes", "off")
eq("a JSON array: the file is left as it is", world.files[SETTINGS_PATH], '[{"biomeColours":false}]')
eq("a JSON array: nothing written", #world.writes, 0)
load_mod({ files = { [SETTINGS_PATH] = "{}" } })
eq("an empty object: loads with the defaults", count_prints("could not read"), 0)

-- AC2: the sonarextras command ------------------------------------------------------------------------------

load_mod()
command()
eq("sonarextras prints the four states", last_print(),
    "[MiningSonarPlusExtras] biomeColours on, plantScanner on, oreEchoes on, border on")
local writes_before = #world.writes
command("plantScanner", "off")
eq("sonarextras plantScanner off: applied", MiningSonarPlusExtras.Settings.plantScanner, false)
eq("sonarextras plantScanner off: saved", parse(world.files[SETTINGS_PATH]).plantScanner, false)
eq("sonarextras plantScanner off: one write", #world.writes, writes_before + 1)
command("PLANTSCANNER", "On")
eq("feature names and values are case-insensitive", MiningSonarPlusExtras.Settings.plantScanner, true)
command("bogus", "on")
check("unknown feature: usage", string.find(last_print(), "usage", 1, true) ~= nil)
command("oreEchoes", "maybe")
check("bad value: usage", string.find(last_print(), "usage", 1, true) ~= nil)
eq("bad value: unchanged", MiningSonarPlusExtras.Settings.oreEchoes, true)
for _, path in ipairs(world.writes) do
    eq("writes only to the save folder", path, SETTINGS_PATH)
end

-- AC3: biome colours ------------------------------------------------------------------------------------

local level = new_level({ biome = "coldcaverns" })
load_mod({ level = level })
eq("level loaded at start: coldcaverns ramp", ramp_text(BLIP_TYPE.Default), expected_ramp_text(RAMPS.coldcaverns))
for key = 1, 4 do
    eq("other BlipType " .. key .. " untouched", ramp_text(key), vanilla_text(key))
end

for biome, ramp in pairs(RAMPS) do
    load_mod({ level = new_level({ biome = biome }) })
    eq("ramp for " .. biome, ramp_text(BLIP_TYPE.Default), expected_ramp_text(ramp))
end

load_mod({ level = new_level({ biome = "outpostlevel" }) })
eq("unlisted biome keeps vanilla", ramp_text(BLIP_TYPE.Default), vanilla_text(BLIP_TYPE.Default))

-- Biome change seen by the think poll alone, throttled.
level = new_level({ biome = "coldcaverns", seed = "a" })
load_mod({ level = level })
Level.Loaded = new_level({ biome = "endzone", seed = "b" })
think(POLL - 1)
eq("poll is throttled: not yet", ramp_text(BLIP_TYPE.Default), expected_ramp_text(RAMPS.coldcaverns))
think(1)
eq("biome change found by the think poll", ramp_text(BLIP_TYPE.Default), expected_ramp_text(RAMPS.endzone))

-- And by roundStart alone, at once.
Level.Loaded = new_level({ biome = "europanridge", seed = "c" })
capture(hook("roundStart"))
eq("biome change found by roundStart", ramp_text(BLIP_TYPE.Default), expected_ramp_text(RAMPS.europanridge))

-- Round end restores while the level is still loaded, and the poll does not put the ramp back.
capture(hook("roundEnd"))
eq("round end restores vanilla", ramp_text(BLIP_TYPE.Default), vanilla_text(BLIP_TYPE.Default))
think(POLL * 3)
eq("after round end the poll keeps vanilla", ramp_text(BLIP_TYPE.Default), vanilla_text(BLIP_TYPE.Default))
capture(hook("roundStart"))
eq("next round start applies again", ramp_text(BLIP_TYPE.Default), expected_ramp_text(RAMPS.europanridge))
capture(hook("roundEnd"))
Level.Loaded = new_level({ biome = "thegreatsea", seed = "d" })
think(POLL)
eq("a new level after round end applies without roundStart", ramp_text(BLIP_TYPE.Default),
    expected_ramp_text(RAMPS.thegreatsea))
Level.Loaded = nil
think(POLL)
eq("no level: vanilla", ramp_text(BLIP_TYPE.Default), vanilla_text(BLIP_TYPE.Default))

-- Toggle off restores; on applies again; both save.
Level.Loaded = new_level({ biome = "coldcaverns", seed = "e" })
think(POLL)
command("biomeColours", "off")
eq("toggle off restores vanilla at once", ramp_text(BLIP_TYPE.Default), vanilla_text(BLIP_TYPE.Default))
think(POLL * 2)
eq("toggle off: poll keeps vanilla", ramp_text(BLIP_TYPE.Default), vanilla_text(BLIP_TYPE.Default))
command("biomeColours", "on")
eq("toggle on applies at once", ramp_text(BLIP_TYPE.Default), expected_ramp_text(RAMPS.coldcaverns))

-- LuaCs stop restores; a reload after it saves true vanilla as the originals.
capture(hook("stop"))
eq("stop restores vanilla", ramp_text(BLIP_TYPE.Default), vanilla_text(BLIP_TYPE.Default))
local shared_gradient = world.gradient
load_mod({ gradient = shared_gradient, level = new_level({ biome = "endzone" }) })
capture(hook("roundEnd"))
eq("reload after stop: originals are vanilla", ramp_text(BLIP_TYPE.Default), vanilla_text(BLIP_TYPE.Default))

-- sonarextras reload re-reads the ramps and reapplies them.
load_mod({ level = new_level({ biome = "endzone" }) })
local settings = parse(world.files[SETTINGS_PATH])
settings.ramps = {}
settings.ramps.endzone = { { 9, 9, 9 }, { 8, 8, 8, 128 } }
world.files[SETTINGS_PATH] = serialize(settings)
command("reload")
eq("reload: new ramp applied, the rest of the ramp vanilla", ramp_text(BLIP_TYPE.Default),
    "0,0,0,0 9,9,9,255 8,8,8,128 " .. colour_text(VANILLA[0][4]) .. " " .. colour_text(VANILLA[0][5]))
settings.ramps.endzone = {}
world.files[SETTINGS_PATH] = serialize(settings)
command("reload")
eq("reload: an empty ramp keeps vanilla", ramp_text(BLIP_TYPE.Default), vanilla_text(BLIP_TYPE.Default))
settings.ramps.endzone = "purple"
world.files[SETTINGS_PATH] = serialize(settings)
command("reload")
eq("bad ramp: the default ramp is used", ramp_text(BLIP_TYPE.Default), expected_ramp_text(RAMPS.endzone))
eq("bad ramp: logged once", count_prints("ramp in"), 1)
think(POLL * 2)
eq("bad ramp: still logged once", count_prints("ramp in"), 1)

-- Per-colour validation: clamped to 0..255 and rounded; a colour that is not a list of numbers, or a
-- ramp that is a JSON object, makes the whole ramp invalid (the default ramp, one line).
local function ramp_after_reload(ramp_json, biome)
    biome = biome or "endzone"
    world.files[SETTINGS_PATH] = '{"ramps":{"' .. biome .. '":' .. ramp_json .. '}}'
    command("reload")
    return ramp_text(BLIP_TYPE.Default)
end
local after_one = " " .. table.concat({ colour_text(VANILLA[0][3]), colour_text(VANILLA[0][4]),
    colour_text(VANILLA[0][5]) }, " ")
eq("ramp colour clamped and rounded", ramp_after_reload("[[300,-5,1.6]]"), "0,0,0,0 255,0,2,255" .. after_one)
local warned = count_prints("ramp in")
eq("ramp colour not a list: default ramp", ramp_after_reload("[5]"), expected_ramp_text(RAMPS.endzone))
eq("ramp colour not a list: one line", count_prints("ramp in"), warned + 1)
eq("ramp colour not numbers: default ramp", ramp_after_reload('[["a",1,2]]'), expected_ramp_text(RAMPS.endzone))
eq("ramp colour not numbers: one line", count_prints("ramp in"), warned + 2)
eq("ramp that is an object: default ramp", ramp_after_reload('{"first":[1,2,3]}'), expected_ramp_text(RAMPS.endzone))
eq("ramp that is an object: one line", count_prints("ramp in"), warned + 3)

-- A ramp for a biome with no default ramp (e.g. a mod's) is applied; a bad one keeps vanilla.
load_mod({ level = new_level({ biome = "modbiome" }) })
eq("biome without a default: vanilla", ramp_text(BLIP_TYPE.Default), vanilla_text(BLIP_TYPE.Default))
eq("biome without a default: its ramp applied", ramp_after_reload("[[1,2,3]]", "ModBiome"), "0,0,0,0 1,2,3,255" .. after_one)
eq("biome without a default: a bad ramp keeps vanilla", ramp_after_reload('"red"', "modbiome"),
    vanilla_text(BLIP_TYPE.Default))
eq("biome without a default: one line", count_prints("the modbiome ramp in"), 1)
check("biome without a default: says vanilla", count_prints("using vanilla colours.") == 1)

-- LuaCs stop restores only colours this mod applied: another mod's later edit to the shared table stays.
load_mod({ level = new_level({ biome = "coldcaverns" }) })
command("biomeColours", "off")
world.gradient[BLIP_TYPE.Default][1] = colour(1, 2, 3) -- another mod's colour, after ours were removed
capture(hook("stop"))
eq("stop with no ramp applied: another mod's colour kept", colour_text(world.gradient[BLIP_TYPE.Default].store[1]),
    "1,2,3,255")
load_mod()
world.gradient[BLIP_TYPE.Default][1] = colour(1, 2, 3)
capture(hook("stop"))
eq("stop with no level: another mod's colour kept", colour_text(world.gradient[BLIP_TYPE.Default].store[1]),
    "1,2,3,255")

-- A colour write that throws part-way stops biomeColours once and puts back every vanilla colour;
-- the other features go on.
load_mod({ level = new_level({ biome = "coldcaverns" }), fail_colour_write = 2 })
eq("colour write fails: one line", count_prints("biomeColours stopped after an error:"), 1)
eq("colour write fails: vanilla colours", ramp_text(BLIP_TYPE.Default), vanilla_text(BLIP_TYPE.Default))
Level.Loaded = new_level({ biome = "endzone", seed = "x" })
think(POLL)
eq("colour write fails: stays vanilla", ramp_text(BLIP_TYPE.Default), vanilla_text(BLIP_TYPE.Default))
eq("colour write fails: still one line", count_prints("biomeColours stopped after an error:"), 1)
command()
check("colour write fails: shown in the states", string.find(last_print(),
    "biomeColours stopped after an error, plantScanner on, oreEchoes on, border on", 1, true) ~= nil)

-- AC4: plant markers ------------------------------------------------------------------------------------

local function plant_level()
    return new_level({ biome = "coldcaverns", clusters = {
        { Resources = { new_resource({ name = "Fiber Plant", x = 100, y = 0, tags = { "plant" } }),
            new_resource({ name = "Fiber Plant", x = 300, y = 200, tags = { "plant" } }) } },
        { Resources = { new_resource({ name = "Iron Ore", x = 500, y = 0, tags = { "ore" } }) } },
        { Resources = { new_resource({ name = "Picked", x = 700, y = 0, tags = { "plant" }, holdable = { Attached = false } }) } },
        { Resources = { new_resource({ name = "Gone", x = 800, y = 0, tags = { "plant" }, removed = true }) } },
        { Resources = { new_resource({ name = "Poppy", x = 900, y = 0, tags = { "plant" }, holdable = false }) } },
        { Resources = { new_resource({ name = "Behind", x = -400, y = 0, tags = { "plant" } }) } },
        { Resources = { new_resource({ name = "Far", x = 20000, y = 0, tags = { "plant" } }) } },
        {}, -- a cluster whose Resources is nil
    }, abyss = {
        { Resources = { new_resource({ name = "Abyss Plant", x = 50, y = 50, tags = { "plant" } }) } },
    } })
end

load_mod({ level = plant_level() })
local sonar = new_sonar()
draw(sonar)
local labels = {}
for _, m in ipairs(sonar.markers) do labels[#labels + 1] = m.label end
eq("plant markers: clusters in range, in the cone, present", table.concat(labels, ","), "Fiber Plant,Poppy,Abyss Plant")
local marker = sonar.markers[1]
eq("marker: at the cluster centre x", marker.pos.X, 200)
eq("marker: at the cluster centre y", marker.pos.Y, 100)
eq("marker: mineral icon", marker.icon.Value, "mineral")
eq("marker: stable id", marker.id, "mspextras.cluster1")
eq("marker: sprite batch passed", marker.batch, "batch")
eq("marker: radius as vanilla's mineral markers", marker.radius, 95)
eq("marker: centre from the private field", marker.center.X, 500)
eq("marker: text only on mouse-over", marker.mouse_only, true)
eq("marker: all ten arguments", marker.count, 10)
eq("marker: transducer without a submarine", marker.transducer.X, 0)

local in_sub = new_sonar({ submarine = {} })
draw(in_sub)
eq("in a submarine: transducer moved by DisplayOffset", in_sub.markers[1].transducer.X, 7)

local function plant_markers(opts)
    local s = new_sonar(opts)
    draw(s)
    return #s.markers
end
eq("all conditions: markers drawn", plant_markers({}), 3)
eq("no upgrade: no markers", plant_markers({ upgrade = false }), 0)
eq("passive mode: no markers", plant_markers({ mode = MODE.Passive }), 0)
eq("no power: no markers", plant_markers({ power = false }), 0)
eq("inside a hull detecting walls: no markers", plant_markers({ hull = {}, detect_walls = true }), 0)
eq("inside a hull, not detecting walls: markers", plant_markers({ hull = {} }), 3)
eq("weak signal: no markers", plant_markers({ weak_signal = true }), 0)
eq("no mineral scanner needed", plant_markers({ scanner = false, use_scanner = false }), 3)
eq("disrupted direction: marker hidden", plant_markers({ disrupted = {
    { Item1 = { X = 0, Y = 1 }, Item2 = 0.5 } } }), 2)
world.disruption_reads = 0
eq("disruption read: three markers", plant_markers({ disrupted = { { Item1 = { X = 0, Y = 1 }, Item2 = 0.01 } } }), 3)
eq("disruption read once per draw, not per cluster", world.disruption_reads, 1)
eq("disruption unreadable: markers still drawn", plant_markers({ disruption_unreadable = true }), 3)
eq("disruption unreadable: logged once", count_prints("could not read sonar disruption"), 1)
world.disruption_reads = 0
plant_markers({ disruption_unreadable = true })
eq("disruption unreadable: still logged once", count_prints("could not read sonar disruption"), 1)
eq("disruption unreadable: not read again this session", world.disruption_reads, 0)
eq("disruption unreadable: later disruption ignored", plant_markers({ disrupted = {
    { Item1 = { X = 0, Y = 1 }, Item2 = 0.5 } } }), 3)
Game.GameSession = nil
eq("no game session: no markers", plant_markers({}), 0)
Game.GameSession = { Missions = {} }
command("plantScanner", "off")
eq("plantScanner off: no markers", plant_markers({}), 0)
command("plantScanner", "on")
eq("plantScanner on again: markers", plant_markers({}), 3)

-- Built once per level: a plant added later shows only on the next level.
local function add_late_plant(lvl)
    local list = lvl.PathPoints[1].ClusterLocations
    list[#list + 1] = { Resources = { new_resource({ name = "Late", x = 60, y = 0, tags = { "plant" } }) } }
end
add_late_plant(Level.Loaded)
eq("cluster list cached for the level", plant_markers({}), 3)
local next_level = plant_level()
next_level.LevelData.Seed = "next"
add_late_plant(next_level)
Level.Loaded = next_level
think(POLL)
eq("new level: clusters rebuilt", plant_markers({}), 4)

-- Retry: the same biome and seed regenerated with new items. The old level is still drawn after
-- round end, so only the round start reset drops the stale list.
local function remove_all(lvl)
    for _, point in ipairs(lvl.PathPoints) do
        for _, cluster in ipairs(point.ClusterLocations) do
            for _, item in ipairs(cluster.Resources or {}) do item.Removed = true end
        end
    end
    for _, cluster in ipairs(lvl.AbyssResources) do
        for _, item in ipairs(cluster.Resources) do item.Removed = true end
    end
end
load_mod({ level = plant_level() })
eq("retry: markers before", plant_markers({}), 3)
remove_all(Level.Loaded)
capture(hook("roundEnd"))
eq("retry: old level after round end, all harvested", plant_markers({}), 0)
Level.Loaded = plant_level()
capture(hook("roundStart"))
think(POLL)
eq("retry with the same seed: plant markers rebuilt", plant_markers({}), 3)

-- AC5: ore echoes -----------------------------------------------------------------------------------------

local function ore_level()
    return new_level({ biome = "coldcaverns", clusters = {
        { Resources = { new_resource({ name = "Iron", x = 300, y = 0, tags = { "ore" } }),
            new_resource({ name = "Plant", x = 310, y = 0, tags = { "plant" } }) } },
        { Resources = { new_resource({ name = "In hull", x = 400, y = 0, tags = { "ore" }, hull = {} }) } },
        { Resources = { new_resource({ name = "Picked up", x = 500, y = 0, tags = { "ore" }, inventory = {} }) } },
        { Resources = { new_resource({ name = "Removed", x = 600, y = 0, tags = { "ore" }, removed = true }) } },
        { Resources = { new_resource({ name = "Out of ring", x = 5000, y = 0, tags = { "ore" } }) } },
        { Resources = { new_resource({ name = "Out of cone", x = -800, y = 0, tags = { "ore" } }) } },
    } })
end

load_mod({ level = ore_level() })
local function echoes(opts, overrides)
    local s = new_sonar(opts)
    ping(s, overrides)
    return s.blips
end
local blips = echoes({})
eq("ore echoes: only ores outside hulls, not picked up, in the ring and cone", #blips, 1)
local blip = blips[1]
check("echo near the ore", blip and math.abs(blip.Position.X - 300) <= 20 and math.abs(blip.Position.Y) <= 20)
eq("echo is strong (ping strength)", blip and blip.FadeTimer, 2.0)
eq("echo scale", blip and blip.Scale, 2.0)
eq("echo blip type Default", blip and blip.BlipType, BLIP_TYPE.Default)
eq("passive ping: no echoes", #echoes({}, { passive = true }), 0)
eq("scanner off: no echoes", #echoes({ use_scanner = false }), 0)
eq("no scanner: no echoes", #echoes({ scanner = false }), 0)
eq("inside a hull detecting walls: no echoes", #echoes({ hull = {}, detect_walls = true }), 0)
eq("ring already passed the ore: no echo", #echoes({}, { prevPingRadius = 350, pingRadius = 400 }), 0)
eq("display scale applies to the ring", #echoes({}, { displayScale = 0.5, prevPingRadius = 100, pingRadius = 200 }), 1)
eq("ring from the ping source", #echoes({}, { pingSource = { X = 300, Y = 950 } }), 1)
eq("ring from the ping source, not the transducer", #echoes({}, { pingSource = { X = 300, Y = 1500 } }), 0)
command("oreEchoes", "off")
eq("oreEchoes off: no echoes", #echoes({}), 0)
command("oreEchoes", "on")
eq("oreEchoes on again: echoes", #echoes({}), 1)

-- An ore removed after the list was built (mined and deconstructed) gives no echo.
Level.Loaded.PathPoints[1].ClusterLocations[1].Resources[1].Removed = true
eq("ore removed after the list was built: no echo", #echoes({}), 0)

-- Retry with the same seed: the ore list is rebuilt at round start.
load_mod({ level = ore_level() })
eq("retry: echoes before", #echoes({}), 1)
remove_all(Level.Loaded)
capture(hook("roundEnd"))
eq("retry: old level after round end, all mined", #echoes({}), 0)
Level.Loaded = ore_level()
capture(hook("roundStart"))
think(POLL)
eq("retry with the same seed: ore echoes rebuilt", #echoes({}), 1)

-- Mining-mission ores sit outside the cluster lists. GameSession.Missions is a List (a table copy);
-- SpawnedResources is a dictionary ValueCollection, which MoonSharp hands over as an iterator.
local function mineral_mission(lists, broken)
    return setmetatable({ type_name = "Barotrauma.MineralMission" }, {
        __index = function(_, key)
            if key ~= "SpawnedResources" then return nil end
            if broken then error("cannot convert ValueCollection") end
            local i = 0
            return function()
                i = i + 1
                return lists[i]
            end
        end,
    })
end
load_mod({ level = ore_level() })
Game.GameSession.Missions = {
    { type_name = "Barotrauma.SalvageMission" },
    mineral_mission({
        { new_resource({ name = "Quartz", x = 0, y = 700, tags = { "ore" } }),
            new_resource({ name = "Quartz", x = 0, y = 720, tags = { "ore" } }) },
        { new_resource({ name = "Not ore", x = 0, y = 740, tags = { "plant" } }) },
    }),
}
eq("mission ores echo as well", #echoes({}), 3)
eq("mission ores: no log line", count_prints("mining missions"), 0)

load_mod({ level = ore_level() })
Game.GameSession.Missions = { mineral_mission({}, true) }
eq("mission ores unreadable: level ores still echo", #echoes({}), 1)
eq("mission ores unreadable: logged once", count_prints("could not read the mining missions' ores"), 1)
capture(hook("roundStart"))
eq("mission ores unreadable: rebuilt list, still echoes", #echoes({}), 1)
eq("mission ores unreadable: still logged once", count_prints("could not read the mining missions' ores"), 1)
check("mission ores unreadable: oreEchoes not stopped", count_prints("oreEchoes stopped") == 0)

-- AC6: a failed prerequisite disables only its feature ------------------------------------------------------

local function failing(opts)
    opts.level = ore_level()
    load_mod(opts)
end

failing({ fails = { [COLOR_ARRAY] = true } })
eq("Color[] fails: one line naming biomeColours", count_prints("biomeColours unavailable:"), 1)
eq("Color[] fails: vanilla colours", ramp_text(BLIP_TYPE.Default), vanilla_text(BLIP_TYPE.Default))
check("Color[] fails: load line says so", string.find(last_print(), "biomeColours unavailable", 1, true) ~= nil
    and string.find(last_print(), "plantScanner on, oreEchoes on", 1, true) ~= nil)
eq("Color[] fails: ore echoes still work", #echoes({}), 1)
think(POLL)
command("biomeColours", "on")
eq("Color[] fails: still one line", count_prints("biomeColours unavailable:"), 1)

-- A RegisterType that returns but still leaves a copy is caught by the probe, per feature.
failing({ register_noop = true })
eq("RegisterType leaves a copy: biomeColours unavailable", count_prints("biomeColours unavailable:"), 1)
eq("RegisterType leaves a copy: oreEchoes unavailable", count_prints("oreEchoes unavailable:"), 1)
eq("RegisterType leaves a copy: plantScanner still on", count_prints("plantScanner unavailable"), 0)
eq("RegisterType leaves a copy: vanilla colours", ramp_text(BLIP_TYPE.Default), vanilla_text(BLIP_TYPE.Default))

failing({ fails = { [BLIP_LIST] = true } })
eq("List<SonarBlip> fails: one line naming oreEchoes", count_prints("oreEchoes unavailable:"), 1)
eq("List<SonarBlip> fails: no ore patch", world.patches["MiningSonarPlusExtras.oreEchoes"], nil)
eq("List<SonarBlip> fails: colours still applied", ramp_text(BLIP_TYPE.Default), expected_ramp_text(RAMPS.coldcaverns))
check("List<SonarBlip> fails: plant patch still installed", world.patches["MiningSonarPlusExtras.plantMarkers"] ~= nil)

failing({ fails = { ["Sonar.DrawMarker()"] = true } })
eq("DrawMarker unlock fails: one line naming plantScanner", count_prints("plantScanner unavailable:"), 1)
eq("DrawMarker unlock fails: no plant patch", world.patches["MiningSonarPlusExtras.plantMarkers"], nil)
eq("DrawMarker unlock fails: ore echoes still work", #echoes({}), 1)

failing({ fails = { ["Patch.Ping"] = true } })
eq("Ping patch fails: one line naming oreEchoes", count_prints("oreEchoes unavailable:"), 1)
check("Ping patch fails: others on", string.find(last_print(), "biomeColours on, plantScanner on", 1, true) ~= nil)

failing({ fails = { ["Sonar.blipColorGradient"] = true } })
eq("gradient unlock fails: one line naming biomeColours", count_prints("biomeColours unavailable:"), 1)
check("gradient unlock fails: stop does not error", pcall(capture, hook("stop")))
check("gradient unlock fails: round end does not error", pcall(capture, hook("roundEnd")))
check("gradient unlock fails: reload does not error", pcall(command, "reload"))

-- A runtime error logs once and stops only that feature.
load_mod({ level = ore_level() })
local broken = new_sonar()
getmetatable(broken).__index = function(_, key)
    if key == "HasMineralScanner" then error("boom") end
    return nil
end
ping(broken)
ping(broken)
ping(broken)
eq("runtime error: logged once", count_prints("oreEchoes stopped after an error"), 1)
eq("runtime error: the feature stops", #echoes({}), 0)
eq("runtime error: plant markers unaffected", plant_markers({}), 1)
command()
check("runtime error: shown in the states", string.find(last_print(), "oreEchoes stopped after an error", 1, true) ~= nil)

local colour_fail = plant_level()
load_mod({ level = colour_fail, fail_colour_write = 3 })
eq("colour write fails mid-apply: one line", count_prints("biomeColours stopped after an error:"), 1)
eq("colour write fails mid-apply: vanilla colours", ramp_text(BLIP_TYPE.Default), vanilla_text(BLIP_TYPE.Default))
eq("colour write fails mid-apply: plant markers still drawn", plant_markers({}), 3)

load_mod({ level = new_level({ biome = "endzone" }) })
Level.Loaded = setmetatable({}, { __index = function() error("level boom") end })
think(POLL)
think(POLL)
eq("level read error: logged once", count_prints("could not read the loaded level"), 1)
eq("level read error: vanilla colours", ramp_text(BLIP_TYPE.Default), vanilla_text(BLIP_TYPE.Default))

-- BT4: the biome border ---------------------------------------------------------------------------------

local function variant(biome) return MOD_DIR .. "/Assets/sonarOverlay_" .. biome .. ".png" end

-- Sonars with the Look overlay (two, every one from the same XML), vanilla's, another mod's with the
-- same file name, a package whose name only ends like the Look's, and none.
local function border_world(biome, extra)
    local look = { origin = { X = 0.25, Y = 0.75 }, size = { X = 512, Y = 256 }, depth = 0.2 }
    local look1, look2 = new_sprite(LOOK_OVERLAY, look),
        new_sprite(GAME_DIR .. "LOCALMODS/MiningSonarPlusLook/Assets/SONAROVERLAY.png", look)
    local vanilla = new_sprite(GAME_DIR .. "Content/Items/Command/sonaroverlay.png")
    local other = new_sprite(GAME_DIR .. "LocalMods/OtherSonar/Assets/sonarOverlay.png")
    local lookalike = new_sprite(GAME_DIR .. "LocalMods/NotMiningSonarPlusLook/Assets/sonarOverlay.png")
    local items, sonars = {}, {}
    for i, sprite in ipairs({ look1, look2, vanilla, other, lookalike, false }) do
        items[i], sonars[i] = sonar_item(sprite or nil)
    end
    items[#items + 1] = { Removed = false, GetComponentString = function() return nil end } -- not a sonar
    local opts = { items = items, level = new_level({ biome = biome, seed = "b1" }) }
    for k, v in pairs(extra or {}) do opts[k] = v end
    load_mod(opts)
    return { items = items, sonars = sonars, look1 = look1, look2 = look2, vanilla = vanilla, other = other,
        lookalike = lookalike }
end

local function overlay_of(sonar) return rawget(sonar, "state").screenOverlay end

-- An item spawned mid-round: it joins Item.ItemList and LuaCs calls the item.created hooks.
local function create_item(item)
    world.items[#world.items + 1] = item
    local fn = world.hooks["item.created/MiningSonarPlusExtras.itemCreated"]
    if fn then capture(fn, item) end
end

-- What the game does when a sonar item is removed: Sonar.RemoveComponentSpecific Remove()s the
-- sonar's own screenOverlay (sonar_shared.cs:385-392), whatever sprite that is.
local function remove_sonar_item(item, sonar)
    item.Removed = true
    local overlay = overlay_of(sonar)
    if overlay ~= nil then overlay.Remove() end
    for i, it in ipairs(world.items) do
        if it == item then table.remove(world.items, i) break end
    end
end

local function count_live_variants()
    local n = 0
    for _, sprite in ipairs(world.sprites) do
        if sprite.removed == 0 then n = n + 1 end
    end
    return n
end

local b = border_world("coldcaverns")
check("hook item.created registered with a mod-unique id",
    world.hooks["item.created/MiningSonarPlusExtras.itemCreated"] ~= nil)
eq("border: Look overlay swapped for the biome variant", overlay_of(b.sonars[1]).file, variant("coldcaverns"))
eq("border: a second Look sonar too", overlay_of(b.sonars[2]).file, variant("coldcaverns"))
check("border: each sonar has its own sprite", overlay_of(b.sonars[1]) ~= overlay_of(b.sonars[2]))
check("border: both draw", draws(overlay_of(b.sonars[1])) and draws(overlay_of(b.sonars[2])))
eq("border: the variants share one texture", overlay_of(b.sonars[1]).Texture, overlay_of(b.sonars[2]).Texture)
eq("border: vanilla overlay left alone", overlay_of(b.sonars[3]), b.vanilla)
eq("border: another mod's overlay of the same name left alone", overlay_of(b.sonars[4]), b.other)
eq("border: a package whose name ends like the Look's left alone", overlay_of(b.sonars[5]), b.lookalike)
eq("border: a sonar without an overlay stays without", overlay_of(b.sonars[6]), nil)
local tinted = overlay_of(b.sonars[1])
eq("border: relative origin copied from the original", serialize(tinted.RelativeOrigin), serialize(b.look1.RelativeOrigin))
eq("border: size copied from the original", serialize(tinted.size), serialize(b.look1.size))
eq("border: depth copied from the original", tinted.Depth, b.look1.Depth)
eq("border: one sprite per swapped sonar", #world.sprites, 2)
eq("border: one full scan at load", world.item_list_reads, 1)
eq("border: no log line", #world.printed, 1)

-- The poll costs nothing per item: no scan of Item.ItemList, no new sprite.
think(POLL * 5)
eq("border: polls do not scan the item list", world.item_list_reads, 1)
eq("border: poll builds no new sprite", #world.sprites, 2)

-- A sonar created mid-round is queued by item.created and swapped by the next poll.
local late_look = new_sprite(LOOK_OVERLAY)
local late_item, late_sonar = sonar_item(late_look)
create_item(late_item)
create_item({ Removed = false, GetComponentString = function() return nil end })
local gone_item, gone_sonar = sonar_item(new_sprite(LOOK_OVERLAY))
create_item(gone_item)
remove_sonar_item(gone_item, gone_sonar) -- removed again before the poll ran
think(POLL)
eq("border: a sonar created mid-round gets the variant", overlay_of(late_sonar).file, variant("coldcaverns"))
check("border: and it draws", draws(overlay_of(late_sonar)))
eq("border: an item removed before the poll is skipped", overlay_of(gone_sonar).FullPath, LOOK_OVERLAY)
eq("border: mid-round sonars need no full scan", world.item_list_reads, 1)
think(POLL * 3)
eq("border: the queue is drained once", #world.sprites, 3)

-- Each biome its own variant; a biome change restores (Remove()s the old variants) and rescans once.
local reads = world.item_list_reads
-- A fixed order that does not start with the world's biome (coldcaverns), so every step is a change.
for _, biome in ipairs({ "endzone", "europanridge", "theaphoticplateau", "thegreatsea", "hydrothermalwastes",
    "coldcaverns" }) do
    Level.Loaded = new_level({ biome = biome, seed = "s-" .. biome })
    think(POLL)
    eq("border: variant for " .. biome, overlay_of(b.sonars[1]).file, variant(biome))
    eq("border: " .. biome .. " other overlays still left alone", overlay_of(b.sonars[3]), b.vanilla)
    eq("border: " .. biome .. " one full scan", world.item_list_reads, reads + 1)
    reads = world.item_list_reads
    think(POLL * 2)
    eq("border: " .. biome .. " no scan on the following polls", world.item_list_reads, reads)
end
eq("border: old variants Remove()d on a biome change", count_live_variants(), 3)

-- An unlisted biome keeps the originals.
Level.Loaded = new_level({ biome = "outpostlevel", seed = "o" })
think(POLL)
eq("border: unlisted biome restores the original", overlay_of(b.sonars[1]), b.look1)
eq("border: unlisted biome restores the second", overlay_of(b.sonars[2]), b.look2)
eq("border: unlisted biome: no variant left", count_live_variants(), 0)

-- Round end restores, the poll does not reapply; round start applies again, with one full scan.
Level.Loaded = new_level({ biome = "endzone", seed = "e1" })
capture(hook("roundStart"))
eq("border: round start applies", overlay_of(b.sonars[1]).file, variant("endzone"))
capture(hook("roundEnd"))
eq("border: round end restores the original", overlay_of(b.sonars[1]), b.look1)
eq("border: round end restores every sonar", overlay_of(late_sonar), late_look)
check("border: round end: the originals draw", draws(b.look1) and draws(late_look))
local queued_item, queued_sonar = sonar_item(new_sprite(LOOK_OVERLAY))
create_item(queued_item) -- between rounds: not queued, the next round start scans
think(POLL * 3)
eq("border: after round end the poll keeps the original", overlay_of(b.sonars[1]), b.look1)
eq("border: after round end a new sonar is left alone", overlay_of(queued_sonar).FullPath, LOOK_OVERLAY)
reads = world.item_list_reads
capture(hook("roundStart"))
eq("border: next round start applies again", overlay_of(b.sonars[1]).file, variant("endzone"))
eq("border: round start scans the item list once", world.item_list_reads, reads + 1)
eq("border: round start picks up a sonar created between rounds", overlay_of(queued_sonar).file, variant("endzone"))
reads = world.item_list_reads
capture(hook("roundStart"))
eq("border: a second round start in the same biome scans again", world.item_list_reads, reads + 1)
eq("border: but swaps nothing twice", count_live_variants(), 4)
Level.Loaded = nil
think(POLL)
eq("border: no level restores", overlay_of(b.sonars[1]), b.look1)

-- Toggle off restores at once and saves; on applies again.
Level.Loaded = new_level({ biome = "europanridge", seed = "t" })
think(POLL)
command("border", "off")
eq("border off: original at once", overlay_of(b.sonars[1]), b.look1)
eq("border off: saved", parse(world.files[SETTINGS_PATH]).border, false)
think(POLL * 2)
eq("border off: poll keeps the original", overlay_of(b.sonars[1]), b.look1)
eq("border off: states", last_print(), "[MiningSonarPlusExtras] border off")
command("BORDER", "on")
eq("border on: variant again", overlay_of(b.sonars[1]).file, variant("europanridge"))

-- LuaCs stop restores every original and Remove()s every variant once.
capture(hook("stop"))
eq("border stop: original restored", overlay_of(b.sonars[1]), b.look1)
eq("border stop: second restored", overlay_of(b.sonars[2]), b.look2)
local removed_once = true
for _, sprite in ipairs(world.sprites) do
    if sprite.removed ~= 1 then removed_once = false end
end
check("border stop: each variant Remove()d exactly once", removed_once)
eq("border stop: the Look originals are not Remove()d", b.look1.removed + b.look2.removed + late_look.removed, 0)
check("border stop: the originals draw", draws(b.look1) and draws(b.look2) and draws(late_look))

-- A tinted sonar removed mid-round (sold, deconstructed): the game Remove()s the sprite it shows.
-- The other tinted sonars keep drawing, now and next round.
b = border_world("coldcaverns")
remove_sonar_item(b.items[1], b.sonars[1])
check("sonar removed: the other tinted sonar still draws", draws(overlay_of(b.sonars[2])))
think(POLL * 2)
check("sonar removed: still draws after the poll", draws(overlay_of(b.sonars[2])))
capture(hook("roundEnd"))
eq("sonar removed: its Look original Remove()d at round end, as the game would have", b.look1.removed, 1)
eq("sonar removed: the other sonar's original back", overlay_of(b.sonars[2]), b.look2)
eq("sonar removed: and not Remove()d", b.look2.removed, 0)
check("sonar removed: the other sonar's original draws", draws(b.look2))
capture(hook("roundStart"))
eq("sonar removed: next round the other sonar is tinted", overlay_of(b.sonars[2]).file, variant("coldcaverns"))
check("sonar removed: next round it draws", draws(overlay_of(b.sonars[2])))
eq("sonar removed: no error", count_prints("border stopped"), 0)

-- A setting off at load: nothing is swapped.
b = border_world("coldcaverns", { files = { [SETTINGS_PATH] = '{"border":false}' } })
eq("border off at load: original kept", overlay_of(b.sonars[1]), b.look1)
eq("border off at load: no sprite built", #world.sprites, 0)
eq("border off at load: no scan", world.item_list_reads, 0)
create_item((sonar_item(new_sprite(LOOK_OVERLAY))))
think(POLL)
eq("border off at load: a created sonar is left alone", #world.sprites, 0)

-- Without the Look add-on: border unavailable with one line naming it, no change, no sprite.
b = border_world("coldcaverns", { packages = { { Name = "Mining Sonar Plus", Dir = "LocalMods/MiningSonarPlus" } } })
eq("no Look add-on: overlays unchanged", overlay_of(b.sonars[1]), b.look1)
eq("no Look add-on: no sprite built", #world.sprites, 0)
eq("no Look add-on: one line naming border", count_prints("border unavailable: "), 1)
check("no Look add-on: the reason is given", count_prints("O'Clock Look add-on is not enabled") == 2)
check("no Look add-on: others on", string.find(last_print(), "biomeColours on, plantScanner on, oreEchoes on", 1, true) ~= nil)
eq("no Look add-on: nothing else printed", #world.printed, 2)
think(POLL * 3)
command("border", "on")
eq("no Look add-on: still one line", count_prints("border unavailable: "), 1)
eq("no Look add-on: still unchanged", overlay_of(b.sonars[1]), b.look1)
eq("no Look add-on: no scan", world.item_list_reads, 0)

-- The Look add-on from the Workshop: an absolute directory.
b = border_world("coldcaverns", { packages = { { Name = LOOK_NAME, Dir = "C:\\Barotrauma\\LocalMods\\MiningSonarPlusLook" } } })
eq("Look add-on at an absolute path: swapped", overlay_of(b.sonars[1]).file, variant("coldcaverns"))

-- The Look under its published name (the Workshop strips ':' from titles) and under its name before
-- publishing, which local copies built before then still carry.
for _, name in ipairs({ "Mining Sonar Plus O'Clock Look", "Mining Sonar Plus: O'Clock Look" }) do
    b = border_world("coldcaverns", { packages = { { Name = name, Dir = "LocalMods\\MiningSonarPlusLook" } } })
    eq("Look add-on named " .. name .. ": swapped", overlay_of(b.sonars[1]).file, variant("coldcaverns"))
    eq("Look add-on named " .. name .. ": no border unavailable line", count_prints("border unavailable"), 0)
end

-- BT5: failures disable only the border ---------------------------------------------------------------

b = border_world("coldcaverns", { fails = { ["Sonar.screenOverlay"] = true } })
eq("screenOverlay unlock fails: one line naming border", count_prints("border unavailable:"), 1)
eq("screenOverlay unlock fails: overlays unchanged", overlay_of(b.sonars[1]), b.look1)
check("screenOverlay unlock fails: others on", string.find(last_print(), "biomeColours on, plantScanner on, oreEchoes on", 1, true) ~= nil)
eq("screenOverlay unlock fails: colours still applied", ramp_text(BLIP_TYPE.Default), expected_ramp_text(RAMPS.coldcaverns))
command("border", "on")
create_item((sonar_item(new_sprite(LOOK_OVERLAY))))
check("screenOverlay unlock fails: stop does not error", pcall(capture, hook("stop")))
check("screenOverlay unlock fails: round end does not error", pcall(capture, hook("roundEnd")))
eq("screenOverlay unlock fails: still one line", count_prints("border unavailable:"), 1)

b = border_world("coldcaverns", { fails = { ["Barotrauma.Sprite"] = true } })
eq("Sprite type fails: one line naming border", count_prints("border unavailable:"), 1)
eq("Sprite type fails: overlays unchanged", overlay_of(b.sonars[1]), b.look1)
eq("Sprite type fails: colours still applied", ramp_text(BLIP_TYPE.Default), expected_ramp_text(RAMPS.coldcaverns))

b = border_world("coldcaverns", { fails = { ["Barotrauma.ContentPackageManager"] = true } })
eq("finding the Look add-on fails: one line naming border", count_prints("border unavailable:"), 1)
eq("finding the Look add-on fails: overlays unchanged", overlay_of(b.sonars[1]), b.look1)

b = border_world("coldcaverns", { mod_dir = false })
eq("no package directory: one line naming border", count_prints("border unavailable:"), 1)

-- A variant that does not load (no texture) stops the border once and keeps the originals.
b = border_world("coldcaverns", { missing_textures = { [variant("endzone")] = true } })
eq("missing variant: other biomes still swap", overlay_of(b.sonars[1]).file, variant("coldcaverns"))
Level.Loaded = new_level({ biome = "endzone", seed = "m" })
think(POLL)
eq("missing variant: original restored", overlay_of(b.sonars[1]), b.look1)
check("missing variant: the original draws", draws(b.look1))
eq("missing variant: logged once", count_prints("border stopped after an error"), 1)
think(POLL * 3)
Level.Loaded = new_level({ biome = "coldcaverns", seed = "m2" })
think(POLL)
eq("missing variant: still logged once", count_prints("border stopped after an error"), 1)
eq("missing variant: the border stays off", overlay_of(b.sonars[1]), b.look1)
eq("missing variant: colours unaffected", ramp_text(BLIP_TYPE.Default), expected_ramp_text(RAMPS.coldcaverns))

-- A runtime error while swapping (here: a created sonar whose overlay path cannot be read) logs
-- once, restores what was swapped and stops only the border.
b = border_world("coldcaverns")
create_item((sonar_item(setmetatable({}, { __index = function() error("sprite boom") end }))))
think(POLL)
think(POLL)
eq("runtime error: logged once", count_prints("border stopped after an error"), 1)
eq("runtime error: originals restored", overlay_of(b.sonars[1]), b.look1)
eq("runtime error: variants Remove()d", count_live_variants(), 0)
eq("runtime error: colours unaffected", ramp_text(BLIP_TYPE.Default), expected_ramp_text(RAMPS.coldcaverns))
command()
check("runtime error: shown in the states", string.find(last_print(), "border stopped after an error", 1, true) ~= nil)

-- AC7: server side does nothing ------------------------------------------------------------------------------

MiningSonarPlusExtras = nil
load_mod({ client = false, level = new_level() })
eq("server: no global", rawget(_G, "MiningSonarPlusExtras"), nil)
eq("server: no hooks", next(world.hooks), nil)
eq("server: no patches", next(world.patches), nil)
eq("server: no file written", #world.writes, 0)
eq("server: colours untouched", ramp_text(BLIP_TYPE.Default), vanilla_text(BLIP_TYPE.Default))

print(string.format("%s: %d passed, %d failed", _VERSION, passed, failed))
os.exit(failed == 0 and 0 or 1)
