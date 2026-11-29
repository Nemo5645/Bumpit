"""Two HUD fixes (BP_BumpitHUD). Safe to run repeatedly. Run with the editor closed:
UnrealEditor-Cmd.exe Bumpit.uproject -run=pythonscript -script=<this file> -unattended -nullrhi -culture=en

1. Space after walking away from a result. After a ball the game waits on the result screen (Phase 2), and only
   the terminal (station 3) took Space to go on. Walking off with W/A/S/D and coming back to the table left the
   game in Phase 2, where the table ignores Space. AdvanceAfterResult (called every frame from UpdateBoard) now
   takes Space in Phase 2 at any other station too and does what the terminal does: NextStage, then visit
   the next station.
2. The two status boxes at the top left are sized to their text (HUD GetTextSize) instead of a fixed 428 wide,
   so the text never runs past the box at any window size or text length.
In Bumpit_Mood, run apply_cell_door.py afterwards: it puts its RenderBoard / AdvanceAfterResult guards back.
"""
import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(__file__).parent))
helpers = {}
source = (Path(__file__).parent / 'apply_gimmicks.py').read_text(encoding='utf-8-sig')
exec(compile(source.split('with toolset_registry.tool_raising_exceptions():')[0], '<gimmick helpers>', 'exec'), helpers)
function, insert_call, BT = helpers['function'], helpers['insert_call'], helpers['BT']

HUD = u.load_asset('/Game/Bumpit/Blueprints/BP_BumpitHUD')
RULES = u.load_asset('/Game/Bumpit/Blueprints/BP_RoundRules')
helpers['BPS'].update(hud=HUD, rules=RULES)
FONT = '/Game/Bumpit/UI/F_Galmuri.F_Galmuri'
PANEL = '(R=0.016,G=0.01,B=0.008,A=0.86)'
HELP = 'WASD 이동   ·   R 둘러보기   ·   TAB 작업실'

ADVANCE = """
(fn AdvanceAfterResult ()
  (if (and (== (|GetPhase) 2) (and (!= (|GetStation) 3) (and (not (|GetBlending)) (Game|Player|WasInputKeyJustPressed (HUD|GetOwningPlayerController) "SpaceBar"))))
    ; same as Space at the terminal
    (|NextStage)
    (|Visit :NewStation (|NextStation :self (|GetRules)))))
"""

RENDER = f"""
(fn RenderBoard (Width Height)
  (|SetScaleHUD (Math|Float|Min(Float) (/ Width 1200.0) (/ Height 740.0)))
  (|SetOffsetX (* 0.5 (- Width (* 1200.0 (|GetScaleHUD)))))
  (|SetOffsetY (* 0.5 (- Height (* 740.0 (|GetScaleHUD)))))
  ; the two boxes at the top left fit their text (measured at the size it is drawn, in HUD units)
  (bind s (|GetScaleHUD))
  (bind status (|StatusLine :self (|GetRules)))
  (bind (sw sh) (HUD|GetTextSize :Text status :Font "{FONT}" :Scale s))
  (bind (hw hh) (HUD|GetTextSize :Text "{HELP}" :Font "{FONT}" :Scale (* 0.95 s)))
  (bind w (+ 22.0 (/ (Math|Float|Max(Float) sw hw) s)))
  (bind statusH (Math|Float|Max(Float) 34.0 (+ 8.0 (/ sh s))))
  (bind helpY (+ 48.0 statusH))
  (|Panel :X 32.0 :Y 44.0 :W w :H statusH :Tint "{PANEL}")
  (|Label :Caption status :X 43.0 :Y 48.0 :Size 1.0 :Tint "(R=0.92,G=0.62,B=0.22,A=1)")
  (|Panel :X 32.0 :Y helpY :W w :H (Math|Float|Max(Float) 30.0 (+ 6.0 (/ hh s))) :Tint "{PANEL}")
  (|Label :Caption "{HELP}" :X 43.0 :Y (+ helpY 3.0) :Size 0.95 :Tint "(R=0.56,G=0.46,B=0.36,A=1)")
  (if (|GetLooking)
    (|Panel :X 593.0 :Y 369.0 :W 14.0 :H 2.0 :Tint "(R=0.86,G=0.79,B=0.66,A=1)")
    (|Panel :X 599.0 :Y 363.0 :W 2.0 :H 14.0 :Tint "(R=0.86,G=0.79,B=0.66,A=1)"))
  (if (== (|GetStation) 0)
    (|DrawRoom)
    (elif (== (|GetStation) 1)
      (|DrawTable)
      (elif (== (|GetStation) 2)
        (|DrawShop)
        (else
          (|DrawTerminal))))))
"""

with helpers['toolset_registry'].tool_raising_exceptions():
    function(HUD, 'AdvanceAfterResult', [], ADVANCE)
    BT.compile_blueprint(HUD)
    insert_call(HUD, 'UpdateBoard', lambda i: i.type_id == '|UpdateView', 'AdvanceAfterResult')
    # RenderBoard may carry a return node (apply_cell_door.py's early-out): clear everything but the entry
    graph = BT.get_graph(HUD, 'RenderBoard')
    for node in BT.find_nodes(graph):
        if not isinstance(node, u.K2Node_FunctionEntry):
            BT.delete_node(node)
    helpers['transpile'](graph, RENDER)
    BT.compile_blueprint(HUD, warnings_as_errors=True)
    assert u.EditorAssetLibrary.save_loaded_asset(HUD, False)
u.log('BUMPIT_HUD_FIXES_APPLIED')
