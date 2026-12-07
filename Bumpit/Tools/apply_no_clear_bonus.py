"""No extra credits after the target is reached (2026-12-06). Safe to run repeatedly. Run with the editor closed:
UnrealEditor-Cmd.exe Bumpit.uproject -run=pythonscript -script=<this file> -unattended -nullrhi -culture=en

BP_RoundRules.AdjustCredits used to pay a ball's credit reward x ClearedCreditRate (1.5, rounded up) once the
stage's points had reached the target. Now every ball pays BP_BumpitHUD.CreditReward as it is (4 + points / 150,
12 from 1200 points); a tilted (voided) ball still pays 0. ClearedCreditRate is left in place, unused.
Before: Saved/Backups/before_copy_fix_20261206.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from blueprint_graph import *

helper = {}
exec(compile((Path(__file__).parent / 'apply_gimmicks.py').read_text(encoding='utf-8-sig').split('with toolset_registry.tool_raising_exceptions():')[0], '<gimmick_helpers>', 'exec'), helper)
helper['BPS'].update(hud=HUD, rules=RULES)
error_scope = helper['toolset_registry'].tool_raising_exceptions(); error_scope.__enter__()

helper['rebuild_returning'](RULES, 'AdjustCredits', '''
(fn AdjustCredits (Base)
 (if (|GetVoided)
  (return 0)
  (else (return Base))))''')
B.compile_blueprint(RULES, warnings_as_errors=True)
assert u.EditorAssetLibrary.save_loaded_asset(RULES, False)
u.log('BUMPIT_NO_CLEAR_BONUS_APPLIED')
