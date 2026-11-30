"""Locked cell door with a sliding observation slot (BP_CellDoor). Safe to run repeatedly. Run with the editor closed:
UnrealEditor-Cmd.exe Bumpit.uproject -run=pythonscript -script=<this file> -unattended -nullrhi -culture=en

The door replaces the old barred red door on the right wall of the workshop (map actors Cell 42-48), between the
pillars at x -805 and -560. Door body, lock and slot cover are separate components; the colours are the room's own
(rusted wall red MI_Cell_280_115_56, iron MI_Cell_75_85_82).

Look at the door from the workshop floor (station 0, within InteractDistance) and left-click:
  1 Approach   the camera glides to the slot (ApproachSeconds, SlotFov)
  2 Opening    the iron cover slides aside (CoverTravel, CoverOpenSeconds) with one metal scrape
  3 Entering   the camera leans into the slot while the screen goes dark (ViewSwitchSeconds / 2);
               every sound in the game is muted (SM_CellSilence pushes Master to 0)
  4 Observing  the observe camera fills the whole screen with what stands around ObserveSpot - and no sound at
               all. The mouse looks around within LookYawLimit / LookPitchLimit. W, A, S or D leaves.
               (The Downtown West street and basement lightwell are placed around ObserveSpot by apply_lightwell.py.)
  5 Leaving    dark again (ViewSwitchSeconds / 2), the sound starts coming back (SoundMix fade out)
  6 Closing    the cover slides shut with a clank while the camera glides back to where the player stood
               (CoverCloseSeconds, ReturnSeconds); then walking and looking work as before.
While the door is busy the HUD's walking, looking, station keys and its panels are held (BP_BumpitHUD DoorBusy /
DoorHideHud); while the door is aimed at, a click opens the slot instead of the HUD's own click-to-focus (DoorAimed).
RequestObserve / RequestLeave / AddLook do the same as the click, the keys and the mouse (for tests or scripts).

ObserveSpot sits far above the workshop (OUT) so whatever is built there never shows over the room's walls. The metal sounds (S_CellSlotOpen/Close)
use their own sound class, SC_CellDoorMetal, outside Master, so the silence never cuts them.
"""
import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(__file__).parent))
helpers = {}
source = (Path(__file__).parent / 'apply_gimmicks.py').read_text(encoding='utf-8-sig')
exec(compile(source.split('with toolset_registry.tool_raising_exceptions():')[0], '<gimmick helpers>', 'exec'), helpers)
function, add_variables, add_component, subobjects = helpers['function'], helpers['add_variables'], helpers['add_component'], helpers['subobjects']
colour_material, transpile = helpers['colour_material'], helpers['transpile']
BT = helpers['BT']
from blueprint_graph import Graph, put

ROOT = '/Game/Bumpit/Blueprints/'
AUDIO = '/Game/Bumpit/Audio/Door'
MAP = '/Game/Bumpit/Maps/BumpitCell'
EAL, MEL = u.EditorAssetLibrary, u.MaterialEditingLibrary
HUD = u.load_asset(ROOT + 'BP_BumpitHUD')
DOOR_PATH = ROOT + 'BP_CellDoor'

DOOR_AT = u.Vector(-682.5, 462.0, -235.0)      # bottom centre of the door, on the floor; the slab is y 456..468
OLD_DOOR = ['Cell %d' % i for i in range(42, 49)]
W, H, T = 230.0, 470.0, 12.0                    # door width, height, thickness
SLOT_X, SLOT_Z, SLOT_W, SLOT_H = 42.0, 395.0, 100.0, 30.0   # slot centre (door space; -X is the viewer's right)
OUT = (0.0, 0.0, 40000.0)                       # meadow origin in door space (ground level there)
PARAMS = {'InteractDistance': 420.0, 'ApproachSeconds': 0.9, 'SlotFov': 56.0, 'CoverTravel': 104.0,
          'CoverOpenSeconds': 0.55, 'CoverCloseSeconds': 0.45, 'ViewSwitchSeconds': 0.7, 'ObserveFov': 82.0,
          'LookYawLimit': 30.0, 'LookPitchLimit': 14.0, 'LookSpeed': 0.35, 'ReturnSeconds': 0.9,
          'OpenVolume': 0.95, 'CloseVolume': 0.9}

