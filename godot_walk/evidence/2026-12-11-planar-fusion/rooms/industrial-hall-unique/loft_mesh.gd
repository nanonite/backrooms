extends RefCounted

# Generic measured-loft surface builder (issue 383) with the #395 unique
# two-sided UV layout ported to the closed-hall profile (issue 402).
#
# This is the second-source test of the #378-#381 method.  It is driven only by
# the candidate spec: the profile template (a closed hall: vertical walls, a
# flat ceiling, floor and ceiling interior points), the per-station half width
# and height, the path samples, the UV tile sizes and the bounded strata field.
# Nothing in here is specific to a slot canyon: an open-top profile would simply
# omit the ceiling points and use an open ring.
#
# The #395 layer adds a spec-driven ``uv_layout`` option:
#
#   * ``swatch`` (the default) is the #383 behaviour: both walls share the same
#     u = path arc / arc span on one repeatable sheet.
#   * ``unique_two_sided`` maps the left wall into u in [0.0, 0.5] and the right
#     wall into [0.5, 1.0] of one atlas, so a fused sheet can hold two distinct
#     walls.  v follows the accumulated wall section arc from the floor edge,
#     normalised by that side's own section span, so vertical texel density is
#     uniform even after the strata displacement.  Floor and ceiling keep their
#     own full-width sheets and their own cross-section v.
#
# The unique option changes UVs only; geometry, normals, indices, strata and the
# same-mesh collider are byte-identical to the library hall for either layout.
#
# The mesh is one triangle mesh with a surface per material (floor, lower,
# upper, ceiling) and the same faces are the collider.  No VGGT point, mesh or
# depth map is read.  The displacement field is mirrored bit-for-bit in
# evidence/2026-12-09-measured-loft-generalize/scripts/generate_general_loft_spec.py
# so the headless test can pin probe values.

const SURFACES := ["floor", "lower", "upper", "ceiling", "cap"]


static func build(stations: Array, loft: Dictionary, materials: Dictionary) -> Dictionary:
	var rings := _extend_ends(_sample_rings(stations, loft), loft)
	var tools := {}
	for surface in SURFACES:
		var tool := SurfaceTool.new()
		tool.begin(Mesh.PRIMITIVE_TRIANGLES)
		tools[surface] = tool
	var faces := PackedVector3Array()
	var triangles: Array[Dictionary] = []
	var arc_start := float((rings[0] as Dictionary)["arc"])
	var arc_span := float((rings[rings.size() - 1] as Dictionary)["arc"]) - arc_start
	if arc_span <= 0.0:
		arc_span = 1.0
	var ring_count := int(loft["ring_vertex_count"])
	var uv: Dictionary = loft["uv"]
	var wall_height := float(uv["wall_section_height_m"])
	var floor_cross := float(uv["floor_cross_section_m"])
	var ceiling_cross := float(uv["ceiling_cross_section_m"])
	var uv_layout := String(uv.get("uv_layout", "swatch"))
	var unique: Dictionary = {}
	if uv_layout == "unique_two_sided":
		unique = _build_unique_uv_tables(rings, loft, arc_start, arc_span)
	var surfaces: Array = (rings[0] as Dictionary)["surfaces"]
	for interval in rings.size() - 1:
		var first: Dictionary = rings[interval]
		var second: Dictionary = rings[interval + 1]
		var first_u := (float(first["arc"]) - arc_start) / arc_span
		var second_u := (float(second["arc"]) - arc_start) / arc_span
		for segment in ring_count:
			var surface: String = surfaces[segment]
			var next := (segment + 1) % ring_count
			var uvs: Array[Vector2] = []
			if uv_layout == "unique_two_sided":
				uvs = _unique_quad_uvs(unique, interval, segment, surface, floor_cross, ceiling_cross)
			else:
				uvs = [
					Vector2(first_u, _section_v(first, segment, surface, wall_height, floor_cross, ceiling_cross)),
					Vector2(first_u, _section_v(first, next, surface, wall_height, floor_cross, ceiling_cross)),
					Vector2(second_u, _section_v(second, next, surface, wall_height, floor_cross, ceiling_cross)),
					Vector2(second_u, _section_v(second, segment, surface, wall_height, floor_cross, ceiling_cross)),
				]
			_add_quad(
				tools[surface] as SurfaceTool,
				(first["points"] as Array)[segment],
				(first["points"] as Array)[next],
				(second["points"] as Array)[next],
				(second["points"] as Array)[segment],
				uvs,
				_inward_hint(first, segment),
				faces,
				triangles,
			)
	var cap_triangles := 0
	if bool(loft["cap_start"]):
		cap_triangles += _add_cap(rings[0], rings[1], tools, wall_height, floor_cross, uv_layout, faces)
	if bool(loft["cap_end"]):
		cap_triangles += _add_cap(rings[rings.size() - 1], rings[rings.size() - 2], tools, wall_height, floor_cross, uv_layout, faces)
	var mesh := ArrayMesh.new()
	for surface in SURFACES:
		var tool: SurfaceTool = tools[surface]
		tool.generate_normals()
		tool.commit(mesh)
		mesh.surface_set_material(mesh.get_surface_count() - 1, materials[surface])
	var metrics := _measure(triangles, rings, cap_triangles, loft)
	metrics["uv_layout"] = uv_layout
	if uv_layout == "unique_two_sided":
		metrics["uv_left_span_m"] = float(unique["left_span_m"])
		metrics["uv_right_span_m"] = float(unique["right_span_m"])
		metrics["uv_left_section_span_m"] = float(unique["left_section_span_m"])
		metrics["uv_right_section_span_m"] = float(unique["right_section_span_m"])
	metrics["vertex_hash_sha256"] = _vertex_hash(mesh)
	return {"mesh": mesh, "faces": faces, "metrics": metrics}


