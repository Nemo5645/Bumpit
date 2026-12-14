"""Bumpit_test only (2026-12-13). Safe to rerun. Replaces apply_rail_tilt.py (don't run that one any more).
Run with the editor closed:
UnrealEditor-Cmd.exe Bumpit.uproject -run=pythonscript -script=<this file> -unattended -nullrhi -culture=en

A ball that comes back into the launch lane after the launch:
1. RoundRules.OnBallStalled's lane check (ball Y >= LaunchRailY) is wired again, but its lane side (the RailKick
   shove + S_08 sound) is cut off, so a ball resting in the lane gets neither the old free kick nor a tilt.
2. Once it has sat still in the lane for LaneRelaunchDelay (3 s, real time) it is launched again by itself, at a
   random power between RELAUNCH_POWER (0.5 - 0.6), the way the first launch goes (BP_PinballTable.RelaunchBall:
   ArmLaunchPower + the plunger shot from the lane bottom, then ApplyLaunchPower's cover and corner ride).
   Score, hits, combo, the split ball and the warp count of the shot are kept; no ball is used up.
   HUD.TickLaneRelaunch runs at the start of UpdateBoard.
"""
import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(__file__).parent))
helper = {}
source = (Path(__file__).parent / 'apply_gimmicks.py').read_text(encoding='utf-8-sig')
exec(compile(source.split('with toolset_registry.tool_raising_exceptions():')[0], '<gimmick helpers>', 'exec'), helper)
BT, fn, addvars, insert_call, is_entry, pin, infos_of = (helper[k] for k in (
    'BT', 'function', 'add_variables', 'insert_call', 'is_entry', 'pin', 'infos_of'))

ROOT = '/Game/Bumpit/Blueprints/'
TABLE, HUD, RULES = (u.load_asset(ROOT + n) for n in ('BP_PinballTable', 'BP_BumpitHUD', 'BP_RoundRules'))
helper['BPS'].update(table=TABLE, hud=HUD, rules=RULES)
DELAY = 3.0
RELAUNCH_POWER = (0.5, 0.6)
STILL_SPEED = 15.0  # cm/s
LANE_START = (-269.0, 356.0, 10.0)  # ResetBall's spot at the bottom of the lane
PLUNGER = '/Game/Bumpit/Audio/Workshop/S_02_Plunger.S_02_Plunger'


def upstream_types(info, depth=4):
    seen, todo = [], [(info, 0)]
    while todo:
        i, d = todo.pop()
        for p in i.input_pins:
            if p.type_id == 'Exec' or d >= depth:
                continue
            for c in p.connected_pins:
                ci = BT._get_node_info(c.node)
                seen.append(ci.type_id)
                todo.append((ci, d + 1))
    return seen


with helper['toolset_registry'].tool_raising_exceptions():
    # 1. lane stall: no kick, no tilt
    infos = infos_of(BT.get_graph(RULES, 'OnBallStalled'))
    compare = [i for i in infos if i.type_id == 'Math|Float|float>=float' and '|GetLaunchRailY' in upstream_types(i, 1)]
    assert len(compare) == 1, len(compare)
    kick = [i for i in infos if i.type_id == 'Physics|SetPhysicsLinearVelocity' and '|GetRailKick' in upstream_types(i)]
    assert len(kick) == 1, len(kick)
    rail_branch = None
    for i in infos:
        if i.type_id == 'Utilities|FlowControl|Branch' and any(
                BT._get_node_info(c.node).type_id == '|SetStallKicks' for side in ('then', 'else') for c in pin(i, side).connected_pins):
            rail_branch = i
    assert rail_branch is not None
    cond = pin(rail_branch, 'Condition')
    if not cond.connected_pins:
        BT.connect_pins(pin(compare[0], 'ReturnValue').pin_id, cond.pin_id)
    # whichever branch side led to the shove now leads nowhere
    BT._resolve_pin(pin(kick[0], 'execute').pin_id).break_pin_links()
    BT.compile_blueprint(RULES, warnings_as_errors=True)

    # 2. relaunch
    fn(TABLE, 'RelaunchBall', [('Power', 'float')], f'''
(fn RelaunchBall (Power)
  (|ArmLaunchPower :Power Power)
  ; a simulating ball is detached from the table, so its 'relative' location is world space: place it in table space
  (Transformation|SetWorldLocation (|GetBall) (Math|Transform|TransformLocation (Transformation|GetActorTransform) (Math|Vector|MakeVector {LANE_START[0]} {LANE_START[1]} {LANE_START[2]})) false true)
  (Physics|SetPhysicsAngularVelocityInDegrees (|GetBall) (Math|Vector|MakeVector 0.0 0.0 0.0) false)
  (Physics|SetSimulatePhysics (|GetBall) true)
  (|SetIncomingVelocity (Math|Transform|TransformDirection (Transformation|GetActorTransform) (Math|Vector|MakeVector (|GetLaneSpeedNow) 0.0 0.0)))
  (Physics|SetPhysicsLinearVelocity (|GetBall) (|GetIncomingVelocity) false)
  (Audio|PlaySound2D "{PLUNGER}" 0.85))''')
    BT.compile_blueprint(TABLE, warnings_as_errors=True)

    addvars(HUD, [('LaneStillSeconds', 'float', None), ('LaneCharging', 'bool', None), ('LaneReadyShown', 'bool', None),
                  ('LaneRelaunchDelay', 'float', None)], 'Lane Relaunch')
    BT.compile_blueprint(HUD)
    u.get_default_object(HUD.generated_class()).set_editor_property('LaneRelaunchDelay', DELAY)
    fn(HUD, 'TickLaneRelaunch', [], f'''
(fn TickLaneRelaunch ()
  (bind ball (|GetBall :self (|GetTable)))
  (bind here (Math|Transform|InverseTransformLocation (Transformation|GetActorTransform :self (|GetTable)) (Transformation|GetWorldLocation ball)))
  (bind inlane (and (== (|GetPhase) 1) (>= (.y here) (|GetLaunchRailY :self (|GetRules)))))
  ; real seconds, as TickBallSpeed counts them
  (bind dt (/ (Utilities|Time|GetWorldDeltaSeconds) (Math|Float|Max(Float) 0.01 (Utilities|Time|GetGlobalTimeDilation))))
  (if (and inlane (< (Math|Vector|VectorLength (Physics|GetPhysicsLinearVelocity ball)) {STILL_SPEED}))
    (|SetLaneStillSeconds (+ (|GetLaneStillSeconds) dt))
    (else
      (|SetLaneStillSeconds 0.0)))
  (if (and inlane (>= (|GetLaneStillSeconds) (|GetLaneRelaunchDelay)))
    (|SetLaneStillSeconds 0.0)
    (|RelaunchBall :self (|GetTable) :Power (Math|Random|RandomFloatInRange {RELAUNCH_POWER[0]} {RELAUNCH_POWER[1]}))))''')
    BT.compile_blueprint(HUD)
    insert_call(HUD, 'UpdateBoard', is_entry, 'TickLaneRelaunch')
    BT.compile_blueprint(HUD, warnings_as_errors=True)

    for bp in (RULES, TABLE, HUD):
        assert u.EditorAssetLibrary.save_loaded_asset(bp, False), bp.get_name()
u.log('BUMPIT_LANE_RELAUNCH_APPLIED')
