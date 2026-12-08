extends Node3D

## Standalone walk scene around a mesh GLB loaded at run time.
##
## The Godot import pass is not available in this environment (`--import` scans
## new files but writes no `.import`/`.scn`, so `load()` on a fresh GLB fails).
## The mesh is therefore read with `GLTFDocument` directly, which keeps the
## scene standalone and the GLB reviewable byte for byte. Collision is the same
## mesh, a two-sided trimesh body, and the production player is spawned at the
## reviewed eye position.
##
## The PSX profile from room_catalog/MATERIAL_LANGUAGE.md is applied to every
## surface at load: unshaded, nearest filtering. Source UVs stay as baked.

@export var scene_glb: String = ""
@export var spawn_eye: Vector3 = Vector3.ZERO
@export var spawn_yaw: float = 0.0
@export var psx_materials: bool = true

const PLAYER_SCENE := "res://scenes/player.tscn"
const EYE_ABOVE_ORIGIN := 0.5


func _ready() -> void:
	var root := _load_glb()
	if root == null:
		return
	add_child(root)
	var instance := _first_mesh_instance(root)
	if instance == null:
		push_error("MeshSceneRuntime: %s has no MeshInstance3D" % scene_glb)
		return
	if psx_materials:
		_apply_psx_profile(instance)
	_build_collision(instance.mesh)
	_spawn_player()


func _load_glb() -> Node:
	var document := GLTFDocument.new()
	var state := GLTFState.new()
	var error := document.append_from_file(scene_glb, state)
	if error != OK:
		push_error("MeshSceneRuntime: cannot read %s (error %d)" % [scene_glb, error])
		return null
	var root := document.generate_scene(state)
	if root == null:
		push_error("MeshSceneRuntime: %s generated no scene" % scene_glb)
	return root


func _first_mesh_instance(node: Node) -> MeshInstance3D:
	if node is MeshInstance3D and (node as MeshInstance3D).mesh != null:
		return node as MeshInstance3D
	for child in node.get_children():
		var found := _first_mesh_instance(child)
		if found != null:
			return found
	return null


func _apply_psx_profile(instance: MeshInstance3D) -> void:
	var mesh := instance.mesh
	if mesh == null:
		return
	for surface in range(mesh.get_surface_count()):
		var material := instance.get_active_material(surface)
		if material == null:
			continue
		var copy := material.duplicate() as BaseMaterial3D
		if copy == null:
			continue
		copy.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		copy.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
		# Poisson's normal orientation is not reliable on an open capture shell,
		# so both sides are drawn; collision is two-sided for the same reason.
		copy.cull_mode = BaseMaterial3D.CULL_DISABLED
		instance.set_surface_override_material(surface, copy)


func _build_collision(mesh: Mesh) -> void:
	if mesh == null:
		return
	var shape := mesh.create_trimesh_shape()
	if shape == null:
		push_error("MeshSceneRuntime: could not build a trimesh shape")
		return
	shape.backface_collision = true
	var body := StaticBody3D.new()
	body.name = "GeneratedCollision"
	var collider := CollisionShape3D.new()
	collider.name = "CollisionShape3D"
	collider.shape = shape
	body.add_child(collider)
	add_child(body)


func _spawn_player() -> void:
	var packed: PackedScene = load(PLAYER_SCENE)
	if packed == null:
		push_error("MeshSceneRuntime: cannot load %s" % PLAYER_SCENE)
		return
	var player := packed.instantiate()
	player.name = "Player"
	var origin := Vector3(spawn_eye.x, spawn_eye.y - EYE_ABOVE_ORIGIN, spawn_eye.z)
	player.transform = Transform3D(Basis(Vector3.UP, spawn_yaw), origin)
	add_child(player)
	var marker := Marker3D.new()
	marker.name = "PlayerSpawn"
	marker.transform = player.transform
	add_child(marker)