RUST, IRON, DARK, BLACK = 'MI_Cell_280_115_56', 'MI_Cell_75_85_82', 'MI_Cell_20_27_31', 'MI_Cell_15_20_25'
CUBE, SPHERE, CYL = '/Engine/BasicShapes/Cube', '/Engine/BasicShapes/Sphere', '/Engine/BasicShapes/Cylinder'


def mat(name):
    return u.load_asset('/Game/Bumpit/Materials/' + name)


# --- Sound -----------------------------------------------------------------------------------------------
def build_sound():
    EAL.make_directory(AUDIO)
    tools = u.AssetToolsHelpers.get_asset_tools()
    cls_path = AUDIO + '/SC_CellDoorMetal'
    metal = u.load_asset(cls_path) if EAL.does_asset_exist(cls_path) else tools.create_asset('SC_CellDoorMetal', AUDIO, u.SoundClass, u.SoundClassFactory())
    EAL.save_loaded_asset(metal)
    for name in ('S_CellSlotOpen', 'S_CellSlotClose'):
        path = AUDIO + '/' + name
        wave = u.load_asset(path) if EAL.does_asset_exist(path) else EAL.duplicate_asset('/Game/Bumpit/Audio/Workshop/S_07_Gate', path)
        wave.set_editor_property('sound_class_object', metal)
        EAL.save_loaded_asset(wave)
    mix_path = AUDIO + '/SM_CellSilence'
    mix = u.load_asset(mix_path) if EAL.does_asset_exist(mix_path) else tools.create_asset('SM_CellSilence', AUDIO, u.SoundMix, u.SoundMixFactory())
    adj = u.SoundClassAdjuster()
    adj.set_editor_property('sound_class_object', u.load_asset('/Engine/EngineSounds/Master'))
    adj.set_editor_property('volume_adjuster', 0.0)
    adj.set_editor_property('apply_to_children', True)
    mix.set_editor_property('sound_class_effects', [adj])
    mix.set_editor_property('fade_in_time', 0.12)
    mix.set_editor_property('fade_out_time', 0.9)
    mix.set_editor_property('duration', -1.0)
    EAL.save_loaded_asset(mix)


# --- Components ------------------------------------------------------------------------------------------
def make_door_bp():
    if EAL.does_asset_exist(DOOR_PATH):
        return u.load_asset(DOOR_PATH)
    factory = u.BlueprintFactory()
    factory.set_editor_property('parent_class', u.Actor)
    return u.AssetToolsHelpers.get_asset_tools().create_asset('BP_CellDoor', ROOT.rstrip('/'), u.Blueprint, factory)


def ensure_root(bp):
    sub, actor_handle, found = subobjects(bp)
    if 'DefaultSceneRoot' in found:
        return
    params = u.AddNewSubobjectParams(parent_handle=actor_handle, new_class=u.SceneComponent, blueprint_context=bp)
    handle, reason = sub.add_new_subobject(params)
    sub.rename_subobject(handle, u.Text('DefaultSceneRoot'))


def place(c, loc, scale=(1, 1, 1), rot=(0, 0, 0)):
    c.set_editor_property('relative_location', u.Vector(*loc))
    c.set_editor_property('relative_rotation', u.Rotator(roll=rot[0], pitch=rot[1], yaw=rot[2]))
    c.set_editor_property('relative_scale3d', u.Vector(*scale))


def mesh_part(bp, name, mesh, material, loc, size, rot=(0, 0, 0)):
    """A cube (size in cm) or other basic shape for the door, lock or cover."""
    c = add_component(bp, name, u.StaticMeshComponent)
    c.set_editor_property('static_mesh', u.load_asset(mesh))
    c.set_editor_property('override_materials', [mat(material)])
    c.set_editor_property('mobility', u.ComponentMobility.MOVABLE)
    c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    place(c, loc, tuple(s / 100.0 for s in size), rot)
    return c


def box(x0, x1, y0, y1, z0, z1):
    return ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (x1 - x0, y1 - y0, z1 - z0)


