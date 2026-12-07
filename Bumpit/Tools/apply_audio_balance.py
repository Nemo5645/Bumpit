"""Music / sound-effect balance (2026-12-07). Safe to run repeatedly. Run with the editor closed:
UnrealEditor-Cmd.exe Bumpit.uproject -run=pythonscript -script=<this file> -unattended -nullrhi -culture=en

User: the background music is a bit loud and the sound effects too quiet.
Measured on the imported SoundWaves (loudness of the active part, 50 ms windows within 20 dB of the loudest):
  - BGM S_BGM_SafeRoom: -11.5 dB, continuous, played at 0.45 -> about -18 dB, as loud as many effects but never
    stops, so it masked them. First 0.30 (-3.5 dB); after listening the user halved it again: 0.15
    (-9.5 dB in all) -> about -28 dB.
  - Bumper hits are -7 dB at volume 1.35 and the loud effects (Clear, Gold, pockets, Blast...) are -9..-11 dB:
    left alone.
  - Quiet one-shot effects (-12..-20 dB) are raised through SoundWave.Volume toward -11 dB (gameplay) or -14 dB
    (menus, steps, score ticks), never above +6.5 dB and never so far that the peak passes -1 dBFS.
  - Loops (charge, roll, magnet, motor, room ambience) and the cell door (own sound class / mix) are unchanged.
Volume is absolute: running this again gives the same result.
Second pass, same day. The user wants a loud, punchy (dopamine) mix: effects up about 1.5x, music well under.
  - The music never got quieter in play because the map BumpitCell holds an editor-only preview table (see
    apply_table_tuning.place_preview) that is hidden in game but still auto-plays MusicBGM and FoleyRoom, so in
    PIE both played twice (+6 dB). Its audio components are now switched off in the map.
  - Most effects already peak near 0 dBFS, so SoundWave.Volume alone can't make them 1.5x louder without
    clipping. Every one-shot effect (bumper hits included; loops, music and the cell door excluded) now goes to
    the submix SMX_Effects, which adds EFFECTS_GAIN_DB of gain into a look-ahead limiter at -1 dBFS.
"""
import unreal as u

AUDIO = '/Game/Bumpit/Audio/Workshop/'
BGM_COMPONENT, BGM_VOLUME = 'MusicBGM', 0.15
SFX_VOLUME = {
    'S_03_Rail': 1.48,
    'S_05_Drain': 1.15,
    'S_06_Plate': 1.29,
    'S_07_Gate': 1.51,
    'S_08_Relaunch': 1.27,
    'S_11_Overdrive': 1.58,
    'S_12_ComboEnd': 1.82,
    'S_13_Milestone': 1.17,
    'S_16_Warp': 1.14,
    'S_21_CopySpent': 2.07,
    'S_22_DashEmpty': 2.11,
    'S_23_DashRefill': 1.74,
    'S_26_Rubber': 1.24,
    'S_27_Heavy': 1.12,
    'S_27_Light': 1.72,
    'S_28_Boost': 1.95,
    'S_28_Lucky': 1.64,
    'S_31_TiltWarning': 1.58,
    'S_32_ScoreTick': 1.32,
    'S_37_Shuffle': 1.66,
    'S_39_Ready': 1.55,
    'S_41_Denied': 1.12,
    'S_42_Reroll': 1.29,
    'S_47_Locked': 1.3,
    'S_49_Move': 1.91,
    'S_52_Flicker': 2.11,
    'S_53_Step1': 1.36,
    'S_53_Step2': 1.45
}

for name, vol in SFX_VOLUME.items():
    wave = u.load_asset(AUDIO + name)
    assert wave, name
    wave.set_editor_property('volume', vol)
    assert u.EditorAssetLibrary.save_loaded_asset(wave, False), name