static func _build_unique_uv_tables(rings: Array, loft: Dictionary, arc_start: float, arc_span: float) -> Dictionary:
	# Per-ring, per-vertex v for each wall side.  The wall vertices run from the
	# floor edge (v = 0) to the top edge (v = 1); accumulating the true section
	# arc keeps the vertical texel density uniform after the strata displacement.
	var layout: Dictionary = (loft["profile"] as Dictionary)["ring_layout"]
	var left_floor := int(layout["left_floor_edge"])
	var right_floor := int(layout["right_floor_edge"])
	var wall_vertices := int(layout["wall_vertices_per_side"])
	var left_v: Array = []
	var right_v: Array = []
	var left_span := 0.0
	var right_span := 0.0
	for ring: Dictionary in rings:
		var local: Array = ring["local"]
		var left_arcs: Array[float] = [0.0]
		for step in range(1, wall_vertices):
			var from: Vector2 = local[(left_floor - (step - 1) + local.size()) % local.size()]
			var to: Vector2 = local[(left_floor - step + local.size()) % local.size()]
			left_arcs.append(left_arcs[step - 1] + from.distance_to(to))
		var right_arcs: Array[float] = [0.0]
		for step in range(1, wall_vertices):
			var from: Vector2 = local[(right_floor + step - 1) % local.size()]
			var to: Vector2 = local[(right_floor + step) % local.size()]
			right_arcs.append(right_arcs[step - 1] + from.distance_to(to))
		left_span = maxf(left_span, left_arcs[wall_vertices - 1])
		right_span = maxf(right_span, right_arcs[wall_vertices - 1])
		var left_values: Array[float] = []
		left_values.resize(local.size())
		left_values.fill(0.0)
		for step in wall_vertices:
			left_values[(left_floor - step + local.size()) % local.size()] = left_arcs[step]
		var right_values: Array[float] = []
		right_values.resize(local.size())
		right_values.fill(0.0)
		for step in wall_vertices:
			right_values[(right_floor + step) % local.size()] = right_arcs[step]
		left_v.append(left_values)
		right_v.append(right_values)
	if left_span <= 0.0:
		left_span = 1.0
	if right_span <= 0.0:
		right_span = 1.0
	var table: Array = []
	var ring_arcs: Array[float] = []
	var ring_locals: Array = []
	for ring_index in rings.size():
		var values: Array[float] = []
		values.resize(int((rings[0] as Dictionary)["points"].size()))
		values.fill(0.0)
		var left_values: Array = left_v[ring_index]
		var right_values: Array = right_v[ring_index]
		for step in wall_vertices:
			values[(left_floor - step + values.size()) % values.size()] = float(left_values[(left_floor - step + values.size()) % values.size()]) / left_span
			values[(right_floor + step) % values.size()] = float(right_values[(right_floor + step) % values.size()]) / right_span
		table.append(values)
		ring_arcs.append(float((rings[ring_index] as Dictionary)["arc"]))
		ring_locals.append((rings[ring_index] as Dictionary)["local"])
	return {
		"v_by_ring_vertex": table,
		"ring_arcs": ring_arcs,
		"ring_locals": ring_locals,
		"left_floor_edge": left_floor,
		"right_floor_edge": right_floor,
		"wall_vertices": wall_vertices,
		"arc_start": arc_start,
		"arc_span": arc_span,
		"left_span_m": left_span,
		"right_span_m": right_span,
		"left_section_span_m": left_span,
		"right_section_span_m": right_span,
	}


