-- Issue #409 P3: place the measured Cathedral loft as an entity mesh and as a
-- node mesh, and measure what the engine can hold and collide with.
--
-- The measured mesh is the #398 aligned Cathedral slot loft (2,832 triangles,
-- 5.02 x 4.41 x 12.81 m). Luanti entity meshes use 10 units = 1 node, so the
-- entity gets visual_size 10. Node meshes use 1 unit = 1 node.

local mesh = {}

local MODNAME = "luanti_pilot"
local NODE_NAME = MODNAME .. ":loft_node"
local ENTITY_NAME = MODNAME .. ":loft_entity"
local BALL_NAME = MODNAME .. ":probe_ball"
local ENTITY_MODEL = "cathedral_loft_aligned_merged.glb"
local NODE_MODEL = "cathedral_loft_aligned.obj"
local TEXTURE = "pilot_wall_section_sheet.png"

-- Measured AABB from the OBJ export (metres, mesh space).
local MESH_MIN = {x = -2.3218, y = 0.0, z = 0.5511}
local MESH_MAX = {x = 2.6993, y = 4.4102, z = 13.3644}

mesh.register = function()
    core.register_node(NODE_NAME, {
        description = "Cathedral loft measured mesh (node mesh, integer placement)",
        drawtype = "mesh",
        mesh = NODE_MODEL,
        tiles = {TEXTURE},
        visual_scale = 1.0,
        paramtype = "light",
        walkable = false,
        pointable = true,
        groups = {cracky = 3},
        -- A node mesh keeps the default full-node collision box unless a
        -- nodebox is declared; the measured shape is not usable as collision.
        collision_box = {type = "regular"},
    })

    core.register_entity(ENTITY_NAME, {
        initial_properties = {
            visual = "mesh",
            mesh = ENTITY_MODEL,
            textures = {TEXTURE, TEXTURE, TEXTURE},
            visual_size = {x = 10, y = 10, z = 10},
            physical = true,
            collide_with_objects = true,
            static_save = false,
            pointable = true,
            glow = 0,
            -- One axis-aligned box is the only collision an entity mesh can have.
            collisionbox = {
                MESH_MIN.x, MESH_MIN.y + 0.01, MESH_MIN.z,
                MESH_MAX.x, MESH_MAX.y, MESH_MAX.z,
            },
            selectionbox = {
                MESH_MIN.x, MESH_MIN.y, MESH_MIN.z,
                MESH_MAX.x, MESH_MAX.y, MESH_MAX.z,
            },
        },
    })

    core.register_entity(BALL_NAME, {
        initial_properties = {
            visual = "cube",
            textures = {"pilot_probe_ball.png"},
            visual_size = {x = 0.5, y = 0.5, z = 0.5},
            physical = true,
            collide_with_objects = true,
            static_save = false,
            pointable = false,
            collisionbox = {-0.25, -0.25, -0.25, 0.25, 0.25, 0.25},
        },
    })
end

local function count_media()
    local files = {
        ENTITY_MODEL, NODE_MODEL, TEXTURE, "pilot_probe_ball.png",
    }
    local total = 0
    local per_file = {}
    local modpath = core.get_modpath("luanti_pilot")
    for _, name in ipairs(files) do
        local candidates = {
            modpath .. "/models/" .. name,
            modpath .. "/textures/" .. name,
        }
        for _, path in ipairs(candidates) do
            local handle = io.open(path, "rb")
            if handle then
                local size = handle:seek("end")
                handle:close()
                per_file[name] = size
                total = total + size
                break
            end
        end
    end
    return {bytes = total, per_file = per_file}
end

local function drop_balls(centre, util)
    local drops = {}
    local started = core.get_us_time()
    for index = 1, 5 do
        local offset_z = -4 + (index - 1) * 2
        local position = {
            x = centre.x,
            y = centre.y + 3.0,
            z = centre.z + offset_z,
        }
        local entity = core.add_entity(position, BALL_NAME)
        drops[#drops + 1] = {
            entity = entity, start = position, index = index, inside_aabb = true,
        }
    end
    -- Control: two balls outside the AABB, same height, same drop. They must
    -- fall to the carved floor; if they do, the inside balls staying put is the
    -- closed AABB and not a stalled engine.
    for index = 6, 7 do
        local position = {
            x = centre.x + (index == 6 and 8 or -8),
            y = centre.y + 3.0,
            z = centre.z + 6,
        }
        local entity = core.add_entity(position, BALL_NAME)
        drops[#drops + 1] = {
            entity = entity, start = position, index = index, inside_aabb = false,
        }
    end
    return {drops = drops, spawn_ms = util.us_to_ms(core.get_us_time() - started)}
end

