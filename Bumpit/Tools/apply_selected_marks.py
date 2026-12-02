from pathlib import Path
import sys,unreal as u
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0,str(root/'Tools'))
from blueprint_graph import Graph,HUD,B
task=u.AssetImportTask()
task.filename=str(root/'ArtSources/ObstacleUI/WorkshopMarks.png')
task.destination_path='/Game/Bumpit/UI'
task.automated=task.replace_existing=task.save=True
u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
texture=u.load_asset('/Game/Bumpit/UI/WorkshopMarks')
assert texture
for k in range(10):
 g=Graph(HUD,'ObstacleIcon'+str(k),True)
 r=g.arg('R');s=g.get('ScaleHUD')
 def coord(axis):
  return g.math('Add_DoubleDouble',g.get('Offset'+axis),g.math('Multiply_DoubleDouble',s,g.math('Subtract_DoubleDouble',g.arg(axis),r)))
 size=g.math('Multiply_DoubleDouble',g.math('Multiply_DoubleDouble',s,r),2.)
 g.action('/Script/Engine.HUD:DrawTexture',Texture=texture.get_path_name(),ScreenX=coord('X'),ScreenY=coord('Y'),ScreenW=size,ScreenH=size,TextureU=(k%5)/5,TextureV=(k//5)/2,TextureUWidth=.2,TextureVHeight=.5)
B.compile_blueprint(HUD,warnings_as_errors=True)
assert u.EditorAssetLibrary.save_loaded_asset(HUD,False)
u.log('MARKS_SAVED')
