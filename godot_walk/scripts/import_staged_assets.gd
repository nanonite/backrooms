extends SceneTree

## Build the import artifacts for a staged scene without opening the editor.
##
## `godot4 --headless --import` refuses to run in this project (the editor's
## scan completes with no import actions), so this script performs exactly the
## work the two importers would: it decodes the PLY with the GDGS decoder and
## builder, saves the `GaussianResource` into `.godot/imported/`, converts the
## collision GLB to a `PackedScene` with `GLTFDocument`, and writes the
## `.import` sidecars that point at those artifacts. The sidecars use Godot's
## own naming (`<file name>-<md5 of the res:// path>`), so a later editor-run
## import sees the same files.
##
## Usage::
##
##   godot4 --headless --path godot_walk \
##     --script res://scripts/import_staged_assets.gd -- \
##     --scene-dir=res://assets/<scene>
##
## Exit 0 when both artifacts were written; 1 otherwise.

const StandardPlyDecoder = preload("res://addons/gdgs/importers/decoders/standard_ply_decoder.gd")
const GaussianResourceBuilder = preload("res://addons/gdgs/importers/builders/gaussian_resource_builder.gd")

const PLY_IMPORTER := "gaussian.splat.importer"
const PLY_IMPORTER_VERSION := 5
const SCENE_IMPORTER := "scene"
const SCENE_IMPORTER_VERSION := 1

var _scene_dir := ""


func _initialize() -> void:
	for argument in OS.get_cmdline_user_args():
		if argument.begins_with("--scene-dir="):
			_scene_dir = argument.trim_prefix("--scene-dir=").trim_suffix("/")
	if _scene_dir.is_empty():
		printerr("FAIL: pass --scene-dir=res://assets/<scene>")
		quit(2)
		return
	call_deferred("_run")


func _run() -> void:
	var ok := _import_ply("%s/scene.ply" % _scene_dir)
	var collision: String = _single_file("%s/collision" % _scene_dir, "glb")
	if collision.is_empty():
		printerr("FAIL: no collision GLB under %s/collision" % _scene_dir)
		ok = false
	else:
		ok = _import_scene(collision) and ok
	quit(0 if ok else 1)


func _import_ply(path: String) -> bool:
	if not FileAccess.file_exists(path):
		printerr("FAIL: %s does not exist" % path)
		return false
	var decoded: Dictionary = StandardPlyDecoder.decode(ProjectSettings.globalize_path(path))
	if not decoded.get("ok", false):
		printerr("FAIL: decode %s: %s" % [path, decoded.get("message", "unknown")])
		return false
	var built: Dictionary = GaussianResourceBuilder.build(decoded["canonical"])
	if not built.get("ok", false):
		printerr("FAIL: build %s: %s" % [path, built.get("message", "unknown")])
		return false
	var target := _imported_path(path, "res")
	var error := ResourceSaver.save(built["resource"], target)
	if error != OK:
		printerr("FAIL: save %s (%d)" % [target, error])
		return false
	var count := int(built["resource"].point_count)
	_write_sidecar(path, PLY_IMPORTER, PLY_IMPORTER_VERSION, "Resource", target, "")
	print("imported %s -> %s (%d splats)" % [path, target, count])
	return true


func _import_scene(path: String) -> bool:
	var document := GLTFDocument.new()
	var state := GLTFState.new()
	var error := document.append_from_file(ProjectSettings.globalize_path(path), state)
	if error != OK:
		printerr("FAIL: read %s (%d)" % [path, error])
		return false
	var scene: Node = document.generate_scene(state)
	if scene == null:
		printerr("FAIL: %s produced no scene" % path)
		return false
	var packed := PackedScene.new()
	packed.pack(scene)
	scene.free()
	var target := _imported_path(path, "scn")
	error = ResourceSaver.save(packed, target)
	if error != OK:
		printerr("FAIL: save %s (%d)" % [target, error])
		return false
	_write_sidecar(path, SCENE_IMPORTER, SCENE_IMPORTER_VERSION, "PackedScene", target, _scene_params())
	print("imported %s -> %s" % [path, target])
	return true


func _scene_params() -> String:
	return "\n".join([
		'nodes/root_type=""',
		'nodes/root_name=""',
		'nodes/root_script=null',
		"nodes/apply_root_scale=true",
		"nodes/root_scale=1.0",
		"nodes/import_as_skeleton_bones=false",
		"nodes/use_name_suffixes=true",
		"nodes/use_node_type_suffixes=true",
		"meshes/ensure_tangents=true",
		"meshes/generate_lods=true",
		"meshes/create_shadow_meshes=true",
		"meshes/light_baking=1",
		"meshes/lightmap_texel_size=0.2",
		"meshes/force_disable_compression=false",
		"skins/use_named_skins=true",
		"animation/import=true",
		"animation/fps=30",
		"animation/trimming=false",
		"animation/remove_immutable_tracks=true",
		"animation/import_rest_as_RESET=false",
		'import_script/path=""',
		"materials/extract=0",
		"materials/extract_format=0",
		'materials/extract_path=""',
		"_subresources={}",
		"gltf/naming_version=2",
		"gltf/embedded_image_handling=1",
	])


func _imported_path(source: String, extension: String) -> String:
	## Godot's own artifact name: `<file name>-<md5 of the res:// path>`.
	var context := HashingContext.new()
	context.start(HashingContext.HASH_MD5)
	context.update(source.to_utf8_buffer())
	var digest := context.finish().hex_encode()
	return "res://.godot/imported/%s-%s.%s" % [source.get_file(), digest, extension]


func _write_sidecar(
	source: String, importer: String, version: int, type: String, target: String, params: String
) -> void:
	var sidecar := "%s.import" % source
	var file := FileAccess.open(sidecar, FileAccess.WRITE)
	if file == null:
		printerr("FAIL: could not write %s (%d)" % [sidecar, FileAccess.get_open_error()])
		return
	file.store_string("\n".join([
		"[remap]",
		"",
		'importer="%s"' % importer,
		"importer_version=%d" % version,
		'type="%s"' % type,
		'path="%s"' % target,
		"",
		"[deps]",
		"",
		'source_file="%s"' % source,
		'dest_files=["%s"]' % target,
		"",
		"[params]",
		"",
		params,
		"",
	]))
	file.close()


func _single_file(directory: String, extension: String) -> String:
	var handle := DirAccess.open(directory)
	if handle == null:
		return ""
	for name in handle.get_files():
		if name.get_extension().to_lower() == extension:
			return "%s/%s" % [directory, name]
	return ""
