"""Live PIE checks for apply_pause_menu.py: the menu pauses the game, blocks game input, changes the volume and
restarts. Launch the editor with -ExecutePythonScript=<this file> -unattended. Writes Saved/Tests/pause_menu_test.json
and quits. The ESC key and the menu clicks are not simulated: OpenMenu / CloseMenu / ChangeVolume / RestartFromMenu are
called the way TickPauseMenu calls them. Window mode is only read, not switched (it would resize the editor).
"""
import json, sys, time, traceback
from pathlib import Path
import unreal as u
sys.path.insert(0, str(Path(__file__).parents[1] / 'Tools'))
from blueprint_graph import B, Graph, HUD, RULES
u.EditorPythonScripting.set_keep_python_script_alive(True)
report_dir = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())) / 'Saved' / 'Tests'
report_dir.mkdir(parents=True, exist_ok=True)
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
level = u.get_editor_subsystem(u.LevelEditorSubsystem)
checks = []; done = False; scenario = None; deadline = time.monotonic() + 120

# in-memory fixture, never saved
g = Graph(RULES, 'TestSetRound', True); g.e.add_graph_input_parameter('Value', B._make_variable_type('int')); g.set('CurrentRound', g.arg('Value'))
B.compile_blueprint(RULES)
g = Graph(HUD, 'TestMenuPage', True); g.e.add_graph_input_parameter('Value', B._make_variable_type('int')); g.set('MenuPage', g.arg('Value'))
B.compile_blueprint(HUD)

def p(o, n): return o.get_editor_property(n)
def call(o, n, *a): return o.call_method(n, tuple(a))
def check(c, m):
    assert c, m
    checks.append(m)

def exercise(h):
    world = editor.get_game_world(); pc = u.GameplayStatics.get_player_controller(world, 0)
    types = [B._get_node_info(n).type_id for n in B.find_nodes(B.get_graph(HUD, 'EventGraph'))]
    check('|TickPauseMenu' in types and '|DrawPauseMenu' in types, 'The HUD tick reads ESC and the HUD draw draws the menu')
    check(not p(h, 'MenuOpen') and not u.GameplayStatics.is_game_paused(world), 'The game starts unpaused with no menu')

    call(h, 'OpenMenu')
    check(p(h, 'MenuOpen') and p(h, 'MenuPage') == 0 and u.GameplayStatics.is_game_paused(world), 'Opening the menu pauses the game')
    station = p(h, 'Station')
    call(h, 'UpdateBoard', 0.016)
    check(p(h, 'Station') == station, 'Game input is ignored while the menu is open')
    for _ in range(30): yield
    u.SystemLibrary.execute_console_command(world, 'Shot showui', pc)  # main page
    for _ in range(8): yield

    check(abs(p(h, 'MenuVolume') - 1.0) < 1e-4, 'Volume starts at 100%')
    call(h, 'ChangeVolume', 0.1)
    check(abs(p(h, 'MenuVolume') - 1.0) < 1e-4, 'Volume stops at 100%')
    for _ in range(3): call(h, 'ChangeVolume', -0.1)
    check(abs(p(h, 'MenuVolume') - 0.7) < 1e-4, f'Three steps down is 70%: {p(h, "MenuVolume")}')
    for _ in range(12): call(h, 'ChangeVolume', -0.1)
    check(p(h, 'MenuVolume') == 0.0, 'Volume stops at 0%')
    call(h, 'ChangeVolume', 1.0)
    check(isinstance(call(h, 'IsWindowed'), bool), 'The window mode can be read')
    call(h, 'TestMenuPage', 1)
    for _ in range(4): yield
    u.SystemLibrary.execute_console_command(world, 'Shot showui', pc)  # settings page
    for _ in range(8): yield

    call(h, 'CloseMenu')
    check(not p(h, 'MenuOpen') and not u.GameplayStatics.is_game_paused(world), 'Continue closes the menu and unpauses')

    call(r := p(h, 'Rules'), 'TestSetRound', 3)
    call(h, 'OpenMenu')
    call(h, 'RestartFromMenu')
    for _ in range(120):
        yield
        w = editor.get_game_world(); c = u.GameplayStatics.get_player_controller(w, 0) if w else None
        n = c.get_hud() if c else None
        if n and n != h and n.get_class().get_name() == 'BP_BumpitHUD_C' and p(n, 'Rules'):
            check(p(p(n, 'Rules'), 'CurrentRound') == 1 and not u.GameplayStatics.is_game_paused(w) and not p(n, 'MenuOpen'), 'Restart starts a new game at stage 1, unpaused')
            return
    raise AssertionError('Restart did not reload the game')

def finish(ok, msg):
    global done
    done = True
    (report_dir / 'pause_menu_test.json').write_text(json.dumps({'passed': ok, 'message': msg, 'checks': checks}, ensure_ascii=False, indent=2), encoding='utf8')
    u.unregister_slate_post_tick_callback(handle)
    level.editor_request_end_play()
    u.SystemLibrary.quit_editor()

def tick(dt):
    global scenario
    if done: return
    try:
        world = editor.get_game_world()
        if world:
            pc = u.GameplayStatics.get_player_controller(world, 0); hud = pc.get_hud() if pc else None
            if scenario is not None or (hud and hud.get_class().get_name() == 'BP_BumpitHUD_C' and p(hud, 'Rules')):
                if scenario is None: scenario = exercise(hud)
                try: next(scenario)
                except StopIteration: finish(True, 'All pause menu checks passed')
                return
        if time.monotonic() > deadline: raise TimeoutError('PIE startup timed out')
    except Exception:
        finish(False, traceback.format_exc())
level.load_level('/Game/Bumpit/Maps/BumpitCell')
handle = u.register_slate_post_tick_callback(tick)
level.editor_request_begin_play()
