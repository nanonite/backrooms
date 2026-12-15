-- Issue #412: 0.5 m sub-voxel builder on Luanti's 1 m node grid.
--
-- Each 1 m node holds 2x2x2 half-metre sub-voxels (8 bits).  One node type is
-- registered per 8-bit occupancy mask; param2 carries the index into the same
-- 6x6x6 palette (#410) so measured rooms keep their sampled colours while the
-- catalogue shells use authored palette indices.  This is the same nodebox
-- pattern technique as #410, with a generic 256-mask set shared by all rooms.

local voxel = {}

local PATTERN_COUNT = 256
local FULL_MASK = 255

local function mask_boxes(mask)
    local boxes = {}
    for bit_index = 0, 7 do
        if bit.band(mask, bit.lshift(1, bit_index)) ~= 0 then
            local lx = bit_index % 2
            local ly = math.floor(bit_index / 2) % 2
            local lz = math.floor(bit_index / 4)
            boxes[#boxes + 1] = {
                lx * 0.5 - 0.5,
                ly * 0.5 - 0.5,
                lz * 0.5 - 0.5,
                lx * 0.5,
                ly * 0.5,
                lz * 0.5,
            }
        end
    end
    return boxes
end

voxel.register_nodes = function()
    local started = core.get_us_time()
    for mask = 1, FULL_MASK do
        local definition = {
            description = string.format("Maze 0.5 m voxel pattern %d", mask),
            tiles = {"voxel_white.png"},
            palette = "voxel_palette.png",
            paramtype = "light",
            paramtype2 = "color",
            walkable = true,
            pointable = false,
            sunlight_propagates = false,
            is_ground_content = false,
            groups = {cracky = 3, voxel = 1, not_in_creative_inventory = 1},
            drop = "",
        }
        if mask == FULL_MASK then
            definition.drawtype = "normal"
        else
            local boxes = mask_boxes(mask)
            definition.drawtype = "nodebox"
            definition.node_box = {type = "fixed", fixed = boxes}
            definition.box = definition.node_box
            definition.collision_box = {type = "fixed", fixed = boxes}
            definition.selection_box = {type = "fixed", fixed = boxes}
        end
        core.register_node("maze:voxel_" .. tostring(mask), definition)
    end
    core.register_node("maze:light", {
        description = "Invisible maze room light",
        drawtype = "airlike",
        tiles = {"voxel_white.png"},
        walkable = false,
        pointable = false,
        sunlight_propagates = true,
        paramtype = "light",
        light_source = 14,
        is_ground_content = false,
        groups = {not_in_creative_inventory = 1},
        drop = "",
    })
    core.register_node("maze:door_blocker", {
        description = "Invisible closed-door collision blocker",
        drawtype = "nodebox",
        node_box = {type = "fixed", fixed = {{-0.01, -0.01, -0.01, 0.01, 0.01, 0.01}}},
        collision_box = {type = "fixed", fixed = {{-0.5, -0.5, -0.5, 0.5, 0.5, 0.5}}},
        selection_box = {type = "fixed", fixed = {{-0.5, -0.5, -0.5, 0.5, 0.5, 0.5}}},
        tiles = {"maze_blank.png"},
        use_texture_alpha = "clip",
        walkable = true,
        pointable = false,
        sunlight_propagates = true,
        is_ground_content = false,
        groups = {not_in_creative_inventory = 1, solid = 1},
        drop = "",
    })
    return math.floor((core.get_us_time() - started) / 1000 * 1000 + 0.5) / 1000
end

local function pack_node(rx, ry, rz)
    return ((rx + 4096) * 8192 + (ry + 1024)) * 8192 + (rz + 4096)
end

local function unpack_node(key)
    local rz = key % 8192 - 4096
    local rest = math.floor(key / 8192)
    local ry = rest % 8192 - 1024
    local rx = math.floor(rest / 8192) - 4096
    return rx, ry, rz
end

voxel.new_builder = function()
    local builder = {
        subcells = {},
        node_colors = {},
        node_masks = {},
        node_keys = {},
        subcell_count = 0,
        removed = 0,
        added_boxes = 0,
    }

    local function pack_sub(ix, iy, iz)
        return ((ix + 8192) * 16384 + (iy + 2048)) * 16384 + (iz + 8192)
    end

    function builder.add_box(box, color)
        local x0, y0, z0 = box[1], box[2], box[3]
        local x1, y1, z1 = box[4], box[5], box[6]
        local ix0, iy0, iz0 = math.floor(x0 * 2 + 0.5), math.floor(y0 * 2 + 0.5), math.floor(z0 * 2 + 0.5)
        local ix1, iy1, iz1 = math.floor(x1 * 2 + 0.5), math.floor(y1 * 2 + 0.5), math.floor(z1 * 2 + 0.5)
        if ix1 <= ix0 or iy1 <= iy0 or iz1 <= iz0 then
            error("maze: empty sub-voxel add box")
        end
        builder.added_boxes = builder.added_boxes + 1
        for ix = ix0, ix1 - 1 do
            for iy = iy0, iy1 - 1 do
                for iz = iz0, iz1 - 1 do
                    local key = pack_sub(ix, iy, iz)
                    if builder.subcells[key] == nil then
                        builder.subcell_count = builder.subcell_count + 1
                    end
                    builder.subcells[key] = color
                end
            end
        end
    end

    function builder.remove_box(box)
        local x0, y0, z0 = box[1], box[2], box[3]
        local x1, y1, z1 = box[4], box[5], box[6]
        local ix0, iy0, iz0 = math.floor(x0 * 2 + 0.5), math.floor(y0 * 2 + 0.5), math.floor(z0 * 2 + 0.5)
        local ix1, iy1, iz1 = math.floor(x1 * 2 + 0.5), math.floor(y1 * 2 + 0.5), math.floor(z1 * 2 + 0.5)
        for ix = ix0, ix1 - 1 do
            for iy = iy0, iy1 - 1 do
                for iz = iz0, iz1 - 1 do
                    local key = pack_sub(ix, iy, iz)
                    if builder.subcells[key] ~= nil then
                        builder.subcells[key] = nil
                        builder.subcell_count = builder.subcell_count - 1
                        builder.removed = builder.removed + 1
                    end
                end
            end
        end
    end

    function builder.add_node_subcells(rx, ry, rz, mask, color)
        -- Node relative index R spans plan [R-1, R]; subcell indices are
        -- 2*(R-1)+local, local in {0,1}.
        local base_x = 2 * (rx - 1)
        local base_y = 2 * (ry - 1)
        local base_z = 2 * (rz - 1)
        for bit_index = 0, 7 do
            if bit.band(mask, bit.lshift(1, bit_index)) ~= 0 then
                local lx = bit_index % 2
                local ly = math.floor(bit_index / 2) % 2
                local lz = math.floor(bit_index / 4)
                local key = pack_sub(base_x + lx, base_y + ly, base_z + lz)
                if builder.subcells[key] == nil then
                    builder.subcell_count = builder.subcell_count + 1
                end
                builder.subcells[key] = color
            end
        end
    end

    function builder.build_node_cells()
        local node_colors = {}
        local node_masks = {}
        local node_keys = {}
        for key, color in pairs(builder.subcells) do
            local iz = key % 16384 - 8192
            local rest = math.floor(key / 16384)
            local iy = rest % 16384 - 2048
            local ix = math.floor(rest / 16384) - 8192
            local rx = math.floor(ix / 2) + 1
            local ry = math.floor(iy / 2) + 1
            local rz = math.floor(iz / 2) + 1
            local lx = ix - 2 * (rx - 1)
            local ly = iy - 2 * (ry - 1)
            local lz = iz - 2 * (rz - 1)
            local bit_index = lx + 2 * ly + 4 * lz
            local nkey = pack_node(rx, ry, rz)
            if node_masks[nkey] == nil then
                node_masks[nkey] = 0
                node_colors[nkey] = color
                node_keys[#node_keys + 1] = nkey
            end
            node_masks[nkey] = bit.bor(node_masks[nkey], bit.lshift(1, bit_index))
        end
        builder.node_masks = node_masks
        builder.node_colors = node_colors
        builder.node_keys = node_keys
        return node_masks, node_colors, node_keys
    end

    function builder.blocks(anchor, block_pad)
        -- Unique mapblocks touched by the built node cells.
        local pad = block_pad or 0
        local blocks = {}
        local count = 0
        for _, nkey in ipairs(builder.node_keys) do
            local rx, ry, rz = unpack_node(nkey)
            local wx, wy, wz = anchor.x + rx, anchor.y + ry, anchor.z + rz
            local bx = math.floor(wx / 16) - pad
            local by = math.floor(wy / 16) - pad
            local bz = math.floor(wz / 16) - pad
            local span = 1 + 2 * pad
            for dx = 0, span - 1 do
                for dy = 0, span - 1 do
                    for dz = 0, span - 1 do
                        local key = pack_node(bx + dx, by + dy, bz + dz)
                        if blocks[key] == nil then
                            blocks[key] = {x = bx + dx, y = by + dy, z = bz + dz}
                            count = count + 1
                        end
                    end
                end
            end
        end
        return blocks, count
    end

    return builder
end

voxel.unpack_node = unpack_node

return voxel
