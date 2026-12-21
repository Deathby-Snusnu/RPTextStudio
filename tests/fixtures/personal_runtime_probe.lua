-- Headless compatibility probe. Runs the checked-out AddOn's actual selectors,
-- not copies of their implementations. The Python driver supplies profile,
-- classToken, expected category keys and placeholder expectations.
local empty = {
    texts = {}, racial = {}, generalTexts = {}, classTexts = {}, raceTexts = {},
    raceClassTexts = {}, ambient = { Dwarf = {"standard ambient"}, NEUTRAL = {"standard ambient"} },
}
local pools = {}
local app = {
    db = {
        outputLanguage = "deDE", personalTexts = {}, personalTextsByLocale = {deDE = pools},
        ambientEnabled = true, ambientChance = 100, textChance = 100,
        musicEnabled = true, musicChance = 100,
    },
    availableLocales = {deDE = true, enUS = true, frFR = true},
    localeData = {deDE = empty, enUS = empty, frFR = empty},
    spellTargets = {}, ready = true, isHunter = true, isPaladin = true,
    isDruid = true, isWarlock = true,
}
local roll, demon, target = 1, "Demon", "Target"
local sent, channel
app.GetOutputLanguage = function() return app.db.outputLanguage end
app.GetPlayerRaceToken = function() return "Dwarf" end
app.NormalizeRace = function(race) return race end
app.GetLocalePoolExact = function(_, section)
    if section == "ambient" then return {"standard ambient"} end
end
app.CooldownReady = function() return true end
app.StartCooldown = function() end
app.SendText = function(line, forcedChannel)
    assert(sent == nil, "More than one simulated output")
    sent, channel = line, forcedChannel
    return true
end
local env = setmetatable({
    UnitExists = function(unit) return (unit == "pet" and demon ~= nil)
        or (unit == "target" and target ~= nil) end,
    UnitName = function(unit) if unit == "pet" then return demon end
        if unit == "target" then return target end return "Player" end,
    UnitClass = function() return "", classToken end,
    UnitRace = function() return "", "Dwarf" end,
    UnitCanAttack = function() return true end,
    UnitCanAssist = function() return false end,
    UnitAffectingCombat = function() return false end,
    issecretvalue = function(value) return value == "SECRET" end,
    CreateFrame = function() return {SetScript = function() end} end,
    SendChatMessage = function() error("Unexpected real chat output") end,
    DoEmote = function() error("Unexpected native emote") end,
    math = setmetatable({random = function(a,b)
        assert(a ~= nil, "Unexpected random form")
        if b then return a + ((roll - 1) % (b - a + 1)) end
        return 1 + ((roll - 1) % a)
    end}, {__index = math}),
}, {__index = _G})
env._G = env
local function exists(path)
    local f = io.open(path)
    if f then f:close(); return true end
    return false
end
local function loadModule(path)
    assert(loadfile(path, "t", env))(profile, app)
end
if exists("core/PersonalTexts.lua") then loadModule("core/PersonalTexts.lua") end
loadModule("core/Text.lua")
loadModule("core/Ambient.lua")
loadModule("music/MusicRP.lua")
if exists("core/Music.lua") then loadModule("core/Music.lua") end

local function eq(actual, expected, message)
    assert(actual == expected, profile .. ": " .. message .. " (expected " ..
        tostring(expected) .. ", got " .. tostring(actual) .. ")")
end
local builderName = app.AmbientText and "AmbientText" or "BuildAmbient"
local build = assert(app[builderName])
local seen = {}
-- Observe the actual scheduler's selected categories, with deterministic rolls
-- covering the whole weighted range and every ordinary category index.
app[builderName] = function(category)
    local key = category and "AMBIENT_" .. category or "AMBIENT_DEFAULT"
    seen[key] = true
    return build(category)
end
for _, key in ipairs(expectedKeys) do pools[key] = {key} end
for i = 1, 100 do
    roll, sent, channel = i, nil, nil
    assert(app.QueueAmbient(), "QueueAmbient failed")
    eq(sent, nil, "queue must not send")
    assert(app.FlushPendingAmbient(true), "FlushPendingAmbient failed")
    assert(sent and pools[sent], "Scheduler used unknown personal ambient pool: " .. tostring(sent))
