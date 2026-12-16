extends SceneTree

## Headless smoke check for the #419 Godot atmosphere demo scene.

func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	var packed := load("res://evidence/2026-12-16-atmosphere-demo-godot/scene/atmosphere_demo_godot.tscn") as PackedScene
	if packed == null:
		printerr("SCENE_LOAD_FAILED")
		quit(1)
		return
	var room := packed.instantiate() as Node3D
	if not room.has_method("get_runtime_metrics"):
		printerr("SCENE_SCRIPT_FAILED")
		quit(1)
		return
	root.add_child(room)
	await process_frame
	await process_frame
	var metrics: Dictionary = room.get_runtime_metrics()
	var summary := {
		"loaded": true,
		"rooms": metrics.get("plan", {}).get("rooms"),
		"cells": metrics.get("plan", {}).get("cells"),
		"lamps": metrics.get("plan", {}).get("lamps"),
		"flicker_lamps": metrics.get("flicker", {}).get("lamps"),
		"audio_buses": metrics.get("audio", {}).get("buses"),
		"bed_playing": metrics.get("audio", {}).get("bed", {}).get("playing"),
		"bed_loaded": metrics.get("audio", {}).get("bed", {}).get("stream_loaded"),
		"cue_loaded": metrics.get("audio", {}).get("cue", {}).get("stream_loaded"),
		"overlay_loaded": metrics.get("overlay", {}).get("loaded"),
		"flashlight": metrics.get("flashlight", {}).get("enabled_default"),
		"errors": metrics.get("errors", []),
		"renderer": metrics.get("renderer", {}),
	}
	print("SMOKE_SUMMARY " + JSON.stringify(summary))
	quit(0)
