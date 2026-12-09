"""Goal-multiplier deal at the cell door every three stages (2026-12-10). Safe to rerun. Run with the editor closed:
UnrealEditor-Cmd.exe Bumpit.uproject -run=pythonscript -script=<this file> -unattended -nullrhi -culture=en

  - After every third cleared stage (stages 4, 7, 10, ... start) BP_RoundRules.LaneDealPending is set
    (CheckLaneDeal, called from AdvanceRound); NextStage's message (AnnounceLaneDeal) and a panel on the table say a
    note came in under the door until the deal is opened.
  - In the workshop, aiming at the cell door then shows "문 아래 쪽지 · 클릭" and the click opens the deal instead of
    the observation slot (BP_CellDoor.TickDoor -> BP_BumpitHUD.OpenLaneDeal); the HUD moves to the table.
  - On the table three of the four deals (LaneDealGoods / LaneDealBads, in halves like LaneSet) are offered, each a
    good and a bad multiplier: x10 + x0, x5 + x0, x5 + x0.5, x2 + x0.5. Or skip.
  - A chosen deal is placed by clicking goal pockets on the table: first the good one, then the bad one. The clicked
    pocket gets the new value and LaneSet is copied from the pockets (BP_RoundRules.ReplaceLane), so it stays for the rest of
    the game; the pockets still shuffle every stage.
  - While a deal is open (HUD LaneDealStep > 0) obstacle placement is ignored, the obstacle card modal stays shut and the
    table's shop arrow (under the deal panel) is hidden.
"""
from pathlib import Path
import unreal as u

helper = {}
source = (Path(__file__).parent / 'apply_gimmicks.py').read_text(encoding='utf-8-sig')
exec(compile(source.split('with toolset_registry.tool_raising_exceptions():')[0], '<gimmick helpers>', 'exec'), helper)
import sys
sys.path.insert(0, str(Path(__file__).parent))
from blueprint_graph import Graph, B, put

ROOT = '/Game/Bumpit/Blueprints/'
TABLE, HUD, RULES, DOOR = (u.load_asset(ROOT + n) for n in ('BP_PinballTable', 'BP_BumpitHUD', 'BP_RoundRules', 'BP_CellDoor'))
helper['BPS'].update(table=TABLE, hud=HUD, rules=RULES, door=DOOR)
fn, rebuild, insert_call, addvars = helper['function'], helper['rebuild_returning'], helper['insert_call'], helper['add_variables']
CT = helper['ContainerType']

GOODS, BADS = [20, 10, 10, 4], [0, 0, 1, 1]  # halves: x10 + x0, x5 + x0, x5 + x0.5, x2 + x0.5
SHUFFLE = '"/Game/Bumpit/Audio/Workshop/S_37_Shuffle.S_37_Shuffle"'
DARK, CARD = '"(R=0.016,G=0.01,B=0.008,A=0.9)"', '"(R=0.12,G=0.06,B=0.035,A=1)"'
TAN, ORANGE = '"(R=0.86,G=0.79,B=0.66,A=1)"', '"(R=0.95,G=0.36,B=0.16,A=1)"'
GREEN, RED = '"(R=0.45,G=0.95,B=0.4,A=1)"', '"(R=0.92,G=0.12,B=0.09,A=1)"'
HUD_CLASS = ROOT + 'BP_BumpitHUD.BP_BumpitHUD_C'


def returning(bp, name, params, typ, body):
    if name not in [g.get_name() for g in B.list_graphs(bp)]:
        g = Graph(bp, name)
        for n, t in params:
            g.e.add_graph_input_parameter(n, B._make_variable_type(t))
        g.e.add_graph_output_parameter('ReturnValue', B._make_variable_type(typ))
        g.ret(False if typ == 'bool' else '' if typ == 'string' else 0)
    rebuild(bp, name, f"(fn {name} ({' '.join(n for n, _ in params)})\n{body}")  # the body closes the fn


