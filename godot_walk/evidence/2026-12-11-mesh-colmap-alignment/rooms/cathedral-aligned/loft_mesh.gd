extends RefCounted

# Lofted slot-canyon surface with bounded wall subdivision, deterministic
# horizontal-strata displacement and baked per-vertex ambient occlusion
# (issue 381), the #385 isotropic swatch UV run and the #395 unique two-sided
# UV layout.
#
# The #395 layer adds a spec-driven ``uv_layout`` option:
#
#   * ``swatch`` (the default, and the #385 behaviour) maps both walls onto the
#     same u = path arc / u_repeat_period_m, which is correct for a repeatable
#     swatch sheet.
#   * ``unique_two_sided`` maps the left wall into u in [0.0, 0.5] and the right
#     wall into [0.5, 1.0] of a 4 608 x 512 atlas, so one fused texture can
#     hold two distinct walls.  u follows each longitudinal column's own path
#     arc length (normalised by the longest column on that side) and v follows
#     the accumulated ring section arc from the floor edge (normalised by the
#     maximum section arc).  That removes the waist/overhang sliver collapse
#     that made #394's G5 minimum fail.
#
# The option changes UVs only.  Geometry, normals, vertex colours, indices,
# strata and the same-mesh collider are byte-identical to ``slot-canyon-loft-v2``
# when the same spec (and either layout) is built; only the UV arrays differ in
# the unique layout.
#
# The #379 loft is one continuous 15-vertex ring swept over 79 rings.  Its
# walls were flat between the measured anchors, so the slot read as a smooth
# tube rather than rock.  This builder keeps the #379 path, stations, UV run and
# same-mesh collision, then does two bounded things:
#
#   * bounded subdivision: every wall span (floor -> waist, waist -> shoulder,
#     shoulder -> rim) is split into a fixed number of sub-segments, raising the
#     ring from 15 to 25 vertices.  The ring arithmetic stops at 2 882 triangles
#     (the #379 mesh is 2 214; the PSX budget is 3 000).
#   * strata displacement: the additional wall vertices are moved along the ring
#     lateral direction by a deterministic value-noise field whose vertical
#     frequency is much higher than its path frequency, so the relief forms
#     near-horizontal layered strata with soft ledges.  The field fades to zero
#     at the floor and at both ends, and its amplitude is scaled down where the
#     measured section is narrow, so the waist and overhang widths stay inside
#     the declared 13 % measurement band.
#
# The #381 layer adds no geometry.  It writes the offline Monte Carlo ambient
# occlusion and warm top-light falloff from ``ao_bake.json`` into the mesh
# ARRAY_COLOR channel, one colour per loft grid vertex, so the unshaded
# nearest-filtered swatch albedo is multiplied by the baked light.  The bake is
# produced by evidence/2026-12-09-canyon-vertex-ao/scripts/bake_vertex_ao.py
# from the bake geometry this builder emits.
#
# The #385 layer changes no geometry.  It fixes the UV sampling density: the
# #379 wall sheet stretched a 100 px source band across a 2.24 m cell (42.5
# px/m) while the same crop covered 2.4 m in 300 px vertically (125 px/m), so
# every horizontal strata line was smeared into a streak.  The wall u now wraps
# one sheet every ``u_repeat_period_m`` (7.2 m, nine 0.8 m cells), which puts
# the source at 125 px/m on both axes; the floor v mirror-tiles its source
# instead of stretching it.  The per-vertex colour channel is still the #381
# bake and the geometry is still 2 882 triangles.
#
# Everything here is derived geometry.  No VGGT point, mesh or depth map is read
# and no frozen room or catalog file is touched.

const RING_VERTEX_COUNT := 25
const RING_SEGMENT_COUNT := RING_VERTEX_COUNT - 1
const FLOOR_INTERIOR_VERTICES := 3
const WALL_VERTICES_PER_SIDE := 11

