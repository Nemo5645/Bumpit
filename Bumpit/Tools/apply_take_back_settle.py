"""Take-backs end at settlement too (2026-12-09). Safe to rerun. Run with the editor closed:
UnrealEditor-Cmd.exe Bumpit.uproject -run=pythonscript -script=<this file> -unattended -nullrhi -culture=en

apply_place_ghost.py lets a piece placed this round go back to the inventory until launch; FreshCells was only
emptied by UpdatePlaceGhost, which runs from the HUD's board drawing. If that did not tick while the ball was in
flight, last round's pieces stayed takeable. BP_BumpitHUD.Settle now empties FreshCells as well (ClearFreshCells,
called right after Settle's SetStation).
"""
from pathlib import Path
import unreal as u

helpers = {}
source = (Path(__file__).parent / 'apply_gimmicks.py').read_text(encoding='utf-8-sig')
exec(compile(source.split('with toolset_registry.tool_raising_exceptions():')[0], '<gimmick helpers>', 'exec'), helpers)
HUD = u.load_asset('/Game/Bumpit/Blueprints/BP_BumpitHUD')
helpers['BPS'].update(hud=HUD)

with helpers['toolset_registry'].tool_raising_exceptions():
    helpers['function'](HUD, 'ClearFreshCells', [], '''
(fn ClearFreshCells ()
  (Utilities|Array|Clear (|GetFreshCells)))''')
    helpers['BT'].compile_blueprint(HUD)
    helpers['insert_call'](HUD, 'Settle', lambda i: i.type_id == '|SetStation', 'ClearFreshCells')
    helpers['BT'].compile_blueprint(HUD, warnings_as_errors=True)
assert u.EditorAssetLibrary.save_loaded_asset(HUD, False)
u.log('BUMPIT_TAKE_BACK_SETTLE_APPLIED')
