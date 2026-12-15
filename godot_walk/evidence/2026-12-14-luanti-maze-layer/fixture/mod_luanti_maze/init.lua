-- Issue #412: runtime-only Luanti Lua maze layer.
--
-- Reads the generated maze plan JSON (catalogue bridge + measured-room layout
-- + sockets + doors + portals) and builds a walkable multi-room maze on a
-- 0.5 m sub-voxel lattice.  Measured rooms are the #410 Cathedral and Hall v2
-- 0.5 m voxel scenes; catalogue fit modules are 20 m cell shells; missing-socket
-- modules are Level 1 portal-only vaults; overflow modules are not placed.
-- Doors and portals are patterned on backroomtest (MIT code) with attribution;
-- no CC-BY media is copied.  Binaries/worlds stay in the runtime directory.

local modname = core.get_current_modname()
local modpath = core.get_modpath(modname)

local util = dofile(modpath .. "/util.lua")
local voxel = dofile(modpath .. "/voxel.lua")
local rooms = dofile(modpath .. "/rooms.lua")
local doors = dofile(modpath .. "/doors.lua")
local portals = dofile(modpath .. "/portals.lua")
local tour = dofile(modpath .. "/tour.lua")

local ANCHOR = {x = 256, y = 96, z = 256}
local SETTLE_SECONDS = 1.0

local register_ms = voxel.register_nodes()
portals.register_nodes()

local worldpath = core.get_worldpath()
local mode = core.settings:get("maze.mode") or "serve"
local plan_path = core.settings:get("maze.plan_path") or (worldpath .. "/maze_plan.json")
local metrics_path = core.settings:get("maze.metrics_path") or (worldpath .. "/maze_metrics.json")
local tour_enabled = core.settings:get_bool("maze.tour", false)
local place_on_join = core.settings:get_bool("maze.place_on_join", true)

local metrics = {
    schema = "luanti-maze-server-metrics/1",
    issue = 412,
    engine = {
        version = core.get_version(),
        luajit = jit and jit.version or "no jit",
    },
    world = {
        path = worldpath,
        seed = core.settings:get("fixed_map_seed"),
        gameid = core.settings:get("gameid"),
        anchor = {ANCHOR.x, ANCHOR.y, ANCHOR.z},
    },
    phases = {},
    errors = {},
}

