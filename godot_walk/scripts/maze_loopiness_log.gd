class_name MazeLoopinessLog
extends RefCounted

## Append-only event log for the #299 loopiness walk experiment.
##
## The envelope, the keyed-draw rules and the fold follow
## ``maze_mutation.py``: the runtime state is ``fold_events(base, E[1..n])``,
## the base map is only read and ``event_index`` is the only ordering that
## feeds a draw.  The prototype writes one JSON object per line and seals every
## record with the same chained state hash the Python replay verifies.
##
## The log is deliberately separate from the committed map and from the run
## save.  The operator passes its path with ``--loopiness-log=``; a missing
## path falls back to ``user://`` so a test or a normal walk never touches the
## catalog.

const SCHEMA_VERSION := 1
const TRIGGER_KINDS := ["room_entered", "player_opened_door", "debug"]
const MUTATION_EVENT_TYPES := ["follower_edit", "door_lock", "door_unlock",
	"door_reroll", "repair"]

var base: Dictionary = {}
var path := ""
var events: Array[Dictionary] = []
var overlay: Dictionary = {}
var last_error := ""


func setup(base_identity: Dictionary, log_path: String) -> void:
	base = base_identity.duplicate(true)
	path = log_path
	events.clear()
	overlay = _empty_overlay(base)
	last_error = ""


## Append a trigger record.  A trigger changes no state.
func append_trigger(kind: String, player_cell: String, from_cell: String,
		visibility: Dictionary = {}) -> Dictionary:
	if not TRIGGER_KINDS.has(kind):
		last_error = "trigger_kind_invalid"
		return {}
	var event := {
		"schema_version": SCHEMA_VERSION,
		"event_index": events.size() + 1,
		"record_kind": "trigger",
		"event_type": kind,
		"trigger": {"kind": kind, "player_cell": player_cell},
	}
	if not from_cell.is_empty():
		event["trigger"]["from_cell"] = from_cell
	if not visibility.is_empty():
		event["visibility"] = visibility.duplicate(true)
	return _seal(event, true)


## Append a mutation event.  ``outcome`` is ``accepted`` or ``rejected``.
func append_mutation(event_type: String, target: Dictionary, stream: String,
		change: Dictionary, validation: Dictionary, visibility: Dictionary = {},
		rewire: Dictionary = {}, draw: Dictionary = {}) -> Dictionary:
	if not MUTATION_EVENT_TYPES.has(event_type):
		last_error = "event_type_invalid"
		return {}
	var event := {
		"schema_version": SCHEMA_VERSION,
		"event_index": events.size() + 1,
		"record_kind": "mutation",
		"event_type": event_type,
		"target": target.duplicate(true),
		"stream": stream,
		"validation": validation.duplicate(true),
	}
	if not change.is_empty():
		event["change"] = change.duplicate(true)
	if not rewire.is_empty():
		event["rewire"] = rewire.duplicate(true)
	if not draw.is_empty():
		event["draw"] = draw.duplicate(true)
	if not visibility.is_empty():
		event["visibility"] = visibility.duplicate(true)
	var accepted := String(validation.get("outcome", "accepted")) == "accepted"
	return _seal(event, accepted)


func trigger_events() -> Array[Dictionary]:
	return _records_of_kind("trigger")


func mutation_events() -> Array[Dictionary]:
	return _records_of_kind("mutation")


func initial_state_hash() -> String:
	return String(_empty_overlay(base).get("state_hash", ""))


## Reversal proof: remove the experiment's own mutation records and replay.
##
## The note's reversal rule is "remove the event from the run log, or load the
## save from before the event, and replay".  This helper performs that replay
## in memory without rewriting the append-only file.
func state_hash_without_experiment_changes() -> String:
	var kept: Array[Dictionary] = []
	for event: Dictionary in events:
		if _is_experiment_mutation(event):
			continue
		kept.append(event.duplicate(true))
	return String(_fold(kept).get("state_hash", ""))


## Recompute every link from the records in this object.  Returns the first
## mismatch, or an empty dictionary.
func validate_chain() -> Dictionary:
	var expected := _empty_overlay(base)
	for event: Dictionary in events:
		if String(event.get("prev_state_hash", "")) != String(expected["state_hash"]):
			return {"ok": false, "reason": "prev_state_hash_mismatch",
				"event_index": int(event.get("event_index", 0))}
		var accepted := String((event.get("validation", {}) as Dictionary).get(
			"outcome", "accepted")) != "rejected"
		if accepted and String(event.get("record_kind", "")) == "mutation":
			_apply_to_overlay(expected, event)
			expected["state_hash"] = _state_hash(expected)
		if String(event.get("state_hash", "")) != String(expected["state_hash"]):
			return {"ok": false, "reason": "state_hash_mismatch",
				"event_index": int(event.get("event_index", 0))}
	return {"ok": true, "reason": ""}


static func append_line(log_path: String, event: Dictionary) -> bool:
	var absolute := ProjectSettings.globalize_path(log_path)
	var directory := absolute.get_base_dir()
	if not directory.is_empty():
		DirAccess.make_dir_recursive_absolute(directory)
	var file: FileAccess
	if FileAccess.file_exists(absolute):
		file = FileAccess.open(absolute, FileAccess.READ_WRITE)
	else:
		file = FileAccess.open(absolute, FileAccess.WRITE)
	if file == null:
		return false
	file.seek_end()
	file.store_line(JSON.stringify(event, "", true))
	file.close()
	return true


