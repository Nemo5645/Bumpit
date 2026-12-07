"""Removing an obstacle costs credits instead of a removal ticket (2026-12-06). Safe to run repeatedly.
Run with the editor closed:
UnrealEditor-Cmd.exe Bumpit.uproject -run=pythonscript -script=<this file> -unattended -nullrhi -culture=en

  - No more free removal tickets: a cleared stage no longer adds 2 to RemovalTickets (BP_RoundRules.RecordBall).
    RemovalTickets stays as an unused variable.
  - Right-click on a placed obstacle pays BP_RoundRules.RemovalCost credits. The price climbs for the whole game
    and never resets between stages: 1, 2, 4, 7, 11, 16, 22, ... (each removal adds RemovalStep to the price and 1
    to RemovalStep). A new game (RestartGame reloads the level) starts again at 1.
  - Removal works before any launch, every round (Phase 0), not only before the stage's first launch.
  - Table/shop labels show the next removal price; texts that mentioned tickets are updated.
BP_BumpitHUD.EditCell is rewritten; its placing branch is unchanged.
Before: Saved/Backups/before_copy_fix_20261206.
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
fn, addvars = helper['function'], helper['add_variables']

FIRST_COST, FIRST_STEP = 1, 1
LOCKED = '"/Game/Bumpit/Audio/Workshop/S_47_Locked.S_47_Locked"'
REMOVE = '"/Game/Bumpit/Audio/Workshop/S_45_Remove.S_45_Remove"'
PLACE = '"/Game/Bumpit/Audio/Workshop/S_44_Place.S_44_Place"'
TEXTS = {
    RULES: {'구슬 구매 · 첫 발사 전 철거권 사용 가능': '구슬 구매 · 발사 전 우클릭으로 철거(코인)',
            '다음 스테이지 · 철거권 +2  [SPACE]': '다음 스테이지  [SPACE]'},
    HUD: {'좌클릭 배치 · 우클릭 철거권': '좌클릭 배치 · 우클릭 철거(코인)'},
}

def infos(graph): return B.get_node_infos(B.find_nodes(graph))
def graphs(bp): return [B.get_graph(bp, g.get_name()) for g in B.list_graphs(bp)]

# 1. price variables, kept for the whole game
addvars(RULES, [('RemovalCost', 'int', None), ('RemovalStep', 'int', None)], 'Removal')
B.compile_blueprint(RULES)
cdo = B.get_default_object(RULES)
cdo.set_editor_property('RemovalCost', FIRST_COST)
cdo.set_editor_property('RemovalStep', FIRST_STEP)

# 2. a cleared stage no longer grants tickets: cut SetRemovalTickets out of RecordBall's exec chain
graph = B.get_graph(RULES, 'RecordBall')
for info in infos(graph):
    if info.type_id != '|SetRemovalTickets':
        continue
    exec_in = next(p for p in info.input_pins if p.type_id == 'Exec')
    then = next(p for p in info.output_pins if p.type_id == 'Exec')
    sources = list(exec_in.connected_pins); targets = list(then.connected_pins)
    for s in sources: B.break_pins(s, exec_in.pin_id)
    for t in targets: B.break_pins(then.pin_id, t)
    for s in sources:
        for t in targets: B.connect_pins(s, t)
    B.delete_node(info.node)

# 3. texts
for bp, table in TEXTS.items():
    for graph in graphs(bp):
        for info in infos(graph):
            for p in info.input_pins:
                if p.value in table:
                    B.set_pin_value(p.pin_id, table[p.value])

# 4. labels "철거권 N개 · 첫 발사 전 사용" -> "철거 N코인 · 발사 전 우클릭", N = RemovalCost
for name in ('DrawTable', 'DrawShop'):
    g = Graph(HUD, name)
    for info in infos(g.g):
        pins = {p.name: p for p in info.input_pins}
        if 'Prefix' in pins and pins['Prefix'].value in ('철거권 ', '철거 '):
            B.set_pin_value(pins['Prefix'].pin_id, '철거 ')
            B.set_pin_value(pins['Suffix'].pin_id, '코인 · 발사 전 우클릭')
            old = [B._resolve_pin(c).get_owning_node() for c in pins['InInt'].connected_pins]
            put(B._resolve_pin(pins['InInt'].pin_id), g.get('RemovalCost', RULES))
            for n in old:  # the old ticket getter (and its Rules getter) are left unconnected: remove them
                if not any(c for p in B._get_node_info(n).output_pins for c in p.connected_pins):
                    feeders = [B._resolve_pin(c).get_owning_node() for p in B._get_node_info(n).input_pins for c in p.connected_pins]
                    B.delete_node(n)
                    for f in feeders:
                        if not any(c for p in B._get_node_info(f).output_pins for c in p.connected_pins):
                            B.delete_node(f)
B.compile_blueprint(RULES, warnings_as_errors=True)

# 5. EditCell: paid removal every round; placing as before
helper['rebuild_returning'](HUD, 'EditCell', f'''
(fn EditCell (Index Remove)
 (bind rules (|GetRules))
 (bind locked (|IsCellLocked :self rules :Cell Index))
 (if (or (or (!= (|GetPhase) 0) (or (< Index 0) (>= Index 48))) locked)
  (if locked
   (|SetMessage (|CellLockMessage :self rules :Cell Index))
   (Audio|PlaySound2D {LOCKED} 0.85))
  (elif (> (Utilities|Array|Get(acopy) (|GetCellTypes) Index) 0)
   (if (not Remove)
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
      (Audio|PlaySound2D {REMOVE} 0.85))))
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
       (|SetMessage "배치 완료")
       (Audio|PlaySound2D {PLACE} 0.85))))))))''')
B.compile_blueprint(HUD, warnings_as_errors=True)
assert u.EditorAssetLibrary.save_loaded_asset(RULES, False)
assert u.EditorAssetLibrary.save_loaded_asset(HUD, False)
u.log('BUMPIT_COIN_REMOVAL_APPLIED')
