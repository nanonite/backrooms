extends RefCounted

# Continuous lofted canyon surface with non-repeating swatch UVs (issue 379).
#
# The #378 loft removed the per-box UV restart but still tiled the same three
# crops, so the deep-shadow teardrop in wall_strata_dark repeated every 2.4 m.
# This builder keeps the one continuous ring sweep and maps u to the path arc
# length over the whole mesh (no tile restart) and v to the ring cross-section
# (height on walls, lateral distance on the floor).  The material sheets are
# generated once by evidence/2026-12-09-canyon-uv/scripts/build_swatch_sheets.py:
# nine wall variants and eight floor variants, tone-lifted, seam cross-faded and
# sampled nearest.
#
# Everything here is derived geometry. No VGGT point, mesh or depth map is read
# and no frozen room or catalog file is touched.

const RING_VERTEX_COUNT := 15
const RING_SEGMENT_COUNT := RING_VERTEX_COUNT - 1
# Segments are indexed between ring vertices k and k + 1.
const FLOOR_SEGMENTS := [5, 6, 7, 8]
const UPPER_SEGMENTS := [0, 1, 2, 11, 12, 13]
const LOWER_SEGMENTS := [3, 4, 9, 10]


static func build(stations: Array, loft: Dictionary, materials: Dictionary) -> Dictionary:
	var rings := _extend_ends(_sample_rings(stations, loft), loft)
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
	for interval in rings.size() - 1:
		var first: Dictionary = rings[interval]
		var second: Dictionary = rings[interval + 1]
		var first_u := (float(first["arc"]) - arc_start) / arc_span
		var second_u := (float(second["arc"]) - arc_start) / arc_span
		for segment in RING_SEGMENT_COUNT:
			var surface := _segment_surface(segment)
			var ids := _segment_ids(interval, segment)
			var uvs: Array[Vector2] = [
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
			)
	var cap_triangles := 0
	if bool(loft["cap_start"]):
		cap_triangles += _add_cap(rings[0], rings[1], tools["cap"] as SurfaceTool, wall_height_m, floor_cross_m, faces)
	if bool(loft["cap_end"]):
		cap_triangles += _add_cap(rings[rings.size() - 1], rings[rings.size() - 2], tools["cap"] as SurfaceTool, wall_height_m, floor_cross_m, faces)
	var mesh := ArrayMesh.new()
	for key: String in ["floor", "lower", "upper", "cap"]:
		var tool: SurfaceTool = tools[key]
		tool.generate_normals()
		tool.commit(mesh)
		mesh.surface_set_material(mesh.get_surface_count() - 1, materials["lower"] if key == "cap" else materials[key])
	var metrics := _measure(triangles, rings, cap_triangles)
	return {"mesh": mesh, "faces": faces, "metrics": metrics}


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
		var local := _ring_profile(waists[index], uppers[index], heights[index], loft)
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
				"points": points,
				"arc": arc,
				"height": heights[index],
			}
		)
	return rings


static func _ring_profile(waist_width: float, upper_width: float, height: float, loft: Dictionary) -> Array[Vector2]:
	# The visible floor is the measured waist width. The measured floor band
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
	var upper_middle := (shoulder + height) / 2.0
	var waist_middle := waist_top / 2.0
	var points: Array[Vector2] = [
		Vector2(-(half_upper + lip), height),
		Vector2(-(half_upper + lip * 0.5), upper_middle),
		Vector2(-half_upper, shoulder),
		Vector2(-half_waist, waist_top),
		Vector2(-half_waist, waist_middle),
		Vector2(-half_waist, 0.0),
		Vector2(-half_waist * 0.5, 0.0),
		Vector2(0.0, 0.0),
		Vector2(half_waist * 0.5, 0.0),
		Vector2(half_waist, 0.0),
		Vector2(half_waist, waist_middle),
		Vector2(half_waist, waist_top),
		Vector2(half_upper, shoulder),
		Vector2(half_upper + lip * 0.5, upper_middle),
		Vector2(half_upper + lip, height),
	]
	return points


