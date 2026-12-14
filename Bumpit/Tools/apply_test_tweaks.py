"""Bumpit_test only (2026-12-13). Safe to run repeatedly. Run with the editor closed:
UnrealEditor-Cmd.exe Bumpit.uproject -run=pythonscript -script=<this file> -unattended -nullrhi -culture=en

1. Shop arrow on the table screen is hidden once the stage's first ball is launched (RoundRules.StageStarted).
2. Ball speed: every 30 s a ball is in flight the game steps up 0.2x (global time dilation 1 + 0.2 x whole 30 s
   steps: 30 s 1.2x, 1 min 1.4x, ... up to BallSpeedMax 5x at 10 min), back to 1x when the ball is done. Physics substepping (DefaultEngine.ini) keeps the
   physics step at 1/60 s however fast it runs.
3. Combo shake follows the speed: at 1x the team values (tiers 1-4 start at combo 5/10/20/50, +0.06 per hit, max 1.5);
   at N x speed tiers 1-4 start N times later (2x: 10/20/40/100; tier 0 still at combo 1) and the shake scale,
   its per-hit growth and its max are divided by N, so the screen shakes about as much per real second.
4. Launch-lane gate never closes (ShouldCloseGate returns false, SetGate always opens it, and the EventGraph
   branch that closed it with the S_07_Gate clank is off): a ball that rolls back in is tilted out.
5. Magnet radius 5% smaller: 130 -> 123.5 cm.
6. Door knocking: BP_CellDoor.KnockSound (empty until the sound is made) plays at the door, again and again, while
   a goal-multiplier deal note is waiting (HUD.LaneDealReady); it stops when the deal is opened or passed.
"""
import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(__file__).parent))
helper = {}
source = (Path(__file__).parent / 'apply_gimmicks.py').read_text(encoding='utf-8-sig')
exec(compile(source.split('with toolset_registry.tool_raising_exceptions():')[0], '<gimmick helpers>', 'exec'), helper)
BT, fn, rebuild, insert_call, addvars, is_entry = (helper[k] for k in (
    'BT', 'function', 'rebuild_returning', 'insert_call', 'add_variables', 'is_entry'))

ROOT = '/Game/Bumpit/Blueprints/'
TABLE, HUD, RULES, DOOR = (u.load_asset(ROOT + n) for n in ('BP_PinballTable', 'BP_BumpitHUD', 'BP_RoundRules', 'BP_CellDoor'))
helper['BPS'].update(table=TABLE, hud=HUD, rules=RULES, door=DOOR)

SPEED_STEP, SPEED_EVERY, SPEED_MAX = 0.2, 30.0, 5.0
SHAKE_TIERS, SHAKE_GROWTH, SHAKE_MAX = [1, 5, 10, 20, 50], 0.06, 1.2  # 1.5 -> 1.2: apply_feedback_fixes.py
MAGNET_RADIUS = 130.0 * 0.95


def set_default(bp, name, value):
    BT.compile_blueprint(bp)
    u.get_default_object(bp.generated_class()).set_editor_property(name, value)


