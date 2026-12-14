-- Issue #409 pilot: small helpers shared by the phases.
-- Read-only towards the repository; metrics go to the runtime log directory.

local util = {}

util.us_to_ms = function(microseconds)
    return math.floor(microseconds / 1000 * 1000 + 0.5) / 1000
end

util.now_ms = function()
    return util.us_to_ms(core.get_us_time())
end

util.log = function(phase, message)
    core.log("action", string.format("[pilot:%s] %s", phase, message))
end

util.round = function(value, places)
    local scale = 10 ^ (places or 3)
    return math.floor(value * scale + 0.5) / scale
end

util.median = function(values)
    if #values == 0 then
        return nil
    end
    local sorted = {}
    for _, value in ipairs(values) do
        sorted[#sorted + 1] = value
    end
    table.sort(sorted)
    local middle = math.floor(#sorted / 2)
    if #sorted % 2 == 1 then
        return sorted[middle + 1]
    end
    return (sorted[middle] + sorted[middle + 1]) / 2
end

util.summary = function(values)
    if #values == 0 then
        return {samples = 0}
    end
    local sum, minimum, maximum = 0, values[1], values[1]
    for _, value in ipairs(values) do
        sum = sum + value
        minimum = math.min(minimum, value)
        maximum = math.max(maximum, value)
    end
    return {
        samples = #values,
        min = util.round(minimum, 4),
        p50 = util.round(util.median(values), 4),
        max = util.round(maximum, 4),
        mean = util.round(sum / #values, 4),
    }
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

return util