static func _unique_quad_uvs(unique: Dictionary, interval: int, segment: int, surface: String, floor_cross: float, ceiling_cross: float) -> Array[Vector2]:
	var ring_count := int((unique["v_by_ring_vertex"] as Array)[interval].size())
	var next := (segment + 1) % ring_count
	var first_arc: float = _ring_arc(interval, unique)
	var second_arc: float = _ring_arc(interval + 1, unique)
	var first_u := (first_arc - float(unique["arc_start"])) / float(unique["arc_span"])
	var second_u := (second_arc - float(unique["arc_start"])) / float(unique["arc_span"])
	if surface == "lower" or surface == "upper":
		var right_side := _segment_is_right(unique, segment)
		var base := 0.5 if right_side else 0.0
		var first_v: Array = (unique["v_by_ring_vertex"] as Array)[interval]
		var second_v: Array = (unique["v_by_ring_vertex"] as Array)[interval + 1]
		return [
			Vector2(base + 0.5 * first_u, float(first_v[segment])),
			Vector2(base + 0.5 * first_u, float(first_v[next])),
			Vector2(base + 0.5 * second_u, float(second_v[next])),
			Vector2(base + 0.5 * second_u, float(second_v[segment])),
		]
	if surface == "floor":
		var first_local: Array = _ring_local(interval, unique)
		var second_local: Array = _ring_local(interval + 1, unique)
		return [
			Vector2(first_u, _cross_v(first_local[segment], floor_cross)),
			Vector2(first_u, _cross_v(first_local[next], floor_cross)),
			Vector2(second_u, _cross_v(second_local[next], floor_cross)),
			Vector2(second_u, _cross_v(second_local[segment], floor_cross)),
		]
	var first_ceiling: Array = _ring_local(interval, unique)
	var second_ceiling: Array = _ring_local(interval + 1, unique)
	return [
		Vector2(first_u, _cross_v(first_ceiling[segment], ceiling_cross)),
		Vector2(first_u, _cross_v(first_ceiling[next], ceiling_cross)),
		Vector2(second_u, _cross_v(second_ceiling[next], ceiling_cross)),
		Vector2(second_u, _cross_v(second_ceiling[segment], ceiling_cross)),
	]


static func _segment_is_right(unique: Dictionary, segment: int) -> bool:
	# Wall segments on the right half of the closed ring start at the right floor
	# edge and climb to the right top edge.
	var right_floor := int(unique["right_floor_edge"])
	return segment >= right_floor and segment < right_floor + int(unique["wall_vertices"]) - 1


static func _cross_v(point: Vector2, cross: float) -> float:
	return (point.x + cross * 0.5) / cross


static func _ring_arc(ring_index: int, unique: Dictionary) -> float:
	return float((unique["ring_arcs"] as Array)[ring_index])


