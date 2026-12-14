"""Bumpit_test only (2026-12-13). Safe to rerun. Run with the editor closed, after apply_test_tweaks.py:
UnrealEditor-Cmd.exe Bumpit.uproject -run=pythonscript -script=<this file> -unattended -nullrhi -culture=en

1. The pounding on the cell door: SoundSources/Door/S_CellDoor_OutsidePounding.wav (mono 48 kHz, 2.2 s) becomes
   /Game/Bumpit/Audio/Door/S_CellDoor_OutsidePounding, set up like the door's own S_CellSlotOpen (sound class,
   submix, attenuation), and is BP_CellDoor.KnockSound: it pounds again and again from the door while a goal-multiplier
   deal note is waiting (every third stage cleared) until the door is clicked and the deal opens.
2. The deal can no longer be passed: no 건너뛰기 row, one of the three offers has to be picked.
3. While the note waits the view is kept in the room (HUD.Visit 0, what TAB does): any station other than the room
   is left as soon as the camera has stopped moving and the stage-clear credit shower is over (that shower ends
   with Visit 2, which used to take the view straight back out to the shop). While it
   pounds the door jolts in towards the room at each of the three bangs in the wav and rattles a little
   (BP_CellDoor.ShakeDoor, KnockPush cm / KnockTilt deg); it is put back where it was when the knocking stops.
"""
from pathlib import Path

import unreal as u

helper = {}
source = (Path(__file__).parent / 'apply_gimmicks.py').read_text(encoding='utf-8-sig')
exec(compile(source.split('with toolset_registry.tool_raising_exceptions():')[0], '<gimmick helpers>', 'exec'), helper)
BT, fn = helper['BT'], helper['function']

ROOT = '/Game/Bumpit/Blueprints/'
HUD, RULES, DOOR = (u.load_asset(ROOT + n) for n in ('BP_BumpitHUD', 'BP_RoundRules', 'BP_CellDoor'))
helper['BPS'].update(hud=HUD, rules=RULES, door=DOOR)
EAL = u.EditorAssetLibrary

WAV = Path(__file__).parent.parent / 'SoundSources' / 'Door' / 'S_CellDoor_OutsidePounding.wav'
DEST = '/Game/Bumpit/Audio/Door'
KNOCK = DEST + '/S_CellDoor_OutsidePounding'
LIKE = DEST + '/S_CellSlotOpen'

DARK, CARD = '"(R=0.016,G=0.01,B=0.008,A=0.9)"', '"(R=0.12,G=0.06,B=0.035,A=1)"'
TAN, ORANGE = '"(R=0.86,G=0.79,B=0.66,A=1)"', '"(R=0.95,G=0.36,B=0.16,A=1)"'
GREEN, RED = '"(R=0.45,G=0.95,B=0.4,A=1)"', '"(R=0.92,G=0.12,B=0.09,A=1)"'
ROWS = [200, 320, 440]
# the three bangs in the wav (5 ms RMS onsets) and their loudness relative to the loudest
HITS, GAINS = [0.025, 0.31, 0.64], [0.93, 0.77, 1.0]