def configure_outdoor_lens(obs):
    pp = u.PostProcessSettings()
    for k, v in (('vignette_intensity', 0.10), ('film_grain_intensity', 0.0), ('bloom_intensity', 0.18),
                 ('motion_blur_amount', 0.0), ('auto_exposure_speed_up', 20.0), ('auto_exposure_speed_down', 20.0)):
        pp.set_editor_property('override_' + k, True)
        pp.set_editor_property(k, v)
    obs.set_editor_property('post_process_settings', pp)
    obs.set_editor_property('post_process_blend_weight', 1.0)


def build_door(bp):
    hw = W / 2
    sx0, sx1 = SLOT_X - SLOT_W / 2, SLOT_X + SLOT_W / 2
    sz0, sz1 = SLOT_Z - SLOT_H / 2, SLOT_Z + SLOT_H / 2
    y0, y1 = -T / 2, T / 2
    # door body: four slabs around the slot opening (so the slot is a real hole)
    for name, b in (('DoorBodyLower', box(-hw, hw, y0, y1, 0, sz0)), ('DoorBodyUpper', box(-hw, hw, y0, y1, sz1, H)),
                    ('DoorBodyLeft', box(sx1, hw, y0, y1, sz0, sz1)), ('DoorBodyRight', box(-hw, sx0, y0, y1, sz0, sz1))):
        mesh_part(bp, name, CUBE, RUST, *b)
    mesh_part(bp, 'DoorSlotBack', CUBE, BLACK, *box(sx0, sx1, y1 - 1.5, y1, sz0, sz1))
    # iron trim: frame, two bands, slot rim, rivets (one instanced mesh)
    trim = add_component(bp, 'DoorTrim', u.InstancedStaticMeshComponent)
    trim.set_editor_property('static_mesh', u.load_asset(CUBE))
    trim.set_editor_property('override_materials', [mat(IRON)])
    trim.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    trim.clear_instances()
    fy = y0 - 1.0
    pieces = [box(hw - 9, hw, fy - 1, fy + 1, 0, H), box(-hw, -hw + 9, fy - 1, fy + 1, 0, H),
              box(-hw, hw, fy - 1, fy + 1, H - 9, H), box(-hw, hw, fy - 1, fy + 1, 0, 9),
              box(-hw + 9, hw - 9, fy - 1, fy + 1, 112, 124), box(-hw + 9, hw - 9, fy - 1, fy + 1, 262, 274),
              box(sx0 - 4, sx1 + 4, fy - 1, fy + 1, sz1, sz1 + 4), box(sx0 - 4, sx1 + 4, fy - 1, fy + 1, sz0 - 4, sz0),
              box(sx1, sx1 + 4, fy - 1, fy + 1, sz0, sz1)]
    for z in (118.0, 268.0):
        for i in range(7):
            x = -hw + 22 + i * (W - 44) / 6
            pieces.append(box(x - 2, x + 2, fy - 2.5, fy, z - 2, z + 2))
    for x in (hw - 4.5, -hw + 4.5):
        for z in (30.0, 160.0, 310.0, 440.0):
            pieces.append(box(x - 2, x + 2, fy - 2.5, fy, z - 2, z + 2))
    for (loc, size) in pieces:
        trim.add_instance(u.Transform(location=u.Vector(*loc), scale=u.Vector(*(s / 100.0 for s in size))), False)
    # slot cover: rails, the sliding plate with its knob, and the housing it slides under (viewer's right)
    cy = y0 - 3.0
    mesh_part(bp, 'CoverRailTop', CUBE, IRON, *box(-hw + 4, sx1 + 6, cy - 2, cy + 1, sz1 + 4, sz1 + 8))
    mesh_part(bp, 'CoverRailBottom', CUBE, IRON, *box(-hw + 4, sx1 + 6, cy - 2, cy + 1, sz0 - 8, sz0 - 4))
    mesh_part(bp, 'Cover', CUBE, IRON, (SLOT_X, cy, SLOT_Z), (SLOT_W + 8, 3.0, SLOT_H + 8))
    mesh_part(bp, 'CoverKnob', CUBE, DARK, (SLOT_X + 46, cy - 3.5, SLOT_Z), (5.0, 5.0, 12.0))
    mesh_part(bp, 'CoverHousing', CUBE, IRON, *box(-hw + 2, sx0 + 4, cy - 6, cy - 1.5, sz0 - 10, sz1 + 10))
    # lock on the viewer's right edge, about two thirds up
    lz = 300.0
    mesh_part(bp, 'LockHasp', CUBE, IRON, *box(-hw - 2, -hw + 22, fy - 2, fy + 1, lz - 16, lz + 16))
    mesh_part(bp, 'LockBody', CUBE, DARK, *box(-hw - 16, -hw + 14, fy - 16, fy - 4, lz - 34, lz))
    mesh_part(bp, 'LockShackleLeft', CYL, IRON, (-hw - 9, fy - 10, lz + 12), (5.0, 5.0, 26.0))
    mesh_part(bp, 'LockShackleRight', CYL, IRON, (-hw + 7, fy - 10, lz + 12), (5.0, 5.0, 26.0))
    mesh_part(bp, 'LockShackleTop', CUBE, IRON, *box(-hw - 12, -hw + 10, fy - 13, fy - 7, lz + 22, lz + 28))
    mesh_part(bp, 'LockKeyhole', CUBE, BLACK, *box(-hw - 3, -hw + 1, fy - 16.6, fy - 16, lz - 26, lz - 14))
    # camera marks and cameras
    for name, loc in (('SlotView', (SLOT_X, -115.0, SLOT_Z)), ('SlotPush', (SLOT_X, -12.0, SLOT_Z)),
                      ('ObserveSpot', (OUT[0], OUT[1], OUT[2] + 230.0))):
        c = add_component(bp, name, u.SceneComponent)
        place(c, loc, rot=(0, 0, 90))
    lens = helpers['subobjects'](u.load_asset(ROOT + 'BP_WorkshopCamera'))[2]['CameraComponent'][1]
    slot_cam = add_component(bp, 'SlotCam', u.CameraComponent)
    slot_cam.set_editor_property('post_process_settings', lens.get_editor_property('post_process_settings'))
    slot_cam.set_editor_property('post_process_blend_weight', 1.0)
    slot_cam.set_editor_property('constrain_aspect_ratio', False)
    place(slot_cam, (SLOT_X, -115.0, SLOT_Z), rot=(0, 0, 90))
    obs = add_component(bp, 'ObserveCam', u.CameraComponent)
    obs.set_editor_property('auto_activate', False)
    configure_outdoor_lens(obs)
    obs.set_editor_property('field_of_view', PARAMS['ObserveFov'])
    obs.set_editor_property('constrain_aspect_ratio', False)
    place(obs, (OUT[0], OUT[1], OUT[2] + 230.0), rot=(0, 0, 90))