static func _ring_local(ring_index: int, unique: Dictionary) -> Array:
	return (unique["ring_locals"] as Array)[ring_index]



static func _extend_ends(rings: Array, loft: Dictionary) -> Array:
	var overlap := float(loft["end_overlap_m"])
	var first: Dictionary = rings[0]
	var second: Dictionary = rings[1]
	var start_ring := _offset_ring(
		first,
		(first["position"] as Vector3) + ((first["position"] as Vector3) - (second["position"] as Vector3)).normalized() * overlap,
		float(first["arc"]) - overlap,
	)
	var last: Dictionary = rings[rings.size() - 1]
	var before: Dictionary = rings[rings.size() - 2]
	var end_ring := _offset_ring(
		last,
		(last["position"] as Vector3) + ((last["position"] as Vector3) - (before["position"] as Vector3)).normalized() * overlap,
		float(last["arc"]) + overlap,
	)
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
		"position": position,
		"heading": heading,
		"local": local,
		"base_local": source.get("base_local", local),
		"points": points,
		"surfaces": source["surfaces"],
		"arc": arc,
	}


static func _sample_rings(stations: Array, loft: Dictionary) -> Array:
	var positions: Array[Vector3] = []
	var half_widths: Array[float] = []
	var ceilings: Array[float] = []
	var subdivisions := maxi(int(loft["samples_per_station_interval"]), 1)
	var count := stations.size()
	for index in count - 1:
		var first := _station_position(stations, index)
		var second := _station_position(stations, index + 1)
		var before := first * 2.0 - second if index == 0 else _station_position(stations, index - 1)
		var after := second * 2.0 - first if index + 2 >= count else _station_position(stations, index + 2)
		for step in subdivisions:
			var ratio := float(step) / float(subdivisions)
			var weights := _catmull_rom_weights(ratio)
			positions.append(_blend_vector(before, first, second, after, weights))
			half_widths.append(lerpf(float((stations[index] as Dictionary)["waist_half_width_m"]), float((stations[index + 1] as Dictionary)["waist_half_width_m"]), ratio))
			ceilings.append(lerpf(float((stations[index] as Dictionary)["ceiling_height_m"]), float((stations[index + 1] as Dictionary)["ceiling_height_m"]), ratio))
	positions.append(_station_position(stations, count - 1))
	half_widths.append(float((stations[count - 1] as Dictionary)["waist_half_width_m"]))
	ceilings.append(float((stations[count - 1] as Dictionary)["ceiling_height_m"]))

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
		var profile := _ring_profile(half_widths[index], ceilings[index], loft)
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
				"position": positions[index],
				"heading": heading,
				"local": local,
				"base_local": base_local,
				"points": points,
				"surfaces": profile["surfaces"],
				"arc": arc,
				"u": u,
			}
		)
	return rings


static func _ring_profile(half_width: float, ceiling: float, loft: Dictionary) -> Dictionary:
	var profile: Dictionary = loft["profile"]
	var ratios: Array = profile["wall_height_ratios"]
	var floor_fractions: Array = profile["floor_interior_width_fractions"]
	var ceiling_fraction := float(profile["ceiling_interior_width_fraction"])
	var width := maxf(half_width, 0.35)
	var height := maxf(ceiling, 0.5)
	var points: Array[Vector2] = []
	# Left wall, rim/top first (closed ring, counter-clockwise in x/y).
	for step in range(ratios.size() - 1, -1, -1):
		points.append(Vector2(-width, float(ratios[step]) * height))
	for fraction: float in floor_fractions:
		points.append(Vector2(float(fraction) * width, 0.0))
	# Right wall, floor first.
	for step in ratios.size():
		points.append(Vector2(width, float(ratios[step]) * height))
	points.append(Vector2(ceiling_fraction * width, height))
	var surfaces: Array[String] = []
	var lower_top := float(profile["lower_surface_top_m"])
	for segment in points.size():
		var next := (segment + 1) % points.size()
		var first: Vector2 = points[segment]
		var second: Vector2 = points[next]
		if first.y <= 0.0 and second.y <= 0.0:
			surfaces.append("floor")
		elif first.y >= height - 0.000001 and second.y >= height - 0.000001:
			surfaces.append("ceiling")
		else:
			surfaces.append("lower" if (first.y + second.y) / 2.0 <= lower_top else "upper")
	if points.size() != int(loft["ring_vertex_count"]):
		push_error("generic profile produced %d vertices, expected %d" % [points.size(), int(loft["ring_vertex_count"])])
	return {"points": points, "surfaces": surfaces}


