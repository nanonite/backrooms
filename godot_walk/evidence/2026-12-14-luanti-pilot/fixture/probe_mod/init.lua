-- Issue #409: pilot orchestration. One server run measures the engine, the
-- catalogue bridge, the lattice layout and the measured-mesh probe, writes one
-- metrics JSON and exits. Nothing here writes outside the runtime directory.

local modname = core.get_current_modname()
local modpath = core.get_modpath(modname)

local util = dofile(modpath .. "/util.lua")
local plan = dofile(modpath .. "/plan.lua")
local survey = dofile(modpath .. "/survey.lua")
local lattice = dofile(modpath .. "/lattice.lua")
local mesh = dofile(modpath .. "/mesh.lua")

mesh.register()

local worldpath = core.get_worldpath()
local metrics_path = core.settings:get("pilot.metrics_path") or (worldpath .. "/pilot_metrics.json")
local plan_path = core.settings:get("pilot.plan_path") or (worldpath .. "/pilot_map.json")
local probe_anchor = {x = 260, y = 2, z = 260}
local lattice_anchor = {x = 300, y = 2, z = 300}
local emerge_radius_blocks = 1
local pilot_mode = core.settings:get("pilot.mode") or "measure"
local view_offset = {x = 20, y = 2.6, z = 6}

local metrics = {
    schema = "luanti-pilot-metrics/1",
    issue = 409,
    engine = {
        version = core.get_version(),
        luajit = jit and jit.version or "no jit",
    },
    world = {
        path = worldpath,
        seed = core.settings:get("fixed_map_seed"),
        gameid = core.settings:get("gameid"),
    },
    phases = {},
    errors = {},
}