OLD_OUTSIDE = ['OutSky', 'OutGround', 'OutPath', 'OutFence', 'OutTrunk', 'OutLeaves', 'OutBushes', 'OutFlowers', 'OutBlooms',
               'OutHouse', 'OutRoof', 'OutHills', 'OutFarHills', 'OutClouds', 'OutSun', 'OutSunLight']
OLD_MATERIALS = ['MI_Out_' + n for n in ('Grass', 'Path', 'Bark', 'Leaf', 'Hill', 'FarHill', 'Sky', 'Cloud', 'Sun', 'House', 'Roof',
                                         'Fence', 'Flower', 'Bloom')]


def remove_old_outside(bp):
    """The first version built a sunny meadow around ObserveSpot; it is taken out again (a real-looking
    outside comes later). Its components and materials are deleted."""
    sub, actor_handle, found = subobjects(bp)
    for name in OLD_OUTSIDE:
        if name in found:
            sub.delete_subobject(actor_handle, found[name][0], bp)
            u.log('CELL_DOOR removed ' + name)


def remove_old_materials():
    for name in OLD_MATERIALS:
        path = '/Game/Bumpit/Materials/' + name
        if EAL.does_asset_exist(path):
            EAL.delete_asset(path)
            u.log('CELL_DOOR deleted ' + path)


# --- Logic -----------------------------------------------------------------------------------------------
OPEN, CLOSE, MIX = AUDIO + '/S_CellSlotOpen.S_CellSlotOpen', AUDIO + '/S_CellSlotClose.S_CellSlotClose', AUDIO + '/SM_CellSilence.SM_CellSilence'
HUD_CLASS = ROOT + 'BP_BumpitHUD.BP_BumpitHUD_C'
BLACKC = '(R=0,G=0,B=0,A=1)'