static func build(stations: Array, loft: Dictionary, materials: Dictionary, bake: Dictionary = {}) -> Dictionary:
	var rings := _extend_ends(_sample_rings(stations, loft), loft)
	var colours := bake_colours(bake)
	var tools := {
		"floor": SurfaceTool.new(),
		"lower": SurfaceTool.new(),
		"upper": SurfaceTool.new(),
		"cap": SurfaceTool.new(),
	}
	for key: String in tools:
		(tools[key] as SurfaceTool).begin(Mesh.PRIMITIVE_TRIANGLES)
	var faces := PackedVector3Array()
	var triangles: Array[Dictionary] = []
	var arc_start := float((rings[0] as Dictionary)["arc"])
	var arc_span := float((rings[rings.size() - 1] as Dictionary)["arc"]) - arc_start
	if arc_span <= 0.0:
		arc_span = 1.0
	var uv_spec: Dictionary = loft["uv"]
	var wall_height_m := float(uv_spec["wall_section_height_m"])
	var floor_cross_m := float(uv_spec["floor_cross_section_m"])
	var wall_period_m := float(uv_spec.get("u_repeat_period_m", arc_span))
	if wall_period_m <= 0.0:
		wall_period_m = arc_span
	# The layout is spec-driven.  "swatch" is the #385 bit-identical path; the
	# #395 "unique_two_sided" path gives each wall its own half of the atlas and
	# makes v proportional to the real ring section arc.
	var uv_layout := String(uv_spec.get("uv_layout", "swatch"))
	var unique_uvs := {}
	if uv_layout == "unique_two_sided":
		unique_uvs = _build_unique_uv_tables(rings, uv_spec)
	for interval in rings.size() - 1:
		var first: Dictionary = rings[interval]
		var second: Dictionary = rings[interval + 1]
		var first_u_wall := (float(first["arc"]) - arc_start) / wall_period_m
		var second_u_wall := (float(second["arc"]) - arc_start) / wall_period_m
		var first_u_floor := (float(first["arc"]) - arc_start) / arc_span
		var second_u_floor := (float(second["arc"]) - arc_start) / arc_span
		var first_surfaces: Array = first["surfaces"]
		for segment in RING_SEGMENT_COUNT:
			var surface: String = first_surfaces[segment]
			var floor_segment := surface == "floor"
			var first_u := first_u_floor if floor_segment else first_u_wall
			var second_u := second_u_floor if floor_segment else second_u_wall
			var ids := _segment_ids(interval, segment)
			var uvs: Array[Vector2] = []
			if uv_layout == "unique_two_sided":
				uvs = _unique_quad_uvs(unique_uvs, interval, segment, surface)
			else:
				uvs = [
					Vector2(first_u, _section_v(first, segment, surface, wall_height_m, floor_cross_m)),
					Vector2(first_u, _section_v(first, segment + 1, surface, wall_height_m, floor_cross_m)),
					Vector2(second_u, _section_v(second, segment + 1, surface, wall_height_m, floor_cross_m)),
					Vector2(second_u, _section_v(second, segment, surface, wall_height_m, floor_cross_m)),
				]
			_add_quad(
				tools[surface] as SurfaceTool,
				(first["points"] as Array)[segment],
				(first["points"] as Array)[segment + 1],
				(second["points"] as Array)[segment + 1],
				(second["points"] as Array)[segment],
				uvs,
				ids,
				_inward_hint(first, segment),
				surface,
				faces,
				triangles,
				colours,
			)
	var cap_triangles := 0
	var cap_ids: Array[Dictionary] = []
	var cap_centre_base := rings.size() * RING_VERTEX_COUNT
	if bool(loft["cap_start"]):
		cap_triangles += _add_cap(rings[0], rings[1], tools["cap"] as SurfaceTool, wall_height_m, floor_cross_m, uv_layout, faces, colours, 0, cap_centre_base, cap_ids)
	if bool(loft["cap_end"]):
		cap_triangles += _add_cap(rings[rings.size() - 1], rings[rings.size() - 2], tools["cap"] as SurfaceTool, wall_height_m, floor_cross_m, uv_layout, faces, colours, rings.size() - 1, cap_centre_base + 1, cap_ids)
	var mesh := ArrayMesh.new()
	for key: String in ["floor", "lower", "upper", "cap"]:
		var tool: SurfaceTool = tools[key]
		tool.generate_normals()
		tool.commit(mesh)
		mesh.surface_set_material(mesh.get_surface_count() - 1, materials["lower"] if key == "cap" else materials[key])
	var metrics := _measure(triangles, rings, cap_triangles)
	metrics["uv_layout"] = uv_layout
	if uv_layout == "unique_two_sided":
		metrics["uv_left_span_m"] = float(unique_uvs["left_span_m"])
		metrics["uv_right_span_m"] = float(unique_uvs["right_span_m"])
		metrics["uv_floor_span_m"] = float(unique_uvs["floor_span_m"])
		metrics["uv_left_section_span_m"] = float(unique_uvs["left_section_span_m"])
		metrics["uv_right_section_span_m"] = float(unique_uvs["right_section_span_m"])
	metrics["vertex_hash_sha256"] = _vertex_hash(mesh)
	metrics["colour_hash_sha256"] = _colour_hash(mesh)
	metrics["vertex_colour_count"] = colours.size()
	var bake_geometry := _bake_geometry(rings, triangles, cap_ids, cap_centre_base)
	return {"mesh": mesh, "faces": faces, "metrics": metrics, "bake_geometry": bake_geometry}


static func bake_colours(bake: Dictionary) -> PackedColorArray:
	# One linear-space multiplier per loft grid vertex.  An absent or malformed
	# bake leaves the mesh white so the geometry receipt can still be produced.
	var vertex_count := int(bake.get("vertex_count", 0))
	var entries: Array = bake.get("vertices", [])
	var colours := PackedColorArray()
	if vertex_count <= 0 or entries.is_empty():
		return colours
	colours.resize(vertex_count)
	colours.fill(Color(1.0, 1.0, 1.0, 1.0))
	for entry: Dictionary in entries:
		var id := int(entry["id"])
		if id < 0 or id >= vertex_count:
			continue
		var rgb: Array = entry["colour"]
		colours[id] = Color(float(rgb[0]), float(rgb[1]), float(rgb[2]), 1.0)
	return colours


static func _vertex_colour(colours: PackedColorArray, id: int) -> Color:
	if id >= 0 and id < colours.size():
		return colours[id]
	return Color(1.0, 1.0, 1.0, 1.0)


static func _bake_geometry(rings: Array, triangles: Array[Dictionary], cap_triangles: Array[Dictionary], cap_centre_base: int) -> Dictionary:
	# Unique loft grid vertices and their area-weighted normals.  This is the
	# exact mesh the bake script traces against: ids match the ring ids used by
	# the builder, plus two cap-centre ids after the last ring.
	var vertex_count := rings.size() * RING_VERTEX_COUNT + 2
	var positions: Array[Vector3] = []
	positions.resize(vertex_count)
	var normal_sums: Array[Vector3] = []
	normal_sums.resize(vertex_count)
	var surfaces: Array[String] = []
	surfaces.resize(vertex_count)
	surfaces.fill("")
	for ring_index in rings.size():
		var ring: Dictionary = rings[ring_index]
		var points: Array = ring["points"]
		for section in RING_VERTEX_COUNT:
			var id := ring_index * RING_VERTEX_COUNT + section
			positions[id] = points[section]
	for cap_triangle: Dictionary in cap_triangles:
		var centre_id := int(cap_triangle["centre_id"])
		positions[centre_id] = cap_triangle["centre"]
		surfaces[centre_id] = "cap"
	var all_triangles: Array[Dictionary] = []
	all_triangles.append_array(triangles)
	all_triangles.append_array(cap_triangles)
	for triangle: Dictionary in all_triangles:
		var ids: Array = triangle["ids"]
		var a: Vector3 = positions[int(ids[0])]
		var b: Vector3 = positions[int(ids[1])]
		var c: Vector3 = positions[int(ids[2])]
		var weighted := (b - a).cross(c - a)
		var surface: String = triangle["surface"] if triangle.has("surface") else "cap"
		for corner in 3:
			var id := int(ids[corner])
			normal_sums[id] += weighted
			if surfaces[id].is_empty():
				surfaces[id] = surface
	var vertices: Array[Dictionary] = []
	for id in vertex_count:
		var normal := normal_sums[id]
		if normal.length() > 0.0000000001:
			normal = normal.normalized()
		else:
			normal = Vector3.UP
		vertices.append(
			{
				"id": id,
				"ring": id / RING_VERTEX_COUNT if id < rings.size() * RING_VERTEX_COUNT else -1,
				"section": id % RING_VERTEX_COUNT if id < rings.size() * RING_VERTEX_COUNT else -1,
				"position": [positions[id].x, positions[id].y, positions[id].z],
				"normal": [normal.x, normal.y, normal.z],
				"surface": surfaces[id],
			}
		)
	var triangle_records: Array = []
	for triangle: Dictionary in all_triangles:
		var ids: Array = triangle["ids"]
		triangle_records.append([int(ids[0]), int(ids[1]), int(ids[2])])
	return {
		"ring_count": rings.size(),
		"ring_vertex_count": RING_VERTEX_COUNT,
		"vertex_count": vertex_count,
		"cap_centre_ids": [cap_centre_base, cap_centre_base + 1],
		"vertices": vertices,
		"triangles": triangle_records,
	}


