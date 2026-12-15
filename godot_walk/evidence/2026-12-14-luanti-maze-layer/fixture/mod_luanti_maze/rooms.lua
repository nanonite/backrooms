-- Issue #412: build all maze geometry into the 0.5 m sub-voxel builder.
--
-- Sources:
--   * catalogue_shell rooms: 20 m cell shells from catalogue metadata/sockets;
--   * measured_voxel rooms: #410 Cathedral / Hall v2 scene.json voxels;
--   * catalogue_vault rooms: missing-socket modules as sealed Level 1 vaults;
--   * gallery: Level 1 portal corridor.
-- Corridors/tunnels carved into the measured rooms are applied after all base
-- rooms are added, then the short connector solids are added.

local rooms = {}

local SIDE_RANGES = {
    north = function(x0, z0, x1, z1) return x0, z0, x1, z0 + 1 end,
    south = function(x0, z0, x1, z1) return x0, z1 - 1, x1, z1 end,
    west = function(x0, z0, x1, z1) return x0, z0, x0 + 1, z1 end,
    east = function(x0, z0, x1, z1) return x1 - 1, z0, x1, z1 end,
}

local CORRIDOR_PALETTE = {
    floor = 85,
    wall = 164,
    ceiling = 172,
}

local function add_box_m(builder, box, color)
    builder.add_box(box, color)
end

local function add_rect_shell(builder, x0, z0, x1, z1, palette, door_sides)
    -- Plan metres to 0.5 m subcell indices.
    local sx0, sx1 = math.floor(x0 * 2 + 0.5), math.floor(x1 * 2 + 0.5)
    local sz0, sz1 = math.floor(z0 * 2 + 0.5), math.floor(z1 * 2 + 0.5)
    local floor_y0, floor_y1 = -1, 0
    local ceiling_y0, ceiling_y1 = 8, 9
    local wall_y0, wall_y1 = 0, 8
    -- Floor and ceiling.
    add_box_m(builder, {sx0 * 0.5, floor_y0 * 0.5, sz0 * 0.5, sx1 * 0.5, floor_y1 * 0.5, sz1 * 0.5}, palette.floor)
    add_box_m(builder, {sx0 * 0.5, ceiling_y0 * 0.5, sz0 * 0.5, sx1 * 0.5, ceiling_y1 * 0.5, sz1 * 0.5}, palette.ceiling)
    -- Four 0.5 m wall layers inside the rectangle perimeter.
    local wy0, wy1 = wall_y0 * 0.5, wall_y1 * 0.5
    add_box_m(builder, {sx0 * 0.5, wy0, sz0 * 0.5, sx1 * 0.5, wy1, (sz0 + 1) * 0.5}, palette.wall)
    add_box_m(builder, {sx0 * 0.5, wy0, (sz1 - 1) * 0.5, sx1 * 0.5, wy1, sz1 * 0.5}, palette.wall)
    add_box_m(builder, {sx0 * 0.5, wy0, sz0 * 0.5, (sx0 + 1) * 0.5, wy1, sz1 * 0.5}, palette.wall)
    add_box_m(builder, {((sx1 - 1) * 0.5), wy0, sz0 * 0.5, sx1 * 0.5, wy1, sz1 * 0.5}, palette.wall)
    if not door_sides then
        return
    end
    local door_half = 2 -- 1 m in 0.5 m subcells
    local door_h = 6 -- 3 m clear height
    local cx = math.floor((sx0 + sx1) / 2)
    local cz = math.floor((sz0 + sz1) / 2)
    for _, side in ipairs(door_sides) do
        local bx0, bz0, bx1, bz1
        if side == "north" then
            bx0, bz0, bx1, bz1 = cx - door_half, sz0, cx + door_half, sz0 + 1
        elseif side == "south" then
            bx0, bz0, bx1, bz1 = cx - door_half, sz1 - 1, cx + door_half, sz1
        elseif side == "west" then
            bx0, bz0, bx1, bz1 = sx0, cz - door_half, sx0 + 1, cz + door_half
        else
            bx0, bz0, bx1, bz1 = sx1 - 1, cz - door_half, sx1, cz + door_half
        end
        builder.remove_box({
            bx0 * 0.5,
            0,
            bz0 * 0.5,
            bx1 * 0.5,
            door_h * 0.5,
            bz1 * 0.5,
        })
    end
end

local function scene_pattern_masks(scene)
    if scene._masks then
        return scene._masks
    end
    local masks = {}
    for index, pattern in ipairs(scene.patterns) do
        local mask = 0
        for bit_index = 0, 7 do
            local lx, ly, lz = bit_index % 2, math.floor(bit_index / 2) % 2, math.floor(bit_index / 4)
            local sx0, sy0, sz0 = lx * 0.5 - 0.5, ly * 0.5 - 0.5, lz * 0.5 - 0.5
            local sx1, sy1, sz1 = sx0 + 0.5, sy0 + 0.5, sz0 + 0.5
            local covered = false
            if pattern.full then
                covered = true
            else
                for _, box in ipairs(pattern.boxes) do
                    if box[1] <= sx0 + 1e-6 and box[4] >= sx1 - 1e-6
                        and box[2] <= sy0 + 1e-6 and box[5] >= sy1 - 1e-6
                        and box[3] <= sz0 + 1e-6 and box[6] >= sz1 - 1e-6 then
                        covered = true
                        break
                    end
                end
            end
            if covered then
                mask = bit.bor(mask, bit.lshift(1, bit_index))
            end
        end
        masks[index] = mask
    end
    scene._masks = masks
    return masks
