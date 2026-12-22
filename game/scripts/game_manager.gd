extends Node3D

enum GameState { PLAYING, WON, LOST }

const SFX_JUMP := "res://assets/audio/jump.wav"
const SFX_PICKUP := "res://assets/audio/pickup.wav"
const SFX_WIN := "res://assets/audio/win.wav"

signal score_changed(new_score: int, target: int)
signal game_won
signal game_lost

var state: GameState = GameState.PLAYING
var score: int = 0
var target_score: int = 5
var elapsed_time: float = 0.0

var _crystals: Array[Node] = []
var _hazards: Array[Node] = []
var _player: Node = null
var _sfx_player: AudioStreamPlayer = null


func _ready() -> void:
	_sfx_player = get_node_or_null("SFXPlayer") as AudioStreamPlayer
	if _sfx_player == null:
		_sfx_player = AudioStreamPlayer.new()
		_sfx_player.name = "SFXPlayer"
		add_child(_sfx_player)

	_crystals.clear()
	_hazards.clear()

	for child in get_children():
		if child.has_signal("collected"):
			_crystals.append(child)
			if not child.is_connected("collected", on_crystal_collected):
				child.connect("collected", on_crystal_collected)
		elif child.has_signal("player_hit"):
			_hazards.append(child)
			if not child.is_connected("player_hit", on_player_hit):
				child.connect("player_hit", on_player_hit)
		elif child.has_signal("jumped"):
			_player = child
			if not child.is_connected("jumped", _on_player_jumped):
				child.connect("jumped", _on_player_jumped)

	if _crystals.size() > 0:
		target_score = _crystals.size()

	_update_hud()


func _process(delta: float) -> void:
	if state == GameState.PLAYING:
		elapsed_time += delta
		_update_hud()


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey:
		var key_event := event as InputEventKey
		if key_event.pressed and not key_event.echo and key_event.keycode == KEY_R:
			restart_game()


func on_crystal_collected(_crystal: Node) -> void:
	if state != GameState.PLAYING:
		return
	score += 1
	score_changed.emit(score, target_score)
	if score >= target_score:
		state = GameState.WON
		_play_sfx(SFX_WIN)
		_update_hud()
		game_won.emit()
	else:
		_play_sfx(SFX_PICKUP)
		_update_hud()


func on_player_hit(_player_node: Node) -> void:
	if state != GameState.PLAYING:
		return
	state = GameState.LOST
	_update_hud()
	game_lost.emit()


func restart_game() -> void:
	state = GameState.PLAYING
	score = 0
	elapsed_time = 0.0

	if _player != null and _player.has_method("reset_player"):
		_player.call("reset_player")

	for crystal in _crystals:
		if crystal.has_method("reset_crystal"):
			crystal.call("reset_crystal")

	for hazard in _hazards:
		if hazard.has_method("reset_hazard"):
			hazard.call("reset_hazard")

	score_changed.emit(score, target_score)
	_update_hud()


func _update_hud() -> void:
	var score_label := get_node_or_null("HUD/ScoreLabel") as Label
	if score_label != null:
		score_label.text = "Crystals: %d / %d" % [score, target_score]

	var timer_label := get_node_or_null("HUD/TimerLabel") as Label
	if timer_label != null:
		timer_label.text = "Time: %.1fs" % elapsed_time

	var status_label := get_node_or_null("HUD/StatusLabel") as Label
	if status_label != null:
		match state:
			GameState.PLAYING:
				status_label.text = ""
			GameState.WON:
				status_label.text = "YOU WIN! Press R to play again"
			GameState.LOST:
				status_label.text = "HIT BY HAZARD! Press R to retry"


func _on_player_jumped() -> void:
	if state == GameState.PLAYING:
		_play_sfx(SFX_JUMP)


func _play_sfx(path: String) -> void:
	if _sfx_player == null or not ResourceLoader.exists(path):
		return
	var stream := load(path) as AudioStream
	if stream != null:
		_sfx_player.stream = stream
		_sfx_player.play()
