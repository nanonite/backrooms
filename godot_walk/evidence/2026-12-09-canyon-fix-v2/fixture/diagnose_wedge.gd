extends SceneTree

# Read-only diagnosis for issue 385.  Rebuilds the #381 loft exactly as the
# candidate does and ray-casts the committed triangle faces from one of the
# matched capture poses.  For each probe pixel it prints the hit triangle index,
# whether the hit belongs to the corridor strip or to an end-cap fan, the hit
# point and the distance.  A NO_HIT probe is background (the current panorama
# sky material).  It never writes a file and never touches the room folders.
#
# Usage:
#   godot4 --headless --path godot_walk --script \
#     res://evidence/2026-12-09-canyon-fix-v2/fixture/diagnose_wedge.gd -- \
#     --pose=spawn --probes=430,60;430,120;430,180

const SPEC_PATH := "res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-vertex-ao-v1/geometry_spec.json"
const LOFT_MESH := preload("res://source_library/sources/video-22909eb734e4d8e2/rooms/slot-canyon-vertex-ao-v1/loft_mesh.gd")
const WIDTH := 1152
const HEIGHT := 648
const FOV_DEGREES := 75.0

const POSES := {
	"spawn": {"position": Vector3(0.0, 0.6, -7.0), "target": Vector3(0.338, 1.5, -1.0095)},
	"walk_02_turn": {"position": Vector3(4.71098518371582, 0.6, 5.05343580245972), "target": Vector3(8.26987266540527, 1.2, 9.88399696350098)},
	"open_sky_slot": {"position": Vector3(4.00600004196167, 0.6, 3.20429992675781), "target": Vector3(4.07660007476807, 8.0, 4.20179986953735)},
}


func _initialize() -> void:
	var pose_name := "spawn"
	var probes: Array = [[430, 60], [430, 120], [430, 180], [430, 240], [470, 120], [380, 120], [500, 30], [400, 260]]
	for argument in OS.get_cmdline_user_args():
		if argument.begins_with("--pose="):
			pose_name = argument.trim_prefix("--pose=")
		elif argument.begins_with("--probes="):
			probes = []
			for item in argument.trim_prefix("--probes=").split(";"):
				var parts := item.split(",")
				probes.append([int(parts[0]), int(parts[1])])
	if not POSES.has(pose_name):
		printerr("unknown pose ", pose_name)
		quit(2)
		return
	var file := FileAccess.open(SPEC_PATH, FileAccess.READ)
	if file == null:
		printerr("cannot read spec")
		quit(2)
		return
	var spec: Dictionary = JSON.parse_string(file.get_as_text())
	file.close()
	var dummy := StandardMaterial3D.new()
	var materials := {"floor": dummy, "lower": dummy, "upper": dummy}
	var result: Dictionary = LOFT_MESH.build(spec["stations"], spec["loft"], materials, {})
	var faces: PackedVector3Array = result["faces"]
	var metrics: Dictionary = result["metrics"]
	var corridor_faces := int(metrics["corridor_triangle_count"])
	print("POSE=", pose_name, " FACES=", faces.size() / 3, " corridor_triangles=", corridor_faces, " cap_triangles=", int(metrics["cap_triangle_count"]))
	var pose: Dictionary = POSES[pose_name]
	var origin: Vector3 = (pose["position"] as Vector3) + Vector3(0.0, 0.5, 0.0)
	var target: Vector3 = pose["target"]
	var transform := Transform3D().looking_at(target - origin, Vector3.UP)
	transform.origin = origin
	var tan_half := tan(deg_to_rad(FOV_DEGREES) * 0.5)
	var aspect := float(WIDTH) / float(HEIGHT)
	var background := 0
	for probe: Array in probes:
		var px := float(probe[0])
		var py := float(probe[1])
		var ndc_x := (2.0 * px / float(WIDTH) - 1.0)
		var ndc_y := (1.0 - 2.0 * py / float(HEIGHT))
		var direction := (transform.basis * Vector3(ndc_x * tan_half * aspect, ndc_y * tan_half, -1.0)).normalized()
		var hit := _nearest_hit(faces, origin, direction)
		if hit.is_empty():
			background += 1
			var elevation := rad_to_deg(asin(clampf(direction.y, -1.0, 1.0)))
			print("PIXEL ", px, ",", py, " NO_HIT elevation_deg=", "%.1f" % elevation)
			continue
		var triangle := int(hit["triangle"])
		var surface := "CAP" if triangle >= corridor_faces else "CORRIDOR"
		print("PIXEL ", px, ",", py, " tri=", triangle, " ", surface, " distance=", "%.3f" % float(hit["distance"]), " point=", hit["point"])
	print("BACKGROUND_PROBES=", background, "/", probes.size())
	quit(0)


func _nearest_hit(faces: PackedVector3Array, origin: Vector3, direction: Vector3) -> Dictionary:
	var best := INF
	var best_triangle := -1
	var best_point := Vector3.ZERO
	var count := faces.size() / 3
	for triangle in count:
		var a := faces[triangle * 3]
		var b := faces[triangle * 3 + 1]
		var c := faces[triangle * 3 + 2]
		var edge1 := b - a
		var edge2 := c - a
		var pvec := direction.cross(edge2)
		var det := edge1.dot(pvec)
		if absf(det) < 0.000000001:
			continue
		var inverse := 1.0 / det
		var tvec := origin - a
		var u := tvec.dot(pvec) * inverse
		if u < 0.0 or u > 1.0:
			continue
		var qvec := tvec.cross(edge1)
		var v := direction.dot(qvec) * inverse
		if v < 0.0 or u + v > 1.0:
			continue
		var distance := edge2.dot(qvec) * inverse
		if distance <= 0.00001 or distance >= best:
			continue
		best = distance
		best_triangle = triangle
		best_point = origin + direction * distance
	if best_triangle < 0:
		return {}
	return {"triangle": best_triangle, "distance": best, "point": best_point}
