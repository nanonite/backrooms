extends SceneTree

## #417 prototype capture: renders a COPY of one library room with the PSX
## renderer first unfiltered (before) and then with the fitted aesthetic
## profile overlay (after).  No frozen room, catalog, script or project file is
## edited by this script.

const DEFAULT_SCENE := "res://evidence/2026-12-16-aesthetic-capture/prototype/godot/industrial_hall_copy/room_copy.tscn"
const DEFAULT_PROFILE := "res://evidence/2026-12-16-aesthetic-capture/profile/aesthetic_profile_v0.1.0.json"
const DEFAULT_OUTPUT := "res://evidence/2026-12-16-aesthetic-capture/prototype/captures/godot_raw"
const OVERLAY := preload("res://evidence/2026-12-16-aesthetic-capture/prototype/godot/aesthetic_filter_overlay.gd")
const VIEWS := [
	{"id": "spawn_toward_windows", "position": Vector3(0.0, 0.6, 4.1), "target": Vector3(0.0, 2.0, -6.0)},
	{"id": "support_rows", "position": Vector3(0.0, 0.6, 3.0), "target": Vector3(5.5, 3.4, -1.5)},
	{"id": "roof_grid", "position": Vector3(-3.5, 0.6, 2.0), "target": Vector3(0.0, 5.0, -1.0)},
	{"id": "far_boundary", "position": Vector3(4.8, 0.6, -4.0), "target": Vector3(8.0, 2.2, -4.0)},
]

var scene_path := DEFAULT_SCENE
var profile_path := DEFAULT_PROFILE
var output_path := DEFAULT_OUTPUT
var records: Array[Dictionary] = []


func _initialize() -> void:
	for argument in OS.get_cmdline_user_args():
		if argument.begins_with("--scene="):
			scene_path = argument.trim_prefix("--scene=")
		elif argument.begins_with("--profile="):
			profile_path = argument.trim_prefix("--profile=")
		elif argument.begins_with("--out="):
			output_path = argument.trim_prefix("--out=")
	call_deferred("_capture")


func _capture() -> void:
	var packed := load(scene_path) as PackedScene
	if packed == null:
		printerr("Cannot load copied library room: ", scene_path)
		quit(1)
		return
	var room := packed.instantiate() as Node3D
	root.add_child(room)
	await process_frame
	var player := room.get_node("Player") as CharacterBody3D
	var camera := room.get_node("Player/Head/Camera3D") as Camera3D
	player.set_physics_process(false)
	player.set_process(false)
	for child: Node in player.get_children():
		if child is CanvasLayer:
			(child as CanvasLayer).visible = false
	var overlay := OVERLAY.new()
	room.add_child(overlay)
	if not overlay.configure(profile_path):
		quit(2)
		return
	await process_frame
	var absolute_output := ProjectSettings.globalize_path(output_path)
	DirAccess.make_dir_recursive_absolute(absolute_output)
	for view: Dictionary in VIEWS:
		await _capture_view(player, camera, overlay, view, absolute_output)
	_write_manifest(absolute_output, overlay)
	print("AESTHETIC_PROTOTYPE_CAPTURE_COMPLETE views=%d profile=%s" % [records.size(), overlay.profile_id])
	quit(0)


func _capture_view(
	player: CharacterBody3D, camera: Camera3D, overlay, view: Dictionary, output_dir: String
) -> void:
	player.global_position = view.position
	camera.look_at(view.target, Vector3.UP)
	for state: String in ["before", "after"]:
		overlay.set_filter_enabled(state == "after")
		for _frame in 16:
			await process_frame
		await RenderingServer.frame_post_draw
		var image := root.get_texture().get_image()
		var filename := "%s_%s.png" % [state, view.id]
		if image.is_empty() or image.save_png(output_dir.path_join(filename)) != OK:
			push_error("Cannot save prototype capture %s" % filename)
			quit(2)
			return
		records.append({
			"pose_id": view.id,
			"state": state,
			"file": filename,
			"width": image.get_width(),
			"height": image.get_height(),
			"eye": [view.position.x, view.position.y, view.position.z],
			"look_at": [view.target.x, view.target.y, view.target.z],
		})


func _write_manifest(output_dir: String, overlay) -> void:
	var manifest := {
		"issue": 417,
		"room_copy_scene": scene_path,
		"profile_path": profile_path,
		"profile_id": overlay.profile_id,
		"profile_version": overlay.profile_version,
		"renderer": "Godot Forward+ Vulkan, copied library room PSX preset + PsxPostEffect, then aesthetic overlay",
		"camera_fov_degrees": 75.0,
		"settle_frames": 16,
		"registration_accepted": false,
		"scale_calibrated": false,
		"operator_approved": false,
		"views": records,
	}
	var file := FileAccess.open(output_dir.path_join("capture_manifest.json"), FileAccess.WRITE)
	if file == null:
		push_error("Cannot write prototype capture manifest")
		return
	file.store_string(JSON.stringify(manifest, "\t") + "\n")
