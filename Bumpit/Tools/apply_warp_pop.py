"""Bumpit_test only (2026-12-13). Safe to rerun. Run with the editor closed, after apply_warp_limit.py:
UnrealEditor-Cmd.exe Bumpit.uproject -run=pythonscript -script=<this file> -unattended -nullrhi -culture=en

Warp bumpers, once the shot's shared warps are used up (WarpUses = WarpMax, every warp bumper white):
each warp bumper can be hit once more. That hit still bounces the ball (ReflectBumper runs before ApplyGimmick),
then the bumper pops (shock ring + S_45_Remove) and is gone from the board for good
(SetObstacle Index 0 and HUD.CellTypes[Index] = 0, as the copy tile does).
The hit bumper is the warp cell (type 7) whose hex centre is nearest the ball, within WARP_POP_RANGE cm.
The shared count itself is unchanged: WarpMax (10) warps per shot over all warp bumpers, reset at each launch.
"""
import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(__file__).parent))
helper = {}
source = (Path(__file__).parent / 'apply_gimmicks.py').read_text(encoding='utf-8-sig')
exec(compile(source.split('with toolset_registry.tool_raising_exceptions():')[0], '<gimmick helpers>', 'exec'), helper)
BT, fn, addvars = helper['BT'], helper['function'], helper['add_variables']

ROOT = '/Game/Bumpit/Blueprints/'
TABLE, HUD, RULES = (u.load_asset(ROOT + n) for n in ('BP_PinballTable', 'BP_BumpitHUD', 'BP_RoundRules'))
helper['BPS'].update(table=TABLE, hud=HUD, rules=RULES)
SND = '/Game/Bumpit/Audio/Workshop/'
WARP_TYPE = 7
WARP_POP_RANGE = 70.0
CELLS = '(|GetCellTypes :self (|GetHud :self (|GetActiveRules)))'

with helper['toolset_registry'].tool_raising_exceptions():
    addvars(TABLE, [('WarpPopBest', 'int', None), ('WarpPopDist', 'float', None)], 'Gimmicks')
    BT.compile_blueprint(TABLE)
    fn(TABLE, 'PopWarpAt', [('TargetBall', u.PrimitiveComponent)], f'''
(fn PopWarpAt (TargetBall)
  (bind here (Math|Transform|InverseTransformLocation (Transformation|GetActorTransform) (Transformation|GetWorldLocation TargetBall)))
  (|SetWarpPopBest -1)
  (|SetWarpPopDist 100000.0)
  (for i (range 48)
    (if (== (Utilities|Array|Get(acopy) {CELLS} i) {WARP_TYPE})
      (bind c (|HexCenter :Index i))
      (bind d (Math|Vector|Distance(Vector) (Math|Vector|MakeVector (.x c) (.y c) 0.0) (Math|Vector|MakeVector (.x here) (.y here) 0.0)))
      (if (< d (|GetWarpPopDist))
        (|SetWarpPopDist d)
        (|SetWarpPopBest i))))
  (if (and (>= (|GetWarpPopBest) 0) (< (|GetWarpPopDist) {WARP_POP_RANGE}))
    (|ImpactFXAt :Kind 4 :Where (Math|Transform|TransformLocation (Transformation|GetActorTransform) (|HexCenter :Index (|GetWarpPopBest))) :Normal (Transformation|GetActorUpVector))
    (Audio|PlaySound2D "{SND}S_45_Remove.S_45_Remove" 0.9)
    (|SetObstacle :Index (|GetWarpPopBest) :Type 0)
    (Utilities|Array|SetArrayElem {CELLS} (|GetWarpPopBest) 0 false)))''')
    BT.compile_blueprint(TABLE)
    # apply_warp_limit.py's ApplyGimmick, with the spent-warp pop
    fn(TABLE, 'ApplyGimmick', [], f'''
(fn ApplyGimmick (Comp TargetBall Split)
  (bind now (Utilities|Time|GetGameTimeInSeconds))
  (if (> (- now (|GetLastGimmickTime)) 0.1)
    (if (Components|ComponentHasTag Comp "Blast")
      (|SetLastGimmickTime now)
      (Audio|PlaySound2D "{SND}S_14_Blast.S_14_Blast" 0.85)
      (Physics|SetPhysicsLinearVelocity TargetBall (* (Physics|GetPhysicsLinearVelocity TargetBall) (|GetBlastBoost)) false))
    (if (Components|ComponentHasTag Comp "Gold")
      (|SetLastGimmickTime now)
      (Audio|PlaySound2D "{SND}S_15_Gold.S_15_Gold" 0.85)
      (if Split
        (|SetSplitHits (+ (|GetSplitHits) (|GetGoldHits)))
        (else
          (|SetHits (+ (|GetHits) (|GetGoldHits))))))
    (if (Components|ComponentHasTag Comp "Warp")
      (|SetLastGimmickTime now)
      (if (< (|GetWarpUses) (|GetWarpMax))
        (|SetWarpUses (+ (|GetWarpUses) 1))
        (|UpdateWarpColor)
        (Audio|PlaySound2D "{SND}S_16_Warp.S_16_Warp" 0.85)
        (Transformation|SetWorldLocation TargetBall (Math|Transform|TransformLocation (Transformation|GetActorTransform) (Math|Vector|MakeVector 300.0 (Math|Random|RandomFloatInRange -220.0 220.0) 12.0)) false true)
        (|ImpactFXAt :Kind 6 :Where (Transformation|GetWorldLocation TargetBall) :Normal (Transformation|GetActorForwardVector))
        (else
          (|PopWarpAt :TargetBall TargetBall))))))''')
    BT.compile_blueprint(TABLE, warnings_as_errors=True)
    assert u.EditorAssetLibrary.save_loaded_asset(TABLE, False)
u.log('BUMPIT_WARP_POP_APPLIED')
