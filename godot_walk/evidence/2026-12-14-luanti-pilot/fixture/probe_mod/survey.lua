-- Issue #409 P1: bounded emerge and node census around a spawn point.
-- Uses core.emerge_area and a node-by-node census so the numbers are counts,
-- not estimates.

local survey = {}

survey.emerge = function(minp, maxp, util, on_done)
    local started = core.get_us_time()
    local seen = {}
    local actions = {
        generated = 0, from_disk = 0, from_memory = 0, errored = 0, cancelled = 0,
    }
    local finished = false
    core.emerge_area(minp, maxp, function(blockpos, action, remaining)
        local key = string.format("%d,%d,%d", blockpos.x, blockpos.y, blockpos.z)
        seen[key] = true
        if action == core.EMERGE_GENERATED then
            actions.generated = actions.generated + 1
        elseif action == core.EMERGE_FROM_DISK then
            actions.from_disk = actions.from_disk + 1
        elseif action == core.EMERGE_FROM_MEMORY then
            actions.from_memory = actions.from_memory + 1
        elseif action == core.EMERGE_ERRORED then
            actions.errored = actions.errored + 1
        else
            actions.cancelled = actions.cancelled + 1
        end
        if remaining == 0 and not finished then
            finished = true
            local blocks = 0
            for _ in pairs(seen) do
                blocks = blocks + 1
            end
            local elapsed_ms = util.us_to_ms(core.get_us_time() - started)
            on_done({
                minp = {minp.x, minp.y, minp.z},
                maxp = {maxp.x, maxp.y, maxp.z},
                blocks = blocks,
                block_actions = actions,
                elapsed_ms = util.round(elapsed_ms, 3),
                ms_per_block = blocks > 0 and util.round(elapsed_ms / blocks, 3) or nil,
            }, nil)
        end
    end)
end

survey.count_nodes = function(minp, maxp, util)
    local started = core.get_us_time()
    local counts = {}
    local total = 0
    for x = minp.x, maxp.x do
        for y = minp.y, maxp.y do
            for z = minp.z, maxp.z do
                local name = core.get_node({x = x, y = y, z = z}).name
                counts[name] = (counts[name] or 0) + 1
                total = total + 1
            end
        end
    end
    local elapsed_ms = util.us_to_ms(core.get_us_time() - started)
    local top = {}
    for name, count in pairs(counts) do
        top[#top + 1] = {name = name, count = count}
    end
    table.sort(top, function(a, b)
        if a.count ~= b.count then
            return a.count > b.count
        end
        return a.name < b.name
    end)
    local trimmed = {}
    for index = 1, math.min(#top, 12) do
        trimmed[index] = top[index]
    end
    return {
        nodes = total,
        distinct_nodes = #top,
        non_air = total - (counts["air"] or 0),
        air = counts["air"] or 0,
        top_nodes = trimmed,
        elapsed_ms = util.round(elapsed_ms, 3),
        nodes_per_second = elapsed_ms > 0 and math.floor(total / (elapsed_ms / 1000)) or nil,
    }
end

survey.mapblock = function(node_position)
    return {
        x = math.floor(node_position.x / 16),
        y = math.floor(node_position.y / 16),
        z = math.floor(node_position.z / 16),
    }
end

survey.block_range = function(minp, maxp)
    local first = survey.mapblock(minp)
    local last = survey.mapblock(maxp)
    return {
        blocks = (last.x - first.x + 1) * (last.y - first.y + 1) * (last.z - first.z + 1),
        first = first,
        last = last,
    }
end

return survey
