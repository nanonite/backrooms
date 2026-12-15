-- Issue #412: animated double-leaf doors patterned on backroomtest's door.
--
-- backroomtest (MIT code, (c) 2025 Sumi/SumianVoice) swaps a closed node for an
-- open node and spawns a short-lived animated entity while the door moves, then
-- removes the entity and leaves the target node.  This implementation follows
-- that pattern with an entity-only leaf animation: two 1 x 3 x 0.16 m cube
-- leaves swing around their jambs, the invisible node blockers are removed
-- while open and restored when closed, and a 6-node blocker fills the 2 x 3 m
-- doorway so the 2.21 m backroomtest player collision box cannot pass through
-- a closed door.  All textures are generated procedurally by the #412 build
-- script; no CC-BY media from backroomtest is copied.

local doors = {}

local AUTO_OPEN_DISTANCE = 2.4
local AUTO_CLOSE_DISTANCE = 3.6
local AUTO_CLOSE_DELAY = 4.0
local ANIMATION_SECONDS = 0.4

local state = {
    defs = {},
    by_id = {},
    order = {},
    anchor = nil,
    util = nil,
    events = {},
    opened_count = 0,
    closed_count = 0,
}

local function plan_to_world(plan_pos)
    local anchor = state.anchor
    return {
        x = anchor.x + 0.5 + plan_pos[1],
        y = anchor.y + 0.5 + plan_pos[2],
        z = anchor.z + 0.5 + plan_pos[3],
    }
end

local function node_world(rx, ry, rz)
    local anchor = state.anchor
    return {x = anchor.x + rx, y = anchor.y + ry, z = anchor.z + rz}
end

