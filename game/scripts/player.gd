extends CharacterBody3D

signal jumped

@export var move_speed: float = 6.0
@export var jump_velocity: float = 5.0
@export var gravity: float = 9.8

var start_position: Vector3 = Vector3.ZERO


func _ready() -> void:
	start_position = position
	if not is_in_group("player"):
		add_to_group("player")


func reset_player() -> void:
	position = start_position
	velocity = Vector3.ZERO


func _physics_process(delta: float) -> void:
	if not is_on_floor():
		velocity.y -= gravity * delta

	if Input.is_action_just_pressed("ui_accept") and is_on_floor():
		velocity.y = jump_velocity
		jumped.emit()

	var input_dir := Input.get_vector("ui_left", "ui_right", "ui_up", "ui_down")
	var direction := (transform.basis * Vector3(input_dir.x, 0.0, input_dir.y)).normalized()

	if direction != Vector3.ZERO:
		velocity.x = direction.x * move_speed
		velocity.z = direction.z * move_speed
	else:
		velocity.x = move_toward(velocity.x, 0.0, move_speed)
		velocity.z = move_toward(velocity.z, 0.0, move_speed)

	move_and_slide()

	if position.y < -5.0:
		reset_player()
