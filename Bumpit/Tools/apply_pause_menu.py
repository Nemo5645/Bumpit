"""ESC pause menu (2026-12-10). Safe to rerun. Run with the editor closed:
UnrealEditor-Cmd.exe Bumpit.uproject -run=pythonscript -script=<this file> -unattended -nullrhi -culture=en

  - ESC opens a menu over the game and pauses it (Game|SetGamePaused; the HUD keeps ticking so the menu works):
    계속하기 (close), 재시작 (the game-over ending, then SPACE starts a new game), 설정.
  - 설정: four volumes in 10% steps (HUD MenuVolumes, applied by ApplyVolumes, also at the start of each game):
      전체   SM_MenuVolume overrides the Master sound class and the cell door's own class (not under Master)
      음악   submix SMX_Music        (S_BGM_SafeRoom)
      효과음 submixes SMX_Effects (the one-shots, with its gain and limiter) and SMX_EffectsLoop (the foley loops and
             the door, no gain); a submix's parent is read-only from Python, so both are set rather than nested
      환경음 submix SMX_Ambience     (S_51_Workshop, the room tone)
    Not saved: a new game starts at 100% again. ESC on the settings page goes back, ESC on the main page closes.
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
from blueprint_graph import Graph, B, put, RULES

ROOT = '/Game/Bumpit/Blueprints/'
HUD = u.load_asset(ROOT + 'BP_BumpitHUD')
fn, insert_call, addvars = helper['function'], helper['insert_call'], helper['add_variables']
EAL = u.EditorAssetLibrary

AUDIO = '/Game/Bumpit/Audio'
MIX = AUDIO + '/SM_MenuVolume.SM_MenuVolume'
CLASSES = ['/Engine/EngineSounds/Master.Master', AUDIO + '/Door/SC_CellDoorMetal.SC_CellDoorMetal']
MIXDIR = AUDIO + '/Mix'
KINDS = [('전체', []), ('음악', ['SMX_Music']), ('효과음', ['SMX_Effects', 'SMX_EffectsLoop']), ('환경음', ['SMX_Ambience'])]
# which waves go to which submix (the other effects already go to SMX_Effects)
WAVES = {'SMX_Music': ['Music/S_BGM_SafeRoom'], 'SMX_Ambience': ['Workshop/S_51_Workshop'],
         'SMX_EffectsLoop': ['Workshop/S_01_Charge', 'Workshop/S_09_Roll', 'Workshop/S_17_Magnet', 'Workshop/S_24_Motor',
                            'Door/S_CellSlotOpen', 'Door/S_CellSlotClose']}
DIM, DARK, CARD = '"(R=0,G=0,B=0,A=0.62)"', '"(R=0.016,G=0.01,B=0.008,A=0.94)"', '"(R=0.12,G=0.06,B=0.035,A=1)"'
TAN, ORANGE = '"(R=0.86,G=0.79,B=0.66,A=1)"', '"(R=0.95,G=0.36,B=0.16,A=1)"'
X, W, H = 470, 260, 46
ROWS = [280, 340, 400, 460, 520]  # main page uses the first three; settings: four volumes, then 뒤로


def inside(x, y, w=W, h=H):
    return f'(|InsideRect :PointX px :PointY py :X {x} :Y {y} :W {w} :H {h})'


def volume_row(k, label):
    y = ROWS[k]
    return f'''
  (|Panel :X {X} :Y {y} :W 50 :H {H} :Tint {CARD})
  (|LabelCentered :Caption "-" :CenterX {X + 25} :Y {y + 6} :Size 1.4 :Tint {TAN})
  (|Panel :X {X + W - 50} :Y {y} :W 50 :H {H} :Tint {CARD})
  (|LabelCentered :Caption "+" :CenterX {X + W - 25} :Y {y + 6} :Size 1.4 :Tint {TAN})
  (|LabelCentered :Caption (Utilities|String|BuildString(Integer) "" "{label} " (Math|Float|Round (* (Utilities|Array|Get(acopy) (|GetMenuVolumes) {k}) 100.0)) "%") :CenterX 600 :Y {y + 10} :Size 1.0 :Tint {TAN})'''


def button(caption, y):
    return f'''
  (|Panel :X {X} :Y {y} :W {W} :H {H} :Tint {CARD})
  (|LabelCentered :Caption {caption} :CenterX 600 :Y {y + 10} :Size 1.0 :Tint {TAN})'''


with helper['toolset_registry'].tool_raising_exceptions():
    if not EAL.does_asset_exist(MIX.split('.')[0]):
        u.AssetToolsHelpers.get_asset_tools().create_asset('SM_MenuVolume', AUDIO, u.SoundMix, u.SoundMixFactory())
    assert EAL.save_loaded_asset(u.load_asset(MIX.split('.')[0]), False)

    # ---- submixes per kind of sound
    tools = u.AssetToolsHelpers.get_asset_tools()
    def submix(name):
        path = f'{MIXDIR}/{name}'
        return u.load_asset(path) if EAL.does_asset_exist(path) else tools.create_asset(name, MIXDIR, u.SoundSubmix, u.SoundSubmixFactory())
    subs = {name: submix(name) for _, names in KINDS for name in names}
    for name, waves in WAVES.items():
        for w in waves:
            wave = u.load_asset(f'{AUDIO}/{w}')
            assert wave.get_editor_property('sound_submix_object') in (None, subs[name]), w
            wave.set_editor_property('sound_submix_object', subs[name])
            assert EAL.save_loaded_asset(wave, False), w
    for x in subs.values():
        assert EAL.save_loaded_asset(x, False), x.get_name()
    # every other sound effect must already reach SMX_Effects, or 효과음 would miss it
    placed = {f'{AUDIO}/{w}' for ws in WAVES.values() for w in ws}
    stray = [a for a in EAL.list_assets(AUDIO, recursive=True)
             if a.split('.')[0] not in placed and isinstance(EAL.find_asset_data(a).get_asset(), u.SoundWave)
             and EAL.find_asset_data(a).get_asset().get_editor_property('sound_submix_object') is None]
    assert not stray, stray

    fresh = 'MenuOpen' not in [str(v) for v in B.list_variables(HUD)]
    addvars(HUD, [('MenuOpen', 'bool', None), ('MenuPage', 'int', None), ('MenuCursorWas', 'bool', None),
                  ('MenuVolumes', 'float', helper['ContainerType'].ARRAY)], 'Pause Menu')
    B.compile_blueprint(HUD)
    B.get_default_object(HUD).set_editor_property('MenuVolumes', [1.0] * len(KINDS))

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
    # 재시작 plays the game-over ending the failed last stage plays (BP_RoundRules.TickFailShow's end): State 2, the
    # view shakes, the screen fades to black with "GAME OVER" (DrawTiltOverlay), then Phase 2 and "다시 [SPACE]"
    # restarts through NextStage -> IsGameOver -> RestartGame. Built with nodes: the DSL names Rules' State getter oddly.
    g = Graph(HUD, 'RestartFromMenu', clear=True)
    g.action(ROOT + 'BP_BumpitHUD.BP_BumpitHUD_C:CloseMenu')
    for name, value in (('FailShowSeconds', -1.0), ('ClearShowSeconds', -1.0), ('CoinSeconds', -1.0), ('Tilted', False), ('State', 2)):
        g.set(name, value, RULES)
    g.set('StallKicks', g.get('MaxTilts', RULES), RULES)
    g.action(ROOT + 'BP_TiltView.BP_TiltView_C:Shake', self=g.get('View', RULES))
    g.action('/Script/Engine.GameplayStatics:PlaySound2D', Sound=AUDIO + '/Workshop/S_38_GameOver.S_38_GameOver', VolumeMultiplier=0.85)
    g.set('Phase', 3)
    g.set('BlackoutSeconds', 0.0, RULES)
    overrides = '\n'.join(f'''  (Audio|SetSoundMixClassOverride :InSoundMixModifier "{MIX}" :InSoundClass "{c}" :Volume (Utilities|Array|Get(acopy) (|GetMenuVolumes) 0) :Pitch 1.0 :FadeInTime 0.0 :bApplyToChildren true)'''
                          for c in CLASSES)
    submixes = '\n'.join(f'''  (Audio|SetSubmixOutputVolume(lineargain) :self "{MIXDIR}/{name}.{name}" :InOutputVolume (Utilities|Array|Get(acopy) (|GetMenuVolumes) {k}))'''
                          for k, (_, names) in enumerate(KINDS) for name in names)
    fn(HUD, 'ApplyVolumes', [], f'''
(fn ApplyVolumes ()
{overrides}
  (Audio|PushSoundMixModifier :InSoundMixModifier "{MIX}")
{submixes})''')
    B.compile_blueprint(HUD)
    fn(HUD, 'ChangeVolumeOf', [('Kind', 'int'), ('Step', 'float')], '''
(fn ChangeVolumeOf (Kind Step)
  ; whole tenths, so ten steps always reach 0 and 100%
  (Utilities|Array|SetArrayElem (|GetMenuVolumes) Kind (/ (Math|Float|Clamp(Float) :Value (Math|Float|Round (* (+ (Utilities|Array|Get(acopy) (|GetMenuVolumes) Kind) Step) 10.0)) :Min 0.0 :Max 10.0) 10.0) false)
  (|ApplyVolumes))''')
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
              (|ChangeVolumeOf :Kind 0 :Step -0.1))
            (if {inside(X + W - 50, ROWS[0], 50)}
              (|ChangeVolumeOf :Kind 0 :Step 0.1))
            (if {inside(X, ROWS[1], 50)}
              (|ChangeVolumeOf :Kind 1 :Step -0.1))
            (if {inside(X + W - 50, ROWS[1], 50)}
              (|ChangeVolumeOf :Kind 1 :Step 0.1))
            (if {inside(X, ROWS[2], 50)}
              (|ChangeVolumeOf :Kind 2 :Step -0.1))
            (if {inside(X + W - 50, ROWS[2], 50)}
              (|ChangeVolumeOf :Kind 2 :Step 0.1))
            (if {inside(X, ROWS[3], 50)}
              (|ChangeVolumeOf :Kind 3 :Step -0.1))
            (if {inside(X + W - 50, ROWS[3], 50)}
              (|ChangeVolumeOf :Kind 3 :Step 0.1))
            (if {inside(X, ROWS[len(KINDS)])}
              (|SetMenuPage 0))))))))''')
    fn(HUD, 'DrawPauseMenu', [], f'''
(fn DrawPauseMenu ()
  (if (|GetMenuOpen)
    (|Panel :X -2000 :Y -2000 :W 5200 :H 4740 :Tint {DIM})
    (|Panel :X 440 :Y 200 :W 320 :H (select (== (|GetMenuPage) 0) 270.0 {ROWS[len(KINDS)] + H + 24 - 200}.0) :Tint {DARK})
    (if (== (|GetMenuPage) 0)
      (|LabelCentered :Caption "일시정지" :CenterX 600 :Y 222 :Size 1.3 :Tint {ORANGE}){button('"계속하기"', ROWS[0])}{button('"재시작"', ROWS[1])}{button('"설정"', ROWS[2])}
      (else
        (|LabelCentered :Caption "설정" :CenterX 600 :Y 222 :Size 1.3 :Tint {ORANGE})
{''.join(volume_row(k, label) for k, (label, _) in enumerate(KINDS))}{button('"뒤로"', ROWS[len(KINDS)])}))))''')
    B.compile_blueprint(HUD, warnings_as_errors=True)
    # settings used to have a window-mode row: drop its functions once nothing calls them
    for old in ('ToggleWindowMode', 'IsWindowed', 'ChangeVolume'):  # ChangeVolume: the one-volume version
        if old in [x.get_name() for x in B.list_graphs(HUD)]:
            B.remove_function_graph(HUD, old)
    if 'MenuVolume' in [str(v) for v in B.list_variables(HUD)]:  # the single volume before the four kinds
        B.remove_variable(HUD, 'MenuVolume')
    B.compile_blueprint(HUD, warnings_as_errors=True)
    # a new game (restart reloads the level) starts from the HUD's volumes
    insert_call(HUD, 'InitializeBoard', helper['is_entry'], 'ApplyVolumes')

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
