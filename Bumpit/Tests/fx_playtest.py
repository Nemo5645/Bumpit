"""Live PIE check for the ball trails and per-bumper impact effects (Content/Bumpit/FX).
Launch the editor with -ExecutePythonScript=<this file>. Writes Saved/Tests/fx_test.json and quits the editor.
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
    world = editor.get_game_world()
    trail_cls = u.load_class(None, '/Game/Bumpit/FX/BP_BallTrail.BP_BallTrail_C')
    fx_cls = u.load_class(None, '/Game/Bumpit/FX/BP_ImpactFX.BP_ImpactFX_C')
    def actors(c): return list(u.GameplayStatics.get_all_actors_of_class(world, c))
    r, t = p(h, 'Rules'), p(h, 'Table')
    call(h, 'Purchase', 0); call(h, 'Visit', 1)
    while p(h, 'Blending'): yield
    call(h, 'EnsureObstacleOffers'); call(h, 'ChooseOffer', 0)
    cell = [i for i, k in enumerate(p(h, 'CellTypes')) if k == 0][12]
    call(t, 'SetObstacle', cell, 1)
    call(h, 'StartRound')
    ball = p(t, 'Ball')
    mine = [a for a in actors(trail_cls) if p(a, 'Target') == ball]
    check(len(mine) == 1, 'The main ball has exactly one trail')
    names = {p(a, 'Target').get_name() for a in actors(trail_cls) if p(a, 'Target') and p(a, 'Target').get_outer() == t}
    check(len(names) == 50, 'Every ball of the table (ball, split ball, 48 copy balls) has a trail')
    trail = mine[0]
    transform = t.get_actor_transform()
    c = call(t, 'HexCenter', cell) + u.Vector(0, 0, 13)
    ball.set_enable_gravity(False)
    # fast run across open table: the trail grows
    ball.set_world_location(u.MathLibrary.transform_location(transform, c + u.Vector(-150, 260, 0)), False, True)
    def push(speed, frames):  # keep the speed fixed so a wall or bumper cannot change it mid-check
        for _ in range(frames):
            ball.set_physics_linear_velocity(u.MathLibrary.transform_direction(transform, u.Vector(speed, 0, 0)))
            yield
    def expected_width():  # TrailTick: head width = 19 * (0.75 + 0.25 f), f = clamp((speed - 200) / 1100)
        f = min(max((ball.get_physics_linear_velocity().length() - 200) / 1100, 0), 1)
        return 0.19 * (0.75 + 0.25 * f)
    yield from push(1400, 12)
    segs = p(trail, 'Segs')
    hist = len(p(trail, 'History'))
    s0 = segs.get_instance_transform(0, True).scale3d
    want = expected_width()
    ball_d = ball.get_world_scale().x
    check(p(trail, 'Shown') and hist >= 8, f'Moving ball records its path (history {hist})')
    check(s0.x > 0.05 and abs(s0.y - want) < 0.01 and abs(s0.y - ball_d) < 0.3 * ball_d, f'Trail head matches the ball size and speed (width {s0.y:.3f}, expected {want:.3f}, ball {ball_d:.3f})')
    yield from push(150, 12)
    slow_w = segs.get_instance_transform(0, True).scale3d.y
    want = expected_width()
    check(abs(slow_w - want) < 0.01 and slow_w < 0.19 * 0.99, f'Trail head narrows when the ball slows (width {slow_w:.3f}, expected {want:.3f})')
    # every bumper kind spawns its own effect, which removes itself
    before = len(actors(fx_cls))
    for k in range(8):
        call(t, 'ImpactFXAt', k, ball.get_world_location(), u.Vector(0, 0, 1))
    fx = actors(fx_cls)
    check(len(fx) == before + 8 and sorted(p(a, 'Kind') for a in fx[-8:]) == list(range(8)), 'Each of the 8 bumper kinds spawns an impact effect')
    yield; yield
    check(all(p(a, 'Inited') for a in fx[-8:] if u.SystemLibrary.is_valid(a)), 'Impact effects set themselves up on their first frame')
    spark_counts = {p(a, 'Kind'): p(a, 'Sparks').get_instance_count() for a in fx[-8:]}
    check(spark_counts[3] == 11 and spark_counts[4] == 0 and spark_counts[0] == 8 and spark_counts[5] == 24 and spark_counts[6] == 32, f'Spark counts follow the bumper kind {spark_counts}')
    by_kind = {p(a, 'Kind'): a for a in fx[-8:]}
    thick = list(p(by_kind[0], 'RingThick'))
    check(all(thick[k] < thick[3] for k in (0, 1, 2, 4, 7)), f'Every bumper but the blast draws thinner lines {thick}')
    check(p(by_kind[5], 'Sparks').static_mesh.get_name() == 'Cylinder', 'Gold bumper bursts coins, not sparks')
    end = time.monotonic() + 0.5
    while time.monotonic() < end: yield
    gold = p(by_kind[5], 'Sparks')
    zs = [gold.get_instance_transform(i, False).translation.z for i in range(gold.get_instance_count())]
    check(min(zs) >= 0.9, f'Coins land on the table instead of sinking through it (lowest {min(zs):.1f})')
    warp = p(by_kind[6], 'Sparks')
    hs = [warp.get_instance_transform(i, False).translation.z for i in range(warp.get_instance_count())]
    check(max(hs) - min(hs) > 15, f'Warp particles hang in a purple column ({min(hs):.0f}..{max(hs):.0f} cm)')
    end = time.monotonic() + 3
    while time.monotonic() < end and actors(fx_cls): yield
    check(not actors(fx_cls), 'Impact effects destroy themselves after their lifetime')
    # a real hit on a round bumper shows the round effect
    seen = set()
    end = time.monotonic() + 6
    while time.monotonic() < end and 0 not in seen:
        ball.set_world_location(u.MathLibrary.transform_location(transform, c + u.Vector(-90, 0, 0)), False, True)
        ball.set_physics_linear_velocity(u.MathLibrary.transform_direction(transform, u.Vector(900, 0, 0)))
        for _ in range(10):
            seen |= {p(a, 'Kind') for a in actors(fx_cls)}
            yield
    check(0 in seen, f'Hitting a round bumper spawns the round bumper effect (seen {sorted(seen)})')
    # magnet: faint arcs while the ball is inside its pull radius
    arcs = p(t, 'MagnetArcs')
    check(arcs is not None, 'The table spawns its magnet arc drawer')
    mcell = [i for i, k in enumerate(p(h, 'CellTypes')) if k == 0][20]
    call(t, 'SetObstacle', mcell, 5)
    check(list(p(t, 'MagnetCells')) == [mcell], f'Placing a magnet tracks it for the pull {list(p(t, "MagnetCells"))}')
    mc = call(t, 'HexCenter', mcell) + u.Vector(0, 0, 13)
    radius = p(t, 'MagnetRadius')
    for _ in range(6):
        ball.set_world_location(u.MathLibrary.transform_location(transform, mc + u.Vector(radius * 0.6, 0, 0)), False, True)
        ball.set_physics_linear_velocity(u.Vector())
        yield
    check(p(arcs, 'LastUsed') == 3 and p(arcs, 'Arcs').get_instance_count() >= 3, f'A ball in the magnet radius draws three pull arcs (used {p(arcs, "LastUsed")})')
    for _ in range(6):
        ball.set_world_location(u.MathLibrary.transform_location(transform, mc + u.Vector(radius * 2.5, 0, 0)), False, True)
        ball.set_physics_linear_velocity(u.Vector())
        yield
    check(p(arcs, 'LastUsed') == 0, 'The arcs go away once the ball leaves the magnet radius')
    call(t, 'SetObstacle', mcell, 0)
    # warp: purple particles at the bumper and where the ball lands
    for _ in range(30): yield  # gimmicks ignore a second hit within 0.1 s of game time
    before = {a.get_name() for a in actors(fx_cls)}
    was = ball.get_world_location()
    call(t, 'ApplyGimmick', p(t, 'WarpBumpers'), ball, False)
    landed = ball.get_world_location()
    new = [a for a in actors(fx_cls) if a.get_name() not in before]
    check(any(p(a, 'Kind') == 6 and (a.get_actor_location() - landed).length() < 5 for a in new), f'Warping leaves purple particles where the ball arrives (moved {(landed - was).length():.0f}, new {[(p(a, "Kind"), round((a.get_actor_location() - landed).length())) for a in new]})')
    # camera shake: a long combo stops growing the shake at ShakeMaxScale
    for _ in range(80): call(t, 'PlayBumperNote')
    call(t, 'BumperShake')
    combo, scale, cap = p(t, 'BumperComboCount'), p(t, 'ShakeScaleNow'), p(t, 'ShakeMaxScale')
    check(combo >= 60 and p(t, 'ShakeTierNow') == 4, f'An 80-hit chain reaches the top shake tier (combo {combo})')
    check(abs(scale - cap) < 1e-4 and cap < 1 + p(t, 'ShakeComboGrowth') * (combo - 50), f'Combo camera shake is capped at ShakeMaxScale ({scale:.2f} = {cap:.2f})')
    yield

def finish(ok, msg):
    global done
    done = True
    (report_dir / 'fx_test.json').write_text(json.dumps({'passed': ok, 'message': msg, 'checks': checks}, ensure_ascii=False, indent=2), encoding='utf8')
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
                except StopIteration: finish(True, 'All trail and impact FX checks passed')
                return
        if time.monotonic() > deadline: raise TimeoutError('PIE startup timed out')
    except Exception:
        finish(False, traceback.format_exc())
level.load_level('/Game/Bumpit/Maps/BumpitCell')
handle = u.register_slate_post_tick_callback(tick)
level.editor_request_begin_play()