static func _displace_point(point: Vector2, u: float, strata: Dictionary) -> Vector2:
	# Floor, floor-edge and ceiling points never move; only the wall points
	# strictly between them are displaced laterally.  The vertical fade keeps
	# the floor-wall and wall-ceiling junctions exact.
	var ceiling := float(strata["ceiling_height_m"])
	if point.y <= 0.0 or point.y >= ceiling - 0.000001:
		return point
	var fade := _smoothstep(0.0, float(strata["floor_blend_m"]), point.y)
	fade *= _smoothstep(0.0, float(strata["ceiling_blend_m"]), ceiling - point.y)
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
	var seed := int(strata["seed"])
	var spacing := maxf(float(strata["layer_spacing_m"]), 0.000001)
	var phase := _value_noise(u * float(strata["phase_frequency_u"]), 0.0, seed + 17) * float(strata["phase_amplitude_m"])
	var layer_t := (y + phase) / spacing
	var layer := ledge_profile(layer_t - floor(layer_t))
	var grain := _value_noise(u * float(strata["grain_frequency_u"]), y * float(strata["grain_frequency_v"]), seed + 31)
	var fine := _value_noise(u * float(strata["fine_frequency_u"]), y * float(strata["fine_frequency_v"]), seed + 43)
	return layer * float(strata["layer_amplitude_m"]) + grain * float(strata["grain_amplitude_m"]) + fine * float(strata["fine_amplitude_m"])


static func ledge_profile(base: float) -> float:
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
	var value := (x * 374761393 + y * 668265263 + seed * 2147483647) & 0xFFFFFFFF
	value = (value ^ (value >> 13)) & 0xFFFFFFFF
	value = (value * 1274126177) & 0xFFFFFFFF
	value = (value ^ (value >> 16)) & 0xFFFFFFFF
	return float(value & 0xFFFF) / 65535.0


static func _smoothstep(edge_zero: float, edge_one: float, value: float) -> float:
	var span := maxf(edge_one - edge_zero, 0.000000001)
	var t := clampf((value - edge_zero) / span, 0.0, 1.0)
	return t * t * (3.0 - 2.0 * t)


static func _section_v(ring: Dictionary, vertex: int, surface: String, wall_height: float, floor_cross: float, ceiling_cross: float) -> float:
	var point: Vector2 = (ring["local"] as Array)[vertex]
	if surface == "floor":
		return (point.x + floor_cross * 0.5) / floor_cross
	if surface == "ceiling":
		return (point.x + ceiling_cross * 0.5) / ceiling_cross
	return point.y / wall_height


static func _inward_hint(first: Dictionary, segment: int) -> Vector3:
	# The ring is a closed counter-clockwise loop in the (lateral, height)
	# plane, so rotating a directed segment by +90 degrees points into the hall.
	var local: Array = first["local"]
	var start: Vector2 = local[segment]
	var finish: Vector2 = local[(segment + 1) % local.size()]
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
	hint: Vector3,
	faces: PackedVector3Array,
	triangles: Array[Dictionary],
) -> void:
	var normal := (a1 - a0).cross(b0 - a0)
	var flip := normal.dot(hint) < 0.0
	var first_diagonal := minf(_triangle_area(a0, a1, b1), _triangle_area(a0, b1, b0))
	var second_diagonal := minf(_triangle_area(a1, b1, b0), _triangle_area(a1, b0, a0))
	var use_first := first_diagonal >= second_diagonal
	if first_diagonal >= second_diagonal * 0.5 and second_diagonal >= first_diagonal * 0.5:
		use_first = _crease_degrees(a0, a1, b1, a0, b1, b0) <= _crease_degrees(a1, b1, b0, a1, b0, a0)
	if use_first:
		_add_oriented(tool, a0, a1, b1, uvs[0], uvs[1], uvs[2], flip, faces, triangles)
		_add_oriented(tool, a0, b1, b0, uvs[0], uvs[2], uvs[3], flip, faces, triangles)
	else:
		_add_oriented(tool, a1, b1, b0, uvs[1], uvs[2], uvs[3], flip, faces, triangles)
		_add_oriented(tool, a1, b0, a0, uvs[1], uvs[3], uvs[0], flip, faces, triangles)


