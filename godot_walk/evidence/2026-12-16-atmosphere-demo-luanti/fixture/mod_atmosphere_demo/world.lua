-- Issue #418: build, clear and read back the deterministic funnel scene.
local world = {}

local function util_round_ms(microseconds)
    return math.floor(microseconds / 1000 * 1000 + 0.5) / 1000
end

local function relative_to_world(anchor, relative)
    return {
        x = anchor.x + relative[1],
        y = anchor.y + relative[2],
        z = anchor.z + relative[3],
    }
end

world.set_anchor = function(plan)
    world.anchor = {x = plan.anchor[1], y = plan.anchor[2], z = plan.anchor[3]}
    world.clear_min = relative_to_world(world.anchor, plan.clear_bbox.min)
    world.clear_max = relative_to_world(world.anchor, plan.clear_bbox.max)
    return world.anchor
end

local function block_range(minp, maxp, pad)
    local margin = pad or 0
    return {
        first = {
            x = math.floor(minp.x / 16) - margin,
            y = math.floor(minp.y / 16) - margin,
            z = math.floor(minp.z / 16) - margin,
        },
        last = {
            x = math.floor(maxp.x / 16) + margin,
            y = math.floor(maxp.y / 16) + margin,
            z = math.floor(maxp.z / 16) + margin,
        },
    }
end

world.forceload = function(plan)
    local started = core.get_us_time()
    local range = block_range(world.clear_min, world.clear_max, 1)
    local count = 0
    for bx = range.first.x, range.last.x do
        for by = range.first.y, range.last.y do
            for bz = range.first.z, range.last.z do
                core.forceload_block({x = bx * 16, y = by * 16, z = bz * 16}, true)
                count = count + 1
            end
        end
    end
    return {
        forceload_blocks = count,
        forceload_ms = util_round_ms(core.get_us_time() - started),
        block_range = {first = range.first, last = range.last},
    }
end

world.clear_and_place = function(plan, util)
    local clear_started = core.get_us_time()
    local cleared = 0
    for x = world.clear_min.x, world.clear_max.x do
        for y = world.clear_min.y, world.clear_max.y do
            for z = world.clear_min.z, world.clear_max.z do
                core.set_node({x = x, y = y, z = z}, {name = "air"})
                cleared = cleared + 1
            end
        end
    end
    local clear_ms = util.us_to_ms(core.get_us_time() - clear_started)

    local place_started = core.get_us_time()
    local placed = 0
    local by_material = {}
    for _, entry in ipairs(plan.nodes) do
        local material = plan.materials[entry[4]]
        local pos = {
            x = world.anchor.x + entry[1],
            y = world.anchor.y + entry[2],
            z = world.anchor.z + entry[3],
        }
        core.set_node(pos, {name = material.node})
        by_material[entry[4]] = (by_material[entry[4]] or 0) + 1
        placed = placed + 1
    end
    local place_ms = util.us_to_ms(core.get_us_time() - place_started)
    return {
        cleared_nodes = cleared,
        clear_ms = util.round(clear_ms, 3),
        nodes_placed = placed,
        place_ms = util.round(place_ms, 3),
        nodes_per_second = place_ms > 0 and math.floor(placed / (place_ms / 1000)) or nil,
        by_material = by_material,
    }
end

world.readback = function(plan, util)
    local started = core.get_us_time()
    local mismatches = 0
    local checked = 0
    for _, entry in ipairs(plan.nodes) do
        local material = plan.materials[entry[4]]
        local pos = {
            x = world.anchor.x + entry[1],
            y = world.anchor.y + entry[2],
            z = world.anchor.z + entry[3],
        }
        local node = core.get_node(pos)
        if node.name ~= material.node then
            mismatches = mismatches + 1
        end
        checked = checked + 1
    end
    local air_checks = 0
    local air_mismatches = 0
    for _, rel in ipairs(plan.air_check_cells or {}) do
        local node = core.get_node(relative_to_world(world.anchor, rel))
        air_checks = air_checks + 1
        if node.name ~= "air" then
            air_mismatches = air_mismatches + 1
        end
    end
    return {
        checked_placed_nodes = checked,
        placed_readback_mismatches = mismatches,
        air_checked = air_checks,
        air_mismatches = air_mismatches,
        elapsed_ms = util.round(util.us_to_ms(core.get_us_time() - started), 3),
    }
end

world.relative_to_world = relative_to_world

return world
