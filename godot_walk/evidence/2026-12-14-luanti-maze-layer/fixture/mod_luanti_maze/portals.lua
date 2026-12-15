-- Issue #412: portal pads, paired same-level transitions, level transitions
-- and a deterministic random portal, patterned on backroomtest's portals.
--
-- backroomtest (MIT code, (c) 2025 Sumi/SumianVoice) has three portal node
-- types with groups backrooms_portal = 1/2/3: portal_0 moves to the next level,
-- portal_1 relocates on the same level and portal_2 moves to a random level.
-- Its globalstep checks the node at player pos + 1 for the group and calls a
-- relocator, with a short rift timer to avoid ping-ponging.  Here the same
-- three roles are implemented on floor pads using our own generated animated
-- texture: pair (same level), next (level transition) and random (deterministic
-- seeded destination list).  An armed/cooldown flag replaces the rift timer so
-- the player must step off a pad before it can fire again.  No backroomtest
-- media is copied.

local portals = {}

local state = {
    anchor = nil,
    util = nil,
    pads = {},
    pad_by_id = {},
    pad_at_node = {},
    plan = nil,
    player_state = {},
    transitions = {},
    level_changes = 0,
}

local function pack_world_node(pos)
    local x = math.floor(pos.x + 0.5)
    local y = math.floor(pos.y + 0.5)
    local z = math.floor(pos.z + 0.5)
    return ((x + 8192) * 16384 + (y + 2048)) * 16384 + (z + 8192)
end

local function plan_to_world(x, y, z)
    local anchor = state.anchor
    return {
        x = anchor.x + 0.5 + x,
        y = anchor.y + 0.5 + y,
        z = anchor.z + 0.5 + z,
    }
end

local function node_name_for(kind)
    if kind == "pair" then
        return "maze:portal_pair"
    elseif kind == "next" then
        return "maze:portal_next"
    elseif kind == "random" then
        return "maze:portal_random"
    end
    error("maze: unknown portal kind " .. tostring(kind))
end

portals.register_nodes = function()
    local definitions = {
        pair = {"maze_cyan", "same-level paired portal"},
        next = {"maze_green", "level-transition portal"},
        random = {"maze_orange", "deterministic seeded random portal"},
    }
    for kind, info in pairs(definitions) do
        core.register_node("maze:portal_" .. kind, {
            description = info[2],
            drawtype = "nodebox",
            node_box = {type = "fixed", fixed = {{-0.45, -0.5, -0.45, 0.45, -0.42, 0.45}}},
            selection_box = {type = "fixed", fixed = {{-0.45, -0.5, -0.45, 0.45, -0.42, 0.45}}},
            collision_box = {type = "fixed", fixed = {{-0.45, -0.5, -0.45, 0.45, -0.42, 0.45}}},
            tiles = {{
                name = "maze_portal.png^[multiply:#" .. ({pair = "667", next = "6a6", random = "a63"})[kind],
                animation = {
                    type = "vertical_frames",
                    aspect_w = 16,
                    aspect_h = 16,
                    length = 1.8,
                },
            }},
            use_texture_alpha = "clip",
            walkable = false,
            pointable = false,
            sunlight_propagates = true,
            paramtype = "light",
            light_source = 10,
            post_effect_color = {a = 80, r = 0x10, g = 0x30, b = 0x38},
            is_ground_content = false,
            groups = {not_in_creative_inventory = 1, maze_portal = 1},
            drop = "",
        })
    end
end

portals.initialize = function(plan, anchor, util)
    state.anchor = anchor
    state.util = util
    state.plan = plan
    state.pads = plan.pads or {}
    state.pad_by_id = {}
    state.pad_at_node = {}
    state.player_state = {}
    state.transitions = {}
    state.level_changes = 0
    for _, pad in ipairs(state.pads) do
        state.pad_by_id[pad.id] = pad
    end
end

