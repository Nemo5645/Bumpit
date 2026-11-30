"""Export the source images of textures over GitHub's 100MB limit to Saved/TexResize."""
from pathlib import Path
import unreal as u

BIG = ['/Game/Downtown_West/Textures/Building_Cafe_A/Bricks_A/T_Bricks_a_normal',
       '/Game/Downtown_West/Textures/Building_Cafe_A/Bricks_B/T_bricks_b_v2_normal']
out = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / 'TexResize'
out.mkdir(parents=True, exist_ok=True)
for path in BIG:
    tex = u.load_asset(path)
    assert isinstance(tex, u.Texture2D), path
    t = u.AssetExportTask()
    t.object = tex
    t.filename = str(out / (tex.get_name() + '.png'))
    t.automated = True
    t.replace_identical = True
    t.prompt = False
    ok = u.Exporter.run_asset_export_task(t)
    u.log(f'TEXEXPORT {ok} {path} {tex.blueprint_get_size_x()}x{tex.blueprint_get_size_y()} -> {t.filename}')
