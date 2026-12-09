"""Live PIE checks for apply_lane_deal.py: the deal comes every third stage, opens on the table, blocks placement,
picks goal pockets by mouse ray and changes the goal set for good.
Launch the editor with -ExecutePythonScript=<this file> -unattended. Writes Saved/Tests/lane_deal_test.json and quits.
The real mouse click (ClickedHudPoint) and the door aim are not simulated: OpenLaneDeal / PickLaneDeal / ReplaceLane
are called the way TickDoor and TickLaneDeal call them.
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

def p(o, n): return o.get_editor_property(n)
def call(o, n, *a): return o.call_method(n, tuple(a))
def check(c, m):
    assert c, m
    checks.append(m)

def pocket_ray(t, x, lane):
    xf = t.get_actor_transform()
    origin = xf.transform_location(u.Vector(x, -253.448873 + 69.102253 * lane, 300.0))
    return origin, u.MathLibrary.transform_direction(xf, u.Vector(0, 0, -1))

def exercise(h):
    r, t = p(h, 'Rules'), p(h, 'Table')
    for _ in range(3): call(h, 'Purchase', 0)
    check(not p(r, 'LaneDealPending') and not call(h, 'LaneDealReady'), 'No deal at the start of the game')
    for stage, want in ((2, False), (3, False), (4, True)):
        call(r, 'TestSetRound', stage); call(r, 'CheckLaneDeal')
        check(p(r, 'LaneDealPending') == want, f'Stage {stage} start: deal pending = {want}')
    call(h, 'AnnounceLaneDeal')
    check(call(h, 'LaneDealReady') and '철문' in str(p(h, 'Message')), 'Deal is ready and announced after three cleared stages')
    check(call(h, 'ObstacleModalOpen'), 'Obstacle card modal would be open (balls bought, choice pending)')

    call(h, 'OpenLaneDeal')
    offers = list(p(h, 'LaneDealOffers'))
    check(p(h, 'Station') == 1 and p(h, 'LaneDealStep') == 1, f'Opening the deal moves to the table: station={p(h,"Station")} step={p(h,"LaneDealStep")} busy={p(h,"DoorBusy")} msg={p(h,"Message")}')
    check(sorted(offers) == [0, 1, 2, 3], f'Four deals shuffled for three cards: {offers}')
    check(not call(h, 'ObstacleModalOpen') and not call(h, 'LaneDealReady'), 'The deal shuts the card modal and cannot reopen')
    check(not call(h, 'ArrowVisible'), 'The shop arrow under the deal panel is hidden')
    for _ in range(90): yield  # DrawLaneDeal / TickLaneDeal / TickDoor run with the deal open; the view settles
    world = editor.get_game_world(); pc = u.GameplayStatics.get_player_controller(world, 0)
    u.SystemLibrary.execute_console_command(world, 'Shot showui', pc)  # Saved/Screenshots: the three deal cards
    for _ in range(8): yield

    goods, bads = list(p(r, 'LaneDealGoods')), list(p(r, 'LaneDealBads'))
    call(h, 'PickLaneDeal', 1)
    good, bad = p(h, 'LaneDealGood'), p(h, 'LaneDealBad')
    check(p(h, 'LaneDealStep') == 2 and (good, bad) == (goods[offers[1]], bads[offers[1]]), f'Second card picks deal {offers[1]}: x{good/2:g} + x{bad/2:g}')
    check(good > bad, 'Each deal pairs a better and a worse multiplier')
    for _ in range(4): yield
    u.SystemLibrary.execute_console_command(world, 'Shot showui', pc)  # the 1/2 prompt
    for _ in range(8): yield

    cells = list(p(h, 'CellTypes')); stock = list(p(h, 'Stock'))
    call(h, 'EditCell', 30, False)
    check(list(p(h, 'CellTypes')) == cells and list(p(h, 'Stock')) == stock, 'Placement is ignored while the deal is open')

    for lane in (0, 4, 8):
        o, d = pocket_ray(t, -315.0, lane)
        check(call(t, 'PickLane', o, d) == lane, f'Mouse ray over pocket {lane} picks it')
    o, d = pocket_ray(t, 0.0, 4)
    check(call(t, 'PickLane', o, d) == -1, 'A ray onto the board is not a pocket')

    before = list(p(r, 'Multipliers'))
    call(r, 'ReplaceLane', 2, good)
    after = list(p(r, 'Multipliers'))
    check(after[2] == good and after[:2] + after[3:] == before[:2] + before[3:], f'Only pocket 2 changes: {before} -> {after}')
    check(sorted(p(r, 'LaneSet')) == sorted(after), 'The goal set follows the pockets')
    label = str(p(p(r, 'LaneLabels')[2], 'text'))
    check(label == call(r, 'LaneText', good), f'Pocket label shows the new multiplier: {label}')
    call(r, 'ReplaceLane', 5, bad)
    call(h, 'EndLaneDeal', '골 배율 변경 완료')
    check(p(h, 'LaneDealStep') == 0 and not p(r, 'LaneDealPending'), 'Finishing the deal clears it')
    check(call(h, 'ObstacleModalOpen'), 'The obstacle card modal comes back')
    check(call(h, 'ArrowVisible'), 'The shop arrow comes back')

    kept = sorted(p(r, 'LaneSet'))
    call(r, 'ShuffleLanes')
    check(sorted(p(r, 'Multipliers')) == kept and len(kept) == 9, 'The changed set survives the next shuffle')
    lane = list(p(r, 'Multipliers')).index(good)
    check(call(r, 'ScoreBall', 0, lane) == 100 * good // 2, f'Scoring uses the new x{good/2:g} pocket')
    yield

def finish(ok, msg):
    global done
    done = True
    (report_dir / 'lane_deal_test.json').write_text(json.dumps({'passed': ok, 'message': msg, 'checks': checks}, ensure_ascii=False, indent=2), encoding='utf8')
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
                except StopIteration: finish(True, 'All lane deal checks passed')
                return
        if time.monotonic() > deadline: raise TimeoutError('PIE startup timed out')
    except Exception:
        finish(False, traceback.format_exc())
level.load_level('/Game/Bumpit/Maps/BumpitCell')
handle = u.register_slate_post_tick_callback(tick)
level.editor_request_begin_play()
