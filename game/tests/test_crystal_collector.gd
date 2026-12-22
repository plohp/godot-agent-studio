extends SceneTree
## Headless integration test suite for the Crystal Collector Arena mini-game.
## Run with: godot --headless --path game -s res://tests/test_crystal_collector.gd

const GameManagerScript = preload("res://scripts/game_manager.gd")

var _failures: Array[String] = []
var _ran: bool = false


func _assert(condition: bool, message: String) -> void:
	if not condition:
		_failures.append(message)


func _process(_delta: float) -> bool:
	if _ran:
		return true
	_ran = true
	_run_tests()
	return true


func _run_tests() -> void:
	var packed_scene := load("res://scenes/main.tscn") as PackedScene
	_assert(packed_scene != null, "Failed to load res://scenes/main.tscn")
	if packed_scene == null:
		_finish(null)
		return

	var main: Node = packed_scene.instantiate()
	_assert(main != null, "Failed to instantiate main.tscn")
	if main == null:
		_finish(null)
		return

	# 1. Add to SceneTree root so _ready() executes on Main and all children.
	root.add_child(main)

	# Track signals emitted by GameManager.
	var score_events: Array = []
	var won_count := [0]
	var lost_count := [0]

	main.connect("score_changed", func(new_score: int, target: int) -> void:
		score_events.append([new_score, target])
	)
	main.connect("game_won", func() -> void:
		won_count[0] += 1
	)
	main.connect("game_lost", func() -> void:
		lost_count[0] += 1
	)

	# 2. Verify initial state.
	_assert(
		main.get("state") == GameManagerScript.GameState.PLAYING,
		"Expected initial state PLAYING, got %s" % str(main.get("state"))
	)
	_assert(
		main.get("score") == 0,
		"Expected initial score == 0, got %s" % str(main.get("score"))
	)
	_assert(
		main.get("target_score") == 5,
		"Expected initial target_score == 5, got %s" % str(main.get("target_score"))
	)

	var crystals: Array[Node] = []
	var hazards: Array[Node] = []
	for child in main.get_children():
		if child.has_signal("collected"):
			crystals.append(child)
		elif child.has_signal("player_hit"):
			hazards.append(child)

	_assert(crystals.size() == 5, "Expected 5 crystals, found %d" % crystals.size())
	_assert(hazards.size() == 2, "Expected 2 hazards, found %d" % hazards.size())

	var player: Node = main.get_node_or_null("Player")
	_assert(player != null, "Expected Player node in Main")
	if player != null:
		_assert(player.is_in_group("player"), "Expected Player to be in 'player' group")

	var score_label := main.get_node_or_null("HUD/ScoreLabel") as Label
	var timer_label := main.get_node_or_null("HUD/TimerLabel") as Label
	var status_label := main.get_node_or_null("HUD/StatusLabel") as Label
	_assert(score_label != null, "Expected HUD/ScoreLabel to exist")
	_assert(timer_label != null, "Expected HUD/TimerLabel to exist")
	_assert(status_label != null, "Expected HUD/StatusLabel to exist")

	if crystals.size() == 5 and hazards.size() == 2 and player != null:
		# 3. Collect 1 crystal via crystal.collect().
		var first_crystal := crystals[0]
		first_crystal.call("collect")
		_assert(
			main.get("score") == 1,
			"Expected score == 1 after collecting 1 crystal, got %s" % str(main.get("score"))
		)
		_assert(
			score_events.size() == 1 and score_events[0] == [1, 5],
			"Expected score_changed(1, 5) to fire once, got %s" % str(score_events)
		)
		_assert(
			first_crystal.get("is_collected") == true,
			"Expected first crystal is_collected == true"
		)

		# 4. Verify idempotency: collecting the same crystal again does not increment score.
		first_crystal.call("collect")
		_assert(
			main.get("score") == 1,
			"Expected score to remain 1 on duplicate collect(), got %s" % str(main.get("score"))
		)
		_assert(
			score_events.size() == 1,
			"Expected no extra score_changed signal on duplicate collect(), got %d events" % score_events.size()
		)

		# 5. Collect the remaining 4 crystals -> win condition.
		for i in range(1, crystals.size()):
			crystals[i].call("collect")

		_assert(
			main.get("score") == 5,
			"Expected score == 5 after collecting all crystals, got %s" % str(main.get("score"))
		)
		_assert(
			main.get("state") == GameManagerScript.GameState.WON,
			"Expected state == WON after collecting all crystals, got %s" % str(main.get("state"))
		)
		_assert(
			won_count[0] == 1,
			"Expected game_won signal to fire once, fired %d times" % won_count[0]
		)

		# 6. Call restart_game() -> reset state, score, and crystals.
		main.call("restart_game")
		_assert(
			main.get("state") == GameManagerScript.GameState.PLAYING,
			"Expected state == PLAYING after restart_game(), got %s" % str(main.get("state"))
		)
		_assert(
			main.get("score") == 0,
			"Expected score == 0 after restart_game(), got %s" % str(main.get("score"))
		)
		for i in range(crystals.size()):
			_assert(
				crystals[i].get("is_collected") == false,
				"Expected crystal %d is_collected == false after restart_game()" % i
			)

		# 7. Trigger hazard hit -> lose condition.
		hazards[0].emit_signal("player_hit", player)
		_assert(
			main.get("state") == GameManagerScript.GameState.LOST,
			"Expected state == LOST after hazard hit, got %s" % str(main.get("state"))
		)
		_assert(
			lost_count[0] == 1,
			"Expected game_lost signal to fire once, fired %d times" % lost_count[0]
		)

	# 8. Cleanly free the instantiated scene to avoid orphan node leaks.
	_finish(main)


func _finish(main: Node) -> void:
	if main != null:
		if main.get_parent() != null:
			main.get_parent().remove_child(main)
		main.free()

	if _failures.is_empty():
		print("PASS: test_crystal_collector.gd")
		quit(0)
	else:
		for msg in _failures:
			printerr("FAIL: ", msg)
		quit(1)
