"""Import the gameplay BGM loop and play it from BP_PinballTable (BumpitCell).

Source : SoundSources/Music/BGM_SafeRoom.wav  (85bpm, 32 beats = 22.588s, seamless loop)
Asset  : /Game/Bumpit/Audio/Music/S_BGM_SafeRoom (looping SoundWave)
Player : BP_PinballTable > MusicBGM (AudioComponent, auto-activate, 2D)
Re-running is safe: the asset is re-imported and the existing component is updated.
"""
from pathlib import Path
import unreal as u

VOLUME = .45  # room ambience (FoleyRoom) sits at .56

project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
wav = project / 'SoundSources/Music/BGM_SafeRoom.wav'
assert wav.exists(), wav

task = u.AssetImportTask()
task.filename = str(wav)
task.destination_path = '/Game/Bumpit/Audio/Music'
task.destination_name = 'S_BGM_SafeRoom'
task.automated = task.replace_existing = task.save = True
u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
music = u.load_asset(task.destination_path + '/' + task.destination_name)
assert isinstance(music, u.SoundWave), wav
music.set_editor_property('looping', True)
assert u.EditorAssetLibrary.save_loaded_asset(music, False)

table = u.load_asset('/Game/Bumpit/Blueprints/BP_PinballTable')
sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
lib = u.SubobjectDataBlueprintFunctionLibrary
found = {}
for h in sub.k2_gather_subobject_data_for_blueprint(table):
    obj = lib.get_object(sub.k2_find_subobject_data_from_handle(h))
    if obj:
        found.setdefault(obj.get_name().replace('_GEN_VARIABLE', ''), (h, obj))
if 'MusicBGM' in found:
    comp = found['MusicBGM'][1]
else:
    params = u.AddNewSubobjectParams(parent_handle=found['DefaultSceneRoot'][0], new_class=u.AudioComponent, blueprint_context=table)
    handle, reason = sub.add_new_subobject(params)
    if not lib.is_handle_valid(handle):
        raise RuntimeError(f'Could not add MusicBGM: {reason}')
    sub.rename_subobject(handle, u.Text('MusicBGM'))
    comp = lib.get_object(sub.k2_find_subobject_data_from_handle(handle))
comp.set_editor_property('sound', music)
comp.set_editor_property('auto_activate', True)
comp.set_editor_property('allow_spatialization', False)
comp.set_editor_property('volume_multiplier', VOLUME)
comp.set_editor_property('is_ui_sound', False)
u.BlueprintEditorLibrary.compile_blueprint(table)
assert u.EditorAssetLibrary.save_loaded_asset(table, False)
u.log('BGM_INSTALLED S_BGM_SafeRoom -> BP_PinballTable.MusicBGM')
