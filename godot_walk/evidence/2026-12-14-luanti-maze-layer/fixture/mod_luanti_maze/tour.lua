-- Issue #412: timed capture tour for the serve-mode client run.
--
-- The tour places a real connected player at the plan's views and logs a
-- "[maze:view] id=... ready" marker after each placement; the runtime capture
-- script waits for those markers and triggers the client's F12 screenshot.
-- It also exercises a closed door -> proximity auto-open animation, a level
-- transition portal (level 0 -> level 1) and a same-level paired portal
-- (gallery -> missing-socket vault), logging what happened for the metrics.

local tour = {}

local function find_view(plan, view_id)
    for _, view in ipairs(plan.views or {}) do
        if view.id == view_id then
            return view
        end
    end
    return nil
end

local function find_pad(plan, pad_id)
    for _, pad in ipairs(plan.pads or {}) do
        if pad.id == pad_id then
            return pad
        end
    end
    return nil
end

tour.start = function(player, plan, metrics, portals, doors, util, write_metrics)
    if not plan then
        util.log("tour", "ERROR no plan available")
        return
    end
    local steps = {}
    local delay = 4.0
    local walk_start = nil
    local function add_step(fn, wait_before, wait_after)
        steps[#steps + 1] = {fn = fn, wait = wait_before or 0.1, after = wait_after or delay}
    end

    local spawn_view = find_view(plan, "cathedral_spawn")
    add_step(function()
        portals.place_player_at(player, spawn_view.position_plan, spawn_view.target_plan, 1.1)
        util.log("view", "id=cathedral_spawn ready")
    end, 0.1, 4.0)

    local door_view = find_view(plan, "door_closed")
    if door_view then
        add_step(function()
            portals.place_player_at(player, door_view.far_position_plan, door_view.target_plan, 1.1)
            util.log("view", "id=door_closed ready door=" .. tostring(door_view.door_id))
        end, 0.2, 4.0)
        add_step(function()
            portals.place_player_at(player, door_view.near_position_plan, door_view.target_plan, 1.1)
            util.log("view", "id=door_open ready door=" .. tostring(door_view.door_id))
        end, 0.2, 4.0)
        add_step(function()
            portals.place_player_at(player, door_view.far_position_plan, door_view.target_plan, 1.1)
            walk_start = player:get_pos()
            util.log("view", "id=walk_start ready")
        end, 0.2, 4.0)
    end

    local hall_view = find_view(plan, "hall_v2")
    if hall_view then
        add_step(function()
            if walk_start then
                local now = player:get_pos()
                local dx = now.x - walk_start.x
                local dz = now.z - walk_start.z
                local dy = math.abs(now.y - walk_start.y)
                local distance = math.sqrt(dx * dx + dz * dz)
                util.log(
                    "walk",
                    string.format(
                        "start=(%.3f,%.3f,%.3f) end=(%.3f,%.3f,%.3f) horizontal=%.3f max_dy=%.3f",
                        walk_start.x,
                        walk_start.y,
                        walk_start.z,
                        now.x,
                        now.y,
                        now.z,
                        distance,
                        dy
                    )
                )
            end
            portals.place_player_at(player, hall_view.position_plan, hall_view.target_plan, 1.1)
            util.log("view", "id=hall_v2 ready")
        end, 0.2, 4.0)
    end

    local room_view = find_view(plan, "maze_room")
    if room_view then
        add_step(function()
            portals.place_player_at(player, room_view.position_plan, room_view.target_plan, 1.1)
            util.log("view", "id=maze_room ready")
        end, 0.2, 6.0)
    end

    local next_pad = find_pad(plan, "pad_level0_next")
    local gallery_view = find_view(plan, "level1_gallery")
    if next_pad and gallery_view then
        add_step(function()
            -- Step exactly onto the Level 0 next-level portal pad.
            local pos = {
                next_pad.center_plan_m[1],
                0.02,
                next_pad.center_plan_m[2],
            }
            portals.place_player_at(player, pos, nil, 1.1)
            util.log("tour", "stepped on pad_level0_next")
        end, 0.2, 2.5)
        add_step(function()
            portals.place_player_at(
                player,
                gallery_view.position_plan,
                gallery_view.target_plan,
                1.1
            )
            util.log("view", "id=level1_gallery ready level=" .. tostring(portals.level_of(player)))
        end, 0.2, 4.0)
    end

    local gallery_pad = find_pad(plan, "pad_gallery_0")
    local vault_view = find_view(plan, "level1_vault")
    if gallery_pad and vault_view then
        add_step(function()
            local pos = {gallery_pad.center_plan_m[1], 0.02, gallery_pad.center_plan_m[2]}
            portals.place_player_at(player, pos, nil, 1.1)
            util.log("tour", "stepped on pad_gallery_0")
        end, 0.2, 2.5)
        add_step(function()
            portals.place_player_at(player, vault_view.position_plan, vault_view.target_plan, 1.1)
            util.log("view", "id=level1_vault ready level=" .. tostring(portals.level_of(player)))
        end, 0.2, 4.0)
    end

    local random_pad = find_pad(plan, "pad_level0_random")
    if random_pad then
        add_step(function()
            local pos = {random_pad.center_plan_m[1], 0.02, random_pad.center_plan_m[2]}
            portals.place_player_at(player, pos, nil, 1.1)
            util.log("tour", "stepped on pad_level0_random")
        end, 0.2, 2.5)
    end

    add_step(function()
        metrics.tour = {
            completed = true,
            doors = doors.summary(),
            portals = portals.summary(),
        }
        util.log("tour", "done")
        write_metrics()
    end, 0.2, 0.2)

    local index = 1
    local function run_next()
        if index > #steps then
            return
        end
        local step = steps[index]
        index = index + 1
        core.after(step.wait, function()
            local still = core.get_player_by_name(player:get_player_name())
            if still then
                local ok, err = pcall(step.fn)
                if not ok then
                    util.log("tour", "ERROR " .. tostring(err))
                end
            end
            core.after(step.after, run_next)
        end)
    end
    run_next()
end

return tour
