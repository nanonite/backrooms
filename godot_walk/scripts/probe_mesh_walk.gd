extends SceneTree

## Headless walk probe for a runtime mesh scene.
##
## Loads the scene, lets the production player settle on the mesh collision, then
## reports the player's height over time and whether the collision body exists.
## The scene is expected to expose `Player` and `GeneratedCollision` after its
## `_ready`; a missing node or a falling player is reported, not hidden.
##
## Usage:
##   godot4 --headless --path godot_walk --script res://scripts/probe_mesh_walk.gd -- \
##     --scene=res://generated_mesh_scenes/<name>/scene_runtime.tscn --frames=180

var _scene_path := ""
var _frames := 180


func _initialize() -> void:
	for argument in OS.get_cmdline_user_args():
		if argument.begins_with("--scene="):
			_scene_path = argument.trim_prefix("--scene=")
		elif argument.begins_with("--frames="):
			_frames = int(argument.trim_prefix("--frames="))
	call_deferred("_run")


func _run() -> void:
	var packed: PackedScene = load(_scene_path)
	if packed == null:
		printerr("FAIL: cannot load %s" % _scene_path)
		quit(2)
		return
	var scene := packed.instantiate()
	root.add_child(scene)
	await process_frame
	await process_frame
	var player := scene.find_child("Player", true, false) as CharacterBody3D
	var collision := scene.find_child("GeneratedCollision", true, false) as StaticBody3D
	var mesh_instance := _first_mesh(scene)
	var report := {
		"scene": _scene_path,
		"has_player": player != null,
		"has_collision": collision != null,
		"collision_shapes": 0 if collision == null else collision.get_child_count(),
		"mesh_surfaces": 0 if mesh_instance == null else mesh_instance.mesh.get_surface_count(),
		"heights": [],
		"on_floor_frames": 0,
		"frames": _frames,
	}
	if collision != null:
		var shape := collision.get_node_or_null("CollisionShape3D") as CollisionShape3D
		if shape != null and shape.shape is ConcavePolygonShape3D:
			report["trimesh_faces"] = shape.shape.get_faces().size() / 3
	if player != null:
		for frame in range(_frames):
			await physics_frame
			if frame % 15 == 0:
				report["heights"].append(snappedf(player.global_position.y, 0.0001))
			if player.is_on_floor():
				report["on_floor_frames"] += 1
		report["final_position"] = [
			snappedf(player.global_position.x, 0.0001),
			snappedf(player.global_position.y, 0.0001),
			snappedf(player.global_position.z, 0.0001),
		]
	print(JSON.stringify(report))
	quit(0)


func _first_mesh(node: Node) -> MeshInstance3D:
	if node is MeshInstance3D and (node as MeshInstance3D).mesh != null:
		return node as MeshInstance3D
	for child in node.get_children():
		var found := _first_mesh(child)
		if found != null:
			return found
	return null