end
if #expectedKeys > 1 then
    -- DEFAULT is a fallback, not an independently scheduled category.
    for i = 2, #expectedKeys do eq(seen[expectedKeys[i]], true, "unreachable " .. expectedKeys[i]) end
    eq(seen.AMBIENT_DEFAULT, nil, "unexpected separately scheduled default")
else
    eq(seen.AMBIENT_DEFAULT, true, "default engine")
end
for key in pairs(seen) do
    assert(pools[key], "Unexpected scheduler category " .. key)
end
app[builderName] = build
for key in pairs(pools) do pools[key] = nil end

-- The target-free default should work; demonic categories deliberately do not
-- inherit it. Category-specific personal lines have precedence.
for _, key in ipairs(expectedKeys) do
    local category = key ~= "AMBIENT_DEFAULT" and key:sub(9) or nil
    pools.AMBIENT_DEFAULT = {"default personal"}
    local demonic = category and category:match("^DEMONIC_")
    -- Category engines take an actual scheduler category for default testing.
    if category or #expectedKeys == 1 then
        eq(build(category), demonic and "standard ambient" or "default personal", "default " .. key)
        pools[key] = {key}
        eq(build(category), key, "personal category " .. key)
        pools[key] = nil
    end
end

-- Python's validation decisions must agree with actual selectors on target
-- and pet placeholders, including the missing/secret-name fallbacks.
app.musicRP.deDE.CONTRACT_TEST = profile == "HexerRP" and {gruppe={"standard music"}} or {"standard music"}
if profile == "HexerRP" then app.musicRPReferences.CONTRACT_TEST = {} end
local function music()
    -- Non-Hexer selectors intentionally ignore the additional arguments.
    return app.ChooseMusicText("CONTRACT_TEST", target, demon, "Dwarf")
end
local category = #expectedKeys > 1 and expectedKeys[2]:sub(9) or nil
local ambientKey = category and expectedKeys[2] or "AMBIENT_DEFAULT"
pools.AMBIENT_DEFAULT = nil
local function checkCases(selector, key, cases, fallback)
    for _, case in ipairs(cases) do
        pools[key] = {case.line}
        local value = selector()
        if case.accept then eq(value, case.rendered, "allowed " .. key .. " " .. case.line)
        else eq(value, fallback, "rejected " .. key .. " " .. case.line) end
    end
    pools[key] = nil
end
checkCases(function() return build(category) end, ambientKey, ambientCases, "standard ambient")
checkCases(music, "MUSIC_CONTRACT_TEST", musicCases, "standard music")
if profile == "HexerRP" then
    pools[ambientKey] = {"%p"}
    pools.MUSIC_CONTRACT_TEST = {"%s / %p"}
    demon = nil
    eq(build(category), "standard ambient", "missing demon")
    eq(music(), "standard music", "missing demon in music")
    demon, target = "Demon", nil
    eq(music(), "standard music", "missing target")
    target = "SECRET"
    eq(music(), "standard music", "secret target")
    target = "Target"
    -- Exercise the real spell path as well, not just direct selector calls.
    pools.MUSIC_CONTRACT_TEST = nil
    pools.MUSIC_SHADOW_BOLT = {"%s / %p"}
    eq(app.BuildText("SHADOW_BOLT"), "Target / Demon", "Hexer BuildText passes target and demon")
    pools.AMBIENT_DEMONIC_WHISPER = {"*whispers*"}
    pools.AMBIENT_DEMONIC_SAY = {"say"}
    pools.AMBIENT_DEMONIC_YELL = {"yell"}
    for _, pair in ipairs({{"DEMONIC_WHISPER", nil}, {"DEMONIC_SAY", "SAY"}, {"DEMONIC_YELL", "YELL"}}) do
        sent, channel = nil, nil
        assert(app.QueueAmbient(pair[1])); assert(app.FlushPendingAmbient(true))
        eq(channel, pair[2], "forced channel " .. pair[1])
    end
end
pools.MUSIC_CONTRACT_TEST = {"personal music"}
app.db.musicEnabled = false
eq(music(), nil, "disabled music")
app.db.musicEnabled, app.db.musicChance = true, 0
eq(music(), nil, "zero music chance")
print(profile .. ": actual scheduler and personal placeholder contract passed")
