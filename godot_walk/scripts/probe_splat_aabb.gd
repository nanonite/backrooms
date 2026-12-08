extends SceneTree

## Report the world-space AABB of a staged splat scene's Gaussian node.
##
## The GDGS resource builder subtracts the mean position of the loaded PLY, so a
## filtered PLY lands in a different local place unless the scene node carries
## the compensating translation. This probe measures what the renderer will
## actually draw, independent of how the scene was authored.
##
## Usage::
##
##   godot4 --headless --path godot_walk \
##     --script res://scripts/probe_splat_aabb.gd -- \
##     --scene=res://assets/<scene>/<scene>.tscn --out=/abs/aabb.json

var _scene_path := ""
var _out_path := ""


func _initialize() -> void:
	for argument in OS.get_cmdline_user_args():
		if argument.begins_with("--scene="):
			_scene_path = argument.trim_prefix("--scene=")
		elif argument.begins_with("--out="):
			_out_path = argument.trim_prefix("--out=")
	if _scene_path.is_empty():
		printerr("FAIL: pass --scene=")
		quit(2)
		return
	call_deferred("_run")


func _run() -> void:
	var packed: PackedScene = load(_scene_path)
	if packed == null:
		printerr("FAIL: could not load %s" % _scene_path)
		quit(1)
		return
	var instance: Node = packed.instantiate()
	root.add_child(instance)
	await process_frame
	var node := instance.get_node_or_null("CorridorSplatNode") as Node3D
	if node == null:
		printerr("FAIL: no CorridorSplatNode")
		quit(1)
		return
	var local: AABB = (node as VisualInstance3D).get_aabb()
	var world := node.global_transform * local
	var gaussian: Variant = node.get("gaussian")
	var count := 0
	if gaussian != null and gaussian.get("point_count") != null:
		count = int(gaussian.get("point_count"))
	var payload := {
		"scene": _scene_path,
		"splat_count": count,
		"node_origin": [node.global_position.x, node.global_position.y, node.global_position.z],
		"local_aabb": _aabb_dictionary(local),
		"world_aabb": _aabb_dictionary(world),
	}
	if not _out_path.is_empty():
		var file := FileAccess.open(_out_path, FileAccess.WRITE)
		if file == null:
			printerr("FAIL: could not write %s" % _out_path)
			quit(1)
			return
		file.store_string(JSON.stringify(payload, "  ") + "\n")
		file.close()
	print(JSON.stringify(payload))
	quit(0)


func _aabb_dictionary(aabb: AABB) -> Dictionary:
	return {
		"position": [aabb.position.x, aabb.position.y, aabb.position.z],
		"size": [aabb.size.x, aabb.size.y, aabb.size.z],
		"end": [aabb.end.x, aabb.end.y, aabb.end.z],
	}