with helper['toolset_registry'].tool_raising_exceptions():
    # 1. shop arrow
    rebuild(HUD, 'ArrowVisible', '''
(fn ArrowVisible ()
  (if (or (!= (|GetPhase) 0) (> (|GetLaneDealStep) 0))
    (return false)
    (else
      (return (or (== (|GetStation) 2) (not (or (|IsBoardLocked :self (|GetRules)) (|GetStageStarted :self (|GetRules)))))))))''')

    # 2. ball speed
    addvars(HUD, [('BallFlightSeconds', 'float', None), ('BallSpeedStep', 'float', None), ('BallSpeedEvery', 'float', None),
                  ('BallSpeedMax', 'float', None)], 'Ball Speed')
    set_default(HUD, 'BallSpeedStep', SPEED_STEP)
    set_default(HUD, 'BallSpeedEvery', SPEED_EVERY)
    set_default(HUD, 'BallSpeedMax', SPEED_MAX)
    fn(HUD, 'TickBallSpeed', [], '''
(fn TickBallSpeed ()
  (if (and (== (|GetPhase) 1) (not (Game|IsGamePaused)))
    ; real seconds: the world delta is already sped up by the dilation
    (|SetBallFlightSeconds (+ (|GetBallFlightSeconds) (/ (Utilities|Time|GetWorldDeltaSeconds) (Math|Float|Max(Float) 0.01 (Utilities|Time|GetGlobalTimeDilation)))))
    (elif (!= (|GetPhase) 1)
      (|SetBallFlightSeconds 0.0)))
  ; whole steps only: floor(x) = x - (x % 1)
  (bind x (/ (|GetBallFlightSeconds) (Math|Float|Max(Float) 1.0 (|GetBallSpeedEvery))))
  (bind want (Math|Float|Min(Float) (|GetBallSpeedMax) (+ 1.0 (* (|GetBallSpeedStep) (- x (Math|Float|%(Float) x 1.0))))))
  (if (> (Math|Float|Absolute(Float) (- want (Utilities|Time|GetGlobalTimeDilation))) 0.001)
    (Utilities|Time|SetGlobalTimeDilation want)))''')
    BT.compile_blueprint(HUD)
    insert_call(HUD, 'UpdateBoard', is_entry, 'TickBallSpeed')
    if 'BallSpeedPerMinute' in [str(v) for v in BT.list_variables(HUD)]:  # the per-minute version
        BT.remove_variable(HUD, 'BallSpeedPerMinute')
    BT.compile_blueprint(HUD, warnings_as_errors=True)

    # 3. shake, 5. magnet
    set_default(TABLE, 'ShakeTierStarts', SHAKE_TIERS)
    set_default(TABLE, 'ShakeComboGrowth', SHAKE_GROWTH)
    set_default(TABLE, 'ShakeMaxScale', SHAKE_MAX)
    set_default(TABLE, 'MagnetRadius', MAGNET_RADIUS)

    shake_classes = [ROOT + n + '.' + n + '_C' for n in ('BP_BumperCameraShake', 'BP_BumperCameraShake_T1',
                     'BP_BumperCameraShake_T2', 'BP_BumperCameraShake_T3', 'BP_BumperCameraShake_T4')]
    cases = '\n'.join(f'    (:{i} (CameraShakes|StartCameraShake :self cam :ShakeClass "{c}" :Scale (|GetShakeScaleNow)))'
                      for i, c in enumerate(shake_classes))
    fn(TABLE, 'BumperShake', [], '''
(fn BumperShake ()
  (bind combo (Math|Conversions|ToFloat(Integer) (|GetBumperComboCount)))
  (bind speed (Math|Float|Max(Float) 1.0 (Utilities|Time|GetGlobalTimeDilation)))
  ; tiers past the first start later the faster the game runs
  (|SetShakeTierNow 0)
  (for i (range (Utilities|Array|Length (|GetShakeTierStarts)))
    (if (>= combo (* (Math|Conversions|ToFloat(Integer) (Utilities|Array|Get(acopy) (|GetShakeTierStarts) i)) (select (> i 0) speed 1.0)))
      (|SetShakeTierNow i)))
  (bind first (* (Math|Conversions|ToFloat(Integer) (Utilities|Array|Get(acopy) (|GetShakeTierStarts) (|GetShakeTierNow))) (select (> (|GetShakeTierNow) 0) speed 1.0)))
  ; and shake less: scale, growth and max all divided by the speed
  (|SetShakeScaleNow (/ (Math|Float|Min(Float) (|GetShakeMaxScale) (+ 1.0 (* (|GetShakeComboGrowth) (- combo first)))) speed))
  (|SetShakeLightNow (* (|GetFlashBase) (+ 1.0 (* (|GetFlashGrowth) (Math|Float|Min(Float) (|GetFlashMaxCombo) combo)))))
  (bind cam (Game|GetPlayerCameraManager :PlayerIndex 0))
  (switch int (|GetShakeTierNow)
''' + cases + '))')
    BT.compile_blueprint(TABLE)

    # 4. launch-lane gate
    rebuild(TABLE, 'ShouldCloseGate', '(fn ShouldCloseGate () (return false))')
    # the EventGraph closes it itself: "ball past the lane and gate not solid -> SetGate(true) + S_07_Gate clank".
    # With the gate always open that held every frame and clanked non-stop, so that branch's condition is now false.
    graph = BT.get_graph(TABLE, 'EventGraph')
    infos = helper['infos_of'](graph)
    gates = [i for i in infos if i.type_id == 'Utilities|FlowControl|Branch'
             and any(BT._get_node_info(c.node).type_id == '|SetGate' for c in helper['pin'](i, 'then').connected_pins)]
    assert len(gates) == 1, len(gates)
    cond = helper['pin'](gates[0], 'Condition')
    BT._resolve_pin(cond.pin_id).break_pin_links()
    BT.set_pin_value(cond.pin_id, 'false')
    # and SetGate keeps the gate open whatever it is asked
    fn(TABLE, 'SetGate', [], '''
(fn SetGate (Closed)
  (Rendering|SetVisibility (|GetLaunchGate) :bNewVisibility false)
  (Collision|SetCollisionEnabled (|GetLaunchGate) :NewType "NoCollision"))''')
    BT.compile_blueprint(TABLE, warnings_as_errors=True)

    # 6. door knocking
    addvars(DOOR, [('KnockSound', u.SoundBase, None), ('KnockAudio', u.AudioComponent, None),
                   ('KnockVolume', 'float', None)], 'Knock')
    set_default(DOOR, 'KnockVolume', 1.0)
    fn(DOOR, 'TickKnock', [], '''
(fn TickKnock ()
  (Utilities|IsValid (|GetHud)
    (:"Is Valid"
      (if (|LaneDealReady :self (|GetHud))
        (Utilities|IsValid (|GetKnockSound)
          (:"Is Valid"
            (Utilities|IsValid (|GetKnockAudio)
              (:"Is Valid"
                (if (not (Audio|Components|Audio|IsPlaying (|GetKnockAudio)))
                  (Audio|Components|Audio|Play (|GetKnockAudio))))
              (:"Is Not Valid"
                (|SetKnockAudio (Audio|SpawnSoundatLocation :Sound (|GetKnockSound) :Location (Transformation|GetActorLocation) :VolumeMultiplier (|GetKnockVolume) :bAutoDestroy false))))))
        (else
          (Utilities|IsValid (|GetKnockAudio)
            (:"Is Valid"
              (if (Audio|Components|Audio|IsPlaying (|GetKnockAudio))
                (Audio|Components|Audio|Stop (|GetKnockAudio))))))))))''')
    BT.compile_blueprint(DOOR)
    insert_call(DOOR, 'TickDoor', lambda i: i.type_id == '|DoorRun', 'TickKnock')
    BT.compile_blueprint(DOOR, warnings_as_errors=True)

    for bp in (HUD, TABLE, DOOR):
        assert u.EditorAssetLibrary.save_loaded_asset(bp, False), bp.get_name()

    # magnet arcs (visual) follow the radius if they keep their own copy
    arcs = u.load_asset('/Game/Bumpit/FX/BP_MagnetArcs')
    if arcs:
        cdo = u.get_default_object(arcs.generated_class())
        for name in [str(v) for v in BT.list_variables(arcs)]:
            if 'radius' in name.lower() or 'range' in name.lower():
                u.log(f'BUMPIT_TEST_ARCS {name} = {cdo.get_editor_property(name)}')
u.log('BUMPIT_TEST_TWEAKS_APPLIED')