static func _segment_surface(segment: int) -> String:
	if segment in FLOOR_SEGMENTS:
		return "floor"
	if segment in UPPER_SEGMENTS:
		return "upper"
	return "lower"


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
) -> void:
	var normal := (a1 - a0).cross(b0 - a0)
	var flip := normal.dot(hint) < 0.0
	# Choose the diagonal that leaves the fatter pair of triangles. On the
	# inside of the tight U-turn the inner ring edge can shrink to centimetres
	# while the radial edge stays metres; the wrong diagonal then produces a
	# near-collinear sliver whose normal is numerical noise.
	var first_diagonal := minf(_triangle_area(a0, a1, b1), _triangle_area(a0, b1, b0))
	var second_diagonal := minf(_triangle_area(a1, b1, b0), _triangle_area(a1, b0, a0))
	if first_diagonal >= second_diagonal:
		_add_oriented(tool, a0, a1, b1, uvs[0], uvs[1], uvs[2], [ids[0], ids[1], ids[2]], flip, surface, faces, triangles)
		_add_oriented(tool, a0, b1, b0, uvs[0], uvs[2], uvs[3], [ids[0], ids[2], ids[3]], flip, surface, faces, triangles)
	else:
		_add_oriented(tool, a1, b1, b0, uvs[1], uvs[2], uvs[3], [ids[1], ids[2], ids[3]], flip, surface, faces, triangles)
		_add_oriented(tool, a1, b0, a0, uvs[1], uvs[3], uvs[0], [ids[1], ids[3], ids[0]], flip, surface, faces, triangles)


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
) -> void:
	if flip:
		_add_flat_triangle(tool, first, third, second, uv_first, uv_third, uv_second, [ids[0], ids[2], ids[1]], surface, faces, triangles)
	else:
		_add_flat_triangle(tool, first, second, third, uv_first, uv_second, uv_third, ids, surface, faces, triangles)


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
) -> void:
	var normal := (second - first).cross(third - first)
	if normal.length() < 0.0000000001:
		return
	normal = normal.normalized()
	tool.set_normal(normal)
	tool.set_uv(uv_first)
	tool.add_vertex(first)
	tool.set_normal(normal)
	tool.set_uv(uv_second)
	tool.add_vertex(second)
	tool.set_normal(normal)
	tool.set_uv(uv_third)
	tool.add_vertex(third)
	faces.append(first)
	faces.append(second)
	faces.append(third)
	triangles.append({"ids": ids, "normal": normal, "surface": surface})


static func _add_cap(ring: Dictionary, neighbour: Dictionary, tool: SurfaceTool, wall_height_m: float, floor_cross_m: float, faces: PackedVector3Array) -> int:
	var points: Array = ring["points"]
	var local: Array = ring["local"]
	var position: Vector3 = ring["position"]
	var outward: Vector3 = (position - (neighbour["position"] as Vector3)).normalized()
	var centre := position + Vector3(0.0, float(ring["height"]) / 2.0, 0.0)
	var centre_uv := Vector2(0.5, float(ring["height"]) / (2.0 * wall_height_m))
	var added := 0
	for index in points.size():
		var first: Vector3 = points[index]
		var second: Vector3 = points[(index + 1) % points.size()]
		var first_local: Vector2 = local[index]
		var second_local: Vector2 = local[(index + 1) % local.size()]
		var uv_first := Vector2(0.5 + first_local.x / floor_cross_m, first_local.y / wall_height_m)
		var uv_second := Vector2(0.5 + second_local.x / floor_cross_m, second_local.y / wall_height_m)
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
		tool.set_normal(normal)
		tool.set_uv(centre_uv)
		tool.add_vertex(centre)
		tool.set_normal(normal)
		tool.set_uv(uv_first)
		tool.add_vertex(first)
		tool.set_normal(normal)
		tool.set_uv(uv_second)
		tool.add_vertex(second)
		faces.append(centre)
		faces.append(first)
		faces.append(second)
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
	}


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