static func _extend_ends(rings: Array, loft: Dictionary) -> Array:
	# The caps sit half a metre beyond the first and last station so the spawn
	# and the end stations are inside the playable tube, not on its end plane.
	var overlap := float(loft["end_overlap_m"])
	var first: Dictionary = rings[0]
	var second: Dictionary = rings[1]
	var start_ring := _offset_ring(first, (first["position"] as Vector3) + ((first["position"] as Vector3) - (second["position"] as Vector3)).normalized() * overlap, float(first["arc"]) - overlap)
	var last: Dictionary = rings[rings.size() - 1]
	var before: Dictionary = rings[rings.size() - 2]
	var end_ring := _offset_ring(last, (last["position"] as Vector3) + ((last["position"] as Vector3) - (before["position"] as Vector3)).normalized() * overlap, float(last["arc"]) + overlap)
	var extended: Array = [start_ring]
	extended.append_array(rings)
	extended.append(end_ring)
	return extended


static func _offset_ring(source: Dictionary, position: Vector3, arc: float) -> Dictionary:
	var heading := float(source["heading"])
	var right := Vector3(cos(heading), 0.0, -sin(heading))
	var local: Array = source["local"]
	var points: Array[Vector3] = []
	for offset: Vector2 in local:
		points.append(position + right * offset.x + Vector3(0.0, offset.y, 0.0))
	return {
		"index": -1,
		"position": position,
		"heading": heading,
		"local": local,
		"base_local": source.get("base_local", local),
		"surfaces": source["surfaces"],
		"points": points,
		"arc": arc,
		"height": source["height"],
	}


static func _sample_rings(stations: Array, loft: Dictionary) -> Array:
	var positions: Array[Vector3] = []
	var waists: Array[float] = []
	var uppers: Array[float] = []
	var heights: Array[float] = []
	var subdivisions := maxi(int(loft["samples_per_station_interval"]), 1)
	var count := stations.size()
	for index in count - 1:
		var first := _station_position(stations, index)
		var second := _station_position(stations, index + 1)
		var before := first * 2.0 - second if index == 0 else _station_position(stations, index - 1)
		var after := second * 2.0 - first if index + 2 >= count else _station_position(stations, index + 2)
		for step in subdivisions:
			var weights := _catmull_rom_weights(float(step) / float(subdivisions))
			positions.append(_blend_vector(before, first, second, after, weights))
			waists.append(_blend_scalar(stations, index, "waist_width_m", weights, 0.35))
			uppers.append(_blend_scalar(stations, index, "upper_width_m", weights, 0.3))
			heights.append(_blend_scalar(stations, index, "authored_wall_height_m", weights, 1.0))
	positions.append(_station_position(stations, count - 1))
	waists.append(float((stations[count - 1] as Dictionary)["waist_width_m"]))
	uppers.append(float((stations[count - 1] as Dictionary)["upper_width_m"]))
	heights.append(float((stations[count - 1] as Dictionary)["authored_wall_height_m"]))

	var strata: Dictionary = loft["strata"]
	var path_length := 0.0
	for index in range(1, positions.size()):
		path_length += positions[index].distance_to(positions[index - 1])
	if path_length <= 0.0:
		path_length = 1.0
	var rings: Array[Dictionary] = []
	var arc := 0.0
	for index in positions.size():
		if index > 0:
			arc += positions[index].distance_to(positions[index - 1])
		var before := positions[maxi(index - 1, 0)]
		var after := positions[mini(index + 1, positions.size() - 1)]
		var delta := after - before
		var heading := atan2(delta.x, delta.z) if delta.length() > 0.000001 else 0.0
		var right := Vector3(cos(heading), 0.0, -sin(heading))
		var profile := _ring_profile(waists[index], uppers[index], heights[index], loft)
		var base_local: Array = profile["points"]
		var local: Array[Vector2] = []
		var u := clampf(arc / path_length, 0.0, 1.0)
		for vertex in base_local.size():
			local.append(_displace_point(base_local[vertex], u, strata))
		var points: Array[Vector3] = []
		for vertex in local.size():
			var offset: Vector2 = local[vertex]
			points.append(positions[index] + right * offset.x + Vector3(0.0, offset.y, 0.0))
		rings.append(
			{
				"index": index,
				"position": positions[index],
				"heading": heading,
				"local": local,
				"base_local": base_local,
				"surfaces": profile["surfaces"],
				"points": points,
				"arc": arc,
				"height": heights[index],
				"u": u,
			}
		)
	return rings


