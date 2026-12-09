"""Placement ghost and take-back of fresh placements (2026-12-09). Safe to run repeatedly.
Run with the editor closed (-culture=en matters: the Blueprint text tools need English node names):
UnrealEditor-Cmd.exe Bumpit.uproject -run=pythonscript -script=<this file> -unattended -nullrhi -culture=en

  - Ghost: at the table before launch, the hex under the mouse shows the selected obstacle in grey when it could be
    placed there (owned, free choice done, empty cell). BP_PinballTable.PlaceGhost is one grey mesh under
    RoundBumpers; ShowPlaceGhost(Index, Type) moves it (Type 0 hides it). BP_BumpitHUD.UpdatePlaceGhost runs first
    in UpdateBoard every frame and only calls the table when the cell or type changes.
  - Take-back: a piece placed this round (FreshCells) goes back to the inventory, free, on either click, until the
    ball is launched. UpdatePlaceGhost empties FreshCells as soon as Phase leaves 0, so older pieces stay fixed
    (paid right-click removal is unchanged).
BP_BumpitHUD.EditCell is rewritten from apply_coin_removal.py's version plus the take-back branch.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from blueprint_graph import *

helper = {}
exec(compile((Path(__file__).parent / 'apply_gimmicks.py').read_text(encoding='utf-8-sig').split('with toolset_registry.tool_raising_exceptions():')[0], '<gimmick_helpers>', 'exec'), helper)
TABLE = u.load_asset(ROOT + 'BP_PinballTable')
helper['BPS'].update(table=TABLE, hud=HUD, rules=RULES)
error_scope = helper['toolset_registry'].tool_raising_exceptions(); error_scope.__enter__()
fn, addvars, subobjects = helper['function'], helper['add_variables'], helper['subobjects']
CT = helper['ContainerType']

GHOST_COLOUR, GHOST_GLOW = (0.42, 0.42, 0.44), 0.25
LOCKED = '"/Game/Bumpit/Audio/Workshop/S_47_Locked.S_47_Locked"'
REMOVE = '"/Game/Bumpit/Audio/Workshop/S_45_Remove.S_45_Remove"'
PLACE = '"/Game/Bumpit/Audio/Workshop/S_44_Place.S_44_Place"'

native = {
    'Native|SetMesh': '/Script/Engine.StaticMeshComponent:SetStaticMesh',
    'Native|SetRelative': '/Script/Engine.SceneComponent:K2_SetRelativeTransform',
    'Native|SetVisibility': '/Script/Engine.SceneComponent:SetVisibility',
}
old_factory = helper['make_node']
def factory(graph, type_id, pos, declaring_class=None):
    if type_id in native:
        n = u.BlueprintGraphEditor.get_graph_editor(graph).add_call_function_node(native[type_id]); n.set_node_pos(pos); return n
    return old_factory(graph, type_id, pos, declaring_class)
helper['make_node'] = factory

# 1. the ghost mesh, a child of RoundBumpers so it shares the obstacles' local space (SetObstacle's coordinates)
sub, _, parts = subobjects(TABLE)
round_bumpers, left, right = (parts[n][1] for n in ('RoundBumpers', 'LeftBumpers', 'RightBumpers'))
for name in ('LeftBumpers', 'RightBumpers', 'BlastBumpers', 'MagnetBumpers', 'GoldBumpers', 'WarpBumpers'):
    assert parts[name][1].get_editor_property('relative_location') == round_bumpers.get_editor_property('relative_location'), name
if 'PlaceGhost' in parts:
    ghost = parts['PlaceGhost'][1]
else:
    handle, reason = sub.add_new_subobject(u.AddNewSubobjectParams(parent_handle=parts['RoundBumpers'][0], new_class=u.StaticMeshComponent, blueprint_context=TABLE))
    assert u.SubobjectDataBlueprintFunctionLibrary.is_handle_valid(handle), reason
    sub.rename_subobject(handle, u.Text('PlaceGhost'))
    ghost = u.SubobjectDataBlueprintFunctionLibrary.get_object(sub.k2_find_subobject_data_from_handle(handle))
ghost.set_editor_property('static_mesh', round_bumpers.static_mesh)
ghost.set_editor_property('override_materials', [helper['colour_material']('MI_PlaceGhost', GHOST_COLOUR, GHOST_GLOW)])
ghost.set_editor_property('mobility', u.ComponentMobility.MOVABLE)
ghost.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
ghost.set_editor_property('cast_shadow', False)
ghost.set_editor_property('visible', False)
B.compile_blueprint(TABLE)

mesh = lambda c: '"%s"' % c.static_mesh.get_path_name()
def place(z, rot, scale):
    return f'(Native|SetRelative :self ghost :NewTransform (Math|Transform|MakeTransform (Math|Vector|MakeVector (.x c) (.y c) {z}) (Math|Rotator|MakeRotator {rot}) (Math|Vector|MakeVector {scale})) :bSweep false :bTeleport true)'
# same poses as SetObstacle / SetGimmicks; the action tiles (types 8+) get a flat disc on the bed
fn(TABLE, 'ShowPlaceGhost', [('Index', 'int'), ('Type', 'int')], f'''
(fn ShowPlaceGhost (Index Type)
 (bind ghost (|GetPlaceGhost))
 (if (or (or (< Index 0) (>= Index 48)) (<= Type 0))
  (Native|SetVisibility :self ghost :bNewVisibility false :bPropagateToChildren false)
  (else
   (bind c (|HexCenter :Index Index))
   (if (== Type 2)
    (Native|SetMesh :self ghost :NewMesh {mesh(left)})
    {place(16.195841, '0.0 0.0 -33', '0.129567 0.680225 0.323917')}
    (elif (== Type 3)
     (Native|SetMesh :self ghost :NewMesh {mesh(right)})
     {place(16.195841, '0.0 0.0 33', '0.129567 0.680225 0.323917')}
     (elif (>= Type 8)
      (Native|SetMesh :self ghost :NewMesh {mesh(round_bumpers)})
      {place(1.5, '0.0', '0.55 0.55 0.02')}
      (else
       (Native|SetMesh :self ghost :NewMesh {mesh(round_bumpers)})
       {place(16.195841, '0.0', '0.323917 0.323917 0.323917')}))))
   (Native|SetVisibility :self ghost :bNewVisibility true :bPropagateToChildren false))))''')
B.compile_blueprint(TABLE, warnings_as_errors=True)

# 2. HUD state
addvars(HUD, [('GhostCell', 'int', None), ('GhostType', 'int', None), ('FreshCells', 'int', CT.ARRAY)], 'Place Ghost')
B.compile_blueprint(HUD)
B.get_default_object(HUD).set_editor_property('GhostCell', -1)

stock_at = '(Utilities|Array|Get(acopy) (|GetStock) sel)'
fn(HUD, 'UpdatePlaceGhost', [], f'''
(fn UpdatePlaceGhost ()
 (bind rules (|GetRules))
 (bind table (|GetTable))
 (if (!= (|GetPhase) 0)
  (Utilities|Array|Clear (|GetFreshCells)))
 (bind sel (|GetSelected))
 (bind (loc dir ok) (Game|Player|ConvertMouseLocationToWorldSpace (HUD|GetOwningPlayerController)))
 (bind cell (|PickCell :self table :Origin loc :Direction dir))
 (bind safe (select (>= cell 0) cell 0))
 (bind owned (and (and (>= sel 0) (< sel (Utilities|Array|Length (|GetStock)))) (> {stock_at} 0)))
 (bind ready (and (and (== (|GetStation) 1) (== (|GetPhase) 0)) (and (not (|GetLooking)) (not (|GetBlending)))))
 (bind free (and (and ok (>= cell 0)) (== (Utilities|Array|Get(acopy) (|GetCellTypes) safe) 0)))
 (bind want (select (and (and ready free) (and owned (not (|GetChoicePending :self rules)))) (+ sel 1) 0))
 (bind shown (select (> want 0) cell -1))
 (if (or (!= want (|GetGhostType)) (!= shown (|GetGhostCell)))
  (|SetGhostType want)
  (|SetGhostCell shown)
  (|ShowPlaceGhost :self table :Index shown :Type want)))''')
B.compile_blueprint(HUD, warnings_as_errors=True)
helper['insert_call'](HUD, 'UpdateBoard', helper['is_entry'], 'UpdatePlaceGhost')

# the mouse ray must reach PickCell as (location, direction), whatever order the DSL bound the outputs in
info = next(i for i in helper['infos_of'](B.get_graph(HUD, 'UpdatePlaceGhost')) if i.type_id == '|PickCell')
for want_pin, source_pin in (('Origin', 'WorldLocation'), ('Direction', 'WorldDirection')):
    src = list(helper['pin'](info, want_pin).connected_pins)
    names = [p.name for s in src for p in B._get_node_info(s.node).output_pins if p.pin_id.index_id == s.index_id]
    assert names == [source_pin], (want_pin, names)

# 3. EditCell: apply_coin_removal.py's version + free take-back of this round's pieces
helper['rebuild_returning'](HUD, 'EditCell', f'''
(fn EditCell (Index Remove)
 (bind rules (|GetRules))
 (bind locked (|IsCellLocked :self rules :Cell Index))
 (if (or (or (!= (|GetPhase) 0) (or (< Index 0) (>= Index 48))) locked)
  (if locked
   (|SetMessage (|CellLockMessage :self rules :Cell Index))
   (Audio|PlaySound2D {LOCKED} 0.85))
  (elif (> (Utilities|Array|Get(acopy) (|GetCellTypes) Index) 0)
   (if (Utilities|Array|RemoveItem (|GetFreshCells) Index)
    (|SetSelected (- (Utilities|Array|Get(acopy) (|GetCellTypes) Index) 1))  ; before the cell is cleared: pure nodes re-read it
    (Utilities|Array|SetArrayElem (|GetStock) (|GetSelected) (+ (Utilities|Array|Get(acopy) (|GetStock) (|GetSelected)) 1) false)
    (Utilities|Array|SetArrayElem (|GetCellTypes) Index 0 false)
    (|SetObstacle :self (|GetTable) :Index Index :Type 0)
    (|SetMessage "회수 · 다른 칸에 다시 배치하세요")
    (Audio|PlaySound2D {REMOVE} 0.85)
    (elif (not Remove)
     (|SetMessage "철거하려면 우클릭하세요")
     (Audio|PlaySound2D {LOCKED} 0.85)
     (elif (< (|GetCredits) (|GetRemovalCost :self rules))
      (|SetMessage (Utilities|String|BuildString(Integer) "" "코인 부족 · 철거 " (|GetRemovalCost :self rules) "코인"))
      (Audio|PlaySound2D {LOCKED} 0.85)
      (else
       (|SetMessage (Utilities|String|BuildString(Integer) "" "철거 완료 · " (|GetRemovalCost :self rules) "코인 사용"))
       (|SetCredits (- (|GetCredits) (|GetRemovalCost :self rules)))
       (|SetRemovalCost :self rules :RemovalCost (+ (|GetRemovalCost :self rules) (|GetRemovalStep :self rules)))
       (|SetRemovalStep :self rules :RemovalStep (+ (|GetRemovalStep :self rules) 1))
       (Utilities|Array|SetArrayElem (|GetCellTypes) Index 0 false)
       (|SetObstacle :self (|GetTable) :Index Index :Type 0)
       (Audio|PlaySound2D {REMOVE} 0.85)))))
   (elif (|GetChoicePending :self rules)
    (|SetMessage "오른쪽 장애물 카드 3개 중 하나를 선택하세요")
    (Audio|PlaySound2D {LOCKED} 0.85)
    (elif Remove
     (return)
     (elif (<= (Utilities|Array|Get(acopy) (|GetStock) (|GetSelected)) 0)
      (|SetMessage "재고 없음")
      (Audio|PlaySound2D {LOCKED} 0.85)
      (else
       (Utilities|Array|SetArrayElem (|GetStock) (|GetSelected) (- (Utilities|Array|Get(acopy) (|GetStock) (|GetSelected)) 1) false)
       (Utilities|Array|SetArrayElem (|GetCellTypes) Index (+ (|GetSelected) 1) false)
       (|SetObstacle :self (|GetTable) :Index Index :Type (+ (|GetSelected) 1))
       (Utilities|Array|AddUnique (|GetFreshCells) Index)
       (|SetMessage "배치 완료 · 발사 전 다시 클릭하면 회수")
       (Audio|PlaySound2D {PLACE} 0.85))))))))''')
B.compile_blueprint(HUD, warnings_as_errors=True)
assert u.EditorAssetLibrary.save_loaded_asset(TABLE, False)
assert u.EditorAssetLibrary.save_loaded_asset(HUD, False)
u.log('BUMPIT_PLACE_GHOST_APPLIED')