def smooth(a):
    return f'(* (* {a} {a}) (- 3.0 (* 2.0 {a})))'


def upto(t, d):
    return f'(Math|Float|Min(Float) 1.0 (/ {t} (Math|Float|Max(Float) 0.01 {d})))'


def use(cam, on):
    return f'(Components|Activation|SetActive :self (|Get{cam}) :bNewActive {"true" if on else "false"} :bReset false)'


def fade(a, b, hold):
    return (f'(CameraFades|StartCameraFade :self (Game|GetPlayerCameraManager :PlayerIndex 0) :FromAlpha {a} :ToAlpha {b} '
            f':Duration (* 0.5 (|GetViewSwitchSeconds)) :Color "{BLACKC}" :bShouldFadeAudio false :bHoldWhenFinished {hold})')


def sound(path, vol):
    return f'(Audio|PlaySound2D :Sound "{path}" :VolumeMultiplier (|Get{vol}))'


PLACE_SLOT_CAM = """
(fn PlaceSlotCam (Pose Fov)
  (Class|CameraComponent|SetPostProcessBlendWeight :self (|GetSlotCam) :PostProcessBlendWeight (Class|CameraComponent|GetPostProcessBlendWeight (Class|CameraActor|GetCameraComponent (|GetViewCamera :self (|GetHud)))))
  (Transformation|SetWorldTransform :self (|GetSlotCam) :NewTransform Pose :bSweep false :bTeleport true)
  (Class|CameraComponent|SetFieldOfView :self (|GetSlotCam) :FieldOfView Fov))
"""

SET_COVER = f"""
(fn MoveCover (Amount)
  (|SetCoverOpen Amount)
  (bind x (- {SLOT_X} (* (|GetCoverTravel) Amount)))
  (Transformation|SetRelativeLocation :self (|GetCover) :NewLocation (Math|Vector|MakeVector x {-T / 2 - 3.0} {SLOT_Z}) :bSweep false :bTeleport true)
  (Transformation|SetRelativeLocation :self (|GetCoverKnob) :NewLocation (Math|Vector|MakeVector (+ x 46.0) {-T / 2 - 6.5} {SLOT_Z}) :bSweep false :bTeleport true))
"""

AIM_OBSERVE = """
(fn AimObserveCam ()
  (Transformation|SetRelativeLocationAndRotation :self (|GetObserveCam) :NewLocation (|GetObserveAt) :NewRotation (Math|Rotator|MakeRotator 0.0 (+ 22.0 (|GetLookPitch)) (+ 90.0 (|GetLookYaw))) :bSweep false :bTeleport true))
"""

ADD_LOOK = """
(fn AddLook (DX DY)
  (|SetLookYaw (Math|Float|Clamp(Float) (+ (|GetLookYaw) (* DX (|GetLookSpeed))) (- 0.0 (|GetLookYawLimit)) (|GetLookYawLimit)))
  (|SetLookPitch (Math|Float|Clamp(Float) (+ (|GetLookPitch) (* DY (|GetLookSpeed))) (- 0.0 (|GetLookPitchLimit)) (|GetLookPitchLimit)))
  (|AimObserveCam))
"""

REQUEST_OBSERVE = """
(fn RequestObserve ()
  ; only from idle: a click while the door is busy is not kept for later
  (if (== (|GetState) 0)
    (|SetWantObserve true)))
"""

REQUEST_LEAVE = """
(fn RequestLeave ()
  (|SetWantLeave true))
"""