static func _ring_profile(waist_width: float, upper_width: float, height: float, loft: Dictionary) -> Dictionary:
	# The visible floor is the measured waist width.  The measured floor band
	# (0-0.5 m) is about 0.24 m wider than the waist; a wider floor under a
	# narrower waist is a reflex undercut that would put the floor-wall dihedral
	# past 140 degrees, so the loft keeps the vertical waist wall down to the
	# floor and records the floor band as a measurement reference only.
	var half_waist := maxf(waist_width, 0.35) / 2.0
	var upper_cap := maxf(half_waist - 0.05, 0.12)
	var half_upper := clampf(upper_width / 2.0, 0.12, upper_cap)
	var lip := float(loft["rim_lip_m"])
	var waist_top := minf(float(loft["waist_top_m"]), maxf(height - 0.2, 0.6))
	var shoulder := minf(float(loft["upper_shoulder_m"]), maxf(height - 0.1, waist_top + 0.1))
	var subdivision: Dictionary = loft["subdivision"]
	var lower_segments := maxi(int(subdivision["lower_segments"]), 1)
	var shoulder_segments := maxi(int(subdivision["waist_to_shoulder_segments"]), 1)
	var rim_segments := maxi(int(subdivision["shoulder_to_rim_segments"]), 1)
	var heights: Array[float] = []
	for step in lower_segments + 1:
		heights.append(waist_top * float(step) / float(lower_segments))
	for step in range(1, shoulder_segments + 1):
		heights.append(lerpf(waist_top, shoulder, float(step) / float(shoulder_segments)))
	for step in range(1, rim_segments + 1):
		heights.append(lerpf(shoulder, height, float(step) / float(rim_segments)))
	var points: Array[Vector2] = []
	var wall_half_widths: Array[float] = []
	for value: float in heights:
		wall_half_widths.append(_wall_half_width(value, half_waist, half_upper, lip, height, waist_top, shoulder))
	# Left wall runs from the rim down to the floor edge.
	for step in range(heights.size() - 1, -1, -1):
		points.append(Vector2(-wall_half_widths[step], heights[step]))
	var left_floor_edge := points.size() - 1
	points.append(Vector2(-half_waist * 0.5, 0.0))
	points.append(Vector2(0.0, 0.0))
	points.append(Vector2(half_waist * 0.5, 0.0))
	var right_floor_edge := points.size()
	# Right wall runs from the floor edge up to the rim.
	for step in heights.size():
		points.append(Vector2(wall_half_widths[step], heights[step]))
	var surfaces: Array[String] = []
	# Label each segment from the actual points, not the ascending height list:
	# the left wall is emitted rim-first, so its segment order is reversed.
	for segment in points.size() - 1:
		var first: Vector2 = points[segment]
		var second: Vector2 = points[segment + 1]
		if first.y <= 0.0 and second.y <= 0.0:
			surfaces.append("floor")
			continue
		var midpoint := (first.y + second.y) / 2.0
		surfaces.append("lower" if midpoint <= waist_top + 0.000001 else "upper")
	if points.size() != RING_VERTEX_COUNT:
		push_error("ring profile produced %d vertices, expected %d" % [points.size(), RING_VERTEX_COUNT])
	if surfaces.size() != RING_SEGMENT_COUNT:
		push_error("ring profile produced %d segments, expected %d" % [surfaces.size(), RING_SEGMENT_COUNT])
	if left_floor_edge != WALL_VERTICES_PER_SIDE - 1 or right_floor_edge != left_floor_edge + 1 + FLOOR_INTERIOR_VERTICES:
		push_error("ring profile floor edges drifted from the expected layout")
	return {"points": points, "surfaces": surfaces, "heights": heights}


static func _wall_half_width(value: float, half_waist: float, half_upper: float, lip: float, height: float, waist_top: float, shoulder: float) -> float:
	var upper_middle := (shoulder + height) / 2.0
	if value <= waist_top:
		return half_waist
	if value <= shoulder:
		return lerpf(half_waist, half_upper, (value - waist_top) / maxf(shoulder - waist_top, 0.000001))
	if value <= upper_middle:
		return lerpf(half_upper, half_upper + lip * 0.5, (value - shoulder) / maxf(upper_middle - shoulder, 0.000001))
	return lerpf(half_upper + lip * 0.5, half_upper + lip, (value - upper_middle) / maxf(height - upper_middle, 0.000001))


static func _displace_point(point: Vector2, u: float, strata: Dictionary) -> Vector2:
	# The floor edge and the flat floor are never moved: the walked width, the
	# floor-wall right angle and the swatch floor run stay exactly as measured.
	if point.y <= 0.0:
		return point
	var fade := _smoothstep(0.0, float(strata["floor_blend_m"]), point.y)
	fade *= _end_fade(u, float(strata["end_fade_fraction"]))
	if fade <= 0.0:
		return point
	var bound := maxf(float(strata["applied_offset_bound_m"]), 0.000001)
	var width_scale := clampf(float(strata["width_scale_fraction"]) * absf(point.x) / bound, float(strata["width_scale_minimum"]), 1.0)
	var offset := strata_offset(u, point.y, strata) * width_scale * fade
	return Vector2(point.x + signf(point.x) * offset, point.y)


static func _end_fade(u: float, fraction: float) -> float:
	var width := clampf(fraction, 0.000001, 0.5)
	return _smoothstep(0.0, width, u) * _smoothstep(0.0, width, 1.0 - u)


static func strata_offset(u: float, y: float, strata: Dictionary) -> float:
	# Deterministic horizontal-layer field.  The layer profile repeats every
	# layer_spacing_m with a slow rise and a short soft ledge; the phase noise
	# lets the layers undulate along the path while staying near-horizontal.
	# grain and fine add small 2D roughness.  The mirrored Python implementation
	# in generate_displace_spec.py pins probe values for the room test.
	var seed := int(strata["seed"])
	var spacing := maxf(float(strata["layer_spacing_m"]), 0.000001)
	var phase := _value_noise(u * float(strata["phase_frequency_u"]), 0.0, seed + 17) * float(strata["phase_amplitude_m"])
	var layer_t := (y + phase) / spacing
	var layer := ledge_profile(layer_t - floor(layer_t))
	var grain := _value_noise(u * float(strata["grain_frequency_u"]), y * float(strata["grain_frequency_v"]), seed + 31)
	var fine := _value_noise(u * float(strata["fine_frequency_u"]), y * float(strata["fine_frequency_v"]), seed + 43)
	return layer * float(strata["layer_amplitude_m"]) + grain * float(strata["grain_amplitude_m"]) + fine * float(strata["fine_amplitude_m"])


static func ledge_profile(base: float) -> float:
	# Periodic, piecewise-smooth layer face: a long rise (0-0.70), a short
	# receding ledge (0.70-0.86) and a return to zero (0.86-1.0).  The shape is
	# continuous at the wrap so the stacked layers never step.
	if base < 0.70:
		return _smoothstep(0.0, 0.70, base)
	if base < 0.86:
		return 1.0 - 2.0 * _smoothstep(0.70, 0.86, base)
	return -1.0 + _smoothstep(0.86, 1.0, base)