static func _add_cap(ring: Dictionary, neighbour: Dictionary, tools: Dictionary, wall_height: float, floor_cross: float, uv_layout: String, faces: PackedVector3Array) -> int:
	var points: Array = ring["points"]
	var count := points.size()
	var centroid := Vector3.ZERO
	for point: Vector3 in points:
		centroid += point
	centroid /= float(count)
	var outward := ((ring["position"] as Vector3) - (neighbour["position"] as Vector3)).normalized()
	var tool: SurfaceTool = tools["cap"]
	var reference: Vector3 = (points[0] as Vector3) - centroid
	var next: Vector3 = (points[1] as Vector3) - centroid
	var winding_positive := reference.cross(next).dot(outward) > 0.0
	var local: Array = ring["local"]
	var centre_uv := Vector2.ZERO
	if uv_layout == "unique_two_sided":
		# Keep both caps inside the left half of the side-split wall atlas at the
		# wall texel scale, matching #395's cap placement for the canyon loft.
		centre_uv = Vector2(0.25, 0.5)
	for index in count:
		var first: Vector3 = points[index]
		var second: Vector3 = points[(index + 1) % count]
		var first_uv := _cap_uv(local[index], wall_height, floor_cross, uv_layout)
		var second_uv := _cap_uv(local[(index + 1) % count], wall_height, floor_cross, uv_layout)
		if winding_positive:
			_add_triangle(tool, centroid, first, second, centre_uv, first_uv, second_uv, faces)
		else:
			_add_triangle(tool, centroid, second, first, centre_uv, second_uv, first_uv, faces)
	return count


static func _cap_uv(point: Vector2, wall_height: float, cross: float, uv_layout: String = "swatch") -> Vector2:
	if uv_layout == "unique_two_sided":
		return Vector2(0.25 + 0.1 * point.x / maxf(cross, 0.000001), point.y / maxf(wall_height, 0.000001))
	return Vector2(point.x / maxf(cross, 0.000001) + 0.5, point.y / maxf(wall_height, 0.000001))


static func _add_triangle(tool: SurfaceTool, first: Vector3, second: Vector3, third: Vector3, uv_first: Vector2, uv_second: Vector2, uv_third: Vector2, faces: PackedVector3Array) -> void:
	tool.set_uv(uv_first)
	tool.add_vertex(first)
	tool.set_uv(uv_second)
	tool.add_vertex(second)
	tool.set_uv(uv_third)
	tool.add_vertex(third)
	faces.append(first)
	faces.append(second)
	faces.append(third)


static func _add_oriented(tool: SurfaceTool, first: Vector3, second: Vector3, third: Vector3, uv_first: Vector2, uv_second: Vector2, uv_third: Vector2, flip: bool, faces: PackedVector3Array, triangles: Array[Dictionary]) -> void:
	if flip:
		_add_flat_triangle(tool, first, third, second, uv_first, uv_third, uv_second, faces, triangles)
	else:
		_add_flat_triangle(tool, first, second, third, uv_first, uv_second, uv_third, faces, triangles)