with helper['toolset_registry'].tool_raising_exceptions():
    # ---- state
    fresh = 'LaneDealStep' not in [str(v) for v in B.list_variables(HUD)]
    addvars(RULES, [('LaneDealPending', 'bool', None), ('LaneDealGoods', 'int', CT.ARRAY), ('LaneDealBads', 'int', CT.ARRAY)], 'Lane Deal')
    addvars(HUD, [('LaneDealStep', 'int', None), ('LaneDealOffers', 'int', CT.ARRAY), ('LaneDealGood', 'int', None),
                  ('LaneDealBad', 'int', None), ('LaneDealAimed', 'bool', None)], 'Lane Deal')
    for bp in (RULES, HUD):
        B.compile_blueprint(bp)
    rules_cdo = B.get_default_object(RULES)
    rules_cdo.set_editor_property('LaneDealGoods', GOODS)
    rules_cdo.set_editor_property('LaneDealBads', BADS)

    # ---- rules: when, text, replace
    fn(RULES, 'CheckLaneDeal', [], '''
(fn CheckLaneDeal ()
  (if (== (Math|Integer|%(Integer) (- (|GetCurrentRound) 1) 3) 0)
    (|SetLaneDealPending true)
    (|SetMessage :self (|GetHud) :Message "철문 아래로 쪽지가 들어왔다 · 골 배율 거래")))''')
    returning(RULES, 'LaneText', [('Value', 'int')], 'string', '''
  (return (Utilities|String|BuildString(Integer) "" "×" (/ Value 2) (Utilities|String|SelectString ".5" "" (== (Math|Integer|%(Integer) Value 2) 1)))))''')
    B.compile_blueprint(RULES)
    fn(RULES, 'ReplaceLane', [('Lane', 'int'), ('Value', 'int')], f'''
(fn ReplaceLane (Lane Value)
  (Utilities|Array|SetArrayElem (|GetMultipliers) Lane Value false)
  ; LaneSet is the same pockets unshuffled: the next ShuffleLanes deals out the changed set
  (|SetLaneSet (|GetMultipliers))
  (bind label (Utilities|Array|Get(acopy) (|GetLaneLabels) Lane))
  (Rendering|Components|TextRender|SetText label (Utilities|Text|ToText(String) (|LaneText :Value Value)))
  (if (== Value 0)
    (Rendering|Components|TextRender|SetTextRenderColor label "(B=24,G=30,R=235,A=255)")
    (else
      (Rendering|Components|TextRender|SetTextRenderColor label "(B=255,G=255,R=255,A=255)")))
  (Audio|PlaySound2D {SHUFFLE} 0.85))''')
    B.compile_blueprint(RULES, warnings_as_errors=True)
    insert_call(RULES, 'AdvanceRound', lambda i: i.type_id == '|ShuffleLanes', 'CheckLaneDeal')
    B.compile_blueprint(RULES, warnings_as_errors=True)

    # ---- table: which goal pocket a mouse ray points at (-1 for none)
    edges = [-218.897747 + 69.102253 * i for i in range(8)]  # BallStatus' lane borders
    lane_of = '8'
    for i in reversed(range(8)):
        lane_of = f'(select (< y {edges[i]:.6f}) {i} {lane_of})'
    returning(TABLE, 'PickLane', [('Origin', 'vector'), ('Direction', 'vector')], 'int', f'''
  (bind o (Math|Transform|InverseTransformLocation (Transformation|GetActorTransform) Origin))
  (bind d (Math|Transform|InverseTransformDirection (Transformation|GetActorTransform) Direction))
  (if (> (.z d) -0.001)
    (return -1)
    (else
      (bind t (/ (- 4.0 (.z o)) (.z d)))
      (bind x (+ (.x o) (* t (.x d))))
      (bind y (+ (.y o) (* t (.y d))))
      (if (and (and (>= x -350.0) (<= x -270.0)) (and (>= y -288.0) (< y 334.0)))
        (return {lane_of})
        (else
          (return -1))))))''')
    B.compile_blueprint(TABLE, warnings_as_errors=True)

    # ---- HUD
    returning(HUD, 'LaneDealReady', [], 'bool', '''
  (return (and (and (|GetLaneDealPending :self (|GetRules)) (== (|GetLaneDealStep) 0)) (== (|GetPhase) 0))))''')
    B.compile_blueprint(HUD)
    fn(HUD, 'OpenLaneDeal', [], '''
(fn OpenLaneDeal ()
  (|Visit :NewStation 1)
  (Utilities|Array|Clear (|GetLaneDealOffers))
  (for i (range (Utilities|Array|Length (|GetLaneDealGoods :self (|GetRules))))
    (Utilities|Array|Add (|GetLaneDealOffers) i))
  (Utilities|Array|Shuffle (|GetLaneDealOffers))
  (|SetLaneDealStep 1)
  (|SetMessage "쪽지: 골 배율 거래 하나를 고르세요"))''')
    fn(HUD, 'EndLaneDeal', [('Text', 'string')], '''
(fn EndLaneDeal (Text)
  (|SetLaneDealStep 0)
  (|SetLaneDealPending :self (|GetRules) :LaneDealPending false)
  (|SetMessage Text))''')
    fn(HUD, 'PickLaneDeal', [('Row', 'int')], '''
(fn PickLaneDeal (Row)
  (bind k (Utilities|Array|Get(acopy) (|GetLaneDealOffers) Row))
  (|SetLaneDealGood (Utilities|Array|Get(acopy) (|GetLaneDealGoods :self (|GetRules)) k))
  (|SetLaneDealBad (Utilities|Array|Get(acopy) (|GetLaneDealBads :self (|GetRules)) k))
  (|SetLaneDealStep 2)
  (|SetMessage "좋은 배율로 바꿀 골 칸을 클릭하세요 (1/2)"))''')
    B.compile_blueprint(HUD)
    rows = [200, 320, 440]
    fn(HUD, 'TickLaneDeal', [], f'''
(fn TickLaneDeal ()
  (if (and (> (|GetLaneDealStep) 0) (and (== (|GetStation) 1) (and (== (|GetPhase) 0) (not (|GetBlending)))))
    (bind (hit x y) (|ClickedHudPoint))
    (if (== (|GetLaneDealStep) 1)
      (if hit
        (if (|InsideRect :PointX x :PointY y :X 40 :Y {rows[0]} :W 310 :H 108)
          (|PickLaneDeal :Row 0)
          (elif (|InsideRect :PointX x :PointY y :X 40 :Y {rows[1]} :W 310 :H 108)
            (|PickLaneDeal :Row 1)
            (elif (|InsideRect :PointX x :PointY y :X 40 :Y {rows[2]} :W 310 :H 108)
              (|PickLaneDeal :Row 2)
              (elif (|InsideRect :PointX x :PointY y :X 40 :Y 560 :W 310 :H 44)
                (|EndLaneDeal :Text "거래를 넘겼습니다"))))))
      (elif hit
        (bind (loc dir ok) (Game|Player|ConvertMouseLocationToWorldSpace (HUD|GetOwningPlayerController)))
        (bind lane (|PickLane :self (|GetTable) :Origin loc :Direction dir))
        (if (>= lane 0)
          (|ReplaceLane :self (|GetRules) :Lane lane :Value (select (== (|GetLaneDealStep) 2) (|GetLaneDealGood) (|GetLaneDealBad)))
          (if (== (|GetLaneDealStep) 2)
            (|SetLaneDealStep 3)
            (|SetMessage "나쁜 배율로 바꿀 골 칸을 클릭하세요 (2/2)")
            (else
              (|EndLaneDeal :Text "골 배율 변경 완료"))))))))''')
    card = lambda row, y: f'''
    (bind k{row} (Utilities|Array|Get(acopy) (|GetLaneDealOffers) {row}))
    (|Panel :X 40 :Y {y} :W 310 :H 108 :Tint {CARD})
    (bind good{row} (|LaneText :self (|GetRules) :Value (Utilities|Array|Get(acopy) (|GetLaneDealGoods :self (|GetRules)) k{row})))
    (|Label :Caption good{row} :X 56 :Y {y + 12} :Size 1.3 :Tint {GREEN})
    (|Label :Caption "골 1칸을 이 배율로" :X 160 :Y {y + 22} :Size 0.82 :Tint {TAN})
    (bind bad{row} (|LaneText :self (|GetRules) :Value (Utilities|Array|Get(acopy) (|GetLaneDealBads :self (|GetRules)) k{row})))
    (|Label :Caption bad{row} :X 56 :Y {y + 56} :Size 1.3 :Tint {RED})
    (|Label :Caption "골 1칸을 이 배율로" :X 160 :Y {y + 66} :Size 0.82 :Tint {TAN})'''
    fn(HUD, 'DrawLaneDeal', [], f'''
(fn DrawLaneDeal ()
  (bind step (|GetLaneDealStep))
  (if (and (== step 1) (>= (Utilities|Array|Length (|GetLaneDealOffers)) 3))
    (|Panel :X 30 :Y 150 :W 330 :H 466 :Tint {DARK})
    (|Label :Caption "철문 아래 쪽지 · 골 배율 거래" :X 44 :Y 162 :Size 0.95 :Tint {ORANGE})
    {card(0, rows[0])}
    {card(1, rows[1])}
    {card(2, rows[2])}
    (|Panel :X 40 :Y 560 :W 310 :H 44 :Tint {CARD})
    (|LabelCentered :Caption "건너뛰기" :CenterX 195 :Y 570 :Size 0.95 :Tint {TAN})
    (elif (> step 1)
      (|Panel :X 30 :Y 150 :W 330 :H 112 :Tint {DARK})
      (|Label :Caption (select (== step 2) "좋은 배율 놓기 (1/2)" "나쁜 배율 놓기 (2/2)") :X 44 :Y 162 :Size 0.95 :Tint {ORANGE})
      (bind shown (|LaneText :self (|GetRules) :Value (select (== step 2) (|GetLaneDealGood) (|GetLaneDealBad))))
      (|Label :Caption shown :X 44 :Y 196 :Size 1.6 :Tint {TAN})
      (|Label :Caption "바꿀 골 칸을 클릭" :X 160 :Y 212 :Size 0.9 :Tint {TAN})
      (elif (|LaneDealReady)
        (|Panel :X 30 :Y 150 :W 330 :H 76 :Tint {DARK})
        (|Label :Caption "철문 아래에 쪽지가 있다" :X 44 :Y 162 :Size 0.95 :Tint {ORANGE})
        (|Label :Caption "작업실(TAB)에서 철문을 클릭" :X 44 :Y 194 :Size 0.82 :Tint {TAN})))))''')
    fn(HUD, 'DrawRoom', [], f'''
(fn DrawRoom ()
  (|Panel :X 50.0 :Y 607.0 :W 675.0 :H 85.0 :Tint "(R=0.016,G=0.01,B=0.008,A=0.86)")
  (|Label :Caption (select (|GetDoorAimed) "CELL 08 · 철문" "CELL 08") :X 68.0 :Y 617.0 :Size 1.15 :Tint {TAN})
  (|Label :Caption (select (|GetLaneDealAimed) "문 아래 쪽지 · 클릭" (select (|GetDoorAimed) "관측구 열기 · 클릭" (select (|LaneDealReady) "철문 아래에 쪽지가 있다" "기계 조준 · 클릭"))) :X 68.0 :Y 655.0 :Size 0.96 :Tint {ORANGE}))''')
    rebuild(HUD, 'ObstacleModalOpen', '''
(fn ObstacleModalOpen ()
  (return (and (== (|GetLaneDealStep) 0) (and (== (|GetPhase) 0) (and (|GetChoicePending :self (|GetRules)) (> (|GetMaxBalls :self (|GetRules)) (|GetBallsUsed :self (|GetRules))))))))''')
    # the deal panel covers the table's "< 상점" arrow: no arrow (and no arrow click) while a deal is open
    rebuild(HUD, 'ArrowVisible', '''
(fn ArrowVisible ()
  (if (or (!= (|GetPhase) 0) (> (|GetLaneDealStep) 0))
    (return false)
    (else
      (return (or (== (|GetStation) 2) (not (|IsBoardLocked :self (|GetRules))))))))''')
    B.compile_blueprint(HUD, warnings_as_errors=True)
    # NextStage writes its ready message after AdvanceRound: announce the note after it
    fn(HUD, 'AnnounceLaneDeal', [], '''
(fn AnnounceLaneDeal ()
  (if (|LaneDealReady)
    (|SetMessage "철문 아래로 쪽지가 들어왔다 · 작업실(TAB)에서 철문을 클릭")))''')
    B.compile_blueprint(HUD)
    insert_call(HUD, 'NextStage', lambda i: i.type_id == '|RefreshBall', 'AnnounceLaneDeal')
    insert_call(HUD, 'UpdateBoard', helper['is_entry'], 'TickLaneDeal')
    insert_call(HUD, 'DrawTable', lambda i: i.type_id == '|DrawBumperSlots', 'DrawLaneDeal')

    # EditCell ignores clicks while a deal is open (the pocket clicks also reach it, through PickCell -> -1)
    if fresh:
        g = Graph(HUD, 'EditCell')
        entry = next(i for i in helper['infos_of'](g.g) if helper['is_entry'](i))
        first = [B._resolve_pin(p) for p in helper['pin'](entry, 'then').connected_pins]
        assert len(first) == 1
        g.entry.break_pin_links()
        g.reject(g.math('Greater_IntInt', g.get('LaneDealStep'), 0))
        put(first[0], g.tail)
    B.compile_blueprint(HUD, warnings_as_errors=True)

    # the mouse click must reach InsideRect as (x, y) and PickLane as (location, direction)
    infos = helper['infos_of'](B.get_graph(HUD, 'TickLaneDeal'))
    def source_names(info, want):
        src = list(helper['pin'](info, want).connected_pins)
        return [p.name for s in src for p in B._get_node_info(s.node).output_pins if p.pin_id.index_id == s.index_id]
    rect = next(i for i in infos if i.type_id == '|InsideRect')
    pick = next(i for i in infos if i.type_id == '|PickLane')
    wiring = (source_names(rect, 'PointX'), source_names(rect, 'PointY'), source_names(pick, 'Origin'), source_names(pick, 'Direction'))
    u.log('LANE_DEAL_WIRING %s' % (wiring,))
    assert wiring[2] == ['WorldLocation'] and wiring[3] == ['WorldDirection'], wiring
    assert wiring[0] != wiring[1] and 'ReturnValue' not in wiring[0] + wiring[1], wiring

    # ---- door: a pending deal takes the click instead of the observation slot
    fn(DOOR, 'TickDoor', [('Delta', 'float')], f'''
(fn TickDoor (Delta)
  (Utilities|IsValid (|GetHud)
    (:"Is Valid"
      (|DoorAim)
      (|SetLaneDealAimed :self (|GetHud) :LaneDealAimed (and (|GetAimed) (|LaneDealReady :self (|GetHud))))
      (if (|GetLaneDealAimed :self (|GetHud))
        (|SetAimed false)
        (if (Game|Player|WasInputKeyJustPressed (Game|GetPlayerController :PlayerIndex 0) "LeftMouseButton")
          (|OpenLaneDeal :self (|GetHud))))
      (|DoorRun :Delta Delta)
      (|SetDoorBusy :self (|GetHud) :DoorBusy (!= (|GetState) 0))
      (|SetDoorHideHud :self (|GetHud) :DoorHideHud (!= (|GetState) 0))
      (|SetDoorAimed :self (|GetHud) :DoorAimed (or (|GetAimed) (|GetLaneDealAimed :self (|GetHud)))))
    (:"Is Not Valid"
      (|SetHud (Actor|GetActorOfClass :ActorClass "{HUD_CLASS}")))))''')
    B.compile_blueprint(DOOR, warnings_as_errors=True)

for bp in (RULES, TABLE, HUD, DOOR):
    assert u.EditorAssetLibrary.save_loaded_asset(bp, False), bp.get_name()
u.log('BUMPIT_LANE_DEAL_APPLIED')