doors.blocker_positions = function(def)
    local cx, _, cz = def.center_plan[1], def.center_plan[2], def.center_plan[3]
    local positions = {}
    for ry = 1, 3 do
        for along = 0, 1 do
            local rx, rz
            if def.axis == "x" then
                rx = cx + along
                rz = cz
            else
                rx = cx
                rz = cz + along
            end
            positions[#positions + 1] = node_world(rx, ry, rz)
        end
    end
    return positions
end

local function set_blockers(door, solid)
    for _, pos in ipairs(door.blockers) do
        if solid then
            core.set_node(pos, {name = "maze:door_blocker"})
        else
            core.set_node(pos, {name = "air"})
        end
    end
end

local function door_leaf_vectors(def)
    local cx, _, cz = def.center_plan[1], def.center_plan[2], def.center_plan[3]
    local dir = def.open_direction or 1
    if def.axis == "x" then
        return {
            {
                hinge = {cx - 1, 1.5, cz},
                closed_vec = {0.5, 0, 0},
                open_vec = {0, 0, 0.5 * dir},
            },
            {
                hinge = {cx + 1, 1.5, cz},
                closed_vec = {-0.5, 0, 0},
                open_vec = {0, 0, 0.5 * dir},
            },
        }
    end
    return {
        {
            hinge = {cx, 1.5, cz - 1},
            closed_vec = {0, 0, 0.5},
            open_vec = {0.5 * dir, 0, 0},
        },
        {
            hinge = {cx, 1.5, cz + 1},
            closed_vec = {0, 0, -0.5},
            open_vec = {0.5 * dir, 0, 0},
        },
    }
end

local door_entity
door_entity = {
    initial_properties = {
        physical = false,
        collide_with_objects = false,
        visual = "cube",
        visual_size = {x = 1.0, y = 3.0, z = 0.16},
        textures = {"maze_door_a.png"},
        pointable = true,
        selectionbox = {-0.5, -1.5, -0.2, 0.5, 1.5, 0.2},
        static_save = false,
        makes_footstep_sound = false,
        use_texture_alpha = false,
    },
    _door_id = nil,
    _hinge = nil,
    _closed_vec = nil,
    _open_vec = nil,
    _t = 0.0,
    on_activate = function(self)
        self.object:set_properties({visual_size = {x = 1.0, y = 3.0, z = 0.16}})
    end,
    on_rightclick = function(self, clicker)
        if not clicker or not clicker:is_player() then
            return
        end
        local door = state.by_id[self._door_id]
        if door then
            doors.set_target(door, not door.target_open, "rightclick")
        end
    end,
    on_step = function(self, dtime)
        local door = state.by_id[self._door_id]
        if not door then
            return
        end
        local target = door.target_open and 1.0 or 0.0
        local step = dtime / ANIMATION_SECONDS
        if self._t < target then
            self._t = math.min(target, self._t + step)
        elseif self._t > target then
            self._t = math.max(target, self._t - step)
        end
        local angle = self._t * math.pi * 0.5
        local cos, sin = math.cos(angle), math.sin(angle)
        local cv, ov, hinge = self._closed_vec, self._open_vec, self._hinge
        local plan_pos = {
            hinge[1] + cv[1] * cos + ov[1] * sin,
            hinge[2] + cv[2] * cos + ov[2] * sin,
            hinge[3] + cv[3] * cos + ov[3] * sin,
        }
        self.object:set_pos(plan_to_world(plan_pos))
        local dx = cv[1] * cos + ov[1] * sin
        local dz = cv[3] * cos + ov[3] * sin
        self.object:set_yaw(math.atan2(dz, dx))
        if target <= 0.0 and self._t <= 0.0 and door.is_open then
            door.is_open = false
            door.target_open = false
            set_blockers(door, true)
            state.closed_count = state.closed_count + 1
            state.util.log("door", string.format("closed id=%s triggers=%d", door.id, state.closed_count))
        end
    end,
}

core.register_entity("maze:door", door_entity)

doors.initialize = function(plan, anchor, util)
    state.anchor = anchor
    state.util = util
    state.defs = plan.doors or {}
    state.by_id = {}
    state.order = {}
    state.events = {}
    state.opened_count = 0
    state.closed_count = 0
    for _, def in ipairs(state.defs) do
        state.by_id[def.id] = {
            id = def.id,
            def = def,
            target_open = false,
            is_open = true, -- blockers not placed yet
            blockers = doors.blocker_positions(def),
            leaves = {},
            stay_open = 0.0,
        }
        state.order[#state.order + 1] = state.by_id[def.id]
    end
end

doors.place_all = function()
    local placed_entities = 0
    local placed_blockers = 0
    for _, door in ipairs(state.order) do
        for _, pos in ipairs(door.blockers) do
            core.set_node(pos, {name = "maze:door_blocker"})
            placed_blockers = placed_blockers + 1
        end
        door.is_open = false
        local texture = door.def.style == "b" and "maze_door_b.png" or "maze_door_a.png"
        for index, vectors in ipairs(door_leaf_vectors(door.def)) do
            local start_plan = {
                vectors.hinge[1] + vectors.closed_vec[1],
                vectors.hinge[2] + vectors.closed_vec[2],
                vectors.hinge[3] + vectors.closed_vec[3],
            }
            local obj = core.add_entity(plan_to_world(start_plan), "maze:door")
            if obj then
                local ent = obj:get_luaentity()
                if ent then
                    ent._door_id = door.id
                    ent._hinge = vectors.hinge
                    ent._closed_vec = vectors.closed_vec
                    ent._open_vec = vectors.open_vec
                    ent._t = 0.0
                    obj:set_properties({
                        textures = {texture},
                        visual_size = {x = 1.0, y = 3.0, z = 0.16},
                    })
                    door.leaves[#door.leaves + 1] = obj
                    placed_entities = placed_entities + 1
                end
            end
        end
    end
    return {entities = placed_entities, blockers = placed_blockers}
end

doors.set_target = function(door, open, cause)
    if door.target_open == open then
        return
    end
    door.target_open = open
    if open then
        door.is_open = true
        set_blockers(door, false)
        door.stay_open = 0.0
        state.opened_count = state.opened_count + 1
        state.events[#state.events + 1] = {
            id = door.id,
            event = "open",
            cause = cause or "unknown",
            gametime = core.get_gametime(),
        }
        state.util.log("door", string.format("open id=%s cause=%s", door.id, cause or "unknown"))
    else
        state.events[#state.events + 1] = {
            id = door.id,
            event = "closing",
            cause = cause or "unknown",
            gametime = core.get_gametime(),
        }
        state.util.log("door", string.format("closing id=%s cause=%s", door.id, cause or "unknown"))
    end
end

doors.step = function(dtime, players)
    for _, door in ipairs(state.order) do
        local center = plan_to_world({door.def.center_plan[1], 1.5, door.def.center_plan[3]})
        local nearest = math.huge
        for _, player in ipairs(players or {}) do
            local p = player:get_pos()
            local d = math.sqrt((p.x - center.x) ^ 2 + (p.z - center.z) ^ 2)
            if d < nearest then
                nearest = d
            end
        end
        if nearest <= AUTO_OPEN_DISTANCE and not door.target_open then
            doors.set_target(door, true, "proximity")
        elseif door.target_open and nearest > AUTO_CLOSE_DISTANCE then
            door.stay_open = door.stay_open + dtime
            if door.stay_open >= AUTO_CLOSE_DELAY then
                doors.set_target(door, false, "timeout")
            end
        else
            door.stay_open = 0.0
        end
    end
end

doors.summary = function()
    local open = 0
    for _, door in ipairs(state.order) do
        if door.target_open then
            open = open + 1
        end
    end
    return {
        doors = #state.order,
        open = open,
        opened_count = state.opened_count,
        closed_count = state.closed_count,
        events = state.events,
    }
end

doors.get = function(id)
    return state.by_id[id]
end

return doors