static func _value_noise(x: float, y: float, seed: int) -> float:
	var ix := int(floor(x))
	var iy := int(floor(y))
	var fx := x - float(ix)
	var fy := y - float(iy)
	var sx := fx * fx * (3.0 - 2.0 * fx)
	var sy := fy * fy * (3.0 - 2.0 * fy)
	var top := lerpf(_hash_unit(ix, iy, seed), _hash_unit(ix + 1, iy, seed), sx)
	var bottom := lerpf(_hash_unit(ix, iy + 1, seed), _hash_unit(ix + 1, iy + 1, seed), sx)
	return lerpf(top, bottom, sy) * 2.0 - 1.0


static func _hash_unit(x: int, y: int, seed: int) -> float:
	# 32-bit integer mixing; mirrored bit-for-bit in the spec generator.
	var value := (x * 374761393 + y * 668265263 + seed * 2147483647) & 0xFFFFFFFF
	value = (value ^ (value >> 13)) & 0xFFFFFFFF
	value = (value * 1274126177) & 0xFFFFFFFF
	value = (value ^ (value >> 16)) & 0xFFFFFFFF
	return float(value & 0xFFFF) / 65535.0


static func _smoothstep(edge_zero: float, edge_one: float, value: float) -> float:
	var span := maxf(edge_one - edge_zero, 0.000000001)
	var t := clampf((value - edge_zero) / span, 0.0, 1.0)
	return t * t * (3.0 - 2.0 * t)


static func _segment_ids(ring: int, segment: int) -> Array[int]:
	return [
		ring * RING_VERTEX_COUNT + segment,
		ring * RING_VERTEX_COUNT + segment + 1,
		(ring + 1) * RING_VERTEX_COUNT + segment + 1,
		(ring + 1) * RING_VERTEX_COUNT + segment,
	]


static func _section_v(ring: Dictionary, vertex: int, surface: String, wall_height_m: float, floor_cross_m: float) -> float:
	# u is the path arc length; v is the ring cross-section coordinate.  Walls
	# use height above the floor so the strata stay upright on both sides of the
	# ring (the raw section arc would run rim-to-floor on the left and
	# floor-to-rim on the right).  The floor uses its lateral coordinate.
	var point: Vector2 = (ring["local"] as Array)[vertex]
	if surface == "floor":
		return (point.x + floor_cross_m * 0.5) / floor_cross_m
	return point.y / wall_height_m


static func _build_unique_uv_tables(rings: Array, uv_spec: Dictionary) -> Dictionary:
	# Unique two-sided layout.  u follows each longitudinal column's own path arc
	# length so the U-turn inner edge cannot compress the texels; v follows the
	# accumulated ring section arc so the near-horizontal overhang slivers cannot
	# collapse.  The left wall owns u in [0.0, 0.5] and the right wall owns
	# [0.5, 1.0], so one fused texture holds two distinct surfaces.
	var ring_count := rings.size()
	var floor_cross_m := float(uv_spec["floor_cross_section_m"])
	var columns: Array = []
	columns.resize(RING_VERTEX_COUNT)
	for vertex in RING_VERTEX_COUNT:
		var accum: Array[float] = []
		accum.resize(ring_count)
		accum[0] = 0.0
		for index in range(1, ring_count):
			var previous: Vector3 = ((rings[index - 1] as Dictionary)["points"] as Array)[vertex]
			var current: Vector3 = ((rings[index] as Dictionary)["points"] as Array)[vertex]
			accum[index] = accum[index - 1] + previous.distance_to(current)
		columns[vertex] = accum
	var left_span_m := 0.0
	var right_span_m := 0.0
	var floor_span_m := 0.0
	for vertex in range(0, 11):
		left_span_m = maxf(left_span_m, ((columns[vertex] as Array)[ring_count - 1] as float))
	for vertex in range(14, 25):
		right_span_m = maxf(right_span_m, ((columns[vertex] as Array)[ring_count - 1] as float))
	for vertex in range(10, 15):
		floor_span_m = maxf(floor_span_m, ((columns[vertex] as Array)[ring_count - 1] as float))
	left_span_m = maxf(left_span_m, 0.000001)
	right_span_m = maxf(right_span_m, 0.000001)
	floor_span_m = maxf(floor_span_m, 0.000001)
	var left_section: Array = []
	var right_section: Array = []
	var left_section_span_m := 0.0
	var right_section_span_m := 0.0
	for index in ring_count:
		var local: Array = (rings[index] as Dictionary)["local"]
		var left_v: Array[float] = []
		left_v.resize(RING_VERTEX_COUNT)
		left_v[10] = 0.0
		var running := 0.0
		for vertex in range(9, -1, -1):
			running += (local[vertex] as Vector2).distance_to(local[vertex + 1])
			left_v[vertex] = running
		left_section.append(left_v)
		left_section_span_m = maxf(left_section_span_m, left_v[0])
		var right_v: Array[float] = []
		right_v.resize(RING_VERTEX_COUNT)
		right_v[14] = 0.0
		running = 0.0
		for vertex in range(15, RING_VERTEX_COUNT):
			running += (local[vertex - 1] as Vector2).distance_to(local[vertex])
			right_v[vertex] = running
		right_section.append(right_v)
		right_section_span_m = maxf(right_section_span_m, right_v[24])
	left_section_span_m = maxf(left_section_span_m, 0.000001)
	right_section_span_m = maxf(right_section_span_m, 0.000001)
	var left_uv := PackedVector2Array()
	var right_uv := PackedVector2Array()
	var floor_uv := PackedVector2Array()
	left_uv.resize(ring_count * RING_VERTEX_COUNT)
	right_uv.resize(ring_count * RING_VERTEX_COUNT)
	floor_uv.resize(ring_count * RING_VERTEX_COUNT)
	for index in ring_count:
		var local: Array = (rings[index] as Dictionary)["local"]
		var left_v: Array = left_section[index]
		var right_v: Array = right_section[index]
		for vertex in range(0, 11):
			var left_column: Array = columns[vertex]
			var left_offset := 0.5 * (left_span_m - float(left_column[ring_count - 1]))
			left_uv[index * RING_VERTEX_COUNT + vertex] = Vector2(
				0.5 * (float(left_column[index]) + left_offset) / left_span_m,
				float(left_v[vertex]) / left_section_span_m,
			)
		for vertex in range(14, 25):
			var right_column: Array = columns[vertex]
			var right_offset := 0.5 * (right_span_m - float(right_column[ring_count - 1]))
			right_uv[index * RING_VERTEX_COUNT + vertex] = Vector2(
				0.5 + 0.5 * (float(right_column[index]) + right_offset) / right_span_m,
				float(right_v[vertex]) / right_section_span_m,
			)
		for vertex in range(10, 15):
			var floor_column: Array = columns[vertex]
			var floor_offset := 0.5 * (floor_span_m - float(floor_column[ring_count - 1]))
			var point: Vector2 = local[vertex]
			floor_uv[index * RING_VERTEX_COUNT + vertex] = Vector2(
				(float(floor_column[index]) + floor_offset) / floor_span_m,
				(point.x + floor_cross_m * 0.5) / floor_cross_m,
			)
	return {
		"left": left_uv,
		"right": right_uv,
		"floor": floor_uv,
		"left_span_m": left_span_m,
		"right_span_m": right_span_m,
		"floor_span_m": floor_span_m,
		"left_section_span_m": left_section_span_m,
		"right_section_span_m": right_section_span_m,
	}