local function fail(phase, message)
    metrics.errors[#metrics.errors + 1] = {phase = phase, message = message}
    util.log(phase, "ERROR " .. tostring(message))
end

local function write_metrics()
    local ok, encoded = pcall(core.write_json, metrics)
    if not ok or type(encoded) ~= "string" then
        util.log("report", "ERROR serialising metrics: " .. tostring(encoded))
        return false
    end
    local write_ok, write_error = core.safe_file_write(metrics_path, encoded)
    if write_ok then
        util.log(
            "report",
            string.format("metrics written to %s (%d bytes, sha256 %s)", metrics_path, #encoded, core.sha256(encoded))
        )
        return true
    end
    util.log("report", "ERROR writing metrics: " .. tostring(write_error))
    return false
end

local function load_plan()
    local started = core.get_us_time()
    local ok, plan, text = pcall(util.parse_json_file, plan_path, "maze plan")
    if not ok then
        fail("plan", plan)
        return nil
    end
    if plan.schema ~= "luanti-maze-plan/1" then
        fail("plan", "unexpected schema " .. tostring(plan.schema))
        return nil
    end
    metrics.phases.plan = {
        read_ms = util.us_to_ms(core.get_us_time() - started),
        bytes = #text,
        sha256 = core.sha256(text),
        seed = plan.seed,
        schema = plan.schema,
    }
    metrics.plan_summary = {
        counts = plan.counts,
        catalogue_counts = plan.catalogue_bridge and plan.catalogue_bridge.counts or nil,
        socket_handling = plan.socket_handling,
        seed = plan.seed,
        lattice_m = plan.lattice_m,
        cell_size_m = plan.cell_size_m,
    }
    util.log("plan", string.format("read %d bytes sha256=%s seed=%s rooms=%d", #text, core.sha256(text), tostring(plan.seed), #(plan.rooms or {})))
    return plan
end

local function load_scenes(plan)
    local started = core.get_us_time()
    local scenes = {}
    local loaded = 0
    for _, room in ipairs(plan.rooms or {}) do
        if room.kind == "measured_voxel" and not scenes[room.scene] then
            local path = modpath .. "/scenes/" .. room.scene
            local ok, scene, text = pcall(util.parse_json_file, path, "measured scene " .. tostring(room.scene))
            if not ok then
                fail("scenes", scene)
                return nil
            end
            scenes[room.scene] = scene
            loaded = loaded + 1
            util.log("scenes", string.format("loaded %s (%d bytes sha256 %s)", room.scene, #text, core.sha256(text)))
        end
    end
    metrics.phases.scenes = {
        load_ms = util.us_to_ms(core.get_us_time() - started),
        loaded = loaded,
    }
    return scenes
end

local function forceload_all(blocks)
    local count = 0
    for _, block in pairs(blocks) do
        core.forceload_block({x = block.x * 16, y = block.y * 16, z = block.z * 16}, true)
        count = count + 1
    end
    return count
end

local function forceload_bounds(minp, maxp, margin)
    local pad = margin or 1
    local first = {
        x = math.floor(minp.x / 16) - pad,
        y = math.floor(minp.y / 16) - pad,
        z = math.floor(minp.z / 16) - pad,
    }
    local last = {
        x = math.floor(maxp.x / 16) + pad,
        y = math.floor(maxp.y / 16) + pad,
        z = math.floor(maxp.z / 16) + pad,
    }
    local count = 0
    for bx = first.x, last.x do
        for by = first.y, last.y do
            for bz = first.z, last.z do
                core.forceload_block({x = bx * 16, y = by * 16, z = bz * 16}, true)
                count = count + 1
            end
        end
    end
    return count, first, last
end

local function readback_census(builder, node_keys)
    local started = core.get_us_time()
    local mismatches = 0
    local checked = 0
    for _, nkey in ipairs(node_keys) do
        local rx, ry, rz = voxel.unpack_node(nkey)
        local node = core.get_node({x = ANCHOR.x + rx, y = ANCHOR.y + ry, z = ANCHOR.z + rz})
        local expected = "maze:voxel_" .. tostring(builder.node_masks[nkey])
        if node.name ~= expected or node.param2 ~= builder.node_colors[nkey] then
            mismatches = mismatches + 1
        end
        checked = checked + 1
    end
    return {
        checked = checked,
        mismatches = mismatches,
        elapsed_ms = util.us_to_ms(core.get_us_time() - started),
    }
end

local function finish_measure(phases)
    for key, value in pairs(phases) do
        metrics.phases[key] = value
    end
    local summary = {
        schema = "luanti-maze-generation/1",
        issue = 412,
        seed = metrics.plan_summary and metrics.plan_summary.seed,
        rooms = phases.room_counts,
        geometry = phases.geometry,
        placement = phases.placement,
        doors = doors.summary(),
        portals = portals.summary(),
        total_wall_ms = phases.total_wall_ms,
    }
    metrics.generation = summary
    util.log(
        "build",
        string.format(
            "done: rooms=%d nodes=%d lights=%d doors=%d portals=%d total=%.1f ms",
            (phases.room_counts and (phases.room_counts.rooms_total_excluding_gallery or 0) + (phases.room_counts.rooms_gallery or 0)) or 0,
            phases.placement.nodes_placed,
            phases.placement.lights_placed,
            summary.doors.doors,
            summary.portals.pads,
            phases.total_wall_ms
        )
    )
    write_metrics()
    if mode == "measure" then
        core.after(0.5, function()
            core.request_shutdown()
        end)
    end
end

local serve_ready = false
local pending_player = nil
local current_plan = nil
local schedule_join

local function start_build(plan, scenes)
    local build_started = core.get_us_time()
    local phases = {}
    local builder = voxel.new_builder()
    local geometry_started = core.get_us_time()
    local ok_geom, lights, room_stats = pcall(rooms.build_geometry, plan, scenes, builder)
    if not ok_geom then
        fail("geometry", lights)
        finish_measure(phases)
        return
    end
    phases.geometry = {
        elapsed_ms = util.us_to_ms(core.get_us_time() - geometry_started),
        subcells = builder.subcell_count,
        added_boxes = builder.added_boxes,
        removed_subcells = builder.removed,
        aux_lights = #lights,
        stats = room_stats,
    }
    local cells_started = core.get_us_time()
    local node_masks, node_colors, node_keys = builder.build_node_cells()
    builder.node_masks, builder.node_colors, builder.node_keys = node_masks, node_colors, node_keys
    phases.node_cells = {
        elapsed_ms = util.us_to_ms(core.get_us_time() - cells_started),
        node_cells = #node_keys,
    }
    local blocks_started = core.get_us_time()
    local blocks, block_count = builder.blocks(ANCHOR, 1)
    local minp = {x = math.huge, y = math.huge, z = math.huge}
    local maxp = {x = -math.huge, y = -math.huge, z = -math.huge}
    for _, nkey in ipairs(node_keys) do
        local rx, ry, rz = voxel.unpack_node(nkey)
        local wx, wy, wz = ANCHOR.x + rx, ANCHOR.y + ry, ANCHOR.z + rz
        minp.x, minp.y, minp.z = math.min(minp.x, wx), math.min(minp.y, wy), math.min(minp.z, wz)
        maxp.x, maxp.y, maxp.z = math.max(maxp.x, wx), math.max(maxp.y, wy), math.max(maxp.z, wz)
    end
    minp = {x = minp.x - 2, y = minp.y - 2, z = minp.z - 2}
    maxp = {x = maxp.x + 2, y = maxp.y + 2, z = maxp.z + 2}
    phases.room_counts = plan.counts
    util.log(
        "geometry",
        string.format(
            "subcells=%d node_cells=%d blocks=%d geometry=%.1f ms; emerging bounds %s..%s",
            builder.subcell_count,
            #node_keys,
            block_count,
            phases.geometry.elapsed_ms,
            core.pos_to_string(minp),
            core.pos_to_string(maxp)
        )
    )
    local emerge_started = core.get_us_time()
    local emerge_actions = {generated = 0, from_disk = 0, from_memory = 0, errored = 0, cancelled = 0}
    local emerge_finished = false
    core.emerge_area(minp, maxp, function(blockpos, action, remaining)
        if action == core.EMERGE_GENERATED then
            emerge_actions.generated = emerge_actions.generated + 1
        elseif action == core.EMERGE_FROM_DISK then
            emerge_actions.from_disk = emerge_actions.from_disk + 1
        elseif action == core.EMERGE_FROM_MEMORY then
            emerge_actions.from_memory = emerge_actions.from_memory + 1
        elseif action == core.EMERGE_ERRORED then
            emerge_actions.errored = emerge_actions.errored + 1
        else
            emerge_actions.cancelled = emerge_actions.cancelled + 1
        end
        if remaining == 0 and not emerge_finished then
            emerge_finished = true
            local forceload_started = core.get_us_time()
            local forceloaded, first_block, last_block = forceload_bounds(minp, maxp, 1)
            phases.forceload = {
                elapsed_ms = util.us_to_ms(core.get_us_time() - forceload_started),
                blocks = block_count,
                forceloaded = forceloaded,
                range = {first = first_block, last = last_block},
                settle_seconds = SETTLE_SECONDS,
            }
            phases.emerge = {
                elapsed_ms = util.us_to_ms(core.get_us_time() - emerge_started),
                actions = emerge_actions,
                bounds = {minp = {minp.x, minp.y, minp.z}, maxp = {maxp.x, maxp.y, maxp.z}},
            }
            util.log(
                "emerge",
                string.format(
                    "emerge done in %.1f ms (gen=%d disk=%d mem=%d err=%d cancel=%d), forceloaded %d blocks",
                    phases.emerge.elapsed_ms,
                    emerge_actions.generated,
                    emerge_actions.from_disk,
                    emerge_actions.from_memory,
                    emerge_actions.errored,
                    emerge_actions.cancelled,
                    forceloaded
                )
            )
            core.after(SETTLE_SECONDS, function()
        local place_started = core.get_us_time()
        local placed = 0
        for _, nkey in ipairs(node_keys) do
            local rx, ry, rz = voxel.unpack_node(nkey)
            local mask = builder.node_masks[nkey]
            local color = builder.node_colors[nkey]
            core.set_node(
                {x = ANCHOR.x + rx, y = ANCHOR.y + ry, z = ANCHOR.z + rz},
                {name = "maze:voxel_" .. tostring(mask), param2 = color}
            )
            placed = placed + 1
        end
        local place_ms = util.us_to_ms(core.get_us_time() - place_started)
        local lights_placed = 0
        for _, light in ipairs(lights) do
            core.set_node(
                {x = ANCHOR.x + light.rx, y = ANCHOR.y + light.ry, z = ANCHOR.z + light.rz},
                {name = "maze:light"}
            )
            lights_placed = lights_placed + 1
        end
        portals.initialize(plan, ANCHOR, util)
        local portal_result = portals.place_all()
        doors.initialize(plan, ANCHOR, util)
        local door_result = doors.place_all()
        local census = readback_census(builder, node_keys)
        phases.placement = {
            elapsed_ms = util.us_to_ms(core.get_us_time() - place_started),
            nodes_placed = placed,
            nodes_per_second = place_ms > 0 and math.floor(placed / (place_ms / 1000)) or nil,
            lights_placed = lights_placed,
            portal_pads = portal_result.pads,
            portal_nodes = portal_result.portal_nodes,
            door_entities = door_result.entities,
            door_blockers = door_result.blockers,
            readback = census,
        }
        phases.total_wall_ms = util.us_to_ms(core.get_us_time() - build_started)
        util.log(
            "place",
            string.format(
                "%d nodes in %.1f ms, %d lights, %d portal pads, %d door entities, readback %d/%d mismatches",
                placed,
                place_ms,
                lights_placed,
                portal_result.pads,
                door_result.entities,
                census.mismatches,
                census.checked
            )
        )
        finish_measure(phases)
        if mode == "serve" then
            serve_ready = true
            if pending_player then
                local player = pending_player
                pending_player = nil
                schedule_join(player)
            end
        end
            end)
        end
    end)
end

local function place_player_at_spawn(player)
    local spawn = current_plan and current_plan.spawn
    if not spawn then
        return
    end
    portals.place_player_at(player, spawn.position_plan, spawn.look_target_plan, 1.6)
    util.log("spawn", string.format("player=%s level=%d", player:get_player_name(), spawn.level))
end

schedule_join = function(player)
    portals.on_join(player)
    if tour_enabled then
        core.after(1.2, function()
            local still = core.get_player_by_name(player:get_player_name())
            if still then
                tour.start(still, current_plan, metrics, portals, doors, util, write_metrics)
            end
        end)
    elseif place_on_join then
        core.after(1.2, function()
            local still = core.get_player_by_name(player:get_player_name())
            if still then
                place_player_at_spawn(still)
            end
        end)
    end
end

core.register_on_joinplayer(function(player)
    if mode ~= "serve" then
        return
    end
    util.log("join", "player " .. player:get_player_name())
    if serve_ready then
        schedule_join(player)
    else
        pending_player = player
    end
end)

core.register_on_leaveplayer(function(player)
    if mode == "serve" then
        portals.on_leave(player)
    end
end)

core.register_globalstep(function(dtime)
    if mode ~= "serve" or not serve_ready then
        return
    end
    local players = core.get_connected_players()
    doors.step(dtime, players)
    portals.step(players)
end)

core.register_chatcommand("maze_spawn", {
    description = "Return to the maze spawn point",
    func = function(name)
        local player = core.get_player_by_name(name)
        if not player then
            return false, "no player"
        end
        place_player_at_spawn(player)
        return true, "moved to maze spawn"
    end,
})

core.register_chatcommand("maze_info", {
    description = "Show maze plan counts and current logical level",
    func = function(name)
        local player = core.get_player_by_name(name)
        local level = player and portals.level_of(player) or 0
        local counts = metrics.plan_summary and metrics.plan_summary.counts or {}
        return true,
            string.format(
                "level=%d rooms=%d edges=%d doors=%d pads=%d seed=%s",
                level,
                (counts.rooms_total_excluding_gallery or 0) + (counts.rooms_gallery or 0),
                counts.edges or 0,
                counts.doors or 0,
                counts.portal_pads or 0,
                tostring(metrics.plan_summary and metrics.plan_summary.seed)
            )
    end,
})

local plan = load_plan()
if plan then
    local scenes = load_scenes(plan)
    if scenes then
        current_plan = plan
        metrics.phases.register = {register_ms = util.round(register_ms, 3)}
        core.after(0.5, function()
            start_build(plan, scenes)
        end)
    else
        write_metrics()
        if mode == "measure" then
            core.after(0.2, core.request_shutdown)
        end
    end
else
    write_metrics()
    if mode == "measure" then
        core.after(0.2, core.request_shutdown)
    end
end