DOOR_AIM = f"""
(fn DoorAim ()
  (bind hud (|GetHud))
  (bind cam (|GetViewCamera :self hud))
  (bind xf (Transformation|GetActorTransform))
  (bind eye (Math|Transform|InverseTransformLocation xf (Transformation|GetActorLocation cam)))
  (bind dir (Math|Transform|InverseTransformDirection xf (Transformation|GetActorForwardVector cam)))
  (bind dy (.y dir))
  (bind t (/ (- {-T / 2} (.y eye)) (Math|Float|Max(Float) 0.01 dy)))
  (bind hx (+ (.x eye) (* (.x dir) t)))
  (bind hz (+ (.z eye) (* (.z dir) t)))
  (bind onDoor (and (and (> dy 0.05) (< t (|GetInteractDistance))) (and (< (Math|Float|Absolute(Float) hx) {W / 2 + 20}) (and (> hz -10.0) (< hz {H + 10})))))
  (bind ready (and (== (|GetStation :self hud) 0) (and (|GetLooking :self hud) (and (not (|GetBlending :self hud)) (!= (|GetPhase :self hud) 1)))))
  (|SetAimed (and (== (|GetState) 0) (and onDoor ready))))
"""

DOOR_RUN = f"""
(fn DoorRun (Delta)
  (bind hud (|GetHud))
  (bind pc (Game|GetPlayerController :PlayerIndex 0))
  (|SetT (+ (|GetT) Delta))
  ; 0 idle, 1 approach, 2 cover opening, 3 into the view, 4 observing, 5 out of the view, 6 cover closing + return
  (if (== (|GetState) 0)
    (if (or (|GetWantObserve) (and (|GetAimed) (Game|Player|WasInputKeyJustPressed pc "LeftMouseButton")))
      (if (|GetAimed)
        (bind cam (|GetViewCamera :self hud))
        (|SetSavedPose (Transformation|GetActorTransform cam))
        (|SetSavedFov (Class|CameraComponent|GetFieldOfView (Class|CameraActor|GetCameraComponent cam)))
        (|PlaceSlotCam :Pose (|GetSavedPose) :Fov (|GetSavedFov))
        {use('ObserveCam', False)}
        {use('SlotCam', True)}
        (Game|Player|SetViewTargetwithBlend :self pc :NewViewTarget self :BlendTime 0.0)
        (|SetState 1)
        (|SetT 0.0))
      (|SetWantObserve false)))
  (if (== (|GetState) 1)
      (bind a {upto('(|GetT)', '(|GetApproachSeconds)')})
      (|PlaceSlotCam :Pose (Math|Transform|Lerp(Transform) (|GetSavedPose) (Transformation|GetWorldTransform :self (|GetSlotView)) {smooth('a')}) :Fov (+ (|GetSavedFov) (* (- (|GetSlotFov) (|GetSavedFov)) {smooth('a')})))
      (if (>= a 1.0)
        {sound(OPEN, 'OpenVolume')}
        (|SetState 2)
        (|SetT 0.0)))
  (if (== (|GetState) 2)
      (bind a {upto('(|GetT)', '(|GetCoverOpenSeconds)')})
      (|MoveCover :Amount {smooth('a')})
      (if (>= a 1.0)
        ; from here on, silence
        (Audio|PushSoundMixModifier :InSoundMixModifier "{MIX}")
        {fade('0.0', '1.0', 'true')}
        (|SetState 3)
        (|SetT 0.0)))
  (if (== (|GetState) 3)
      (bind a {upto('(|GetT)', '(* 0.5 (|GetViewSwitchSeconds))')})
      (|PlaceSlotCam :Pose (Math|Transform|Lerp(Transform) (Transformation|GetWorldTransform :self (|GetSlotView)) (Transformation|GetWorldTransform :self (|GetSlotPush)) (* a a)) :Fov (|GetSlotFov))
      (if (>= a 1.0)
        (|SetLookYaw 0.0)
        (|SetLookPitch 0.0)
        (|AimObserveCam)
        (Class|CameraComponent|SetFieldOfView :self (|GetObserveCam) :FieldOfView (|GetObserveFov))
        {use('SlotCam', False)}
        {use('ObserveCam', True)}
        {fade('1.0', '0.0', 'false')}
        (|SetWantLeave false)
        (|SetState 4)
        (|SetT 0.0)))
  (if (== (|GetState) 4)
      (bind (dx dy) (Game|Player|GetInputMouseDelta pc))
      (|AddLook :DX dx :DY dy)
      (bind keys (or (or (Game|Player|WasInputKeyJustPressed pc "W") (Game|Player|WasInputKeyJustPressed pc "A")) (or (Game|Player|WasInputKeyJustPressed pc "S") (Game|Player|WasInputKeyJustPressed pc "D"))))
      (if (and (>= (|GetT) 0.25) (or keys (|GetWantLeave)))
        (Audio|PopSoundMixModifier :InSoundMixModifier "{MIX}")
        {fade('0.0', '1.0', 'true')}
        (|SetWantLeave false)
        (|SetState 5)
        (|SetT 0.0)))
  (if (== (|GetState) 5)
      (if (>= (|GetT) (* 0.5 (|GetViewSwitchSeconds)))
        (|PlaceSlotCam :Pose (Transformation|GetWorldTransform :self (|GetSlotView)) :Fov (|GetSlotFov))
        {use('ObserveCam', False)}
        {use('SlotCam', True)}
        {fade('1.0', '0.0', 'false')}
        {sound(CLOSE, 'CloseVolume')}
        (|SetState 6)
        (|SetT 0.0)))
  (if (== (|GetState) 6)
      (bind c {upto('(|GetT)', '(|GetCoverCloseSeconds)')})
      (|MoveCover :Amount (- 1.0 {smooth('c')}))
      (bind a {upto('(|GetT)', '(|GetReturnSeconds)')})
      (|PlaceSlotCam :Pose (Math|Transform|Lerp(Transform) (Transformation|GetWorldTransform :self (|GetSlotView)) (|GetSavedPose) {smooth('a')}) :Fov (+ (|GetSlotFov) (* (- (|GetSavedFov) (|GetSlotFov)) {smooth('a')})))
      (if (and (>= a 1.0) (>= c 1.0))
        (Game|Player|SetViewTargetwithBlend :self pc :NewViewTarget (|GetViewCamera :self hud) :BlendTime 0.0)
        (|SetState 0)
        (|SetT 0.0))))
"""

