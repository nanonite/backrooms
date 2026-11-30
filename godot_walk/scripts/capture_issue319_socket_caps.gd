extends SceneTree

## Renders the free (unconnected) socket of every library module placed in a generated map.
## godot4 --path godot_walk --rendering-driver vulkan --resolution 960x540 \
##   --script res://scripts/capture_issue319_socket_caps.gd -- --map=res://...json \
##   --rooms=res://.../index.json --out=<dir> [--seal=0]
## `--seal=0` removes the #319 runtime socket caps after assembly, reproducing the old
## open end for the before/after pair. Positions come from the module socket records.

const ASSEMBLY := preload("res://scripts/generative_map_assembly.gd")
const VIEWS := [["face", 4.5, 0.0, 0.6], ["wide", 7.5, 0.9, 1.4]]


func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	var map_path := ""
	var rooms_path := ""
	var out := ""
	var seal := true
	for argument in OS.get_cmdline_user_args():
		if argument.begins_with("--map="):
			map_path = argument.substr(6)
		elif argument.begins_with("--rooms="):
			rooms_path = argument.substr(8)
		elif argument.begins_with("--out="):
			out = argument.substr(6)
		elif argument.begins_with("--seal="):
			seal = argument.substr(7) != "0"
	if map_path.is_empty() or rooms_path.is_empty() or out.is_empty():
		push_error("Pass --map= --rooms= and --out= after --")
		quit(2)
		return
	DirAccess.make_dir_recursive_absolute(out)
	var scene: Node = load("res://scenes/generative_map_walkthrough.tscn").instantiate()
	scene.auto_start = false
	scene.source_map_path = map_path
	root.add_child(scene)
	await process_frame
	var map_data: Variant = ASSEMBLY.load_json(map_path)
	var specs := ASSEMBLY.load_specs(rooms_path)
	if not map_data is Dictionary or specs.is_empty():
		push_error("Cannot load the map or room specs")
		quit(3)
		return
	scene._build_environment(String(map_data.generator_version) in ASSEMBLY.LIT_VERSIONS)
	scene.assemble(map_data, specs)
	scene.install_runtimes()
	if not seal:
		_remove_caps(scene)
	await physics_frame
	await physics_frame
	var player := scene.get_node_or_null("Player") as Node3D
	if player == null:
		push_error("Walkthrough scene did not expose its assembly player")
		quit(4)
		return
	player.set_physics_process(false)
	player.set_process_unhandled_input(false)
	var head: Node3D = player.get_node("Head")
	var map_id := String(map_data.get("map_id", map_path.get_file().get_basename()))
	var count := 0
	for shot: Dictionary in _shots(scene):
		player.global_position = shot.position
		player.rotation = Vector3(0.0, float(shot.yaw), 0.0)
		head.rotation.x = deg_to_rad(float(shot.pitch_deg))
		for _frame in 10:
			await process_frame
		var suffix := "sealed" if seal else "open"
		root.get_viewport().get_texture().get_image().save_png("%s/%s_%s_%s.png" % [out, map_id, shot.name, suffix])
		count += 1
	print("captured %d free-socket views (seal=%s)" % [count, str(seal)])
	quit()


func _remove_caps(scene: Node) -> void:
	for cap: Dictionary in scene.socket_caps:
		for node_name: String in [String(cap.node), String(cap.node) + "Visual"]:
			var node := scene.find_child(node_name, true, false)
			if node != null:
				node.get_parent().remove_child(node)
				node.free()


func _shots(scene: Node) -> Array[Dictionary]:
	var shots: Array[Dictionary] = []
	for cell_id: String in scene.module_info:
		var info: Dictionary = scene.module_info[cell_id]
		var room: Node3D = scene.module_rooms[cell_id]
		var connected := String(info.placement.socket_id)
		for socket: Dictionary in info.entry.sockets:
			if String(socket.id) == connected:
				continue
			var center := Vector3(float(socket.local_floor_center[0]), float(socket.local_floor_center[1]),
				float(socket.local_floor_center[2]))
			var normal := Vector3(float(socket.outward_normal[0]), 0.0, float(socket.outward_normal[2])).normalized()
			var world_center := room.to_global(center)
			var world_normal := (room.global_transform.basis * normal).normalized()
			var flat := Vector2(world_normal.x, world_normal.z).normalized()
			var side := Vector2(-flat.y, flat.x)
			for view: Array in VIEWS:
				var from := Vector2(world_center.x, world_center.z) - flat * float(view[1]) + side * float(view[2])
				var heading := (Vector2(world_center.x, world_center.z) - from).normalized()
				shots.append({"name": "%s_%s_%s" % [cell_id, String(socket.id), view[0]],
					"position": Vector3(from.x, world_center.y + float(view[3]) + 1.0, from.y),
					"yaw": atan2(-heading.x, -heading.y), "pitch_deg": 0.0})
	return shots