table = u.load_asset('/Game/Bumpit/Blueprints/BP_PinballTable')
sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
lib = u.SubobjectDataBlueprintFunctionLibrary
hits = 0
for h in sub.k2_gather_subobject_data_for_blueprint(table):
    comp = lib.get_object(lib.get_data(h))
    if isinstance(comp, u.AudioComponent) and comp.get_name() in (BGM_COMPONENT, BGM_COMPONENT + '_GEN_VARIABLE'):
        comp.set_editor_property('volume_multiplier', BGM_VOLUME); hits += 1
assert hits >= 1, f'{BGM_COMPONENT} not found'   # the component template and its archetype both answer
u.BlueprintEditorLibrary.compile_blueprint(table)
assert u.EditorAssetLibrary.save_loaded_asset(table, False)

# effects submix: gain into a limiter
EFFECTS_GAIN_DB = 4.0          # about 1.6x
MIX = '/Game/Bumpit/Audio/Mix/'
EAL, tools = u.EditorAssetLibrary, u.AssetToolsHelpers.get_asset_tools()
def asset(name, cls, factory):
    return u.load_asset(MIX + name) if EAL.does_asset_exist(MIX + name) else tools.create_asset(name, MIX[:-1], cls, factory)
limiter = asset('DP_EffectsLimiter', u.SubmixEffectDynamicsProcessorPreset, None)
st = limiter.get_editor_property('settings')
st.set_editor_property('dynamics_processor_type', u.SubmixEffectDynamicsProcessorType.LIMITER)
st.set_editor_property('threshold_db', -1.0)
st.set_editor_property('input_gain_db', EFFECTS_GAIN_DB)
st.set_editor_property('output_gain_db', 0.0)
st.set_editor_property('look_ahead_msec', 3.0)
st.set_editor_property('attack_time_msec', 1.0)
st.set_editor_property('release_time_msec', 120.0)
limiter.set_editor_property('settings', st)
assert EAL.save_loaded_asset(limiter, False)
submix = asset('SMX_Effects', u.SoundSubmix, u.SoundSubmixFactory())
submix.set_editor_property('submix_effect_chain', [limiter])
assert EAL.save_loaded_asset(submix, False)
LOOPS = {'S_01_Charge', 'S_09_Roll', 'S_17_Magnet', 'S_24_Motor', 'S_51_Workshop'}
routed = 0
for path in EAL.list_assets('/Game/Bumpit/Audio', recursive=False) + EAL.list_assets(AUDIO, recursive=False):
    wave = u.load_asset(path)
    if isinstance(wave, u.SoundWave) and wave.get_name() not in LOOPS:
        if wave.get_editor_property('sound_submix_object') != submix:
            wave.set_editor_property('sound_submix_object', submix)
            assert EAL.save_loaded_asset(wave, False), path
        routed += 1
assert routed >= 60, routed

# the editor-only preview table in BumpitCell must stay silent
u.EditorLoadingAndSavingUtils.load_map('/Game/Bumpit/Maps/BumpitCell')
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
previews = [a for a in actors.get_all_level_actors() if a.get_actor_label() == 'Pinball table preview']
assert len(previews) == 1, len(previews)
# every property change re-runs the actor's construction script and rebuilds its components, so fetch the
# component again before each change (a stale reference silently loses the edit)
def preview_sound(name):
    return next(c for c in previews[0].get_components_by_class(u.AudioComponent) if c.get_name() == name)
for name in [c.get_name() for c in previews[0].get_components_by_class(u.AudioComponent)]:
    for prop, value in (('auto_activate', False), ('sound', None), ('volume_multiplier', 0.0)):
        preview_sound(name).set_editor_property(prop, value)
for c in previews[0].get_components_by_class(u.AudioComponent):
    assert c.get_editor_property('sound') is None and not c.get_editor_property('auto_activate'), c.get_name()
assert u.get_editor_subsystem(u.LevelEditorSubsystem).save_current_level()
u.log(f'BUMPIT_AUDIO_BALANCE_APPLIED routed={routed}')
