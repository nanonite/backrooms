-- Issue #418: runtime-only Luanti atmosphere demo (funnel section S1).
--
-- One continuous walkable section built from deterministic plan JSON beside
-- this file: node-tile materials with Luanti light_source tiers, profile
-- sky/fog/colour grade, original procedural ambient bed, seeded 8 Hz flicker,
-- mod-managed flashlight node, convergent multi-exit layout and a timed
-- capture tour. The world and mod live only in the runtime directory.

local modname = core.get_current_modname()
local modpath = core.get_modpath(modname)

local util = dofile(modpath .. "/util.lua")
local nodes = dofile(modpath .. "/nodes.lua")
local world = dofile(modpath .. "/world.lua")
local runtime = dofile(modpath .. "/runtime.lua")

local scene_path = core.settings:get("atmosphere.scene_path") or (modpath .. "/scene.json")
local plan, scene_text = util.parse_json_file(scene_path, "atmosphere demo scene")
local anchor = world.set_anchor(plan)
local register_info = nodes.register(plan)

local worldpath = core.get_worldpath()
local mode = core.settings:get("atmosphere.mode") or "measure"
local metrics_path = core.settings:get("atmosphere.metrics_path")
    or (worldpath .. "/atmosphere_metrics.json")
local scene_sha256 = core.sha256(scene_text)

local metrics = {
    schema = "luanti-atmosphere-demo-server-metrics/1",
    issue = 418,
    engine = {
        version = core.get_version(),
        luajit = jit and jit.version or "no jit",
    },
    world = {
        path = worldpath,
        gameid = core.settings:get("gameid"),
        seed = core.settings:get("fixed_map_seed"),
        anchor = {anchor.x, anchor.y, anchor.z},
    },
    plan = {
        scene_sha256 = scene_sha256,
        declared_plan_sha256 = plan.plan_sha256,
        scene_id = plan.scene_id,
        section_id = plan.section.section_id,
        profile_id = plan.profile_id,
        profile_version = plan.profile_version,
        profile_sha256 = plan.profile_sha256,
        graph = plan.graph_validation,
    },
    scene = {
        nodes = #plan.nodes,
        materials = (function()
            local count = 0
            for _ in pairs(plan.materials) do
                count = count + 1
            end
            return count
        end)(),
        lights = #(plan.lights or {}),
        rooms = #(plan.rooms or {}),
        views = #(plan.views or {}),
        flicker_lamps = (function()
            local count = 0
            for _, light in ipairs(plan.lights or {}) do
                if light.flicker then
                    count = count + 1
                end
            end
            return count
        end)(),
    },
    phases = {
        register = register_info,
    },
    errors = {},
}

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
            string.format(
                "metrics written to %s (%d bytes, sha256 %s)",
                metrics_path,
                #encoded,
                core.sha256(encoded)
            )
        )
        return true
    end
    util.log("report", "ERROR writing metrics: " .. tostring(write_error))
    return false
end

runtime.initialize(plan, util, world, nodes, metrics, write_metrics)
runtime.register_commands()

local serve_ready = false
local pending_player = nil
local build_started = core.get_us_time()

local function finish_build(phases, total_started)
    for key, value in pairs(phases) do
        metrics.phases[key] = value
    end
    metrics.phases.total_wall_ms = util.round(util.us_to_ms(core.get_us_time() - total_started), 3)
    util.log(
        "build",
        string.format(
            "done nodes=%d lights=%d defs=%d mismatches=%d total_ms=%.1f",
            #plan.nodes,
            #(plan.lights or {}),
            register_info.node_definitions,
            phases.readback and phases.readback.placed_readback_mismatches or -1,
            metrics.phases.total_wall_ms
        )
    )
    write_metrics()
    if mode == "measure" then
        core.after(0.3, core.request_shutdown)
    end
end

local function start_build()
    local phases = {}
    local minp = vector.new(world.clear_min.x, world.clear_min.y, world.clear_min.z)
    local maxp = vector.new(world.clear_max.x, world.clear_max.y, world.clear_max.z)
    local emerge_started = core.get_us_time()
    local emerge_actions = {generated = 0, from_disk = 0, from_memory = 0, errored = 0, cancelled = 0}
    local finished = false
    util.log(
        "emerge",
        string.format(
            "emerge area %s..%s",
            util.node_pos_string(minp),
            util.node_pos_string(maxp)
        )
    )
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
        if remaining == 0 and not finished then
            finished = true
            phases.emerge = {
                elapsed_ms = util.round(util.us_to_ms(core.get_us_time() - emerge_started), 3),
                actions = emerge_actions,
            }
            local ok_load, load_result = pcall(world.forceload, plan)
            if ok_load then
                phases.forceload = load_result
            else
                metrics.errors[#metrics.errors + 1] = {phase = "forceload", message = tostring(load_result)}
                phases.forceload = {forceload_blocks = 0, error = tostring(load_result)}
            end
            util.log(
                "emerge",
                string.format(
                    "done gen=%d disk=%d mem=%d err=%d cancel=%d in %.1f ms; forceloaded %d blocks",
                    emerge_actions.generated,
                    emerge_actions.from_disk,
                    emerge_actions.from_memory,
                    emerge_actions.errored,
                    emerge_actions.cancelled,
                    phases.emerge.elapsed_ms,
                    phases.forceload.forceload_blocks or 0
                )
            )
            core.after(0.3, function()
                local ok_build, build_result = pcall(world.clear_and_place, plan, util)
                if not ok_build then
                    metrics.errors[#metrics.errors + 1] = {phase = "build", message = tostring(build_result)}
                    util.log("build", "ERROR " .. tostring(build_result))
                    finish_build(phases, build_started)
                    return
                end
                phases.build = build_result
                local ok_read, read_result = pcall(world.readback, plan, util)
                if not ok_read then
                    metrics.errors[#metrics.errors + 1] = {phase = "readback", message = tostring(read_result)}
                    read_result = {placed_readback_mismatches = -1}
                end
                phases.readback = read_result
                util.log(
                    "place",
                    string.format(
                        "%d nodes in %.1f ms, readback %d/%d mismatches, air %d/%d",
                        build_result.nodes_placed,
                        build_result.place_ms,
                        read_result.placed_readback_mismatches,
                        read_result.checked_placed_nodes or 0,
                        read_result.air_mismatches or 0,
                        read_result.air_checked or 0
                    )
                )
                finish_build(phases, build_started)
                if mode == "serve" then
                    serve_ready = true
                    runtime.on_ready()
                    util.log("serve", "ready")
                    if pending_player then
                        local player = pending_player
                        pending_player = nil
                        runtime.on_join(player)
                    end
                end
            end)
        end
    end)
end

core.register_on_joinplayer(function(player)
    if mode ~= "serve" then
        return
    end
    util.log("join", "player " .. player:get_player_name())
    if serve_ready then
        runtime.on_join(player)
    else
        pending_player = player
    end
end)

core.register_on_leaveplayer(function(player)
    if mode == "serve" then
        runtime.on_leave(player)
    end
end)

core.register_globalstep(function(dtime)
    if mode == "serve" and serve_ready then
        runtime.globalstep(dtime)
    end
end)

core.after(0.4, start_build)
