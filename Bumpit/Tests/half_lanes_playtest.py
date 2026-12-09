"""Live PIE checks for apply_half_lanes.py: two x0.5 pockets, scores halved and rounded down, labels and tally agree.
Launch the editor with -ExecutePythonScript=<this file>. Writes Saved/Tests/half_lanes_test.json and quits the editor.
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
    call(r, 'ShuffleLanes')
    mult = list(p(r, 'Multipliers'))
    check(sorted(mult) == [0, 1, 1, 2, 4, 4, 10, 10, 20], 'Pockets are x0 x0.5 x0.5 x1 x2 x2 x5 x5 x10 (in halves)')
    half, one, ten = mult.index(1), mult.index(2), mult.index(20)
    labels = [str(p(l, 'text')) for l in p(r, 'LaneLabels')]
    check(labels[half] == '×0.5' and labels[one] == '×1' and labels[ten] == '×10', f'Pocket labels: {labels}')
    check(call(r, 'ScoreBall', 0, half) == 50 and call(r, 'ScoreBall', 1, half) == 62, 'x0.5 halves the ball score, rounding down')
    check(call(r, 'ScoreBall', 1, one) == 125 and call(r, 'ScoreBall', 2, ten) == 1500, 'x1 and x10 scores unchanged')
    check(call(r, 'ScoreCombo', 7, half) == 3 and call(r, 'ScoreCombo', 7, one) == 7, 'Combo points follow the pocket too')
    # a real round into a x0.5 pocket: the board's total matches the points actually added
    call(h, 'EnsureObstacleOffers'); call(h, 'ChooseOffer', 0)
    call(h, 'StartRound')
    mult = list(p(r, 'Multipliers')); half = mult.index(1)
    # drop the ball into the x0.5 pocket and let the table's own CheckBall record the goal lane
    ball = p(t, 'Ball'); ball.set_simulate_physics(False)
    ball.set_world_location(t.get_actor_transform().transform_location(u.Vector(-320.0, -253.448873 + 69.102253 * half, 4.0)), False, False)
    call(t, 'CheckBall')
    check(p(t, 'PrimaryLane') == half, f'Ball in the x0.5 pocket counts as lane {half}: {p(t, "PrimaryLane")}')
    before = p(h, 'TotalPoints')
    call(h, 'Settle', half)
    gained = p(h, 'TotalPoints') - before
    show = p(r, 'Show')
    check(gained == call(r, 'ScoreBall', p(t, 'Hits'), half) + call(r, 'ScoreCombo', p(t, 'ComboPoints'), half), f'Settle into x0.5 adds the halved score: {gained}')
    check(p(show, 'TallyMult') == 1 and p(show, 'TallyFinal') + p(show, 'TallyExtra') == gained, f'Tally board shows the same total: {p(show, "TallyFinal")}+{p(show, "TallyExtra")} vs {gained}')
    yield

def finish(ok, msg):
    global done
    done = True
    (report_dir / 'half_lanes_test.json').write_text(json.dumps({'passed': ok, 'message': msg, 'checks': checks}, ensure_ascii=False, indent=2), encoding='utf8')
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
                except StopIteration: finish(True, 'All half lane checks passed')
                return
        if time.monotonic() > deadline: raise TimeoutError('PIE startup timed out')
    except Exception:
        finish(False, traceback.format_exc())
level.load_level('/Game/Bumpit/Maps/BumpitCell')
handle = u.register_slate_post_tick_callback(tick)
level.editor_request_begin_play()