end

local function add_measured_scene(builder, room, scene, lights)
    local masks = scene_pattern_masks(scene)
    local origin_x, _, origin_z = room.origin_plan_m[1], room.origin_plan_m[2], room.origin_plan_m[3]
    local off_x, off_y, off_z = room.offset_nodes[1], room.offset_nodes[2], room.offset_nodes[3]
    local shift_x = origin_x + off_x
    local shift_y = off_y
    local shift_z = origin_z + off_z
    local scene_nodes = 0
    for _, entry in ipairs(scene.nodes) do
        local nx, ny, nz, pattern_id, color = entry[1], entry[2], entry[3], entry[4], entry[5]
        local mask = masks[pattern_id + 1]
        local rx, ry, rz = shift_x + nx, shift_y + ny, shift_z + nz
        builder.add_node_subcells(rx, ry, rz, mask, color)
        scene_nodes = scene_nodes + 1
    end
    for _, relative in ipairs(scene.lights or {}) do
        lights[#lights + 1] = {
            rx = shift_x + relative[1],
            ry = shift_y + relative[2],
            rz = shift_z + relative[3],
            source = room.id,
        }
    end
    return scene_nodes
end

local function main_cell_light(room, lights)
    local ox, _, oz = room.origin_plan_m[1], room.origin_plan_m[2], room.origin_plan_m[3]
    lights[#lights + 1] = {
        rx = math.floor(ox + 10 + 0.5),
        ry = 4,
        rz = math.floor(oz + 10 + 0.5),
        source = room.id,
    }
end

local function vault_and_gallery_lights(room, lights)
    local rect
    if room.kind == "gallery" then
        rect = room.rect_plan_m
    else
        rect = room.footprint_plan_m
    end
    local cx = math.floor((rect[1] + rect[3]) / 2 + 0.5)
    local cz = math.floor((rect[2] + rect[4]) / 2 + 0.5)
    if room.kind == "gallery" then
        for z = 4, rect[4] - 2, 8 do
            lights[#lights + 1] = {
                rx = math.floor(cx),
                ry = 4,
                rz = math.floor(z),
                source = room.id,
            }
        end
    else
        lights[#lights + 1] = {rx = cx, ry = 4, rz = cz, source = room.id}
    end
end

local function add_corridors(builder, plan)
    -- First carve all measured-room tunnels/openings, then add connector solids.
    for _, room in ipairs(plan.rooms) do
        for _, corridor in ipairs(room.corridors or {}) do
            for _, box in ipairs(corridor.carve_boxes_m or {}) do
                builder.remove_box(box)
            end
        end
    end
    for _, room in ipairs(plan.rooms) do
        for _, corridor in ipairs(room.corridors or {}) do
            for _, box in ipairs(corridor.add_boxes_m or {}) do
                local color = CORRIDOR_PALETTE.floor
                local height = box[5] - box[2]
                if height >= 2.5 then
                    color = CORRIDOR_PALETTE.wall
                elseif box[2] >= 3.0 then
                    color = CORRIDOR_PALETTE.ceiling
                end
                builder.add_box(box, color)
            end
        end
    end
end

rooms.build_geometry = function(plan, scenes, builder)
    local lights = {}
    local stats = {
        catalogue_shells = 0,
        measured_voxels = 0,
        catalogue_vaults = 0,
        gallery_shells = 0,
        scene_nodes = 0,
    }
    for _, room in ipairs(plan.rooms) do
        if room.kind == "catalogue_shell" then
            local ox, _, oz = room.origin_plan_m[1], room.origin_plan_m[2], room.origin_plan_m[3]
            add_rect_shell(
                builder,
                ox,
                oz,
                ox + plan.cell_size_m,
                oz + plan.cell_size_m,
                room.palette,
                room.sockets
            )
            main_cell_light(room, lights)
            stats.catalogue_shells = stats.catalogue_shells + 1
        elseif room.kind == "catalogue_vault" or room.kind == "gallery" then
            local rect = room.footprint_plan_m or room.rect_plan_m
            add_rect_shell(builder, rect[1], rect[2], rect[3], rect[4], room.palette, nil)
            vault_and_gallery_lights(room, lights)
            if room.kind == "gallery" then
                stats.gallery_shells = stats.gallery_shells + 1
            else
                stats.catalogue_vaults = stats.catalogue_vaults + 1
            end
        elseif room.kind == "measured_voxel" then
            local scene = scenes[room.scene]
            if not scene then
                error("maze: missing parsed measured scene " .. tostring(room.scene))
            end
            stats.scene_nodes = stats.scene_nodes + add_measured_scene(builder, room, scene, lights)
            stats.measured_voxels = stats.measured_voxels + 1
        end
    end
    add_corridors(builder, plan)
    return lights, stats
end

rooms.add_rect_shell = add_rect_shell
rooms.CORRIDOR_PALETTE = CORRIDOR_PALETTE

return rooms