static func _add_flat_triangle(tool: SurfaceTool, first: Vector3, second: Vector3, third: Vector3, uv_first: Vector2, uv_second: Vector2, uv_third: Vector2, faces: PackedVector3Array, triangles: Array[Dictionary]) -> void:
	tool.set_uv(uv_first)
	tool.add_vertex(first)
	tool.set_uv(uv_second)
	tool.add_vertex(second)
	tool.set_uv(uv_third)
	tool.add_vertex(third)
	faces.append(first)
	faces.append(second)
	faces.append(third)
	triangles.append({"points": [first, second, third]})


static func _triangle_area(first: Vector3, second: Vector3, third: Vector3) -> float:
	return (second - first).cross(third - first).length() * 0.5


static func _crease_degrees(first_a: Vector3, first_b: Vector3, first_c: Vector3, second_a: Vector3, second_b: Vector3, second_c: Vector3) -> float:
	var first := (first_b - first_a).cross(first_c - first_a)
	var second := (second_b - second_a).cross(second_c - second_a)
	if first.length() < 0.0000000001 or second.length() < 0.0000000001:
		return 180.0
	return rad_to_deg(acos(clampf(first.normalized().dot(second.normalized()), -1.0, 1.0)))


static func _measure(triangles: Array[Dictionary], rings: Array, cap_triangles: int, loft: Dictionary) -> Dictionary:
	var bounds := AABB()
	if not triangles.is_empty():
		bounds = AABB(((triangles[0] as Dictionary)["points"] as Array)[0], Vector3.ZERO)
	for triangle: Dictionary in triangles:
		for point: Vector3 in triangle["points"]:
			bounds = bounds.expand(point)
	var strata := {
		"displaced_point_count": 0,
		"max_outward_m": 0.0,
		"max_inward_m": 0.0,
		"rms_offset_m": 0.0,
		"min_displaced_height_m": 0.0,
		"max_displaced_height_m": 0.0,
	}
	var offset_sum := 0.0
	var displaced := 0
	var minimum_height := INF
	var maximum_height := -INF
	for ring: Dictionary in rings:
		var local: Array = ring["local"]
		var base_local: Array = ring.get("base_local", local)
		for index in local.size():
			var point: Vector2 = local[index]
			var base: Vector2 = base_local[index]
			var offset := point.x - base.x
			if absf(offset) <= 0.0000001:
				continue
			displaced += 1
			offset_sum += offset * offset
			minimum_height = minf(minimum_height, base.y)
			maximum_height = maxf(maximum_height, base.y)
			if offset > 0.0:
				strata["max_outward_m"] = maxf(float(strata["max_outward_m"]), offset)
			else:
				strata["max_inward_m"] = maxf(float(strata["max_inward_m"]), -offset)
	strata["displaced_point_count"] = displaced
	strata["rms_offset_m"] = sqrt(offset_sum / maxf(float(displaced), 1.0))
	strata["min_displaced_height_m"] = 0.0 if minimum_height == INF else minimum_height
	strata["max_displaced_height_m"] = 0.0 if maximum_height == -INF else maximum_height
	var dihedrals := _ring_dihedrals(rings, int(loft["ring_vertex_count"]), float((loft["profile"] as Dictionary)["lower_surface_top_m"]))
	return {
		"triangle_count": triangles.size() + cap_triangles,
		"corridor_triangle_count": triangles.size(),
		"cap_triangle_count": cap_triangles,
		"ring_count": rings.size(),
		"ring_vertex_count": (rings[0] as Dictionary)["points"].size() if not rings.is_empty() else 0,
		"ring_origins": _ring_origins(rings),
		"bounds": [bounds.size.x, bounds.size.y, bounds.size.z],
		"max_dihedral_degrees": dihedrals["all"],
		"max_cross_section_dihedral_degrees": dihedrals["cross_section"],
		"max_longitudinal_dihedral_degrees": dihedrals["longitudinal"],
		"max_floor_wall_dihedral_degrees": dihedrals["floor_wall"],
		"max_wall_ceiling_dihedral_degrees": dihedrals["wall_ceiling"],
		"strata": strata,
	}


static func _ring_origins(rings: Array) -> Array:
	var origins: Array = []
	for ring: Dictionary in rings:
		origins.append(ring["position"])
	return origins