TICK_DOOR = f"""
(fn TickDoor (Delta)
  (Utilities|IsValid (|GetHud)
    (:"Is Valid"
      (|DoorAim)
      (|DoorRun :Delta Delta)
      (|SetDoorBusy :self (|GetHud) :DoorBusy (!= (|GetState) 0))
      (|SetDoorHideHud :self (|GetHud) :DoorHideHud (!= (|GetState) 0))
      (|SetDoorAimed :self (|GetHud) :DoorAimed (|GetAimed)))
    (:"Is Not Valid"
      (|SetHud (Actor|GetActorOfClass :ActorClass "{HUD_CLASS}")))))
"""

EVENTS = """
(event EventTick (DeltaSeconds)
  (|TickDoor :Delta DeltaSeconds))
"""

DRAW_ROOM = """
(fn DrawRoom ()
  (|Panel :X 50.0 :Y 607.0 :W 675.0 :H 85.0 :Tint "(R=0.016,G=0.01,B=0.008,A=0.86)")
  (|Label :Caption (select (|GetDoorAimed) "CELL 08 · 철문" "CELL 08") :X 68.0 :Y 617.0 :Size 1.15 :Tint "(R=0.86,G=0.79,B=0.66,A=1)")
  (|Label :Caption (select (|GetDoorAimed) "관측구 열기 · 클릭" "기계 조준 · 클릭") :X 68.0 :Y 655.0 :Size 0.96 :Tint "(R=0.95,G=0.36,B=0.16,A=1)"))
"""


def guard(name, var_names):
    """Returns early from HUD.<name> while any of the HUD bools var_names is set (added once)."""
    g = Graph(HUD, name)
    infos = [BT._get_node_info(n) for n in g.nodes.values()]
    if any(i.type_id == '|Get' + var_names[0] for i in infos):
        return
    entry_info = BT._get_node_info(g.entry.get_owning_node())
    then = next(p for p in entry_info.output_pins if p.name == 'then')
    target = BT._resolve_pin(then.connected_pins[0]) if then.connected_pins else None
    g.entry.break_pin_links()
    cond = g.get(var_names[0])
    for v in var_names[1:]:
        cond = g.math('BooleanOR', cond, g.get(v))
    g.reject(cond)
    if target is not None:
        put(target, g.tail)


