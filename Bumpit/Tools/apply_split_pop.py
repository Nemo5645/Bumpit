"""Bumpit_test only (2026-12-13). Safe to rerun. Run with the editor closed:
UnrealEditor-Cmd.exe Bumpit.uproject -run=pythonscript -script=<this file> -unattended -nullrhi -culture=en

Split ball, reworked:
1. The split-off ball never reaches a goal. It pops (shock-ring FX + S_21_CopySpent) as soon as
     - it drops below the hex grid (table X < SplitPopX = bottom row centre -157.9 - hex radius 42.1 = -200 cm), or
     - the main ball drops below that line first (outside the launch lane, local Y < 280 as in MaybeSplit:
       a main ball back in the lane gets tilted out, it is not done), or the main ball is already done.
   BP_PinballTable.SplitPopCheck runs at the start of CheckBall (after RescueSplitBall) and calls PopSplit, which
   marks it done, so CheckBall's own split poll (and its pocket sound) is skipped.
2. Its bumper points are scored with the main ball's goal: HUD.Settle's second ScoreBall now takes Settle's Lane
   (the main ball's) instead of SplitLane, which stays -1 for a popped ball.
3. It looks like a ghost of the ball: M_SplitGhost, translucent light red (opacity 0.65, a little glow), set by
   MaybeSplit instead of MI_Ball_Demolition.
"""
import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(__file__).parent))
helper = {}
source = (Path(__file__).parent / 'apply_gimmicks.py').read_text(encoding='utf-8-sig')
exec(compile(source.split('with toolset_registry.tool_raising_exceptions():')[0], '<gimmick helpers>', 'exec'), helper)
BT, fn, insert_call, addvars = helper['BT'], helper['function'], helper['insert_call'], helper['add_variables']
from blueprint_graph import Graph, put

ROOT = '/Game/Bumpit/Blueprints/'
TABLE, HUD, RULES = (u.load_asset(ROOT + n) for n in ('BP_PinballTable', 'BP_BumpitHUD', 'BP_RoundRules'))
helper['BPS'].update(table=TABLE, hud=HUD, rules=RULES)
EAL, MEL = u.EditorAssetLibrary, u.MaterialEditingLibrary

MAT_DIR, MAT_NAME = '/Game/Bumpit/Materials', 'M_SplitGhost'
OLD_MAT = '/Game/Bumpit/Materials/MI_Ball_Demolition.MI_Ball_Demolition'
NEW_MAT = f'{MAT_DIR}/{MAT_NAME}.{MAT_NAME}'
COLOR, OPACITY, GLOW = (1.0, 0.42, 0.42), 0.65, 0.35
POP_X = -157.909489 - 63.16 / 1.5   # bottom hex row centre minus the hex radius (pointy top: row step = 1.5 r)
POP_SOUND = '/Game/Bumpit/Audio/Workshop/S_21_CopySpent.S_21_CopySpent'
POP_FX_KIND = 4                     # BP_ImpactFX kind of the blast bumper: the thick shock ring


def ghost_material():
    path = f'{MAT_DIR}/{MAT_NAME}'
    if EAL.does_asset_exist(path):  # rebuilt in place: MaybeSplit already points at it
        mat = u.load_asset(path)
        MEL.delete_all_material_expressions(mat)
    else:
        mat = u.AssetToolsHelpers.get_asset_tools().create_asset(MAT_NAME, MAT_DIR, u.Material, u.MaterialFactoryNew())
    mat.set_editor_property('blend_mode', u.BlendMode.BLEND_TRANSLUCENT)
    color = MEL.create_material_expression(mat, u.MaterialExpressionVectorParameter, -600, -100)
    color.set_editor_property('parameter_name', 'Color')
    color.set_editor_property('default_value', u.LinearColor(*COLOR, 1.0))
    opacity = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -600, 200)
    opacity.set_editor_property('parameter_name', 'Opacity')
    opacity.set_editor_property('default_value', OPACITY)
    glow = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -600, 60)
    glow.set_editor_property('parameter_name', 'Glow')
    glow.set_editor_property('default_value', GLOW)
    emissive = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -300, 20)
    rough = MEL.create_material_expression(mat, u.MaterialExpressionConstant, -300, 120)
    rough.set_editor_property('r', 0.35)
    assert MEL.connect_material_property(color, '', u.MaterialProperty.MP_BASE_COLOR)
    assert MEL.connect_material_expressions(color, '', emissive, 'A')
    assert MEL.connect_material_expressions(glow, '', emissive, 'B')
    assert MEL.connect_material_property(emissive, '', u.MaterialProperty.MP_EMISSIVE_COLOR)
    assert MEL.connect_material_property(rough, '', u.MaterialProperty.MP_ROUGHNESS)
    assert MEL.connect_material_property(opacity, '', u.MaterialProperty.MP_OPACITY)
    MEL.recompile_material(mat)
    assert EAL.save_loaded_asset(mat, False)


