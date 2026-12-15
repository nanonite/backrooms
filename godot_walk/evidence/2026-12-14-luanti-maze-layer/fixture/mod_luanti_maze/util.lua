-- Issue #412: shared helpers for the runtime-only maze mod.
local util = {}

util.round = function(value, places)
    local scale = 10 ^ (places or 3)
    return math.floor(value * scale + 0.5) / scale
end

util.us_to_ms = function(microseconds)
    return math.floor(microseconds / 1000 * 1000 + 0.5) / 1000
end

util.log = function(phase, message)
    core.log("action", string.format("[maze:%s] %s", phase, message))
end

util.read_file = function(path)
    local handle = io.open(path, "rb")
    if not handle then
        return nil
    end
    local text = handle:read("*a")
    handle:close()
    return text
end

util.file_size = function(path)
    local handle = io.open(path, "rb")
    if not handle then
        return -1
    end
    local size = handle:seek("end")
    handle:close()
    return size
end

util.parse_json_file = function(path, label)
    local text = util.read_file(path)
    if not text then
        error(string.format("maze: missing %s at %s", label, path))
    end
    local ok, decoded = pcall(core.parse_json, text)
    if not ok or type(decoded) ~= "table" then
        error(string.format("maze: %s did not parse: %s", label, tostring(decoded)))
    end
    return decoded, text
end

util.pack3 = function(x, y, z)
    -- Coordinates are small integers; this stays exact in a double.
    return ((x + 4096) * 8192 + (y + 1024)) * 8192 + (z + 4096)
end

return util