func _seal(event: Dictionary, accepted: bool) -> Dictionary:
	var record := event.duplicate(true)
	record["base"] = base.duplicate(true)
	record["occurred_at_utc"] = _utc_now()
	record["event_id"] = "%s-%s-%06d" % [
		"trg" if String(record["record_kind"]) == "trigger" else "mut",
		String(base.get("map_id", "")), int(record["event_index"]),
	]
	record["prev_state_hash"] = String(overlay["state_hash"])
	var next_overlay: Dictionary = overlay.duplicate(true)
	if accepted and String(record["record_kind"]) == "mutation":
		_apply_to_overlay(next_overlay, record)
		next_overlay["state_hash"] = _state_hash(next_overlay)
	record["state_hash"] = String(next_overlay["state_hash"])
	if not append_line(path, record):
		last_error = "log_write_failed"
		return {}
	events.append(record)
	overlay = next_overlay
	return record


func _apply_to_overlay(target_overlay: Dictionary, event: Dictionary) -> void:
	var event_type := String(event.get("event_type", ""))
	if event_type == "door_reroll":
		var target: Dictionary = event.get("target", {})
		var threshold := String(target.get("threshold_id", ""))
		if not threshold.is_empty():
			target_overlay["passage_overrides"][threshold] = \
				(event.get("rewire", {}) as Dictionary).duplicate(true)
		return
	var change: Variant = event.get("change")
	var event_target: Variant = event.get("target")
	if not (change is Dictionary) or not (event_target is Dictionary):
		return
	var change_class := String((change as Dictionary).get("class", ""))
	var after: Variant = (change as Dictionary).get("after")
	var target_data: Dictionary = event_target as Dictionary
	if target_data.has("cell_id"):
		var cell_id := String(target_data["cell_id"])
		var bucket: Dictionary = target_overlay["cell_overrides"].get(cell_id, {})
		bucket[change_class] = after
		target_overlay["cell_overrides"][cell_id] = bucket
	elif target_data.has("threshold_id"):
		var threshold := String(target_data["threshold_id"])
		var bucket: Dictionary = target_overlay["door_overrides"].get(threshold, {})
		bucket[change_class] = after
		target_overlay["door_overrides"][threshold] = bucket


func _fold(records: Array[Dictionary]) -> Dictionary:
	var result := _empty_overlay(base)
	for event: Dictionary in records:
		var accepted := String((event.get("validation", {}) as Dictionary).get(
			"outcome", "accepted")) != "rejected"
		if accepted and String(event.get("record_kind", "")) == "mutation":
			_apply_to_overlay(result, event)
			result["state_hash"] = _state_hash(result)
	return result


static func _empty_overlay(base_identity: Dictionary = {}) -> Dictionary:
	var result := {
		"schema_version": SCHEMA_VERSION,
		"base": base_identity.duplicate(true),
		"cell_overrides": {},
		"door_overrides": {},
		"passage_overrides": {},
		"breadcrumbs": {},
		"run": {"ended": false, "exit_cell": null, "ended_at_event": null},
	}
	result["state_hash"] = _state_hash(result)
	return result


static func _state_hash(target_overlay: Dictionary) -> String:
	var payload := target_overlay.duplicate(true)
	payload.erase("state_hash")
	return (_canonical(payload) + "\n").sha256_text()


## Python-compatible canonical JSON (``json.dumps(indent=2, sort_keys=True)``).
## Godot's stringifier writes empty objects over several lines, so the state
## hash needs its own serializer to match ``maze_mutation.py`` byte for byte.
static func _canonical(value: Variant, depth: int = 0) -> String:
	match typeof(value):
		TYPE_NIL:
			return "null"
		TYPE_BOOL:
			return "true" if bool(value) else "false"
		TYPE_INT:
			return str(int(value))
		TYPE_FLOAT:
			var text := str(float(value))
			if not ("." in text) and not ("e" in text) and not ("E" in text):
				text += ".0"
			return text
		TYPE_STRING, TYPE_STRING_NAME:
			return JSON.stringify(String(value))
		TYPE_ARRAY, TYPE_PACKED_STRING_ARRAY:
			var items: Array = value
			if items.is_empty():
				return "[]"
			var parts: Array[String] = []
			for item: Variant in items:
				parts.append("  ".repeat(depth + 1) + _canonical(item, depth + 1))
			return "[\n" + ",\n".join(parts) + "\n" + "  ".repeat(depth) + "]"
		TYPE_DICTIONARY:
			var record: Dictionary = value
			if record.is_empty():
				return "{}"
			var keys: Array = record.keys()
			keys.sort()
			var entries: Array[String] = []
			for key: Variant in keys:
				entries.append("  ".repeat(depth + 1) + JSON.stringify(String(key)) +
					": " + _canonical(record[key], depth + 1))
			return "{\n" + ",\n".join(entries) + "\n" + "  ".repeat(depth) + "}"
	return JSON.stringify(value)


static func _utc_now() -> String:
	return Time.get_datetime_string_from_system(true, false) + "Z"


static func _is_experiment_mutation(event: Dictionary) -> bool:
	if String(event.get("record_kind", "")) != "mutation":
		return false
	return String(event.get("stream", "")).begins_with("loopiness-")


func _records_of_kind(kind: String) -> Array[Dictionary]:
	var result: Array[Dictionary] = []
	for event: Dictionary in events:
		if String(event.get("record_kind", "")) == kind:
			result.append(event)
	return result
