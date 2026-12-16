-- Issue #418: player atmosphere, original sound bed, seeded flicker, flashlight,
-- timed capture tour and walk trace for the Luanti demo.
local runtime = {}

local state = {
    plan = nil,
    util = nil,
    world = nil,
    metrics = nil,
    write_metrics = nil,
    anchor = nil,
    flicker_lights = {},
    flicker_swaps = 0,
    last_flicker_step = -1,
    flicker_time = 0.0,
    flash_pos = {},
    flash_enabled = {},
    flash_timer = 0.0,
    cue_timer = 0.0,
    sound_handles = {},
    tour_running = false,
    walk = nil,
    join_order = {},
}

local function plan_world(relative)
    return state.world.relative_to_world(state.anchor, relative)
end

local function vec_copy(pos)
    return {x = pos.x, y = pos.y, z = pos.z}
end

local function round_pos(pos, places)
    local scale = 10 ^ (places or 3)
    return {
        x = math.floor(pos.x * scale + 0.5) / scale,
        y = math.floor(pos.y * scale + 0.5) / scale,
        z = math.floor(pos.z * scale + 0.5) / scale,
    }
end

local function room_for_world(pos)
    local util = state.util
    local anchor = state.anchor
    local rx = util.vec_round_node(pos).x - anchor.x
    local rz = util.vec_round_node(pos).z - anchor.z
    for _, room in ipairs(state.plan.rooms or {}) do
        local rect = room.rect
        if rx >= rect[1] and rx <= rect[2] and rz >= rect[3] and rz <= rect[4] then
            return room.id
        end
    end
    return nil
end

local function place_player(player, position, target)
    local plan = state.plan
    local util = state.util
    local pos = plan_world(position)
    local eye_height = plan.player.eye_height or 1.6
    player:set_properties({
        eye_height = eye_height,
        physical = true,
    })
    player:set_eye_offset(
        {x = 0, y = 0, z = 0},
        {x = 0, y = 0, z = 0},
        {x = 0, y = 0, z = 0}
    )
    player:set_pos(pos)
    if target then
        local tgt = plan_world(target)
        local dx = tgt.x - pos.x
        local dy = tgt.y - (pos.y + eye_height)
        local dz = tgt.z - pos.z
        local horizontal = math.sqrt(dx * dx + dz * dz)
        player:set_look_horizontal(math.atan2(-dx, dz))
        player:set_look_vertical(math.atan2(-dy, horizontal))
    end
    util.log("place", string.format("player=%s pos=%s", player:get_player_name(), util.pos_string(player:get_pos())))
end

runtime.place_player = place_player

