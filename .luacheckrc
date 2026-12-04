-- luacheck config for the LuaCs Extras package. Run from the repo root:
--   luacheck extras/Lua tests/run_extras_tests.lua
-- MoonSharp (the LuaCs interpreter) is close to Lua 5.2.
std = "lua52"
max_line_length = 120

-- Engine globals provided by LuaCs, read-only for the mod (STANDARDS.md: list them under read_globals).
local luacs_globals = {
    "CLIENT", "Game", "File", "json", "Hook", "LuaUserData", "Descriptors", "Components", "Color", "Vector2",
    "Identifier", "Level",
}

-- MiningSonarPlusExtras is the mod's one global table (STANDARDS.md: one global named after the mod).
files["extras/Lua"] = {
    globals = { "MiningSonarPlusExtras" },
    read_globals = luacs_globals,
}

-- The test runner defines stubs for the same globals, swaps print to capture log lines, and reads
-- `arg` for its own path. table.pack/unpack and os.exit are standard. 140: the vanilla colour table
-- and the level fixtures keep one entry per line.
files["tests/run_extras_tests.lua"] = {
    std = "lua52+lua53",
    max_line_length = 140,
    globals = {
        "MiningSonarPlusExtras", "CLIENT", "Game", "File", "json", "Hook", "LuaUserData", "Descriptors",
        "Components", "Color", "Vector2", "Identifier", "Level", "print",
    },
}