local function fail(phase, message)
    metrics.errors[#metrics.errors + 1] = {phase = phase, message = message}
    util.log(phase, "ERROR " .. message)
end

local function finish()
    -- core.write_json(data) serialises to a string in this engine version;
    -- core.safe_file_write(path, content) is the file API.
    local ok, encoded = pcall(core.write_json, metrics)
    if not ok or type(encoded) ~= "string" then
        util.log("report", "ERROR serialising metrics: " .. tostring(encoded))
        core.request_shutdown()
        return
    end
    local write_ok, write_error = core.safe_file_write(metrics_path, encoded)
    if write_ok then
        util.log("report", string.format("metrics written to %s (%d bytes, sha256 %s)",
            metrics_path, #encoded, core.sha256(encoded)))
    else
        util.log("report", "ERROR writing metrics: " .. tostring(write_error))
    end
    core.request_shutdown()
end

local function run_plan_phase(next_phase)
    local started = util.now_ms()
    local decoded, error_message = plan.load(plan_path, util)
    if not decoded then
        fail("plan", error_message)
        next_phase()
        return
    end
    local summary = plan.summary(decoded)
    local logged = plan.log_cells(decoded, util)
    metrics.phases.plan = {
        elapsed_ms = util.round(util.now_ms() - started, 3),
        cells_logged = logged,
        summary = summary,
    }
    metrics.plan = decoded
    util.log("plan", string.format("read %d bytes sha256=%s cells=%d",
        summary.file_bytes, summary.file_sha256, logged))
    next_phase()
end

local function spawn_position()
    local height = 0
    if core.get_spawn_level then
        height = core.get_spawn_level(0, 0) or 0
    end
    return {x = 0, y = height, z = 0}
end

local function run_emerge_phase(next_phase)
    local spawn = spawn_position()
    local radius = emerge_radius_blocks * 16
    local minp = {x = spawn.x - radius, y = spawn.y - radius, z = spawn.z - radius}
    local maxp = {x = spawn.x + radius, y = spawn.y + radius, z = spawn.z + radius}
    local range = survey.block_range(minp, maxp)
    util.log("emerge", string.format("emerging %d blocks around %s .. %s",
        range.blocks, core.pos_to_string(minp), core.pos_to_string(maxp)))
    survey.emerge(minp, maxp, util, function(result, error_message)
        if not result then
            fail("emerge", error_message or "unknown")
            next_phase()
            return
        end
        result.requested_blocks = range.blocks
        result.block_range = range
        result.spawn = {spawn.x, spawn.y, spawn.z}
        result.census = survey.count_nodes(minp, maxp, util)
        metrics.phases.emerge = result
        util.log("emerge", string.format("%d blocks in %.1f ms; census %d nodes in %.1f ms",
            result.blocks, result.elapsed_ms, result.census.nodes, result.census.elapsed_ms))
        next_phase()
    end)
end

local function run_lattice_phase(next_phase)
    if not metrics.plan then
        fail("lattice", "no plan to lay out")
        next_phase()
        return
    end
    local result = lattice.build(metrics.plan, lattice_anchor, util)
    metrics.phases.lattice = result
    util.log("lattice", string.format("%d cells, %d nodes, %d doorway openings in %.1f ms",
        result.cells, result.nodes_placed, result.doorway_openings, result.elapsed_ms))
    for _, record in ipairs(result.cell_records) do
        util.log("lattice", string.format("cell=%d module=%s origin=(%d,%d,%d)",
            record.cell, tostring(record.module_id),
            record.origin[1], record.origin[2], record.origin[3]))
    end
    next_phase()
end

local function run_mesh_phase(next_phase)
    local blocks = mesh.forceload_area(probe_anchor)
    util.log("mesh", "forceloaded " .. #blocks .. " blocks around the probe; waiting one second")
    core.after(1.5, function()
        local cleared = mesh.prepare_area(probe_anchor)
        util.log("mesh", "cleared probe volume: " .. cleared .. " nodes")
        mesh.probe(probe_anchor, util, function(result)
            metrics.phases.mesh = result
            local node = core.get_node({x = result.node_mesh.pos[1],
                y = result.node_mesh.pos[2], z = result.node_mesh.pos[3]})
            result.node_mesh.name_after_place = node.name
            util.log("mesh", string.format("entity %.3f ms, node %.3f ms, media %d bytes, node now %s",
                result.entity.spawn_ms, result.node_mesh.set_node_ms, result.media.bytes, node.name))
            next_phase()
        end)
    end)
end

local function run_player_phase(next_phase)
    metrics.phases.player_view = {
        position = {probe_anchor.x + view_offset.x, probe_anchor.y + view_offset.y,
            probe_anchor.z + view_offset.z},
        look_at = {probe_anchor.x, probe_anchor.y + 2.0, probe_anchor.z + 7},
    }
    next_phase()
end

local function start()
    metrics.phases.start = {
        gametime = core.get_gametime(),
        us_time = core.get_us_time(),
    }
    util.log("run", "pilot run starting")
    local phases = {
        {"plan", run_plan_phase},
        {"emerge", run_emerge_phase},
        {"lattice", run_lattice_phase},
        {"mesh", run_mesh_phase},
        {"player", run_player_phase},
    }
    local index = 1
    local function step()
        if index > #phases then
            finish()
            return
        end
        local phase = phases[index]
        index = index + 1
        local ok, error_message = pcall(phase[2], step)
        if not ok then
            fail(phase[1], tostring(error_message))
            step()
        end
    end
    core.after(0.5, step)
end

local function place_player_at_probe(player)
    local view = metrics.phases.player_view
    if not view then
        return
    end
    player:set_pos(vector.new(view.position[1], view.position[2], view.position[3]))
    local dx = view.look_at[1] - view.position[1]
    local dz = view.look_at[3] - view.position[3]
    player:set_look_horizontal(math.atan2(-dx, dz))
    player:set_look_vertical(0)
    util.log("client", string.format("player %s placed at the mesh probe view",
        player:get_player_name()))
end

local function start_serve_mode()
    -- Client-capture mode: lay out the probe, keep the server running so the
    -- client can join and be screenshotted.
    local ok, error_message = pcall(function()
        mesh.prepare_area(probe_anchor)
        core.add_entity(probe_anchor, "luanti_pilot:loft_entity")
        -- Scale reference: a 4-node column of 1 m nodes beside the near end of
        -- the measured mesh, so the screenshot carries its own metre.
        for step = 0, 3 do
            core.set_node({x = probe_anchor.x - 4, y = probe_anchor.y + 1 + step,
                z = probe_anchor.z + 1}, {name = "br_core:white"})
        end
        if metrics.plan == nil then
            local decoded = plan.load(plan_path, util)
            if decoded then
                metrics.plan = decoded
                lattice.build(decoded, lattice_anchor, util)
            end
        end
        metrics.phases.player_view = {
            position = {probe_anchor.x + view_offset.x, probe_anchor.y + view_offset.y,
                probe_anchor.z + view_offset.z},
            look_at = {probe_anchor.x, probe_anchor.y + 2.0, probe_anchor.z + 7},
        }
        util.log("serve", "serve mode ready: probe entity and lattice placed")
        -- Timed tour for the capture script: lattice at +25 s, probe at +50 s.
        local function move_players(position, look_horizontal)
            for _, player in ipairs(core.get_connected_players()) do
                player:set_pos(position)
                player:set_look_horizontal(look_horizontal)
                player:set_look_vertical(0)
            end
        end
        core.after(25, function()
            move_players(vector.new(lattice_anchor.x + 10, lattice_anchor.y + 1.6,
                lattice_anchor.z + 10), 3 * math.pi / 4)
            metrics.phases.serve_lattice = true
            util.log("serve", "tour: lattice view")
        end)
        core.after(50, function()
            move_players(vector.new(probe_anchor.x + view_offset.x,
                probe_anchor.y + view_offset.y, probe_anchor.z + view_offset.z), math.pi / 2)
            metrics.phases.serve_probe = true
            util.log("serve", "tour: mesh probe view")
        end)
    end)
    if not ok then
        util.log("serve", "ERROR " .. tostring(error_message))
    end
end

if pilot_mode == "serve" then
    core.after(0.5, start_serve_mode)
else
    core.after(0.2, start)
end

core.register_on_joinplayer(function(player)
    core.after(1.0, function()
        if player and player:is_player() then
            place_player_at_probe(player)
        end
    end)
end)

core.register_chatcommand("pilot_view", {
    description = "Teleport to the lattice layout or the mesh probe",
    func = function(name, param)
        local player = core.get_player_by_name(name)
        if not player then
            return false, "no player"
        end
        if param == "lattice" then
            player:set_pos(vector.new(lattice_anchor.x + 10, lattice_anchor.y + 1.6,
                lattice_anchor.z + 10))
            player:set_look_horizontal(3 * math.pi / 4)
        else
            place_player_at_probe(player)
        end
        return true, "moved to " .. (param == "lattice" and "lattice" or "mesh probe")
    end,
})
