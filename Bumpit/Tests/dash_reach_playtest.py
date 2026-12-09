"""Live PIE check for apply_dash_reach.py: a ball crossing the outer part of a dash pad uses it, once.
Launch the editor with -ExecutePythonScript=<this file>. Writes Saved/Tests/dash_reach_test.json and quits the editor.
Nothing is saved to the assets.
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
    r, t = p(h, 'Rules'), p(h, 'Table')
    call(h, 'Purchase', 0); call(h, 'Visit', 1)
    while p(h, 'Blending'): yield
    call(h, 'EnsureObstacleOffers'); call(h, 'ChooseOffer', 0)
    cell = [i for i, k in enumerate(p(h, 'CellTypes')) if k == 0][12]
    call(t, 'SetObstacle', cell, 8)
    call(h, 'StartRound')
    check(p(t, 'DashCharges')[cell] == 3, 'Dash pad charged at launch')
    ball = p(t, 'Ball'); ball.set_enable_gravity(False)
    transform = t.get_actor_transform()
    c = call(t, 'HexCenter', cell) + u.Vector(0, 0, 13)
    def go(x, y):
        ball.set_world_location(u.MathLibrary.transform_location(transform, c + u.Vector(x, y, 0)), False, True)
        ball.set_physics_linear_velocity(u.Vector())
        call(t, 'ProcessActionBall', ball, 0)
    def cross(y):  # a straight pass across the pad, y cm to the side of its centre, then back round well clear of it
        for x, side in ((-120, y), (120, y), (120, 200), (-120, 200)):
            go(x, side)
    cross(45)
    check(p(t, 'DashCharges')[cell] == 3, 'Passing beside the pad (45 cm) does not dash')
    cross(30)
    check(p(t, 'DashCharges')[cell] == 2, 'Crossing the outer part of the pad (30 cm) dashes once')
    cross(0)
    check(p(t, 'DashCharges')[cell] == 1, 'Crossing the centre dashes once')
    for _ in range(4): go(0, 34)
    check(p(t, 'DashCharges')[cell] == 0, 'Stopping on the pad edge uses one charge, not one per frame')
    yield

def finish(ok, msg):
    global done
    done = True
    (report_dir / 'dash_reach_test.json').write_text(json.dumps({'passed': ok, 'message': msg, 'checks': checks}, ensure_ascii=False, indent=2), encoding='utf8')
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
                except StopIteration: finish(True, 'All dash reach checks passed')
                return
        if time.monotonic() > deadline: raise TimeoutError('PIE startup timed out')
    except Exception:
        finish(False, traceback.format_exc())
level.load_level('/Game/Bumpit/Maps/BumpitCell')
handle = u.register_slate_post_tick_callback(tick)
level.editor_request_begin_play()