local function apply_player_atmosphere(player)
    local plan = state.plan
    local util = state.util
    local sky = plan.sky
    local result = {sky_applied = false, lighting_applied = false, errors = {}}
    local ok_sky, sky_err = pcall(function()
        player:set_sky({
            type = sky.type,
            base_color = sky.base_color,
            clouds = sky.clouds == true,
            auto_dim_skybox = sky.auto_dim_skybox == true,
            fog = {
                fog_distance = sky.fog.fog_distance,
                fog_start = sky.fog.fog_start,
                fog_color = sky.fog.fog_color,
            },
        })
        player:set_sun({visible = false})
        player:set_moon({visible = false})
        player:set_stars({visible = false})
        if sky.clouds == false then
            player:set_clouds({density = 0})
        end
        if sky.day_night_ratio ~= nil then
            player:override_day_night_ratio(sky.day_night_ratio)
        end
    end)
    if ok_sky then
        result.sky_applied = true
    else
        result.errors[#result.errors + 1] = "sky: " .. tostring(sky_err)
    end
    local ok_light, light_err = pcall(function()
        player:set_lighting(plan.player_lighting)
    end)
    if ok_light then
        result.lighting_applied = true
    else
        result.errors[#result.errors + 1] = "lighting: " .. tostring(light_err)
    end
    local ok_read, reading = pcall(function()
        return player:get_lighting()
    end)
    if ok_read and type(reading) == "table" then
        result.lighting_readback = reading
    end
    result.effective = {
        fog_color = sky.fog.fog_color,
        fog_distance = sky.fog.fog_distance,
        fog_start = sky.fog.fog_start,
        sky_type = sky.type,
        clouds = sky.clouds,
        saturation = plan.player_lighting.saturation,
        flash_light_source = plan.flashlight.light_source,
        flashlight_policy = plan.atmosphere.light.flashlight,
        tier = plan.atmosphere.light.level_tier,
    }
    util.log(
        "atmo",
        string.format(
            "sky=%s lighting=%s fog=%s/%s",
            tostring(result.sky_applied),
            tostring(result.lighting_applied),
            sky.fog.fog_color,
            tostring(sky.fog.fog_distance)
        )
    )
    return result
end

local function play_bed(player)
    local plan = state.plan
    local util = state.util
    local bed = plan.sound and (plan.sound.bed or plan.sound.ambient_bed)
    if not bed or bed.name == nil or bed.name == "" then
        return
    end
    local gain = 10 ^ ((bed.gain_db or 0.0) / 20.0)
    local spec = {name = bed.name, gain = gain}
    local params = {
        to_player = player:get_player_name(),
        loop = true,
        fade = bed.fade_in_seconds or 1.0,
    }
    local ok, handle = pcall(core.sound_play, spec, params, false)
    if ok then
        state.sound_handles[player:get_player_name()] = handle
        state.metrics.sound.bed_handles[player:get_player_name()] = handle
        util.log(
            "sound",
            string.format(
                "bed start player=%s name=%s gain_db=%.2f loop=%s handle=%s",
                player:get_player_name(),
                bed.name,
                bed.gain_db or 0.0,
                tostring(bed.loop_seconds),
                tostring(handle)
            )
        )
    else
        state.metrics.errors[#state.metrics.errors + 1] = "sound bed: " .. tostring(handle)
        util.log("sound", "ERROR bed " .. tostring(handle))
    end
end

local function play_cue()
    local plan = state.plan
    local util = state.util
    local cues = plan.sound and plan.sound.cues or {}
    if #cues == 0 then
        return
    end
    local cue = cues[1]
    local pos = plan_world(cue.position)
    local gain = 10 ^ ((cue.gain_db or 0.0) / 20.0)
    local ok, handle = pcall(
        core.sound_play,
        {name = cue.name, gain = gain},
        {
            pos = pos,
            max_hear_distance = cue.max_hear_distance_m or 32,
            loop = false,
        },
        false
    )
    state.metrics.sound.cue_plays = state.metrics.sound.cue_plays + 1
    if #state.metrics.sound.cue_events < 24 then
        state.metrics.sound.cue_events[#state.metrics.sound.cue_events + 1] = {
            cue_id = cue.cue_id or cue.id,
            gametime = state.util.round(core.get_gametime(), 3),
            pos = {pos.x, pos.y, pos.z},
            handle = ok and handle or nil,
            ok = ok,
        }
    end
    if ok then
        util.log("sound", string.format("cue id=%s handle=%s pos=%s", cue.cue_id or cue.id, tostring(handle), util.pos_string(pos)))
    else
        state.metrics.errors[#state.metrics.errors + 1] = "sound cue: " .. tostring(handle)
        util.log("sound", "ERROR cue " .. tostring(handle))
    end
end

local function start_tour(player)
    local plan = state.plan
    local util = state.util
    local views = plan.views or {}
    state.tour_running = true
    local function finish_tour()
        state.tour_running = false
        state.metrics.tour.completed = true
        local walk = plan.walk
        place_player(player, walk.start, walk.target)
        local pos = player:get_pos()
        state.walk = {
            active = true,
            elapsed = 0.0,
            next_sample = plan.walk.sample_seconds or 0.5,
            start = vec_copy(pos),
            max_dy = 0.0,
            samples = {},
            player = player:get_player_name(),
        }
        state.metrics.walk = {
            active = true,
            start_pos = round_pos(pos, 4),
            samples = {},
        }
        util.log("walk", string.format("start pos=%s", util.pos_string(pos)))
    end
    local function run_view(index)
        if index > #views then
            finish_tour()
            return
        end
        local view = views[index]
        place_player(player, view.position, view.target)
        local pos = player:get_pos()
        local record = {
            id = view.id,
            index = index,
            requested_pos = view.position,
            requested_target = view.target,
            pos = {pos.x, pos.y, pos.z},
            room = room_for_world(pos),
        }
        state.metrics.tour.views[#state.metrics.tour.views + 1] = record
        util.log(
            "view",
            string.format(
                "start id=%s index=%d pos=%s",
                view.id,
                index,
                util.pos_string(pos)
            )
        )
        core.after(view.dwell_seconds or (plan.tour and plan.tour.dwell_seconds) or 3.5, function()
            local still = core.get_player_by_name(player:get_player_name())
            if still then
                run_view(index + 1)
            end
        end)
    end
    core.after(1.0, function()
        local still = core.get_player_by_name(player:get_player_name())
        if still then
            run_view(1)
        end
    end)
end

runtime.on_join = function(player)
    local plan = state.plan
    local util = state.util
    local name = player:get_player_name()
    state.metrics.player.atmosphere = apply_player_atmosphere(player)
    state.flash_enabled[name] = plan.flashlight.enabled_default ~= false
    state.metrics.flashlight.states[name] = state.flash_enabled[name]
    play_bed(player)
    core.after(1.5, function()
        if core.get_player_by_name(name) then
            play_cue()
        end
    end)
    state.cue_timer = 0.0
    if plan.tour and plan.tour.enabled then
        start_tour(player)
    else
        place_player(player, plan.spawn.position, plan.spawn.target)
        local pos = player:get_pos()
        state.metrics.player.join = {
            player = name,
            pos = {pos.x, pos.y, pos.z},
            room = room_for_world(pos),
            look_horizontal = player:get_look_horizontal(),
            look_vertical = player:get_look_vertical(),
        }
        util.log("serve", string.format("ready spawn=%s", util.pos_string(pos)))
    end
    state.join_order[#state.join_order + 1] = name
end

runtime.on_leave = function(player)
    local name = player:get_player_name()
    local old = state.flash_pos[name]
    if old then
        local node = core.get_node(old)
        if node.name == "atmosphere_demo:flashlight" then
            core.set_node(old, {name = "air"})
        end
        state.flash_pos[name] = nil
    end
    state.flash_enabled[name] = nil
    state.sound_handles[name] = nil
    if state.walk and state.walk.player == name then
        state.walk.active = false
    end
    state.util.log("leave", "player " .. name)
end

runtime.on_ready = function()
    state.metrics.runtime_ready = true
end

local function update_flicker(dtime)
    local plan = state.plan
    local util = state.util
    if #state.flicker_lights == 0 then
        return
    end
    local step_seconds = plan.flicker.step_seconds or 0.125
    local steps = plan.flicker.steps or 32
    state.flicker_time = state.flicker_time + dtime
    local step = math.floor(state.flicker_time / step_seconds) % steps
    if step == state.last_flicker_step then
        return
    end
    state.last_flicker_step = step
    state.metrics.flicker.events = state.metrics.flicker.events + 1
    for _, lamp in ipairs(state.flicker_lights) do
        local want_dim = (lamp.pattern[step + 1] or 0) == 1
        local want_material = want_dim and lamp.dim or lamp.lit
        if lamp.current ~= want_material then
            local material = plan.materials[want_material]
            if material then
                core.set_node(lamp.pos, {name = material.node})
                lamp.current = want_material
                state.flicker_swaps = state.flicker_swaps + 1
                if want_dim then
                    lamp.dim_count = (lamp.dim_count or 0) + 1
                else
                    lamp.lit_count = (lamp.lit_count or 0) + 1
                end
                if state.metrics.flicker.swaps == 0 then
                    util.log(
                        "flicker",
                        string.format("first swap id=%s step=%d state=%s", lamp.id, step, want_material)
                    )
                end
            end
        end
    end
    state.metrics.flicker.swaps = state.flicker_swaps
    state.metrics.flicker.last_step = step
    for index, lamp in ipairs(state.flicker_lights) do
        local record = state.metrics.flicker.by_lamp or {}
        state.metrics.flicker.by_lamp = record
        record[lamp.id] = {
            dim_swaps = lamp.dim_count or 0,
            lit_swaps = lamp.lit_count or 0,
            current = lamp.current,
        }
    end
end

local function update_flashlight(dtime)
    local plan = state.plan
    state.flash_timer = state.flash_timer + dtime
    if state.flash_timer < 0.1 then
        return
    end
    state.flash_timer = 0.0
    local offsets = {plan.flashlight.offset_m or 1.8, (plan.flashlight.offset_m or 1.8) * 0.66, 0.8}
    for _, player in ipairs(core.get_connected_players()) do
        local name = player:get_player_name()
        if state.flash_enabled[name] then
            local pos = player:get_pos()
            local dir = player:get_look_dir()
            local eye = {
                x = pos.x,
                y = pos.y + (plan.player.eye_height or 1.6) * 0.85,
                z = pos.z,
            }
            local chosen = nil
            for _, dist in ipairs(offsets) do
                local candidate = state.util.vec_round_node({
                    x = eye.x + dir.x * dist,
                    y = eye.y + dir.y * dist,
                    z = eye.z + dir.z * dist,
                })
                local node = core.get_node(candidate)
                if node.name == "air" or node.name == "atmosphere_demo:flashlight" then
                    chosen = candidate
                    break
                end
            end
            if chosen then
                local old = state.flash_pos[name]
                local moved = not old
                    or old.x ~= chosen.x
                    or old.y ~= chosen.y
                    or old.z ~= chosen.z
                if moved then
                    if old then
                        local old_node = core.get_node(old)
                        if old_node.name == "atmosphere_demo:flashlight" then
                            core.set_node(old, {name = "air"})
                        end
                    end
                    core.set_node(chosen, {name = "atmosphere_demo:flashlight"})
                    state.flash_pos[name] = chosen
                    state.metrics.flashlight.placements = state.metrics.flashlight.placements + 1
                    state.metrics.flashlight.current[name] = {
                        x = chosen.x,
                        y = chosen.y,
                        z = chosen.z,
                    }
                end
            end
        end
    end
end

local function update_walk(dtime)
    local walk = state.walk
    if not walk or not walk.active then
        return
    end
    walk.elapsed = walk.elapsed + dtime
    local player = core.get_player_by_name(walk.player)
    if not player then
        walk.active = false
        return
    end
    local pos = player:get_pos()
    local dy = math.abs(pos.y - walk.start.y)
    if dy > walk.max_dy then
        walk.max_dy = dy
    end
    local dx = pos.x - walk.start.x
    local dz = pos.z - walk.start.z
    local horizontal = math.sqrt(dx * dx + dz * dz)
    while walk.elapsed >= walk.next_sample do
        local sample = {
            t = state.util.round(walk.elapsed, 3),
            pos = round_pos(pos, 4),
            horizontal_displacement_m = state.util.round(horizontal, 3),
        }
        walk.samples[#walk.samples + 1] = sample
        state.metrics.walk.samples[#state.metrics.walk.samples + 1] = sample
        state.util.log(
            "walk",
            string.format(
                "t=%.1f pos=%s",
                sample.t,
                state.util.pos_string(pos)
            )
        )
        walk.next_sample = walk.next_sample + (state.plan.walk.sample_seconds or 0.5)
    end
    local duration = state.plan.walk.duration_seconds or 5.0
    if walk.elapsed >= duration then
        walk.active = false
        state.metrics.walk = {
            active = false,
            start_pos = round_pos(walk.start, 4),
            end_pos = round_pos(pos, 4),
            duration_seconds = duration,
            horizontal_displacement_m = state.util.round(horizontal, 3),
            max_dy = state.util.round(walk.max_dy, 4),
            stayed_on_floor = walk.max_dy <= 0.08,
            moved = horizontal >= 1.0,
            samples = walk.samples,
        }
        state.util.log(
            "walk",
            string.format(
                "done horizontal=%.3f max_dy=%.3f samples=%d",
                horizontal,
                walk.max_dy,
                #walk.samples
            )
        )
        if state.write_metrics then
            state.write_metrics()
        end
    end
end

runtime.globalstep = function(dtime)
    if not state.metrics.runtime_ready then
        return
    end
    update_flicker(dtime)
    update_flashlight(dtime)
    update_walk(dtime)
    local cues = state.plan.sound and state.plan.sound.cues or {}
    if #cues > 0 and #core.get_connected_players() > 0 then
        local interval = cues[1].interval_seconds or 12.0
        state.cue_timer = state.cue_timer + dtime
        if state.cue_timer >= interval then
            state.cue_timer = 0.0
            play_cue()
        end
    end
end

runtime.initialize = function(plan, util, world, nodes, metrics, write_metrics)
    state.plan = plan
    state.util = util
    state.world = world
    state.anchor = world.anchor
    state.metrics = metrics
    state.write_metrics = write_metrics
    state.flicker_lights = {}
    state.flicker_swaps = 0
    state.last_flicker_step = -1
    state.flicker_time = 0.0
    state.flash_pos = {}
    state.flash_enabled = {}
    state.sound_handles = {}
    state.tour_running = false
    state.walk = nil
    state.join_order = {}
    metrics.errors = metrics.errors or {}
    metrics.sound = {bed_handles = {}, cue_plays = 0, cue_events = {}}
    metrics.flicker = {swaps = 0, events = 0, last_step = -1, by_lamp = {}}
    metrics.flashlight = {
        enabled_default = plan.flashlight.enabled_default ~= false,
        placements = 0,
        states = {},
        current = {},
    }
    metrics.player = {}
    metrics.tour = {views = {}, completed = false}
    metrics.walk = {active = false, samples = {}}
    for _, light in ipairs(plan.lights or {}) do
        if light.flicker then
            state.flicker_lights[#state.flicker_lights + 1] = {
                id = light.id,
                pos = plan_world(light.position),
                pattern = light.flicker_pattern or {},
                lit = light.material,
                dim = light.flicker_dim_material or light.material,
                current = light.material,
                dim_count = 0,
                lit_count = 0,
            }
        end
    end
    metrics.flicker.lamps = #state.flicker_lights
    metrics.flicker.step_seconds = plan.flicker.step_seconds
    metrics.flicker.steps = plan.flicker.steps
end

runtime.register_commands = function()
    core.register_chatcommand("atmo_spawn", {
        description = "Return to the atmosphere demo spawn point",
        func = function(name)
            local player = core.get_player_by_name(name)
            if not player then
                return false, "no player"
            end
            place_player(
                player,
                state.plan.spawn.position,
                state.plan.spawn.target
            )
            return true, "returned to spawn"
        end,
    })
    core.register_chatcommand("atmo_flashlight", {
        description = "Toggle the mod-managed handheld flashlight node",
        func = function(name)
            state.flash_enabled[name] = not state.flash_enabled[name]
            if not state.flash_enabled[name] then
                local old = state.flash_pos[name]
                if old then
                    local node = core.get_node(old)
                    if node.name == "atmosphere_demo:flashlight" then
                        core.set_node(old, {name = "air"})
                    end
                    state.flash_pos[name] = nil
                end
            end
            state.metrics.flashlight.states[name] = state.flash_enabled[name]
            return true, "flashlight=" .. tostring(state.flash_enabled[name])
        end,
    })
    core.register_chatcommand("atmo_plan", {
        description = "Show the atmosphere demo plan identity and effective values",
        func = function()
            local plan = state.plan
            return true,
                string.format(
                    "plan=%s section=%s profile=%s@%s lights=%d flicker=%d",
                    plan.plan_sha256 or "unhashed",
                    plan.section.section_id,
                    plan.profile_id,
                    plan.profile_version,
                    #(plan.lights or {}),
                    #(state.flicker_lights or {})
                )
        end,
    })
    core.register_chatcommand("atmo_state", {
        description = "Show current room, position and atmosphere state",
        func = function(name)
            local player = core.get_player_by_name(name)
            if not player then
                return false, "no player"
            end
            local pos = player:get_pos()
            local room = room_for_world(pos) or "unknown"
            local handle = state.sound_handles[name]
            return true,
                string.format(
                    "room=%s pos=%s flashlight=%s bed_handle=%s cue_plays=%d flicker_swaps=%d",
                    room,
                    state.util.pos_string(pos),
                    tostring(state.flash_enabled[name]),
                    tostring(handle),
                    state.metrics.sound.cue_plays,
                    state.flicker_swaps
                )
        end,
    })
end

return runtime