static func _unique_quad_uvs(tables: Dictionary, interval: int, segment: int, surface: String) -> Array[Vector2]:
	var table: PackedVector2Array
	if surface == "floor":
		table = tables["floor"] as PackedVector2Array
	elif segment <= 9:
		table = tables["left"] as PackedVector2Array
	else:
		table = tables["right"] as PackedVector2Array
	return [
		table[interval * RING_VERTEX_COUNT + segment],
		table[interval * RING_VERTEX_COUNT + segment + 1],
		table[(interval + 1) * RING_VERTEX_COUNT + segment + 1],
		table[(interval + 1) * RING_VERTEX_COUNT + segment],
	]


static func _inward_hint(first: Dictionary, segment: int) -> Vector3:
	# The ring runs left rim -> left wall -> floor -> right wall -> right rim,
	# so the closed cross-section is counter-clockwise in the (lateral, height)
	# plane and rotating every directed segment by +90 degrees points at the
	# corridor interior: +u on the left wall, +y on the floor, -u on the right.
	var local: Array = first["local"]
	var start: Vector2 = local[segment]
	var finish: Vector2 = local[segment + 1]
	var direction := finish - start
	var normal := Vector2(-direction.y, direction.x).normalized()
	var heading := float(first["heading"])
	var right := Vector3(cos(heading), 0.0, -sin(heading))
	return right * normal.x + Vector3(0.0, normal.y, 0.0)


static func _add_quad(
	tool: SurfaceTool,
	a0: Vector3,
	a1: Vector3,
	b1: Vector3,
	b0: Vector3,
	uvs: Array[Vector2],
	ids: Array[int],
	hint: Vector3,
	surface: String,
	faces: PackedVector3Array,
	triangles: Array[Dictionary],
	colours: PackedColorArray,
) -> void:
	var hint_normal := hint.normalized()
	# A ring quad can be slightly non-planar or concave where the measured path
	# bends.  Score both diagonals by the signed area of their two triangles
	# against the inward hint; a concave quad has exactly one diagonal that
	# keeps both triangles on the same side.  Per-triangle orientation is then
	# taken from the signed area, so a bow-tie fallback cannot emit a triangle
	# whose winding is opposite to its neighbours (the #395 builder used one
	# flip for the whole quad, which left 16 inverted floor triangles on the
	# unsmoothed Cathedral path).
	var first_a := (a1 - a0).cross(b1 - a0)
	var first_b := (b1 - a0).cross(b0 - a0)
	var second_a := (b1 - a1).cross(b0 - a1)
	var second_b := (b0 - a1).cross(a0 - a1)
	var first_valid := (
		first_a.dot(hint_normal) > 0.000000001
		and first_b.dot(hint_normal) > 0.000000001
	)
	var second_valid := (
		second_a.dot(hint_normal) > 0.000000001
		and second_b.dot(hint_normal) > 0.000000001
	)
	var first_diagonal := minf(_triangle_area(a0, a1, b1), _triangle_area(a0, b1, b0))
	var second_diagonal := minf(_triangle_area(a1, b1, b0), _triangle_area(a1, b0, a0))
	var use_first := first_valid and not second_valid
	if first_valid and second_valid:
		use_first = first_diagonal >= second_diagonal
		if first_diagonal >= second_diagonal * 0.5 and second_diagonal >= first_diagonal * 0.5:
			use_first = _crease_degrees(a0, a1, b1, a0, b1, b0) <= _crease_degrees(a1, b1, b0, a1, b0, a0)
	elif not first_valid and not second_valid:
		use_first = first_diagonal >= second_diagonal
	if use_first:
		_add_oriented(tool, a0, a1, b1, uvs[0], uvs[1], uvs[2], [ids[0], ids[1], ids[2]], first_a.dot(hint_normal) < 0.0, surface, faces, triangles, colours)
		_add_oriented(tool, a0, b1, b0, uvs[0], uvs[2], uvs[3], [ids[0], ids[2], ids[3]], first_b.dot(hint_normal) < 0.0, surface, faces, triangles, colours)
	else:
		_add_oriented(tool, a1, b1, b0, uvs[1], uvs[2], uvs[3], [ids[1], ids[2], ids[3]], second_a.dot(hint_normal) < 0.0, surface, faces, triangles, colours)
		_add_oriented(tool, a1, b0, a0, uvs[1], uvs[3], uvs[0], [ids[1], ids[3], ids[0]], second_b.dot(hint_normal) < 0.0, surface, faces, triangles, colours)


static func _crease_degrees(first_a: Vector3, first_b: Vector3, first_c: Vector3, second_a: Vector3, second_b: Vector3, second_c: Vector3) -> float:
	var first := (first_b - first_a).cross(first_c - first_a)
	var second := (second_b - second_a).cross(second_c - second_a)
	if first.length() < 0.0000000001 or second.length() < 0.0000000001:
		return 180.0
	return rad_to_deg(acos(clampf(first.normalized().dot(second.normalized()), -1.0, 1.0)))


