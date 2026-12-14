-- Issue #409 P2: place the lattice-room layout derived from the projected
-- catalogue plan. Every cell is a 20 m x 4 m x 20 m shell; a 2 m doorway is
-- cut on a side only where the assigned module declares a socket, so the
-- layout records which sockets the plan could actually honour.

local lattice = {}

local FLOOR_NODE = "br_core:carpet_0"
local CEILING_NODE_CANDIDATES = {"br_core:ceiling_tiles_yellow", "br_core:white"}
local WALL_NODE = "br_core:wallpaper_0"
local LIGHT_NODE = "br_core:light_diffuse"
local WALL_HEIGHT = 3
local DOOR_HALF_WIDTH = 1
local CELL_TOP_M = 4

local function resolve_node(candidates, fallback)
    for _, name in ipairs(candidates) do
        if core.registered_nodes[name] then
            return name
        end
    end
    return fallback
end

local socket_sides = {
    north = "z0",
    south = "z1",
    west = "x0",
    east = "x1",
}

local function side_has_socket(cell, side)
    for _, socket in ipairs(cell.module_sockets or {}) do
        if socket_sides[socket] == side then
            return true
        end
    end
    return false
end

local function inside_door(side, offset)
    local centre = 10
    return math.abs(offset - centre) <= DOOR_HALF_WIDTH
end

lattice.build = function(decoded, base, util)
    local started = core.get_us_time()
    local ceiling_node = resolve_node(CEILING_NODE_CANDIDATES, "br_core:white")
    local placed = 0
    local doors = 0
    local cell_records = {}
    for _, cell in ipairs(decoded.lattice or {}) do
        local ox = base.x + cell.origin_node[1]
        local oy = base.y + cell.origin_node[2]
        local oz = base.z + cell.origin_node[3]
        local span = decoded.cell_size_m - 1
        for x = 0, span do
            for z = 0, span do
                core.set_node({x = ox + x, y = oy, z = oz + z}, {name = FLOOR_NODE})
                core.set_node({x = ox + x, y = oy + CELL_TOP_M, z = oz + z},
                    {name = ceiling_node})
                placed = placed + 2
            end
        end
        for y = 1, WALL_HEIGHT do
            for offset = 0, span do
                local sides = {
                    {side = "z0", position = {x = ox + offset, y = oy + y, z = oz}},
                    {side = "z1", position = {x = ox + offset, y = oy + y, z = oz + span}},
                    {side = "x0", position = {x = ox, y = oy + y, z = oz + offset}},
                    {side = "x1", position = {x = ox + span, y = oy + y, z = oz + offset}},
                }
                for _, entry in ipairs(sides) do
                    if side_has_socket(cell, entry.side) and inside_door(entry.side, offset) then
                        if y == 1 then
                            doors = doors + 1
                        end
                    else
                        core.set_node(entry.position, {name = WALL_NODE})
                        placed = placed + 1
                    end
                end
            end
        end
        core.set_node({x = ox + 10, y = oy + WALL_HEIGHT, z = oz + 10}, {name = LIGHT_NODE})
        placed = placed + 1
        cell_records[#cell_records + 1] = {
            cell = cell.cell,
            module_id = cell.module_id,
            origin = {ox, oy, oz},
            sockets = cell.module_sockets,
        }
    end
    local elapsed_ms = util.us_to_ms(core.get_us_time() - started)
    return {
        cells = #cell_records,
        nodes_placed = placed,
        doorway_openings = doors,
        elapsed_ms = util.round(elapsed_ms, 3),
        nodes_per_second = elapsed_ms > 0 and math.floor(placed / (elapsed_ms / 1000)) or nil,
        cell_records = cell_records,
        nodes_used = {floor = FLOOR_NODE, ceiling = ceiling_node, wall = WALL_NODE, light = LIGHT_NODE},
    }
end

lattice.base_for = function(decoded, anchor)
    return {x = anchor.x, y = anchor.y, z = anchor.z}
end

return lattice
