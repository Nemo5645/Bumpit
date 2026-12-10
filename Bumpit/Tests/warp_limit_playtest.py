"""Live PIE check for apply_warp_limit.py: warp bumpers warp at most ten times per shot (all of them, both balls
together), fade from purple to white as they are used, and the next launch resets them. ApplyGimmick is called the
way a bumper hit calls it. Launch the editor with -ExecutePythonScript=<this file>. Writes
Saved/Tests/warp_limit_test.json and quits the editor. Nothing is saved to the assets.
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
    call(h, 'StartRound')
    ball, warps = p(t, 'Ball'), p(t, 'WarpBumpers')
    def colour():
        m = warps.get_material(0)
        c = m.get_vector_parameter_value('Color') if isinstance(m, u.MaterialInstanceDynamic) else None
        return (round(c.r, 2), round(c.g, 2), round(c.b, 2)) if c else None
    check(p(t, 'WarpUses') == 0 and p(t, 'WarpMax') == 10, 'A shot starts with ten warps')
    check(colour() == (0.62, 0.22, 0.95), f'Warp bumpers start purple: {colour()}')
    seen = []
    for n in range(12):
        start = u.GameplayStatics.get_time_seconds(t)
        while u.GameplayStatics.get_time_seconds(t) - start < 0.15: yield  # gimmicks ignore a second hit within 0.1 s of game time
        ball.set_world_location(t.get_actor_location() + u.Vector(0, 0, 30), False, True)
        before = ball.get_world_location()
        call(t, 'ApplyGimmick', warps, ball, n % 2 == 1)  # both balls count; the hit ball is the one moved
        moved = (ball.get_world_location() - before).length() > 1
        seen.append((p(t, 'WarpUses'), moved, colour()))
    check([s[0] for s in seen] == list(range(1, 11)) + [10, 10], f'Warps count up to ten, all bumpers and both balls together: {[s[0] for s in seen]}')
    check(all(s[1] for s in seen[:10]) and not any(s[1] for s in seen[10:]), f'The first ten hits warp the ball, later ones do not: {[s[1] for s in seen]}')
    check(seen[4][2] and all(abs(a - b) < 0.02 for a, b in zip(seen[4][2], (0.81, 0.61, 0.975))), f'Halfway the colour is half faded: {seen[4][2]}')
    check(seen[9][2] == (1.0, 1.0, 1.0) and seen[11][2] == (1.0, 1.0, 1.0), f'Used up = white: {seen[9][2]}')
    gs = [s[2] for s in seen[:10]]
    check(all(gs[i][1] < gs[i + 1][1] for i in range(9)), 'Each warp fades the colour a step further')
    call(t, 'Launch', 1.0)
    check(p(t, 'WarpUses') == 0 and colour() == (0.62, 0.22, 0.95), 'The next shot has ten warps again and purple bumpers')
    yield

def finish(ok, msg):
    global done
    done = True
    (report_dir / 'warp_limit_test.json').write_text(json.dumps({'passed': ok, 'message': msg, 'checks': checks}, ensure_ascii=False, indent=2), encoding='utf8')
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
                except StopIteration: finish(True, 'All warp limit checks passed')
                return
        if time.monotonic() > deadline: raise TimeoutError('PIE startup timed out')
    except Exception:
        finish(False, traceback.format_exc())
level.load_level('/Game/Bumpit/Maps/BumpitCell')
handle = u.register_slate_post_tick_callback(tick)
level.editor_request_begin_play()
