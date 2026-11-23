extends SceneTree

## Issue #293 evidence capture: one view inside every walkable cell that is at
## least 20 m on its long side, so the opt-in gmap-0.14.0 cells can be judged.
## Run only through run_capture_guarded.py with DISPLAY=:1; --headless cannot
## render. Positions come from the map envelope, no coordinates are hard-coded.
##
## godot4 --path godot_walk --rendering-driver vulkan --resolution 960x540 \
##   --script res://evidence/2026-11-23-issue-293/capture_large_cells.gd -- \
##   --map=res://room_catalog/generative_maps/<map>.json \
##   --rooms=res://room_catalog/shape_rooms/<map_id>/index.json \
##   --out=res://evidence/2026-11-23-issue-293/captures

const WALK_SCENE := "res://scenes/generative_map_walkthrough.tscn"
const EYE_HEIGHT_M := 1.6
const SETTLE_FRAMES := 6
const LONG_SIDE_THRESHOLD_M := 20.0
const INSET_M := 1.2


func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	var map_path := ""
	var rooms_path := ""
	var out := ""
	for argument in OS.get_cmdline_user_args():
		if argument.begins_with("--map="):
			map_path = argument.substr(6)
		elif argument.begins_with("--rooms="):
			rooms_path = argument.substr(8)
		elif argument.begins_with("--out="):
			out = argument.substr(6)
	if map_path.is_empty() or out.is_empty():
		push_error("Pass --map=<path> and --out=<directory>")
		quit(2)
		return
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(out))
	var map_data: Variant = JSON.parse_string(FileAccess.get_file_as_string(map_path))
	if not map_data is Dictionary:
		push_error("Cannot read the map")
		quit(2)
		return
	var specs := _load_specs(rooms_path)
	var scene := load(WALK_SCENE).instantiate() as Node3D
	root.add_child(scene)
	await process_frame
	await process_frame
	var player := scene.get_node_or_null("Player") as CharacterBody3D
	if player == null:
		push_error("Walkthrough did not start")
		quit(2)
		return
	player.set_physics_process(false)
	player.set_process_unhandled_input(false)
	var head := player.get_node("Head") as Node3D
	var captured := 0
	for cell: Dictionary in map_data.cells:
		if String(cell.role) == "void" or cell.has("module"):
			continue
		var envelope: Array = cell.envelope_xz
		var x0 := float(envelope[0][0]); var z0 := float(envelope[0][1])
		var x1 := float(envelope[2][0]); var z1 := float(envelope[2][1])
		if maxf(x1 - x0, z1 - z0) < LONG_SIDE_THRESHOLD_M:
			continue
		var cell_id := String(cell.cell_id)
		if specs.has(cell_id):
			var rect: Array = _largest_rect(specs[cell_id])
			x0 = float(rect[0]); z0 = float(rect[1])
			x1 = float(rect[2]); z1 = float(rect[3])
		var start := Vector2(x0 + INSET_M, z0 + INSET_M)
		var target := Vector2(x1 - INSET_M, z1 - INSET_M)
		var width := x1 - x0
		var depth := z1 - z0
		if width >= depth:
			start = Vector2(x0 + width * 0.2, (z0 + z1) * 0.5)
			target = Vector2(x1 - INSET_M, (z0 + z1) * 0.5)
		else:
			start = Vector2((x0 + x1) * 0.5, z0 + depth * 0.2)
			target = Vector2((x0 + x1) * 0.5, z1 - INSET_M)
		_set_view(player, head, start, target, float(cell.get("floor_y", 0.0)))
		for _frame in SETTLE_FRAMES:
			await process_frame
		var filename := "large_%s.png" % String(cell.cell_id)
		var result := root.get_viewport().get_texture().get_image().save_png(
			out.path_join(filename))
		if result != OK:
			push_error("Failed to save %s: %s" % [filename, error_string(result)])
			continue
		captured += 1
		print("large-cell capture %s" % filename)
	print("captured %d large-cell views" % captured)
	quit()


func _set_view(player: CharacterBody3D, head: Node3D, position: Vector2,
		target: Vector2, floor_y: float) -> void:
	var direction := target - position
	if direction.length_squared() < 0.0001:
		direction = Vector2(1.0, 0.0)
	player.global_position = Vector3(position.x, floor_y + EYE_HEIGHT_M, position.y)
	player.rotation = Vector3(0.0, atan2(-direction.x, -direction.y), 0.0)
	head.rotation.x = -0.12


func _load_specs(rooms_path: String) -> Dictionary:
	if rooms_path.is_empty():
		return {}
	var index: Variant = JSON.parse_string(FileAccess.get_file_as_string(rooms_path))
	if not index is Dictionary:
		return {}
	var found := {}
	for entry: Dictionary in index.rooms:
		var spec: Variant = JSON.parse_string(FileAccess.get_file_as_string(
			rooms_path.get_base_dir().path_join(String(entry.file))))
		if spec is Dictionary:
			found[String(entry.cell_id)] = spec
	return found


func _largest_rect(spec: Dictionary) -> Array:
	var largest: Array = spec.rects[0]
	for rect: Array in spec.rects:
		var area := (float(rect[2]) - float(rect[0])) * (float(rect[3]) - float(rect[1]))
		var largest_area := (float(largest[2]) - float(largest[0])) * (float(largest[3]) - float(largest[1]))
		if area > largest_area:
			largest = rect
	return largest
