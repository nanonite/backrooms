-- Issue #409 P2: read the projected catalogue plan with core.parse_json and log
-- the chosen module per lattice cell. The plan file is read only.

local plan = {}

plan.load = function(path, util)
    local text = util.read_file(path)
    if not text then
        return nil, "cannot read " .. path
    end
    local ok, decoded = pcall(core.parse_json, text)
    if not ok or type(decoded) ~= "table" then
        return nil, "JSON parse failed for " .. path
    end
    decoded._file_sha256 = core.sha256(text)
    decoded._file_bytes = #text
    return decoded
end

plan.summary = function(decoded)
    local status_counts = {}
    local eligibility_counts = {}
    for _, module in ipairs(decoded.modules or {}) do
        local status = module.status or "unknown"
        local eligibility = module.eligibility or "unknown"
        status_counts[status] = (status_counts[status] or 0) + 1
        eligibility_counts[eligibility] = (eligibility_counts[eligibility] or 0) + 1
    end
    return {
        schema = decoded.schema,
        cell_size_m = decoded.cell_size_m,
        seed = decoded.seed,
        grid = decoded.grid,
        modules = #(decoded.modules or {}),
        status_counts = status_counts,
        eligibility_counts = eligibility_counts,
        catalog_version = decoded.source_catalog_catalog_version,
        catalog_sha256 = decoded.source_catalog_sha256,
        file_sha256 = decoded._file_sha256,
        file_bytes = decoded._file_bytes,
    }
end

plan.log_cells = function(decoded, util)
    local logged = 0
    for _, cell in ipairs(decoded.lattice or {}) do
        local origin = cell.origin_node or {}
        util.log("plan", string.format(
            "cell=%d row=%d col=%d origin=(%s,%s,%s) module=%s sockets=%s role=%s",
            cell.cell, cell.row, cell.col,
            tostring(origin[1]), tostring(origin[2]), tostring(origin[3]),
            tostring(cell.module_id),
            table.concat(cell.module_sockets or {}, ","),
            tostring(cell.biome_role)))
        logged = logged + 1
    end
    return logged
end

plan.module_index = function(decoded, module_id)
    for _, module in ipairs(decoded.modules or {}) do
        if module.id == module_id then
            return module
        end
    end
    return nil
end

return plan
