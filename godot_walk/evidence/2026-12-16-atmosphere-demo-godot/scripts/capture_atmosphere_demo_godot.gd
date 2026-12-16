extends SceneTree

## #419 capture tour for the Godot PSX atmosphere demo.
##
## Loads the evidence scene, visits the same 11 view poses as the #418 Luanti
## prototype (same layout/naming/order), captures each to PNG after settle, then
## walks the player forward from spawn with the real CharacterBody3D collision
## and captures walk_end.  Writes runtime_metrics_<tag>.json for measurement and
## provenance.  Must be run through godot_walk/scripts/virtual_display.sh.

const DEFAULT_SCENE := "res://evidence/2026-12-16-atmosphere-demo-godot/scene/atmosphere_demo_godot.tscn"
const WALK_SAMPLE_SECONDS := 0.5

var scene_path := DEFAULT_SCENE
var out_dir := ""
var tag := "capture"
var records: Array[Dictionary] = []
var started_unix := 0


func _initialize() -> void:
	started_unix = int(Time.get_unix_time_from_system())
	for argument in OS.get_cmdline_user_args():
		if argument.begins_with("--scene="):
			scene_path = argument.trim_prefix("--scene=")
		elif argument.begins_with("--out="):
			out_dir = argument.trim_prefix("--out=")
		elif argument.begins_with("--tag="):
			tag = argument.trim_prefix("--tag=")
	if out_dir == "":
		out_dir = ProjectSettings.globalize_path("res://evidence/2026-12-16-atmosphere-demo-godot/captures/godot_demo/%s" % tag)
	call_deferred("_capture")


func _capture() -> void:
	var packed := load(scene_path) as PackedScene
	if packed == null:
		printerr("Cannot load scene: ", scene_path)
		quit(1)
		return
	var room := packed.instantiate() as Node3D
	root.add_child(room)
	await process_frame
	await process_frame
	var player := room.get_node("Player") as CharacterBody3D
	var camera := room.get_node("Player/Head/Camera3D") as Camera3D
	player.set_physics_process(false)
	player.set_process(false)
	for child in player.get_children():
		if child is CanvasLayer:
			child.visible = false
	DirAccess.make_dir_recursive_absolute(out_dir)
	var plan: Dictionary = room.plan
	var tuning: Dictionary = room.tuning
	var dwell := float(tuning.get("tour_dwell_seconds", 1.5))
	var views: Array = plan["views"]
	for index in views.size():
		var view: Dictionary = views[index]
		var eye: Array = view["eye_godot"]
		var target: Array = view["target_godot"]
		player.global_position = Vector3(float(eye[0]), 0.62, float(eye[2]))
		camera.global_position = Vector3(float(eye[0]), float(eye[1]), float(eye[2]))
		camera.look_at(Vector3(float(target[0]), float(target[1]), float(target[2])), Vector3.UP)
		await create_timer(dwell).timeout
		await RenderingServer.frame_post_draw
		var label := str(view["id"])
		var filename := "%02d_%s.png" % [index, label]
		await _save_capture(filename, index, label, view, target)
	var walk_metrics := await _walk_and_capture(room, player, camera, plan)
	var metrics: Dictionary = room.get_runtime_metrics()
	metrics["walk"] = walk_metrics
	var payload := {
		"schema_version": 1,
		"issue": 419,
		"tag": tag,
		"scene_path": scene_path,
		"out_dir": out_dir,
		"captured_unix": started_unix,
		"resolution": [root.get_texture().get_width(), root.get_texture().get_height()],
		"settle_dwell_seconds": dwell,
		"views": records,
		"walk": walk_metrics,
		"room_metrics": metrics,
		"plan_sha256": plan.get("plan_sha256"),
		"profile_id": plan.get("profile_id"),
		"profile_version": plan.get("profile_version"),
		"profile_sha256": plan.get("profile_sha256"),
		"tuning": tuning,
	}
	var manifest_path := out_dir.path_join("runtime_metrics_%s.json" % tag)
	var file := FileAccess.open(manifest_path, FileAccess.WRITE)
	if file == null:
		printerr("Cannot write runtime metrics: ", manifest_path)
		quit(2)
		return
	file.store_string(JSON.stringify(payload, "\t") + "\n")
	file.close()
	print("ATMOSPHERE_GODOT_CAPTURE_COMPLETE tag=%s views=%d walk=%s" % [
		tag, records.size(), str(payload.get("walk", {}).get("moved", false))
	])
	quit(0)


