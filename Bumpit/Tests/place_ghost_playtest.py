"""Live PIE checks for apply_place_ghost.py: grey ghost under the mouse, free take-back only before launch.
Launch the editor with -ExecutePythonScript=<this file> (with a screen: the ghost follows the real mouse ray).
Writes Saved/Tests/place_ghost_test.json and quits the editor. Nothing is saved to the assets.
"""
import json, time, traceback
from pathlib import Path
import unreal as u
u.EditorPythonScripting.set_keep_python_script_alive(True)
report_dir = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())) / 'Saved' / 'Tests'
report_dir.mkdir(parents=True, exist_ok=True)
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
level = u.get_editor_subsystem(u.LevelEditorSubsystem)
checks = []; done = False; scenario = None; deadline = time.monotonic() + 120

def p(o, n): return o.get_editor_property(n)
def call(o, n, *a): return o.call_method(n, tuple(a))
def check(c, m):
    assert c, m
    checks.append(m)

def exercise(h):
    r, table = p(h, 'Rules'), p(h, 'Table')
    for _ in range(2): call(h, 'Purchase', 0)
    call(h, 'Visit', 1)
    while p(h, 'Blending'): yield
    call(h, 'EnsureObstacleOffers'); call(h, 'ChooseOffer', 0)
    kind = p(h, 'Selected')
    check(not p(r, 'ChoicePending') and p(h, 'Stock')[kind] == 1, 'Free choice gives one piece')
    empty = [i for i, t in enumerate(p(h, 'CellTypes')) if t == 0]
    c1, c2, c3 = empty[10], empty[11], empty[12]

    # ghost follows the mouse over an empty cell
    pc = u.GameplayStatics.get_player_controller(editor.get_game_world(), 0)
    world = p(table, 'RoundBumpers').get_world_transform().transform_location(call(table, 'HexCenter', c3))
    screen = pc.project_world_location_to_screen(world)
    screen = screen[-1] if isinstance(screen, tuple) else screen
    pc.set_mouse_location(round(screen.x), round(screen.y))
    for _ in range(5): yield
    check(not p(h, 'Looking') and p(h, 'GhostCell') == c3 and p(h, 'GhostType') == kind + 1, 'Ghost shows the selected piece on the hovered cell')
    check(p(table, 'PlaceGhost').is_visible(), 'Ghost mesh visible')

    # place, take back, place again
    call(h, 'EditCell', c1, False)
    check(p(h, 'CellTypes')[c1] == kind + 1 and list(p(h, 'FreshCells')) == [c1] and p(h, 'Stock')[kind] == 0, 'Placing marks the cell fresh')
    for _ in range(3): yield
    check(p(h, 'GhostType') == 0 and not p(table, 'PlaceGhost').is_visible(), 'No ghost with nothing left to place')
    credits = p(h, 'Credits')
    call(h, 'EditCell', c1, False)
    check(p(h, 'CellTypes')[c1] == 0 and p(h, 'Stock')[kind] == 1 and p(h, 'Selected') == kind, 'Fresh piece goes back to the inventory')
    check(p(h, 'Credits') == credits and len(p(h, 'FreshCells')) == 0, 'Take-back is free')
    call(h, 'EditCell', c2, False)
    check(p(h, 'CellTypes')[c2] == kind + 1, 'Placed again elsewhere')

    # after launch the piece is fixed
    call(h, 'StartRound')
    check(p(h, 'Phase') == 1, 'Launched')
    for _ in range(3): yield
    check(len(p(h, 'FreshCells')) == 0 and p(h, 'GhostType') == 0, 'Launch locks fresh pieces and hides the ghost')
    call(h, 'Settle', list(p(r, 'Multipliers')).index(10)); call(h, 'NextStage')
    check(p(h, 'Phase') == 0, 'Next round')
    call(h, 'EditCell', c2, False)
    check(p(h, 'CellTypes')[c2] == kind + 1 and p(h, 'Stock')[kind] == 0, 'Earlier piece cannot be taken back')
    yield

def finish(ok, msg):
    global done
    done = True
    (report_dir / 'place_ghost_test.json').write_text(json.dumps({'passed': ok, 'message': msg, 'checks': checks}, ensure_ascii=False, indent=2), encoding='utf8')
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
            if hud and hud.get_class().get_name() == 'BP_BumpitHUD_C' and p(hud, 'Rules'):
                if scenario is None: scenario = exercise(hud)
                try: next(scenario)
                except StopIteration: finish(True, 'All place ghost checks passed')
                return
        if time.monotonic() > deadline: raise TimeoutError('PIE startup timed out')
    except Exception:
        finish(False, traceback.format_exc())
level.load_level('/Game/Bumpit/Maps/BumpitCell')
handle = u.register_slate_post_tick_callback(tick)
level.editor_request_begin_play()