static func _add_oriented(
	tool: SurfaceTool,
	first: Vector3,
	second: Vector3,
	third: Vector3,
	uv_first: Vector2,
	uv_second: Vector2,
	uv_third: Vector2,
	ids: Array,
	flip: bool,
	surface: String,
	faces: PackedVector3Array,
	triangles: Array[Dictionary],
	colours: PackedColorArray,
) -> void:
	if flip:
		_add_flat_triangle(tool, first, third, second, uv_first, uv_third, uv_second, [ids[0], ids[2], ids[1]], surface, faces, triangles, colours)
	else:
		_add_flat_triangle(tool, first, second, third, uv_first, uv_second, uv_third, ids, surface, faces, triangles, colours)


static func _triangle_area(first: Vector3, second: Vector3, third: Vector3) -> float:
	return (second - first).cross(third - first).length() * 0.5


static func _add_flat_triangle(
	tool: SurfaceTool,
	first: Vector3,
	second: Vector3,
	third: Vector3,
	uv_first: Vector2,
	uv_second: Vector2,
	uv_third: Vector2,
	ids: Array,
	surface: String,
	faces: PackedVector3Array,
	triangles: Array[Dictionary],
	colours: PackedColorArray,
) -> void:
	var normal := (second - first).cross(third - first)
	if normal.length() < 0.0000000001:
		return
	normal = normal.normalized()
	tool.set_normal(normal)
	tool.set_uv(uv_first)
	tool.set_color(_vertex_colour(colours, int(ids[0])))
	tool.add_vertex(first)
	tool.set_normal(normal)
	tool.set_uv(uv_second)
	tool.set_color(_vertex_colour(colours, int(ids[1])))
	tool.add_vertex(second)
	tool.set_normal(normal)
	tool.set_uv(uv_third)
	tool.set_color(_vertex_colour(colours, int(ids[2])))
	tool.add_vertex(third)
	faces.append(first)
	faces.append(second)
	faces.append(third)
	triangles.append({"ids": ids, "normal": normal, "surface": surface})


static func _add_cap(ring: Dictionary, neighbour: Dictionary, tool: SurfaceTool, wall_height_m: float, floor_cross_m: float, uv_layout: String, faces: PackedVector3Array, colours: PackedColorArray, ring_index: int, centre_id: int, cap_triangles: Array[Dictionary]) -> int:
	var points: Array = ring["points"]
	var local: Array = ring["local"]
	var position: Vector3 = ring["position"]
	var outward: Vector3 = (position - (neighbour["position"] as Vector3)).normalized()
	var centre := position + Vector3(0.0, float(ring["height"]) / 2.0, 0.0)
	var centre_u := 0.5
	var lateral_scale := 1.0
	if uv_layout == "unique_two_sided":
		# Keep the cap inside the left half of the side-split atlas and match the
		# wall texel scale: a half-width of 0.05 UV over floor_cross_m metres.
		centre_u = 0.25
		lateral_scale = 0.1
	var centre_uv := Vector2(centre_u, float(ring["height"]) / (2.0 * wall_height_m))
	var added := 0
	for index in points.size():
		var first: Vector3 = points[index]
		var second: Vector3 = points[(index + 1) % points.size()]
		var first_local: Vector2 = local[index]
		var second_local: Vector2 = local[(index + 1) % local.size()]
		var uv_first := Vector2(centre_u + lateral_scale * first_local.x / floor_cross_m, first_local.y / wall_height_m)
		var uv_second := Vector2(centre_u + lateral_scale * second_local.x / floor_cross_m, second_local.y / wall_height_m)
		var normal := (first - centre).cross(second - centre)
		if normal.dot(outward) < 0.0:
			var swap := first
			first = second
			second = swap
			var swap_uv := uv_first
			uv_first = uv_second
			uv_second = swap_uv
		normal = (first - centre).cross(second - centre)
		if normal.length() < 0.0000000001:
			continue
		normal = normal.normalized()
		var first_id := ring_index * RING_VERTEX_COUNT + index
		var second_id := ring_index * RING_VERTEX_COUNT + (index + 1) % points.size()
		tool.set_normal(normal)
		tool.set_uv(centre_uv)
		tool.set_color(_vertex_colour(colours, centre_id))
		tool.add_vertex(centre)
		tool.set_normal(normal)
		tool.set_uv(uv_first)
		tool.set_color(_vertex_colour(colours, first_id))
		tool.add_vertex(first)
		tool.set_normal(normal)
		tool.set_uv(uv_second)
		tool.set_color(_vertex_colour(colours, second_id))
		tool.add_vertex(second)
		faces.append(centre)
		faces.append(first)
		faces.append(second)
		cap_triangles.append({"ids": [centre_id, first_id, second_id], "normal": normal, "centre_id": centre_id, "centre": centre, "surface": "cap"})
		added += 1
	return added