static func _ring_dihedrals(rings: Array, ring_vertices: int, lower_top: float) -> Dictionary:
	# Angles are the maximum crease between adjacent faces of the stated class.
	# Cross-section creases are measured inside one ring; longitudinal creases
	# are measured between the same segment in consecutive rings.
	var cross_section := 0.0
	var longitudinal := 0.0
	var floor_wall := 0.0
	var wall_ceiling := 0.0
	var ceiling_height := 0.0
	for ring: Dictionary in rings:
		var local: Array = ring["local"]
		for index in ring_vertices:
			if local[index].y > ceiling_height:
				ceiling_height = local[index].y
	for ring: Dictionary in rings:
		var local: Array = ring["local"]
		for index in ring_vertices:
			var previous := (index - 1 + ring_vertices) % ring_vertices
			var next := (index + 1) % ring_vertices
			var angle := _crease_xy(local[previous], local[index], local[next])
			cross_section = maxf(cross_section, angle)
			var height: float = local[index].y
			if height <= 0.000001:
				floor_wall = maxf(floor_wall, angle)
			elif height >= ceiling_height - 0.000001:
				wall_ceiling = maxf(wall_ceiling, angle)
	for interval in rings.size() - 1:
		var first: Array = (rings[interval] as Dictionary)["local"]
		var second: Array = (rings[interval + 1] as Dictionary)["local"]
		for index in ring_vertices:
			var next := (index + 1) % ring_vertices
			var a: Vector2 = first[index]
			var b: Vector2 = first[next]
			var c: Vector2 = second[index]
			var d: Vector2 = second[next]
			var first_edge := b - a
			var second_edge := d - c
			if first_edge.length() < 0.000001 or second_edge.length() < 0.000001:
				continue
			# Undo the ring heading so the longitudinal crease is measured in
			# the plane both segments share.
			var angle := rad_to_deg(acos(clampf(first_edge.normalized().dot(second_edge.normalized()), -1.0, 1.0)))
			longitudinal = maxf(longitudinal, angle)
	return {
		"all": maxf(maxf(cross_section, longitudinal), maxf(floor_wall, wall_ceiling)),
		"cross_section": cross_section,
		"longitudinal": longitudinal,
		"floor_wall": floor_wall,
		"wall_ceiling": wall_ceiling,
		"lower_top": lower_top,
	}


static func _crease_xy(previous: Vector2, middle: Vector2, next: Vector2) -> float:
	var first := middle - previous
	var second := next - middle
	if first.length() < 0.000001 or second.length() < 0.000001:
		return 0.0
	return rad_to_deg(acos(clampf(first.normalized().dot(second.normalized()), -1.0, 1.0)))


static func _vertex_hash(mesh: ArrayMesh) -> String:
	var context := HashingContext.new()
	context.start(HashingContext.HASH_SHA256)
	for surface in mesh.get_surface_count():
		var arrays := mesh.surface_get_arrays(surface)
		context.update((arrays[Mesh.ARRAY_VERTEX] as PackedVector3Array).to_byte_array())
	return context.finish().hex_encode()


static func _station_position(stations: Array, index: int) -> Vector3:
	var station: Dictionary = stations[index]
	var position: Array = station["position"] if station.has("position") else station["path_position_m"]
	return Vector3(float(position[0]), 0.0, float(position[1]))


static func _catmull_rom_weights(ratio: float) -> Array[float]:
	var t := ratio
	var t2 := t * t
	var t3 := t2 * t
	return [
		0.5 * (-t3 + 2.0 * t2 - t),
		0.5 * (3.0 * t3 - 5.0 * t2 + 2.0),
		0.5 * (-3.0 * t3 + 4.0 * t2 + t),
		0.5 * (t3 - t2),
	]


static func _blend_vector(before: Vector3, first: Vector3, second: Vector3, after: Vector3, weights: Array[float]) -> Vector3:
	return before * weights[0] + first * weights[1] + second * weights[2] + after * weights[3]
