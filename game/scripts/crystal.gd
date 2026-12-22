extends Area3D

const MODEL_PATH := "res://assets/models/crystal.glb"

signal collected(crystal: Node)

@export var spin_speed: float = 2.0
@export var bob_amplitude: float = 0.2
@export var bob_speed: float = 3.0

var is_collected: bool = false

var _base_y: float = 0.0
var _elapsed: float = 0.0


func _ready() -> void:
	_base_y = position.y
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


func _process(delta: float) -> void:
	if is_collected:
		return
	_elapsed += delta
	rotate_y(spin_speed * delta)
	position.y = _base_y + sin(_elapsed * bob_speed) * bob_amplitude


func collect() -> void:
	if is_collected:
		return
	is_collected = true
	visible = false
	set_deferred("monitoring", false)
	set_deferred("monitorable", false)
	var collision := get_node_or_null("CollisionShape3D") as CollisionShape3D
	if collision != null:
		collision.set_deferred("disabled", true)
	collected.emit(self)


func reset_crystal() -> void:
	is_collected = false
	_elapsed = 0.0
	position.y = _base_y
	visible = true
	set_deferred("monitoring", true)
	set_deferred("monitorable", true)
	var collision := get_node_or_null("CollisionShape3D") as CollisionShape3D
	if collision != null:
		collision.set_deferred("disabled", false)


func _on_body_entered(body: Node) -> void:
	if body.is_in_group("player") or body.name == "Player":
		collect()