static func _measure(triangles: Array[Dictionary], rings: Array, cap_triangles: int) -> Dictionary:
	var edges: Dictionary = {}
	for triangle in triangles:
		var ids: Array = triangle["ids"]
		var normal: Vector3 = triangle["normal"]
		var surface: String = triangle["surface"]
		for corner in 3:
			var first := mini(int(ids[corner]), int(ids[(corner + 1) % 3]))
			var second := maxi(int(ids[corner]), int(ids[(corner + 1) % 3]))
			var key := "%d:%d" % [first, second]
			if not edges.has(key):
				edges[key] = {"normals": [], "rings": [], "points": [], "surfaces": []}
			var record: Dictionary = edges[key]
			(record["normals"] as Array).append(normal)
			(record["rings"] as Array).append(first / RING_VERTEX_COUNT)
			(record["rings"] as Array).append(second / RING_VERTEX_COUNT)
			(record["points"] as Array).append(first % RING_VERTEX_COUNT)
			(record["points"] as Array).append(second % RING_VERTEX_COUNT)
			(record["surfaces"] as Array).append(surface)
	var maximum := 0.0
	var wall_maximum := 0.0
	var longitudinal := 0.0
	var cross_section := 0.0
	var floor_wall := 0.0
	var bounds := AABB()
	var first_point := true
	for edge: Dictionary in edges.values():
		var normals: Array = edge["normals"]
		if normals.size() != 2:
			continue
		var angle := rad_to_deg(acos(clampf((normals[0] as Vector3).dot(normals[1] as Vector3), -1.0, 1.0)))
		maximum = maxf(maximum, angle)
		var surfaces: Array = edge["surfaces"]
		if surfaces.has("floor") and surfaces.has("lower") or surfaces.has("floor") and surfaces.has("upper"):
			floor_wall = maxf(floor_wall, angle)
			continue
		if surfaces.size() != 2 or surfaces[0] != surfaces[1]:
			continue
		if surfaces[0] == "floor":
			continue
		wall_maximum = maxf(wall_maximum, angle)
		var ring_values: Array = edge["rings"]
		var point_values: Array = edge["points"]
		if int(point_values[0]) == int(point_values[1]):
			# Same ring vertex in two consecutive rings: the shared edge runs
			# along the path and exposes the crease between two cross-section
			# segments.
			cross_section = maxf(cross_section, angle)
		elif int(ring_values[0]) == int(ring_values[1]):
			# Same ring, two section vertices: the shared edge runs across the
			# section and exposes the change between consecutive path samples.
			longitudinal = maxf(longitudinal, angle)
	for ring: Dictionary in rings:
		for point: Vector3 in ring["points"]:
			if first_point:
				bounds = AABB(point, Vector3.ZERO)
				first_point = false
			else:
				bounds = bounds.expand(point)
	var height_max := 0.0
	for ring: Dictionary in rings:
		height_max = maxf(height_max, float(ring["height"]))
	var strata_stats := _strata_stats(rings)
	var ring_origins: Array[Vector3] = []
	for ring: Dictionary in rings:
		if int(ring["index"]) >= 0:
			ring_origins.append(ring["position"])
	return {
		"ring_count": rings.size(),
		"grid_vertex_count": rings.size() * RING_VERTEX_COUNT,
		"triangle_count": triangles.size() + cap_triangles,
		"corridor_triangle_count": triangles.size(),
		"cap_triangle_count": cap_triangles,
		"max_dihedral_degrees": maximum,
		"max_dihedral_wall_degrees": wall_maximum,
		"max_dihedral_longitudinal_degrees": longitudinal,
		"max_dihedral_cross_section_degrees": cross_section,
		"max_dihedral_floor_wall_degrees": floor_wall,
		"max_ring_height_m": height_max,
		"bounds": {
			"position": [bounds.position.x, bounds.position.y, bounds.position.z],
			"size": [bounds.size.x, bounds.size.y, bounds.size.z],
		},
		"strata": strata_stats,
		"ring_origins": ring_origins,
	}


static func _strata_stats(rings: Array) -> Dictionary:
	var outward_max := 0.0
	var inward_max := 0.0
	var offset_squares := 0.0
	var offset_count := 0
	var displaced_points := 0
	var min_displaced_y := INF
	var max_displaced_y := -INF
	for ring: Dictionary in rings:
		var local: Array = ring["local"]
		var base: Array = ring["base_local"]
		for vertex in local.size():
			var point: Vector2 = local[vertex]
			var original: Vector2 = base[vertex]
			var delta := point.x - original.x
			if absf(delta) > 0.000000001:
				displaced_points += 1
				offset_squares += delta * delta
				offset_count += 1
				min_displaced_y = minf(min_displaced_y, point.y)
				max_displaced_y = maxf(max_displaced_y, point.y)
			outward_max = maxf(outward_max, delta)
			inward_max = maxf(inward_max, -delta)
	return {
		"displaced_point_count": displaced_points,
		"max_outward_m": outward_max,
		"max_inward_m": inward_max,
		"rms_offset_m": sqrt(offset_squares / float(offset_count)) if offset_count > 0 else 0.0,
		"min_displaced_height_m": min_displaced_y if displaced_points > 0 else 0.0,
		"max_displaced_height_m": max_displaced_y if displaced_points > 0 else 0.0,
	}


static func _colour_hash(mesh: ArrayMesh) -> String:
	var context := HashingContext.new()
	context.start(HashingContext.HASH_SHA256)
	for surface in mesh.get_surface_count():
		var arrays := mesh.surface_get_arrays(surface)
		var colours: PackedColorArray = arrays[Mesh.ARRAY_COLOR]
		for colour: Color in colours:
			context.update(var_to_bytes(colour))
	var digest := context.finish()
	return digest.hex_encode()


static func _vertex_hash(mesh: ArrayMesh) -> String:
	var context := HashingContext.new()
	context.start(HashingContext.HASH_SHA256)
	for surface in mesh.get_surface_count():
		var arrays := mesh.surface_get_arrays(surface)
		var vertices: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		for point: Vector3 in vertices:
			context.update(var_to_bytes(point))
	var digest := context.finish()
	return digest.hex_encode()


static func _station_position(stations: Array, index: int) -> Vector3:
	var position: Array = (stations[index] as Dictionary)["position"]
	return Vector3(float(position[0]), 0.0, float(position[1]))


static func _catmull_rom_weights(t: float) -> Array[float]:
	var squared := t * t
	var cubed := squared * t
	return [
		-0.5 * t + squared - 0.5 * cubed,
		1.0 - 2.5 * squared + 1.5 * cubed,
		0.5 * t + 2.0 * squared - 1.5 * cubed,
		-0.5 * squared + 0.5 * cubed,
	]


static func _blend_vector(before: Vector3, first: Vector3, second: Vector3, after: Vector3, weights: Array[float]) -> Vector3:
	return before * weights[0] + first * weights[1] + second * weights[2] + after * weights[3]


static func _blend_scalar(stations: Array, index: int, key: String, weights: Array[float], minimum: float) -> float:
	var count := stations.size()
	var first := float((stations[index] as Dictionary)[key])
	var second := float((stations[index + 1] as Dictionary)[key])
	var before := first * 2.0 - second if index == 0 else float((stations[index - 1] as Dictionary)[key])
	var after := second * 2.0 - first if index + 2 >= count else float((stations[index + 2] as Dictionary)[key])
	return maxf(before * weights[0] + first * weights[1] + second * weights[2] + after * weights[3], minimum)
