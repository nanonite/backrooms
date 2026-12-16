-- Issue #418: shared helpers for the runtime-only atmosphere demo mod.
local util = {}

util.round = function(value, places)
    local scale = 10 ^ (places or 3)
    return math.floor(value * scale + 0.5) / scale
end

util.us_to_ms = function(microseconds)
    return math.floor(microseconds / 1000 * 1000 + 0.5) / 1000
end

util.log = function(phase, message)
    core.log("action", string.format("[atmo:%s] %s", phase, message))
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

util.parse_json_file = function(path, label)
    local text = util.read_file(path)
    if not text then
        error(string.format("atmo: missing %s at %s", label, path))
    end
    local ok, decoded = pcall(core.parse_json, text)
    if not ok or type(decoded) ~= "table" then
        error(string.format("atmo: %s did not parse: %s", label, tostring(decoded)))
    end
    return decoded, text
end

util.vec_add = function(a, b)
    return {x = a.x + b.x, y = a.y + b.y, z = a.z + b.z}
end

util.vec_round_node = function(pos)
    return {
        x = math.floor(pos.x + 0.5),
        y = math.floor(pos.y + 0.5),
        z = math.floor(pos.z + 0.5),
    }
end

util.pos_string = function(pos)
    return string.format("(%.3f,%.3f,%.3f)", pos.x, pos.y, pos.z)
end

util.node_pos_string = function(pos)
    return string.format("(%d,%d,%d)", pos.x, pos.y, pos.z)
end

return util
