extends Area3D

const MODEL_PATH := "res://assets/models/hazard.glb"

signal player_hit(player: Node)

@export var patrol_offset: Vector3 = Vector3(6.0, 0.0, 0.0)
@export var patrol_speed: float = 3.0

var _start_pos: Vector3 = Vector3.ZERO
var _elapsed: float = 0.0


func _ready() -> void:
	_start_pos = position
	if not body_entered.is_connected(_on_body_entered):
		body_entered.connect(_on_body_entered)

	if ResourceLoader.exists(MODEL_PATH):
		var scene_res := load(MODEL_PATH) as PackedScene
		if scene_res != null:
			var model_instance := scene_res.instantiate()
			model_instance.name = "Model"
			add_child(model_instance)
			var placeholder := get_node_or_null("MeshInstance3D") as Node3D
			if placeholder != null:
				placeholder.visible = false


func _physics_process(delta: float) -> void:
	var distance := patrol_offset.length()
	if distance <= 0.0001:
		return
	_elapsed += delta
	var t := 0.5 * (1.0 - cos(_elapsed * (patrol_speed / distance) * PI))
	position = _start_pos.lerp(_start_pos + patrol_offset, t)


func reset_hazard() -> void:
	_elapsed = 0.0
	position = _start_pos


func _on_body_entered(body: Node) -> void:
	if body.is_in_group("player") or body.name == "Player":
		player_hit.emit(body)
