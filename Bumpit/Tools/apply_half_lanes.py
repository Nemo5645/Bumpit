"""Two x0.5 goal pockets (2026-12-09). Safe to rerun. Run with the editor closed:
UnrealEditor-Cmd.exe Bumpit.uproject -run=pythonscript -script=<this file> -unattended -nullrhi -culture=en

The nine pockets were x0 x1 x1 x1 x2 x2 x5 x5 x10 (shuffled each round); two x1 become x0.5:
x0 x0.5 x0.5 x1 x2 x2 x5 x5 x10. Multipliers stay integers but now count halves (x0.5 = 1, x1 = 2, x10 = 20):
  - BP_RoundRules.LaneSet holds halves; LaneMultiplier (x2 for the lucky ball) is unchanged and returns halves;
  - ScoreBall and ScoreCombo divide by 2 at the end (rounding down: x0.5 of 125 is 62);
  - the "xN" texts (pocket labels in ShuffleLanes, the tally board in BP_BumpitShow.TickTally) print N/2 and ".5";
  - BP_BumpitShow.StartTally: TallyFinal = Base*Mult/2 + Combo*Mult/2, rounded like ScoreBall + ScoreCombo;
  - BP_PinballTable.WorkshopPocket: the x10 / x5 / x2 pocket sounds trigger at 20 / 10 / 4 halves.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from blueprint_graph import *

OLD_SET = [0, 1, 1, 1, 2, 2, 5, 5, 10]
HALVES = [0, 1, 1, 2, 4, 4, 10, 10, 20]
TABLE = u.load_asset(ROOT + 'BP_PinballTable')
SHOW = u.load_asset(ROOT + 'BP_BumpitShow')
MATH = '/Script/Engine.KismetMathLibrary:'

cdo = B.get_default_object(RULES)
fresh = list(cdo.get_editor_property('LaneSet')) == OLD_SET  # steps 2 and 4 rewire / rescale: first run only
assert fresh or list(cdo.get_editor_property('LaneSet')) == HALVES
cdo.set_editor_property('LaneSet', HALVES)
helper = {}
exec(compile((Path(__file__).parent / 'apply_gimmicks.py').read_text(encoding='utf-8-sig').split('with toolset_registry.tool_raising_exceptions():')[0], '<gimmick_helpers>', 'exec'), helper)
helper['BPS'].update(table=TABLE, hud=HUD, rules=RULES, show=SHOW)

def infos(graph): return B.get_node_infos(B.find_nodes(graph))
def src_pin(p):  # the output pin feeding input p
    assert len(p.connected_pins) == 1, p.name
    return B._resolve_pin(p.connected_pins[0])

# 1. scores: halves / 2
for name, first in (('ScoreBall', 'Hits'), ('ScoreCombo', 'Combo')):
    g = Graph(RULES, name, True)
    yes, no = g.branch(g.math('Less_IntInt', g.arg('Lane'), 0)); g.tail = yes; g.ret(0); g.tail = no
    lane = g.call('LaneMultiplier', Lane=g.arg('Lane')).find_output_pin('ReturnValue')
    if name == 'ScoreBall':
        hits = g.math('Multiply_IntInt', g.arg('Hits'), g.call('BallScoreMultiplier').find_output_pin('ReturnValue'))
        value = g.math('Add_IntInt', 100, g.math('Multiply_IntInt', hits, 25))
    else:
        value = g.arg('Combo')
    g.ret(g.math('Divide_IntInt', g.math('Multiply_IntInt', value, lane), 2))
    for info in infos(g.g):  # the old result nodes Graph(clear=True) keeps, now cut off
        if isinstance(info.node, u.K2Node_FunctionResult) and not any(p.connected_pins for p in info.input_pins):
            B.delete_node(info.node)
B.compile_blueprint(RULES, warnings_as_errors=True)

# 2. "x" + N  ->  "x" + N/2 + (".5" if N is odd)
def half_texts(bp, graph_name, expected):
    g = Graph(bp, graph_name)
    done = 0
    for info in infos(g.g):
        pins = {p.name: p for p in info.input_pins}
        if 'Prefix' not in pins or pins['Prefix'].value != '×':
            continue
        n = src_pin(pins['InInt'])
        odd = g.math('EqualEqual_IntInt', g.math('Percent_IntInt', n, 2), 1)
        put(B._resolve_pin(pins['InInt'].pin_id), g.math('Divide_IntInt', n, 2))
        put(B._resolve_pin(pins['Suffix'].pin_id), g.call(MATH + 'SelectString', A='.5', B='', bPickA=odd).find_output_pin('ReturnValue'))
        done += 1
    assert done == expected, (graph_name, done)
if fresh:
    half_texts(RULES, 'ShuffleLanes', 1)
    half_texts(SHOW, 'TickTally', 2)
B.compile_blueprint(RULES, warnings_as_errors=True)

# 3. tally total, rounded like ScoreBall + ScoreCombo
g = Graph(SHOW, 'StartTally')
setter = next(i for i in infos(g.g) if i.type_id.endswith('SetTallyFinal'))
half = lambda v: g.math('Divide_IntInt', g.math('Multiply_IntInt', g.arg(v), g.arg('Mult')), 2)
put(B._resolve_pin(next(p for p in setter.input_pins if p.name == 'TallyFinal').pin_id), g.math('Add_IntInt', half('Base'), half('Combo')))
B.compile_blueprint(SHOW, warnings_as_errors=True)

# 4. pocket sounds: thresholds 10 / 5 / 2 -> 20 / 10 / 4 (one pass, keyed by the old value)
pins = [p for i in infos(B.get_graph(TABLE, 'WorkshopPocket')) for p in i.input_pins
        if p.name == 'B' and not p.connected_pins and p.value.split('.')[0] in ('10', '5', '2', '20', '4')]
if fresh:
    assert sorted(int(float(p.value)) for p in pins) == [2, 5, 10], [p.value for p in pins]
    for p in pins:
        B.set_pin_value(p.pin_id, str(int(float(p.value)) * 2))
assert sorted(int(float(p.value)) for p in pins) == [4, 10, 20], [p.value for p in pins]
B.compile_blueprint(TABLE, warnings_as_errors=True)

# 5. HUD.StartScoreTally (apply_score_tally.py's version): the split/copy "extra" is the total minus the ball's
#    own halved score, not minus (base + combo) x mult
helper['function'](HUD, 'StartScoreTally', [], '''
(fn StartScoreTally ()
  (bind rules (|GetRules))
  (bind table (|GetTable))
  (bind show (|GetShow :self rules))
  (Utilities|IsValid show
    (:"Is Valid"
      (bind lane (|GetPrimaryLane :self table))
      (bind kind (|GetActiveBallType :self rules))
      (bind bm (select (== kind 1) 2 1))
      (bind base (+ 100 (* (* (|GetHits :self table) bm) 25)))
      (bind laneMult (Utilities|Array|Get(acopy) (|GetMultipliers :self rules) (select (< lane 0) 0 lane)))
      (bind mult (select (< lane 0) 0 (* laneMult (select (== kind 6) 2 1))))
      (bind total (|GetLastPoints))
      (bind combo (|GetComboPoints :self table))
      (bind extra (- total (+ (/ (* base mult) 2) (/ (* combo mult) 2))))
      (bind from (|GetRoundPoints :self rules))
      (|StartTally :self show :Base base :Mult mult :Extra (select (< extra 0) 0 extra) :Combo combo :From from :To (+ from total) :Target (|TargetFor :self rules :Level (|GetCurrentRound :self rules)))
      (|SetFinalScoreSeconds :self rules :FinalScoreSeconds (+ (|GetTallyLength :self show) 0.3)))))''')
B.compile_blueprint(HUD, warnings_as_errors=True)

for bp in (RULES, SHOW, TABLE, HUD):
    assert u.EditorAssetLibrary.save_loaded_asset(bp, False), bp.get_name()
u.log('BUMPIT_HALF_LANES_APPLIED')
