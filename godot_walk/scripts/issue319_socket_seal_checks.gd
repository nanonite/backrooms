class_name Issue319SocketSealChecks
extends RefCounted

## #319: a library module may declare more than one open socket. A map connects exactly one
## (the placement socket); every other socket is a free opening. The chevron corridor and
## wooden-verdure hall are through rooms with a north and a south socket, so a placed module
## used to leave its far socket as a black hole above the void: the player could run straight
## through it and fall off the map. The runtime seals each free socket with a wall cap; this
## check proves the cap is there (and the negative control proves it detects its absence).
##
## The probe stands a player capsule 0.4 m beyond every free socket plane at three heights
## and three lateral offsets. A sealed socket has a non-floor collider there. An unsealed one
## has nothing, because no map cell lies behind it.

const PROBE := preload("res://scripts/shape_room_probe.gd")
const OUTSIDE_PROBE_M := 0.4
const PORT_TOLERANCE_M := 0.05
const PROBE_HEIGHTS_M: Array[float] = [0.45, 1.05, 1.75]
const LATERAL_FRACTIONS: Array[float] = [-0.3, 0.0, 0.3]


static func check(space: PhysicsDirectSpaceState3D, assembly: Node3D) -> Dictionary:
	var result := {"modules": 0, "free_sockets": 0, "sealed": 0, "cap_nodes": 0,
		"failures": [] as Array[String]}
	for cell_id: String in assembly.module_info:
		var info: Dictionary = assembly.module_info[cell_id]
		var room: Node3D = assembly.module_rooms[cell_id]
		var connected := _connected_socket_ids(assembly, cell_id, info, room)
		result.modules += 1
		for socket: Dictionary in info.entry.sockets:
			var socket_id := String(socket.id)
			if connected.has(socket_id):
				continue
			result.free_sockets += 1
			if _sealed(space, room, socket):
				result.sealed += 1
			else:
				result.failures.append(
					"%s: free socket %s is unsealed; a player can walk through the black opening and fall off the map"
					% [cell_id, socket_id])
	result["cap_nodes"] = assembly.socket_cap_count()
	return result


## Independent copy of the assembly rule: the placement socket plus any socket whose world
## centre lands on a required port of the cell is a real joint, not a free opening.
static func _connected_socket_ids(assembly: Node3D, cell_id: String, info: Dictionary, room: Node3D) -> Dictionary:
	var connected := {String(info.placement.socket_id): true}
	var ports: Array = []
	for cell: Dictionary in assembly.map.cells:
		if String(cell.cell_id) == cell_id:
			ports = cell.get("required_ports", [])
			break
	for socket: Dictionary in info.entry.sockets:
		var world_center := room.to_global(_vec3(socket.local_floor_center))
		for port: Dictionary in ports:
			var port_point := Vector2(float(port.pos_xz[0]), float(port.pos_xz[1]))
			if Vector2(world_center.x, world_center.z).distance_to(port_point) <= PORT_TOLERANCE_M:
				connected[String(socket.id)] = true
	return connected


static func _sealed(space: PhysicsDirectSpaceState3D, room: Node3D, socket: Dictionary) -> bool:
	var local_center := _vec3(socket.local_floor_center)
	var local_normal := _vec3(socket.outward_normal)
	var world_center := room.to_global(local_center)
	var world_normal := (room.global_transform.basis * local_normal).normalized()
	var along := Vector2(world_normal.x, world_normal.z).normalized()
	var across := Vector2(-along.y, along.x)
	var clear: Array = socket.clear_size_m
	var half_width := float(clear[0]) * 0.5
	var floor_y := world_center.y
	for height: float in PROBE_HEIGHTS_M:
		for fraction: float in LATERAL_FRACTIONS:
			var point := Vector2(world_center.x, world_center.z) + along * OUTSIDE_PROBE_M + across * half_width * fraction
			var probe_floor_y := floor_y + height - PROBE.CENTER_Y
			if PROBE.blockers(space, point.x, point.y, probe_floor_y).is_empty():
				return false
	return true


static func _vec3(values: Array) -> Vector3:
	return Vector3(float(values[0]), float(values[1]), float(values[2]))
