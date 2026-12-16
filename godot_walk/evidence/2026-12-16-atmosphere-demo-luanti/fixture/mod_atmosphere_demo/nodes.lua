-- Issue #418: material and flashlight node registration for the demo mod.
local nodes = {}

local function util_round_ms(microseconds)
    return math.floor(microseconds / 1000 * 1000 + 0.5) / 1000
end

nodes.register = function(plan)
    local started = core.get_us_time()
    local defs = plan.materials or {}
    local count = 0
    for name, spec in pairs(defs) do
        local definition = {
            description = spec.description or name,
            tiles = {spec.tile},
            paramtype = "light",
            walkable = true,
            pointable = false,
            sunlight_propagates = false,
            is_ground_content = false,
            light_source = spec.light_source or 0,
            groups = {cracky = 3, atmo_demo = 1, not_in_creative_inventory = 1},
            drop = "",
        }
        core.register_node(spec.node, definition)
        count = count + 1
    end
    local flashlight = plan.flashlight or {}
    core.register_node("atmosphere_demo:flashlight", {
        description = "Invisible atmosphere-demo handheld flashlight node",
        drawtype = "airlike",
        tiles = {"atmo_lamp_guide.png"},
        walkable = false,
        pointable = false,
        sunlight_propagates = true,
        paramtype = "light",
        light_source = flashlight.light_source or 10,
        is_ground_content = false,
        groups = {not_in_creative_inventory = 1},
        drop = "",
    })
    return {
        register_ms = util_round_ms(core.get_us_time() - started),
        node_definitions = count,
    }
end


return nodes