with helper['toolset_registry'].tool_raising_exceptions():
    # 1. the sound
    task = u.AssetImportTask()
    for key, value in (('filename', str(WAV)), ('destination_path', DEST), ('destination_name', 'S_CellDoor_OutsidePounding'),
                       ('replace_existing', True), ('automated', True), ('save', False)):
        task.set_editor_property(key, value)
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    wave, like = u.load_asset(KNOCK), u.load_asset(LIKE)
    assert isinstance(wave, u.SoundWave), KNOCK
    for prop in ('sound_class_object', 'sound_submix_object', 'attenuation_settings'):
        wave.set_editor_property(prop, like.get_editor_property(prop))
    wave.set_editor_property('looping', False)  # TickKnock plays it again the moment it ends
    assert EAL.save_loaded_asset(wave, False)
    BT.compile_blueprint(DOOR)
    u.get_default_object(DOOR.generated_class()).set_editor_property('KnockSound', wave)

    # 3. the note sends you off the table, and the door jolts with every bang
    helper['add_variables'](DOOR, [('KnockActive', 'bool', None), ('KnockStart', 'float', None), ('KnockAmp', 'float', None),
                                   ('KnockHits', 'float', helper['ContainerType'].ARRAY),
                                   ('KnockHitGains', 'float', helper['ContainerType'].ARRAY),
                                   ('KnockBaseLoc', 'Vector', None), ('KnockBaseRot', 'Rotator', None),
                                   ('KnockPush', 'float', None), ('KnockTilt', 'float', None)], 'Knock')
    BT.compile_blueprint(DOOR)
    cdo = u.get_default_object(DOOR.generated_class())
    for name, value in (('KnockHits', HITS), ('KnockHitGains', GAINS), ('KnockPush', 1.6), ('KnockTilt', 0.35)):
        cdo.set_editor_property(name, value)
    fn(DOOR, 'ShakeDoor', [], '''
(fn ShakeDoor ()
  (bind now (Utilities|Time|GetGameTimeinSeconds))
  (bind t (- now (|GetKnockStart)))
  ; each bang: full jolt, gone after 0.2 s
  (|SetKnockAmp 0.0)
  (for i (range (Utilities|Array|Length (|GetKnockHits)))
    (bind dt (- t (Utilities|Array|Get(acopy) (|GetKnockHits) i)))
    (if (>= dt 0.0)
      (bind fall (Math|Float|Max(Float) 0.0 (- 1.0 (* dt 5.0))))
      (|SetKnockAmp (Math|Float|Max(Float) (|GetKnockAmp) (* (Utilities|Array|Get(acopy) (|GetKnockHitGains) i) (* fall fall))))))
  (bind a (|GetKnockAmp))
  ; rattle: a 13 Hz triangle wave between -1 and 1
  (bind wob (- (* 2.0 (Math|Float|Absolute(Float) (- (Math|Float|%(Float) (* now 26.0) 2.0) 1.0))) 1.0))
  (bind (roll pitch yaw) (Math|Rotator|BreakRotator (|GetKnockBaseRot)))
  ; pushed in towards the room (door -Y) and rocking a little
  (Transformation|SetActorLocationAndRotation
    :NewLocation (- (|GetKnockBaseLoc) (* (Math|Vector|GetRightVector (|GetKnockBaseRot)) (* a (|GetKnockPush))))
    :NewRotation (Math|Rotator|MakeRotator (+ roll (* (* a wob) (|GetKnockTilt))) pitch (+ yaw (* (* a wob) (* 0.6 (|GetKnockTilt)))))
    :bSweep false :bTeleport true))''')
    BT.compile_blueprint(DOOR)
    fn(DOOR, 'TickKnock', [], '''
(fn TickKnock ()
  (Utilities|IsValid (|GetHud)
    (:"Is Valid"
      (if (|LaneDealReady :self (|GetHud))
        (if (not (|GetKnockActive))
          (|SetKnockActive true)
          (|SetKnockBaseLoc (Transformation|GetActorLocation))
          (|SetKnockBaseRot (Transformation|GetActorRotation)))
        ; off the table / shop, into the room (as TAB does) - every frame until the note is opened, once the camera
        ; is not moving and the stage-clear credit shower (which ends with Visit 2) is over
        (if (and (!= (|GetStation :self (|GetHud)) 0)
                 (and (not (|GetBlending :self (|GetHud))) (< (|GetCoinSeconds :self (|GetRules :self (|GetHud))) 0.0)))
          (|Visit :self (|GetHud) :NewStation 0))
        (|ShakeDoor)
        (Utilities|IsValid (|GetKnockSound)
          (:"Is Valid"
            (Utilities|IsValid (|GetKnockAudio)
              (:"Is Valid"
                (if (not (Audio|Components|Audio|IsPlaying (|GetKnockAudio)))
                  (Audio|Components|Audio|Play (|GetKnockAudio))
                  (|SetKnockStart (Utilities|Time|GetGameTimeinSeconds))))
              (:"Is Not Valid"
                (|SetKnockAudio (Audio|SpawnSoundatLocation :Sound (|GetKnockSound) :Location (Transformation|GetActorLocation) :VolumeMultiplier (|GetKnockVolume) :bAutoDestroy false))
                (|SetKnockStart (Utilities|Time|GetGameTimeinSeconds))))))
        (else
          (if (|GetKnockActive)
            (|SetKnockActive false)
            (Transformation|SetActorLocationAndRotation :NewLocation (|GetKnockBaseLoc) :NewRotation (|GetKnockBaseRot) :bSweep false :bTeleport true))
          (Utilities|IsValid (|GetKnockAudio)
            (:"Is Valid"
              (if (Audio|Components|Audio|IsPlaying (|GetKnockAudio))
                (Audio|Components|Audio|Stop (|GetKnockAudio))))))))))''')
    BT.compile_blueprint(DOOR, warnings_as_errors=True)
    assert EAL.save_loaded_asset(DOOR, False)

    # 2. no passing on the deal
    fn(HUD, 'TickLaneDeal', [], f'''
(fn TickLaneDeal ()
  (if (and (> (|GetLaneDealStep) 0) (and (== (|GetStation) 1) (and (== (|GetPhase) 0) (not (|GetBlending)))))
    (bind (hit x y) (|ClickedHudPoint))
    (if (== (|GetLaneDealStep) 1)
      (if hit
        (if (|InsideRect :PointX x :PointY y :X 40 :Y {ROWS[0]} :W 310 :H 108)
          (|PickLaneDeal :Row 0)
          (elif (|InsideRect :PointX x :PointY y :X 40 :Y {ROWS[1]} :W 310 :H 108)
            (|PickLaneDeal :Row 1)
            (elif (|InsideRect :PointX x :PointY y :X 40 :Y {ROWS[2]} :W 310 :H 108)
              (|PickLaneDeal :Row 2))))))))''')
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
    (|Panel :X 30 :Y 150 :W 330 :H 410 :Tint {DARK})
    (|Label :Caption "철문 아래 쪽지 · 골 배율 거래" :X 44 :Y 162 :Size 0.95 :Tint {ORANGE})
    {card(0, ROWS[0])}
    {card(1, ROWS[1])}
    {card(2, ROWS[2])}
    (elif (|LaneDealReady)
      (|Panel :X 30 :Y 150 :W 330 :H 76 :Tint {DARK})
      (|Label :Caption "철문 아래에 쪽지가 있다" :X 44 :Y 162 :Size 0.95 :Tint {ORANGE})
      (|Label :Caption "작업실(TAB)에서 철문을 클릭" :X 44 :Y 194 :Size 0.82 :Tint {TAN}))))''')
    BT.compile_blueprint(HUD, warnings_as_errors=True)
    assert EAL.save_loaded_asset(HUD, False)
u.log('BUMPIT_KNOCK_FORCED_DEAL_APPLIED')