func _save_capture(
	filename: String, order: int, label: String, view: Dictionary, target: Array
) -> void:
	var image := root.get_texture().get_image()
	if image == null or image.is_empty():
		printerr("Empty viewport capture for ", filename)
		return
	var path := out_dir.path_join(filename)
	var save_error := image.save_png(path)
	if save_error != OK:
		printerr("Cannot save capture %s error=%d" % [path, save_error])
		return
	var eye: Array = view["eye_godot"]
	records.append({
		"order": order,
		"label": label,
		"file": filename,
		"path": path,
		"width": image.get_width(),
		"height": image.get_height(),
		"eye_godot": [float(eye[0]), float(eye[1]), float(eye[2])],
		"target_godot": [float(target[0]), float(target[1]), float(target[2])],
		"room": view.get("room"),
		"timestamp": Time.get_ticks_msec() / 1000.0,
	})


func _walk_and_capture(
	room: Node3D, player: CharacterBody3D, camera: Camera3D, plan: Dictionary
) -> Dictionary:
	var spawn: Dictionary = plan["spawn"]
	var origin: Array = spawn["player_origin_godot"]
	player.global_position = Vector3(float(origin[0]), 0.62, float(origin[2]))
	player.velocity = Vector3.ZERO
	player.rotation.y = float(spawn.get("yaw_godot", -PI / 2.0))
	var head := player.get_node("Head") as Node3D
	head.rotation = Vector3.ZERO
	camera.transform = Transform3D.IDENTITY
	await process_frame
	var walk_spec: Dictionary = plan["walk"]
	var duration := float(walk_spec.get("duration_seconds", 2.6))
	var speed := float(walk_spec.get("speed_mps", 4.0))
	var start_pos := player.global_position
	var samples: Array = []
	var next_sample := WALK_SAMPLE_SECONDS
	var elapsed := 0.0
	var max_dy := 0.0
	var physics_dt := 1.0 / 60.0
	var steps := int(round(duration / physics_dt))
	for _step in steps:
		var forward := -player.global_transform.basis.z
		forward.y = 0.0
		forward = forward.normalized()
		player.velocity = Vector3(forward.x * speed, -0.5, forward.z * speed)
		player.move_and_slide()
		elapsed += physics_dt
		var pos := player.global_position
		max_dy = max(max_dy, abs(pos.y - start_pos.y))
		if elapsed + 0.0001 >= next_sample:
			samples.append({
				"t": roundf(elapsed * 1000.0) / 1000.0,
				"pos": {"x": pos.x, "y": pos.y, "z": pos.z},
				"horizontal_displacement_m": Vector2(
					pos.x - start_pos.x, pos.z - start_pos.z
				).length(),
			})
			next_sample += WALK_SAMPLE_SECONDS
		await physics_frame
	await RenderingServer.frame_post_draw
	var label := "walk_end"
	var filename := "%02d_%s.png" % [records.size(), label]
	var end_pos := player.global_position
	var horizontal := Vector2(
		end_pos.x - start_pos.x, end_pos.z - start_pos.z
	).length()
	var walk_metrics := {
		"active": false,
		"duration_seconds": duration,
		"speed_mps": speed,
		"start_pos": {"x": start_pos.x, "y": start_pos.y, "z": start_pos.z},
		"end_pos": {"x": end_pos.x, "y": end_pos.y, "z": end_pos.z},
		"horizontal_displacement_m": roundf(horizontal * 1000.0) / 1000.0,
		"max_dy": roundf(max_dy * 10000.0) / 10000.0,
		"stayed_on_floor": max_dy <= 0.08,
		"moved": horizontal >= 1.0,
		"samples": samples,
		"on_floor": player.is_on_floor(),
	}
	var view := {
		"id": label,
		"eye_godot": [end_pos.x, end_pos.y + 0.5, end_pos.z],
		"target_godot": [end_pos.x + 1.0, end_pos.y + 0.5, end_pos.z],
		"room": "entry",
	}
	await _save_capture(filename, records.size(), label, view, view["target_godot"])
	return walk_metrics