def apply_map(door_class):
    u.EditorLoadingAndSavingUtils.load_map(MAP)
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    found = None
    for a in actors.get_all_level_actors():
        label = a.get_actor_label()
        if label in OLD_DOOR:
            actors.destroy_actor(a)
        elif label == 'Cell door':
            found = a
    if found is None:
        found = actors.spawn_actor_from_class(door_class, DOOR_AT)
        found.set_actor_label('Cell door')
    found.set_actor_location(DOOR_AT, False, True)
    found.set_actor_rotation(u.Rotator(), True)
    u.get_editor_subsystem(u.LevelEditorSubsystem).save_current_level()


with helpers['toolset_registry'].tool_raising_exceptions():
    build_sound()
    # the HUD flags first: the door's graphs set them
    add_variables(HUD, [('DoorBusy', 'bool', None), ('DoorAimed', 'bool', None), ('DoorHideHud', 'bool', None)], 'Cell Door')
    BT.compile_blueprint(HUD)

    bp = make_door_bp()
    helpers['BPS'].update(door=bp, hud=HUD)
    ensure_root(bp)
    BT.compile_blueprint(bp)
    build_door(bp)
    remove_old_outside(bp)
    BT.compile_blueprint(bp)

    existing = set(str(v) for v in BT.list_variables(bp))
    if 'Hud' not in existing:
        BT.add_object_variable(bp, 'Hud', HUD.generated_class())
        BT.set_variable_category(bp, 'Hud', 'Cell Door')
    add_variables(bp, [('State', 'int', None), ('T', 'float', None), ('SavedPose', 'Transform', None), ('SavedFov', 'float', None),
                       ('Aimed', 'bool', None), ('WantObserve', 'bool', None), ('WantLeave', 'bool', None),
                       ('LookYaw', 'float', None), ('LookPitch', 'float', None), ('CoverOpen', 'float', None),
                       ('ObserveAt', 'Vector', None)] + [(n, 'float', None) for n in PARAMS], 'Cell Door')
    BT.compile_blueprint(bp)
    function(bp, 'PlaceSlotCam', [('Pose', 'Transform'), ('Fov', 'float')], PLACE_SLOT_CAM)
    function(bp, 'MoveCover', [('Amount', 'float')], SET_COVER)
    function(bp, 'AimObserveCam', [], AIM_OBSERVE)
    BT.compile_blueprint(bp)
    function(bp, 'AddLook', [('DX', 'float'), ('DY', 'float')], ADD_LOOK)
    function(bp, 'RequestObserve', [], REQUEST_OBSERVE)
    function(bp, 'RequestLeave', [], REQUEST_LEAVE)
    function(bp, 'DoorAim', [], DOOR_AIM)
    BT.compile_blueprint(bp)
    function(bp, 'DoorRun', [('Delta', 'float')], DOOR_RUN)
    BT.compile_blueprint(bp)
    function(bp, 'TickDoor', [('Delta', 'float')], TICK_DOOR)
    BT.compile_blueprint(bp)
    events = BT.get_graph(bp, 'EventGraph')
    for node in BT.find_nodes(events):
        BT.delete_node(node)
    transpile(events, EVENTS)
    BT.compile_blueprint(bp, warnings_as_errors=True)
    cdo = BT.get_default_object(bp)
    for name, value in PARAMS.items():
        cdo.set_editor_property(name, value)
    cdo.set_editor_property('ObserveAt', u.Vector(OUT[0], OUT[1], OUT[2] + 230.0))
    assert EAL.save_loaded_asset(bp, False)

    for name in ('Walk', 'RotateView', 'Look', 'Visit'):
        guard(name, ['DoorBusy'])
    guard('Focus', ['DoorBusy', 'DoorAimed'])
    guard('RenderBoard', ['DoorHideHud'])
    if 'AdvanceAfterResult' in [g.get_name() for g in BT.list_graphs(HUD)]:  # apply_hud_fixes.py
        guard('AdvanceAfterResult', ['DoorBusy'])
    function(HUD, 'DrawRoom', [], DRAW_ROOM)
    BT.compile_blueprint(HUD, warnings_as_errors=True)
    assert EAL.save_loaded_asset(HUD, False)

    apply_map(bp.generated_class())
    remove_old_materials()
u.log('BUMPIT_CELL_DOOR_APPLIED')
