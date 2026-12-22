extends SceneTree
## Minimal headless test runner script (works with zero external addons).
## Run with: godot --headless --path game -s res://tests/test_player.gd

func _init() -> void:
	var failures: Array[String] = []

	var player_script = load("res://scripts/player.gd")
	if player_script == null:
		failures.append("Failed to load res://scripts/player.gd")
	else:
		var player = CharacterBody3D.new()
		player.set_script(player_script)
		if player.get("move_speed") != 6.0:
			failures.append("Expected default move_speed == 6.0, got %s" % str(player.get("move_speed")))
		if player.get("jump_velocity") != 5.0:
			failures.append("Expected default jump_velocity == 5.0, got %s" % str(player.get("jump_velocity")))
		player.free()

	var main_scene = load("res://scenes/main.tscn")
	if main_scene == null:
		failures.append("Failed to load res://scenes/main.tscn")

	if failures.is_empty():
		print("PASS: test_player.gd")
		quit(0)
	else:
		for msg in failures:
			printerr("FAIL: ", msg)
		quit(1)
