"""Target curve and 15 starting credits (2026-12-07). Safe to run repeatedly.
Run with the editor closed:
UnrealEditor-Cmd.exe Bumpit.uproject -run=pythonscript -script=<this file> -unattended -nullrhi -culture=en

  Design (user, 2026-12-07): easy up to stage 5, rather hard by stage 10, brutal after that (endless mode).
  The game is meant to be "blow up a combo or die", so the score spread stays as it is.
  - Stage 1:                 Stage1Target                                        (400)
  - Stages 2..MidCut:        FirstTarget x TargetGrowth^(L-2)                    (1300 x 2.0^(L-2), 10400 at stage 5)
  - Stages MidCut..GrowthCut: target(MidCut) x MidGrowth^(L-MidCut)              (x 2.2 per stage, 535900 at stage 10)
  - After GrowthCut:         target(GrowthCut) x LateGrowth^(L-GrowthCut)        (x 2.4 per stage from stage 11)
    rounded to TargetStep (50) and capped at 2,000,000,000 (scores are int32; the cap is reached around stage 20).
    FirstTarget is therefore the stage-2 target.
    Chosen by the user on a graph of the combo-hunting V-house bot (15 runs, 5 editors x 15 min): within one run the
    stage score grows ~1.5x per stage up to 10 and ~1.13x after; mean stage score 9,085 at stage 2, 134,244 at 10.
    Replaying those runs: 7 of 13 reach stage 5 and none passes 10 (the bot is weaker than a player who aims).
    Earlier curves: 600 x 1.65 then x1.25; 1500 x 1.35 from stage 2 then x1.5; 600 x 1.4 to stage 10 then x1.5.
  - A new game starts with 15 credits instead of 12, so stage 1 always buys at least 3 balls (balls cost 3-5).
Before: Saved/Backups/before_target_curve_20261207 (first change), before_target_curve3_20261207 (this curve).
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

STAGE1, FIRST, GROWTH, MID_CUT, MID, CUT, LATE = 400, 1300.0, 2.0, 5, 2.2, 10, 2.4
START_CREDITS = 15

def infos(graph): return B.get_node_infos(B.find_nodes(graph))

# 1. curve variables
helper['add_variables'](RULES, [('Stage1Target', 'int', None), ('MidCut', 'int', None), ('MidGrowth', 'float', None), ('GrowthCut', 'int', None), ('LateGrowth', 'float', None)], 'Target')
B.compile_blueprint(RULES)
cdo = B.get_default_object(RULES)
cdo.set_editor_property('Stage1Target', STAGE1)
cdo.set_editor_property('FirstTarget', FIRST)
cdo.set_editor_property('TargetGrowth', GROWTH)
cdo.set_editor_property('MidCut', MID_CUT)
cdo.set_editor_property('MidGrowth', MID)
cdo.set_editor_property('GrowthCut', CUT)
cdo.set_editor_property('LateGrowth', LATE)

# 2. TargetFor: stage 1 fixed; three exponents (from stage 2 to MidCut, MidCut to GrowthCut, past GrowthCut), capped
helper['rebuild_returning'](RULES, 'TargetFor', '''
(fn TargetFor (Level)
 (if (<= Level 1)
  (return (|GetStage1Target))
  (else
   (return (* (Math|Float|Round (/ (Math|Float|Min(Float) 2000000000.0 (* (* (* (|GetFirstTarget)
       (Math|Float|Power (|GetTargetGrowth) (Math|Conversions|ToFloat(Integer) (select (> Level (|GetMidCut)) (- (|GetMidCut) 2) (- Level 2)))))
       (Math|Float|Power (|GetMidGrowth) (Math|Conversions|ToFloat(Integer) (select (> Level (|GetGrowthCut)) (- (|GetGrowthCut) (|GetMidCut)) (select (> Level (|GetMidCut)) (- Level (|GetMidCut)) 0)))))
       (Math|Float|Power (|GetLateGrowth) (Math|Conversions|ToFloat(Integer) (select (> Level (|GetGrowthCut)) (- Level (|GetGrowthCut)) 0)))))
      (|GetTargetStep))) (|GetTargetStep))))))''')
B.compile_blueprint(RULES, warnings_as_errors=True)

# 3. starting credits: the literal on InitializeBoard's SetCredits node
graph = B.get_graph(HUD, 'InitializeBoard')
hits = 0
for info in infos(graph):
    if info.type_id.endswith('SetCredits'):
        for p in info.input_pins:
            if p.type_id != 'Exec' and p.value in ('12', str(START_CREDITS)):
                B.set_pin_value(p.pin_id, str(START_CREDITS)); hits += 1
assert hits == 1, f'expected one SetCredits literal in InitializeBoard, found {hits}'
B.compile_blueprint(HUD, warnings_as_errors=True)

assert u.EditorAssetLibrary.save_loaded_asset(RULES, False)
assert u.EditorAssetLibrary.save_loaded_asset(HUD, False)
u.log('BUMPIT_TARGET_CURVE_APPLIED')
