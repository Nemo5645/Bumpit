"""Warp bumpers warp at most WARP_MAX times per shot, all warp bumpers together (2026-12-10). Safe to rerun.
Run with the editor closed:
UnrealEditor-Cmd.exe Bumpit.uproject -run=pythonscript -script=<this file> -unattended -nullrhi -culture=en

User: a warp bumper could throw the ball back to the top forever, so the shot never ended.
  - BP_PinballTable.WarpUses counts warps of both balls on every warp bumper; at WarpMax the warp bumpers only
    bounce (ApplyGimmick skips the warp).
  - Each warp fades the warp bumpers' colour from purple to white (UpdateWarpColor, a dynamic material on the
    WarpBumpers instanced mesh, "Color" of M_BumpitMood); white = used up.
  - Launch resets the count and the colour for the next shot.
"""
from pathlib import Path
import unreal as u

helper = {}
source = (Path(__file__).parent / 'apply_gimmicks.py').read_text(encoding='utf-8-sig')
exec(compile(source.split('with toolset_registry.tool_raising_exceptions():')[0], '<gimmick helpers>', 'exec'), helper)
B = helper['BT']
fn, insert_call, addvars = helper['function'], helper['insert_call'], helper['add_variables']

TABLE = u.load_asset('/Game/Bumpit/Blueprints/BP_PinballTable')
WARP_MAX = 10
PURPLE = (0.62, 0.22, 0.95)  # apply_gimmicks.py's warp colour; it fades to white (1, 1, 1)
SND = '/Game/Bumpit/Audio/Workshop/'

with helper['toolset_registry'].tool_raising_exceptions():
    addvars(TABLE, [('WarpUses', 'int', None), ('WarpMax', 'int', None)], 'Gimmicks')
    B.compile_blueprint(TABLE)
    B.get_default_object(TABLE).set_editor_property('WarpMax', WARP_MAX)

    a = '(/ (* (|GetWarpUses) 1.0) (|GetWarpMax))'
    rgb = ' '.join(f'(+ {c} (* {1 - c:.2f} {a}))' for c in PURPLE)
    fn(TABLE, 'UpdateWarpColor', [], f'''
(fn UpdateWarpColor ()
  ; the component makes (once) and sets its own dynamic materials
  (Rendering|Material|SetVectorParameterValueonMaterials :self (|GetWarpBumpers) :ParameterName "Color" :ParameterValue (Math|Vector|MakeVector {rgb})))''')
    B.compile_blueprint(TABLE)
    fn(TABLE, 'ResetWarps', [], '''
(fn ResetWarps ()
  (|SetWarpUses 0)
  (|UpdateWarpColor))''')
    B.compile_blueprint(TABLE)
    # main's ApplyGimmick (apply_gimmicks.py + the sounds and FX added since), with the warp limited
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
    (if (and (Components|ComponentHasTag Comp "Warp") (< (|GetWarpUses) (|GetWarpMax)))
      (|SetLastGimmickTime now)
      (|SetWarpUses (+ (|GetWarpUses) 1))
      (|UpdateWarpColor)
      (Audio|PlaySound2D "{SND}S_16_Warp.S_16_Warp" 0.85)
      (Transformation|SetWorldLocation TargetBall (Math|Transform|TransformLocation (Transformation|GetActorTransform) (Math|Vector|MakeVector 300.0 (Math|Random|RandomFloatInRange -220.0 220.0) 12.0)) false true)
      (|ImpactFXAt :Kind 6 :Where (Transformation|GetWorldLocation TargetBall) :Normal (Transformation|GetActorForwardVector)))))''')
    B.compile_blueprint(TABLE, warnings_as_errors=True)
    insert_call(TABLE, 'Launch', lambda i: i.type_id == '|ResetActionRound', 'ResetWarps')
    B.compile_blueprint(TABLE, warnings_as_errors=True)

assert u.EditorAssetLibrary.save_loaded_asset(TABLE, False)
u.log('BUMPIT_WARP_LIMIT_APPLIED')