local function clear_probe_room(anchor)
    -- Carve an open test volume: the lattice and the probe sit outside the
    -- generated level-0 corridor, so the surrounding mapgen fill is solid.
    local cleared = 0
    for x = -12, 24 do
        for y = -1, 16 do
            for z = -12, 26 do
                local position = {x = anchor.x + x, y = anchor.y + y, z = anchor.z + z}
                if y == -1 then
                    core.set_node(position, {name = "br_core:carpet_0"})
                else
                    core.set_node(position, {name = "air"})
                end
                cleared = cleared + 1
            end
        end
    end
    for _, offset in ipairs({{-8, 14, 0}, {-8, 14, 14}, {10, 14, 0}, {10, 14, 14}, {1, 14, 7},
                             {20, 14, 7}, {20, 14, 0}, {20, 14, 14}}) do
        core.set_node({x = anchor.x + offset[1], y = anchor.y + offset[2],
            z = anchor.z + offset[3]}, {name = "br_core:light_diffuse"})
        cleared = cleared + 1
    end
    return cleared
end

mesh.prepare_area = function(anchor)
    return clear_probe_room(anchor)
end

mesh.forceload_area = function(anchor)
    -- forceload_block marks blocks for loading; they are not available in the
    -- same server step, which is why the caller waits a second before writing.
    local blocks = {}
    for block_x = -1, 2 do
        for block_y = -1, 1 do
            for block_z = -1, 2 do
                local position = {
                    x = anchor.x + block_x * 16,
                    y = anchor.y + block_y * 16,
                    z = anchor.z + block_z * 16,
                }
                core.forceload_block(position, true)
                blocks[#blocks + 1] = {position.x, position.y, position.z}
            end
        end
    end
    return blocks
end

mesh.probe = function(anchor, util, done)
    local results = {}
    local media = count_media()
    results.media = media
    results.mesh = {
        triangles = 2832,
        aabb_min = {MESH_MIN.x, MESH_MIN.y, MESH_MIN.z},
        aabb_max = {MESH_MAX.x, MESH_MAX.y, MESH_MAX.z},
        entity_visual_scale = 10,
        node_visual_scale = 1,
    }

    local entity_position = {
        x = anchor.x, y = anchor.y, z = anchor.z,
    }
    local spawn_started = core.get_us_time()
    local entity = core.add_entity(entity_position, ENTITY_NAME)
    local spawn_ms = util.us_to_ms(core.get_us_time() - spawn_started)
    results.entity = {
        pos = {entity_position.x, entity_position.y, entity_position.z},
        spawn_ms = util.round(spawn_ms, 3),
        spawned = entity ~= nil,
    }
    core.log("action", string.format("[pilot:mesh] entity mesh spawned at %s (%.3f ms)",
        core.pos_to_string(entity_position), spawn_ms))

    local node_position = {
        x = anchor.x + 8, y = anchor.y, z = anchor.z,
    }
    local node_started = core.get_us_time()
    core.set_node(node_position, {name = NODE_NAME, param2 = 0})
    local node_ms = util.us_to_ms(core.get_us_time() - node_started)
    results.node_mesh = {
        pos = {node_position.x, node_position.y, node_position.z},
        set_node_ms = util.round(node_ms, 3),
        node = core.get_node(node_position).name,
        param2 = core.get_node(node_position).param2,
    }
    core.log("action", string.format("[pilot:mesh] node mesh placed at %s (%.3f ms)",
        core.pos_to_string(node_position), node_ms))

    -- Reference: three 1 m nodes beside the entity, so the screenshot can be
    -- checked against a known 3 m run.
    for index = 0, 2 do
        core.set_node({x = anchor.x + 4, y = anchor.y, z = anchor.z + index}, {name = "br_core:white"})
    end

    core.forceload_block(entity_position, true)
    core.forceload_block(node_position, true)

    local ball_report = drop_balls(entity_position, util)
    core.after(4.0, function()
        local resting = {}
        for _, drop in ipairs(ball_report.drops) do
            local entry = {
                index = drop.index,
                start = {drop.start.x, drop.start.y, drop.start.z},
                inside_aabb = drop.inside_aabb,
            }
            if drop.entity then
                local position = drop.entity:get_pos()
                local velocity = drop.entity:get_velocity()
                if position and velocity then
                    entry.rest = {util.round(position.x, 4), util.round(position.y, 4),
                        util.round(position.z, 4)}
                    entry.velocity_y = util.round(velocity.y, 4)
                    entry.on_ground = velocity.y > -0.5
                end
            end
            resting[#resting + 1] = entry
        end
        results.ball_drops = {
            spawn_ms = util.round(ball_report.spawn_ms, 3),
            drops = resting,
            note = "Balls start 3 m above the measured floor inside the entity AABB and fall under engine gravity; the AABB is solid, so a resting height near the AABB top means the room volume is closed.",
        }
        done(results)
    end)
end

return mesh
