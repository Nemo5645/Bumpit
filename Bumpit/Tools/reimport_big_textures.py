"""Reimport the two >100MB brick normal maps from 8-bit 4K sources (was 16-bit) so each .uasset fits GitHub's 100MB limit.
Asset paths stay the same, so every material reference is kept."""
from pathlib import Path
import unreal as u

project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
src = project / 'SoundSources/../Saved/TexResize/8bit'
items = {'/Game/Downtown_West/Textures/Building_Cafe_A/Bricks_A': 'T_Bricks_a_normal',
         '/Game/Downtown_West/Textures/Building_Cafe_A/Bricks_B': 'T_bricks_b_v2_normal'}
import zipfile
z = (src / 'bricks_b_normal.zip').resolve()
if z.exists():
    zipfile.ZipFile(z).extractall(z.parent)
tasks = []
for folder, name in items.items():
    f = (src / (name + '.png')).resolve()
    assert f.exists(), f
    t = u.AssetImportTask()
    t.filename = str(f)
    t.destination_path = folder
    t.destination_name = name
    t.automated = True
    t.replace_existing = True
    t.replace_existing_settings = False
    t.save = False
    tasks.append(t)
u.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
for folder, name in items.items():
    tex = u.load_asset(folder + '/' + name)
    assert isinstance(tex, u.Texture2D), name
    tex.set_editor_property('compression_settings', u.TextureCompressionSettings.TC_NORMALMAP)
    tex.set_editor_property('srgb', False)
    assert u.EditorAssetLibrary.save_loaded_asset(tex, False)
    u.log(f'TEXREIMPORT {name} {tex.blueprint_get_size_x()}x{tex.blueprint_get_size_y()}')