with helper['toolset_registry'].tool_raising_exceptions():
    # 3. the ghost look
    ghost_material()
    swapped = 0
    for node in BT.find_nodes(BT.get_graph(TABLE, 'MaybeSplit')):
        for p in BT._get_node_info(node).input_pins:
            if p.name == 'Material' and p.value in (OLD_MAT, NEW_MAT):
                BT.set_pin_value(p.pin_id, NEW_MAT)
                swapped += 1
    assert swapped == 1, swapped

    # 1. popping
    addvars(TABLE, [('SplitPopX', 'float', None)], 'Split Ball')
    BT.compile_blueprint(TABLE)
    u.get_default_object(TABLE.generated_class()).set_editor_property('SplitPopX', POP_X)
    fn(TABLE, 'PopSplit', [], f'''
(fn PopSplit ()
  (|SetSplitDone true)
  (|SetSplitLane -1)
  (|ImpactFXAt :Kind {POP_FX_KIND} :Where (Transformation|GetWorldLocation (|GetSplitBall)) :Normal (Transformation|GetActorUpVector))
  (Audio|PlaySound2D :Sound "{POP_SOUND}" :VolumeMultiplier 0.9)
  (|StopCopyBall :Target (|GetSplitBall)))''')
    BT.compile_blueprint(TABLE)
    fn(TABLE, 'SplitPopCheck', [], '''
(fn SplitPopCheck ()
  (if (and (|GetSplitSpawned) (not (|GetSplitDone)))
    (bind (sx sy sz) (Math|Vector|BreakVector (Math|Transform|InverseTransformLocation (Transformation|GetActorTransform) (Transformation|GetWorldLocation (|GetSplitBall)))))
    (bind (px py pz) (Math|Vector|BreakVector (Math|Transform|InverseTransformLocation (Transformation|GetActorTransform) (Transformation|GetWorldLocation (|GetBall)))))
    (if (or (|GetPrimaryDone) (or (< sx (|GetSplitPopX)) (and (< px (|GetSplitPopX)) (< py 280.0))))
      (|PopSplit))))''')
    BT.compile_blueprint(TABLE)
    insert_call(TABLE, 'CheckBall', lambda i: i.type_id == '|RescueSplitBall', 'SplitPopCheck')
    BT.compile_blueprint(TABLE, warnings_as_errors=True)

    # 2. split points go with the main ball's goal
    g = Graph(HUD, 'Settle')
    for node in BT.find_nodes(g.g):
        info = BT._get_node_info(node)
        if info.type_id == '|ScoreBall':
            lane = next(p for p in info.input_pins if p.name == 'Lane')
            if [BT._get_node_info(c.node).type_id for c in lane.connected_pins] == ['|GetSplitLane']:
                put(BT._resolve_pin(lane.pin_id), g.arg('Lane'))
    lanes = []
    for node in BT.find_nodes(g.g):
        info = BT._get_node_info(node)
        if info.type_id == '|ScoreBall':
            lanes += [BT._get_node_info(c.node).type_id for p in info.input_pins if p.name == 'Lane' for c in p.connected_pins]
    assert '|GetSplitLane' not in lanes and len(lanes) >= 2, lanes
    BT.compile_blueprint(HUD, warnings_as_errors=True)

    for bp in (TABLE, HUD):
        assert EAL.save_loaded_asset(bp, False), bp.get_name()
u.log('BUMPIT_SPLIT_POP_APPLIED')
