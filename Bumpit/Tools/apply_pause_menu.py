"""ESC pause menu (2026-12-10). Safe to rerun. Run with the editor closed:
UnrealEditor-Cmd.exe Bumpit.uproject -run=pythonscript -script=<this file> -unattended -nullrhi -culture=en

  - ESC opens a menu over the game and pauses it (Game|SetGamePaused; the HUD keeps ticking so the menu works):
    계속하기 (close), 재시작 (BP_RoundRules.RestartGame: reloads the level), 설정.
  - 설정: sound volume in 10% steps (SM_MenuVolume overrides the Master class and the cell door's own class, which is
    not under Master) and window mode (창 / 전체 창). ESC on the settings page goes back, ESC on the main page closes.
  - While the menu is open UpdateBoard returns at once, so no game input gets through.
  - In PIE the editor's "stop" key is Escape too: rebind it (Editor Preferences > Keyboard Shortcuts > Stop) to try ESC
    there; a packaged game gets ESC as is.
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
HUD = u.load_asset(ROOT + 'BP_BumpitHUD')
fn, insert_call, addvars = helper['function'], helper['insert_call'], helper['add_variables']
EAL = u.EditorAssetLibrary

AUDIO = '/Game/Bumpit/Audio'
MIX = AUDIO + '/SM_MenuVolume.SM_MenuVolume'
CLASSES = ['/Engine/EngineSounds/Master.Master', AUDIO + '/SC_CellDoorMetal.SC_CellDoorMetal']
DIM, DARK, CARD = '"(R=0,G=0,B=0,A=0.62)"', '"(R=0.016,G=0.01,B=0.008,A=0.94)"', '"(R=0.12,G=0.06,B=0.035,A=1)"'
TAN, ORANGE = '"(R=0.86,G=0.79,B=0.66,A=1)"', '"(R=0.95,G=0.36,B=0.16,A=1)"'
X, W, H = 470, 260, 46
ROWS = [280, 340, 400]


def inside(x, y, w=W, h=H):
    return f'(|InsideRect :PointX px :PointY py :X {x} :Y {y} :W {w} :H {h})'


def button(caption, y):
    return f'''
  (|Panel :X {X} :Y {y} :W {W} :H {H} :Tint {CARD})
  (|LabelCentered :Caption {caption} :CenterX 600 :Y {y + 10} :Size 1.0 :Tint {TAN})'''


with helper['toolset_registry'].tool_raising_exceptions():
    if not EAL.does_asset_exist(MIX.split('.')[0]):
        u.AssetToolsHelpers.get_asset_tools().create_asset('SM_MenuVolume', AUDIO, u.SoundMix, u.SoundMixFactory())
    assert EAL.save_loaded_asset(u.load_asset(MIX.split('.')[0]), False)

    fresh = 'MenuOpen' not in [str(v) for v in B.list_variables(HUD)]
    addvars(HUD, [('MenuOpen', 'bool', None), ('MenuPage', 'int', None), ('MenuCursorWas', 'bool', None),
                  ('MenuVolume', 'float', None)], 'Pause Menu')
    B.compile_blueprint(HUD)
    B.get_default_object(HUD).set_editor_property('MenuVolume', 1.0)

    fn(HUD, 'OpenMenu', [], '''
(fn OpenMenu ()
  (|SetMenuOpen true)
  (|SetMenuPage 0)
  (|SetMenuCursorWas (Class|PlayerController|GetShowMouseCursor :self (HUD|GetOwningPlayerController)))
  (Class|PlayerController|SetShowMouseCursor :self (HUD|GetOwningPlayerController) :bShowMouseCursor true)
  (Actor|Tick|SetTickablewhenPaused :bTickableWhenPaused true)
  (Game|SetGamePaused :bPaused true))''')
    fn(HUD, 'CloseMenu', [], '''
(fn CloseMenu ()
  (|SetMenuOpen false)
  (Game|SetGamePaused :bPaused false)
  (Class|PlayerController|SetShowMouseCursor :self (HUD|GetOwningPlayerController) :bShowMouseCursor (|GetMenuCursorWas)))''')
    B.compile_blueprint(HUD)
    # the DSL can't tell BP_RoundRules.RestartGame from GameMode's: build it with nodes
    g = Graph(HUD, 'RestartFromMenu', clear=True)
    g.action(ROOT + 'BP_BumpitHUD.BP_BumpitHUD_C:CloseMenu')
    g.exec(g.rulecall('RestartGame'))
    overrides = '\n'.join(f'''  (Audio|SetSoundMixClassOverride :InSoundMixModifier "{MIX}" :InSoundClass "{c}" :Volume (|GetMenuVolume) :Pitch 1.0 :FadeInTime 0.0 :bApplyToChildren true)'''
                          for c in CLASSES)
    fn(HUD, 'ChangeVolume', [('Step', 'float')], f'''
(fn ChangeVolume (Step)
  ; whole tenths, so ten steps always reach 0 and 100%
  (|SetMenuVolume (/ (Math|Float|Clamp(Float) :Value (Math|Float|Round (* (+ (|GetMenuVolume) Step) 10.0)) :Min 0.0 :Max 10.0) 10.0))
{overrides}
  (Audio|PushSoundMixModifier :InSoundMixModifier "{MIX}"))''')
    # EWindowMode compared as a byte (Windowed = 2): the DSL's == won't take the enum
    new = 'IsWindowed' not in [x.get_name() for x in B.list_graphs(HUD)]
    g = Graph(HUD, 'IsWindowed', clear=True)
    if new:
        g.e.add_graph_output_parameter('ReturnValue', B._make_variable_type('bool'))
    settings = g.action('/Script/Engine.GameUserSettings:GetGameUserSettings').find_output_pin('ReturnValue')
    mode = g.call('/Script/Engine.GameUserSettings:GetFullscreenMode', self=settings).find_output_pin('ReturnValue')
    g.ret(g.math('EqualEqual_ByteByte', mode, 2))
    B.compile_blueprint(HUD, warnings_as_errors=True)
    fn(HUD, 'ToggleWindowMode', [], '''
(fn ToggleWindowMode ()
  (bind s (Settings|GetGameUserSettings))
  (if (|IsWindowed)
    (Settings|SetFullscreenMode :self s :InFullscreenMode "WindowedFullscreen")
    (else
      (Settings|SetFullscreenMode :self s :InFullscreenMode "Windowed")))
  (Settings|ApplySettings :self s :bCheckForCommandLineOverrides false))''')
    B.compile_blueprint(HUD, warnings_as_errors=True)

    fn(HUD, 'TickPauseMenu', [], f'''
(fn TickPauseMenu ()
  (if (Game|Player|WasInputKeyJustPressed (HUD|GetOwningPlayerController) "Escape")
    (if (|GetMenuOpen)
      (if (== (|GetMenuPage) 1)
        (|SetMenuPage 0)
        (else
          (|CloseMenu)))
      (else
        (|OpenMenu)))
    (elif (|GetMenuOpen)
      (bind (hit px py) (|ClickedHudPoint))
      (if hit
        (if (== (|GetMenuPage) 0)
          (if {inside(X, ROWS[0])}
            (|CloseMenu)
            (elif {inside(X, ROWS[1])}
              (|RestartFromMenu)
              (elif {inside(X, ROWS[2])}
                (|SetMenuPage 1))))
          (else
            (if {inside(X, ROWS[0], 50)}
              (|ChangeVolume :Step -0.1)
              (elif {inside(X + W - 50, ROWS[0], 50)}
                (|ChangeVolume :Step 0.1)
                (elif {inside(X, ROWS[1])}
                  (|ToggleWindowMode)
                  (elif {inside(X, ROWS[2])}
                    (|SetMenuPage 0)))))))))))''')
    fn(HUD, 'DrawPauseMenu', [], f'''
(fn DrawPauseMenu ()
  (if (|GetMenuOpen)
    (|Panel :X -2000 :Y -2000 :W 5200 :H 4740 :Tint {DIM})
    (|Panel :X 440 :Y 200 :W 320 :H 270 :Tint {DARK})
    (if (== (|GetMenuPage) 0)
      (|LabelCentered :Caption "일시정지" :CenterX 600 :Y 222 :Size 1.3 :Tint {ORANGE}){button('"계속하기"', ROWS[0])}{button('"재시작"', ROWS[1])}{button('"설정"', ROWS[2])}
      (else
        (|LabelCentered :Caption "설정" :CenterX 600 :Y 222 :Size 1.3 :Tint {ORANGE})
        (|Panel :X {X} :Y {ROWS[0]} :W 50 :H {H} :Tint {CARD})
        (|LabelCentered :Caption "-" :CenterX {X + 25} :Y {ROWS[0] + 6} :Size 1.4 :Tint {TAN})
        (|Panel :X {X + W - 50} :Y {ROWS[0]} :W 50 :H {H} :Tint {CARD})
        (|LabelCentered :Caption "+" :CenterX {X + W - 25} :Y {ROWS[0] + 6} :Size 1.4 :Tint {TAN})
        (|LabelCentered :Caption (Utilities|String|BuildString(Integer) "" "소리 " (Math|Float|Round (* (|GetMenuVolume) 100.0)) "%") :CenterX 600 :Y {ROWS[0] + 10} :Size 1.0 :Tint {TAN}){button('(select (|IsWindowed) "화면: 창" "화면: 전체 창")', ROWS[1])}{button('"뒤로"', ROWS[2])}))))''')
    B.compile_blueprint(HUD, warnings_as_errors=True)

    # ESC is read after UpdateBoard (which returns at once while the menu is open); the menu draws over everything
    insert_call(HUD, 'EventGraph', lambda i: i.type_id == '|UpdateBoard', 'TickPauseMenu')
    insert_call(HUD, 'EventGraph', lambda i: i.type_id == '|DrawTiltOverlay', 'DrawPauseMenu')
    if fresh:
        g = Graph(HUD, 'UpdateBoard')
        entry = next(i for i in helper['infos_of'](g.g) if helper['is_entry'](i))
        first = [B._resolve_pin(p) for p in helper['pin'](entry, 'then').connected_pins]
        assert len(first) == 1
        g.entry.break_pin_links()
        g.reject(g.get('MenuOpen'))
        put(first[0], g.tail)
    B.compile_blueprint(HUD, warnings_as_errors=True)

assert EAL.save_loaded_asset(HUD, False)
u.log('BUMPIT_PAUSE_MENU_APPLIED')