portals.place_all = function()
    local placed = 0
    for _, pad in ipairs(state.pads) do
        local node_name = node_name_for(pad.kind)
        local origin_x, origin_z = pad.node_origin[1], pad.node_origin[2]
        local size_x, size_z = pad.node_size[1], pad.node_size[2]
        for dx = 0, size_x - 1 do
            for dz = 0, size_z - 1 do
                local rx, ry, rz = origin_x + dx, 1, origin_z + dz
                local pos = {
                    x = state.anchor.x + rx,
                    y = state.anchor.y + ry,
                    z = state.anchor.z + rz,
                }
                core.set_node(pos, {name = node_name})
                core.get_meta(pos):set_string("portal_id", pad.id)
                state.pad_at_node[pack_world_node(pos)] = pad.id
                placed = placed + 1
            end
        end
    end
    return {pads = #state.pads, portal_nodes = placed}
end

local function player_is_on_pad(player)
    local pos = player:get_pos()
    return state.pad_at_node[pack_world_node(pos)]
end

local function destination_for(pstate, pad)
    if pad.kind == "random" then
        local sequence = state.plan.random_sequence or {}
        if #sequence == 0 then
            return pad.linked_pad or pad.id
        end
        local cursor = pstate.random_cursor or 0
        pstate.random_cursor = cursor + 1
        return sequence[(cursor % #sequence) + 1]
    end
    return pad.linked_pad
end

local function send_level_message(player, level_index)
    local level_def = nil
    for _, level in ipairs(state.plan.levels or {}) do
        if level.index == level_index then
            level_def = level
            break
        end
    end
    local label = level_def and level_def.label or ("Level " .. tostring(level_index))
    core.chat_send_player(player:get_player_name(), "[maze] " .. label)
end

local function teleport(player, from_pad, dest_pad, kind)
    local pstate = state.player_state[player:get_player_name()]
    local exit_plan = dest_pad.exit_plan_m
    local world_pos = plan_to_world(exit_plan[1], 0.02, exit_plan[2])
    player:set_pos(world_pos)
    -- Face away from the destination pad so the exit reads clearly.
    local dx = exit_plan[1] - dest_pad.center_plan_m[1]
    local dz = exit_plan[2] - dest_pad.center_plan_m[2]
    if math.abs(dx) > 0.01 or math.abs(dz) > 0.01 then
        player:set_look_horizontal(math.atan2(-dx, dz))
        player:set_look_vertical(0)
    end
    local from_level = pstate.level
    pstate.level = dest_pad.level
    pstate.armed = false
    local record = {
        player = player:get_player_name(),
        kind = kind or from_pad.kind,
        from = from_pad.id,
        to = dest_pad.id,
        from_level = from_level,
        to_level = dest_pad.level,
        gametime = state.util.round(core.get_gametime(), 3),
    }
    state.transitions[#state.transitions + 1] = record
    state.util.log(
        "portal",
        string.format(
            "trigger player=%s kind=%s from=%s to=%s level=%d->%d",
            record.player,
            record.kind,
            record.from,
            record.to,
            from_level,
            dest_pad.level
        )
    )
    if dest_pad.level ~= from_level then
        state.level_changes = state.level_changes + 1
        state.util.log(
            "level",
            string.format(
                "change player=%s level=%d->%d at=%s",
                record.player,
                from_level,
                dest_pad.level,
                dest_pad.id
            )
        )
    end
    send_level_message(player, dest_pad.level)
end

portals.step = function(players)
    for _, player in ipairs(players or {}) do
        local name = player:get_player_name()
        local pstate = state.player_state[name]
        if pstate then
            local pad_id = player_is_on_pad(player)
            if not pad_id then
                pstate.armed = true
            elseif pstate.armed then
                local pad = state.pad_by_id[pad_id]
                if pad then
                    local dest_id = destination_for(pstate, pad)
                    local dest_pad = dest_id and state.pad_by_id[dest_id] or nil
                    if dest_pad then
                        teleport(player, pad, dest_pad, pad.kind)
                    else
                        state.util.log(
                            "portal",
                            string.format("ERROR pad=%s has no destination", pad.id)
                        )
                    end
                end
            end
        end
    end
end

portals.on_join = function(player)
    local name = player:get_player_name()
    state.player_state[name] = {
        armed = true,
        level = state.plan.spawn.level or 0,
        random_cursor = 0,
    }
end

portals.on_leave = function(player)
    state.player_state[player:get_player_name()] = nil
end

portals.place_player_at = function(player, position_plan, target_plan, eye_height)
    local pos = plan_to_world(position_plan[1], position_plan[2], position_plan[3])
    player:set_properties({
        eye_height = eye_height or 1.1,
        physical = true,
    })
    player:set_eye_offset({x = 0, y = 0, z = 0}, {x = 0, y = 0, z = 0}, {x = 0, y = 0, z = 0})
    player:set_pos(pos)
    if target_plan then
        local dx = target_plan[1] - position_plan[1]
        local dy = target_plan[2] - (position_plan[2] + (eye_height or 1.1))
        local dz = target_plan[3] - position_plan[3]
        local horizontal = math.sqrt(dx * dx + dz * dz)
        player:set_look_horizontal(math.atan2(-dx, dz))
        player:set_look_vertical(math.atan2(-dy, horizontal))
    end
end

portals.level_of = function(player)
    local pstate = state.player_state[player:get_player_name()]
    return pstate and pstate.level or 0
end

portals.summary = function()
    return {
        pads = #state.pads,
        transitions = state.transitions,
        level_changes = state.level_changes,
    }
end

return portals
