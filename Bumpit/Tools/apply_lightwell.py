"""Build the daylight street seen through the BumpitCell door observation slot."""
from pathlib import Path
import unreal as u

project=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
door_tools=project/'Tools/apply_cell_door.py'
ctx={'__file__':str(door_tools)}
exec(compile(door_tools.read_text(encoding='utf-8-sig').split("with helpers['toolset_registry'].tool_raising_exceptions():")[0],str(door_tools),'exec'),ctx)
E=u.EditorAssetLibrary
level=u.get_editor_subsystem(u.LevelEditorSubsystem)
actors=u.get_editor_subsystem(u.EditorActorSubsystem)
u.EditorLoadingAndSavingUtils.load_map(ctx['MAP'])
door=next(a for a in actors.get_all_level_actors() if a.get_actor_label()=='Cell door')
origin=door.get_actor_location()+door.get_editor_property('ObserveAt')
folder='Door observation/Daylight street'
used=set()
existing={a.get_actor_label():a for a in actors.get_all_level_actors() if str(a.get_folder_path())==folder}
def pos(x,y,z):return origin+u.Vector(x,y,z)
def rot(yaw=0,pitch=0):return u.Rotator(roll=0,pitch=pitch,yaw=yaw)
def actor(name,cls,at,rotation):
    label='Lightwell '+name
    a=existing.get(label) or actors.spawn_actor_from_class(cls,at,rotation)
    a.set_actor_label(label);a.set_folder_path(folder)
    a.set_actor_location_and_rotation(at,rotation,False,True);used.add(label)
    return a
cube='/Engine/BasicShapes/Cube'
lib='/Game/Downtown_West/Assets/'
def mesh(name,path,center,size=None,yaw=0,material=None,turn_facade=False):
    asset=u.load_asset(path)
    assert asset,path
    bounds=asset.get_bounds()
    e=bounds.box_extent
    if turn_facade and e.x<e.y:yaw+=90
    a=actor(name,u.StaticMeshActor,pos(*center),rot(yaw))
    c=a.static_mesh_component
    c.set_mobility(u.ComponentMobility.MOVABLE)
    c.set_static_mesh(asset);c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    a.set_actor_scale3d(u.Vector(1,1,1))
    if size:
        dims=(2*e.x,2*e.y,2*e.z)
        target=(size[1],size[0],size[2]) if abs(yaw)%180==90 else size
        a.set_actor_scale3d(u.Vector(*[v/max(d,.01) for v,d in zip(target,dims)]))
    actual,_=a.get_actor_bounds(False)
    a.set_actor_location(a.get_actor_location()+pos(*center)-actual,False,True)
    if material:c.set_material(0,material)
    return c
concrete=u.load_asset('/Game/Bumpit/Concrete/MI_WorkshopConcreteWorn')
iron=ctx['mat']('MI_Cell_75_85_82')
# The camera sits below the pavement at (0,0,0), facing +Y.
for name,center,size in [
 ('sill',(0,170,-51),(680,100,122)),('left reveal',(-265,45,75),(68,345,365)),
 ('right reveal',(265,45,75),(68,345,365)),('lintel',(0,30,238),(600,310,55))]:
    mesh(name,cube,center,size,material=concrete)
for i,x in enumerate((-182,-99,99,182)):
    mesh('iron upright '+str(i),cube,(x,144,110),(4.5,7,204),material=iron)
mesh('upper crossbar',cube,(0,144,192),(525,8,5),material=iron)
mesh('pavement',lib+'ground_walkways/SM_ground_mod_walk_tile_a_6m_a',(0,1370,34),(6400,2300,16))
def prop(name,path,x,y,z,size,yaw=0):
    mesh(name,lib+path,(x,y,z+size[2]/2),size,yaw)
for i,(x,y,h) in enumerate([(-650,860,790),(465,650,690),(-1460,1200,880),(1350,1480,860)]):
    prop('street tree '+str(i),'foliage/tree_narrowleaf/SM_tree_narrowleaf_'+('a' if i%2==0 else 'b'),x,y,42,(h*.68,h*.68,h),i*48)
prop('park bench','props/prop_bench_wood/SM_bench_wood_a',-150,650,42,(185,70,92))
prop('cafe parasol','props/prop_table/SM_prop_table_umbrella_a',-440,1070,42,(280,280,270))
prop('street lamp','props/props_light_post/SM_lightpost_light_post_a',335,1080,42,(90,90,490))
for i in range(11):
    x=(i-5)*490
    for j,path in enumerate(('building_b/SM_build_b_mod_lvl1_storefront_a_5m','building_b/SM_build_b_mod_lvl2_widewindow','building_b/SM_build_b_mod_lvl2_doublewindow')):
        if j==2 and i in (4,5,6,7):continue
        mesh(f'facade {i} floor {j}',lib+path,(x,1940,42+180+j*360),(490,90,360),yaw=180,turn_facade=True)
    top=762 if i in (4,5,6,7) else 1122
    mesh(f'cornice {i}',lib+'building_b/SM_build_b_mod_lvl2_trim_long',(x,1930,top),(492,111,32),yaw=180,turn_facade=True)
# Local sky, visible only from inside the inverted sphere.
path='/Game/Bumpit/Materials/M_LightwellSky'
sky=u.load_asset(path) if E.does_asset_exist(path) else u.AssetToolsHelpers.get_asset_tools().create_asset('M_LightwellSky','/Game/Bumpit/Materials',u.Material,u.MaterialFactoryNew())
mel=u.MaterialEditingLibrary
mel.delete_all_material_expressions(sky)
sky.set_editor_property('two_sided',True)
sky.set_editor_property('shading_model',u.MaterialShadingModel.MSM_UNLIT)
direction=mel.create_material_expression(sky,u.MaterialExpressionCameraVectorWS)
shader=mel.create_material_expression(sky,u.MaterialExpressionCustom,220,0)
inp=u.CustomInput();inp.set_editor_property('input_name','Eye');shader.set_editor_property('inputs',[inp])
shader.set_editor_property('output_type',u.CustomMaterialOutputType.CMOT_FLOAT3)
shader.set_editor_property('code','float3 d=-Eye; float h=saturate(d.z); float3 sky=lerp(float3(1.5,1.77,1.8),float3(.23,.67,1.3),smoothstep(-.03,.80,h)); float2 p=d.xy/max(.08,d.z)*2.4; float n=sin(p.x+sin(p.y*.8))+0.55*sin(p.y*2.2+p.x*.7)+.22*sin(p.x*4.3-p.y*1.4); return lerp(sky,float3(1.9,1.94,1.92),smoothstep(.62,1.57,n)*smoothstep(.11,.31,h)*.65);')
assert mel.connect_material_expressions(direction,'',shader,'Eye')
assert mel.connect_material_property(shader,'',u.MaterialProperty.MP_EMISSIVE_COLOR)
mel.recompile_material(sky);assert E.save_loaded_asset(sky,False)
c=mesh('sky enclosure','/Engine/BasicShapes/Sphere',(0,0,0),(9000,9000,9000),material=sky)
c.get_owner().set_actor_scale3d(u.Vector(90,90,90));c.set_cast_shadow(False)
for name,xyz,intensity,radius,color in [
 ('afternoon light',(-820,380,1260),13000,3900,(255,232,194)),
 ('sky fill',(900,700,790),6800,3400,(211,232,255)),
 ('window bounce',(0,10,65),25,360,(202,210,214))]:
    light=actor(name,u.PointLight,pos(*xyz),rot()).light_component
    light.set_mobility(u.ComponentMobility.MOVABLE);light.set_intensity(intensity)
    light.set_editor_property('attenuation_radius',radius);light.set_editor_property('source_radius',65)
    light.set_light_color(u.LinearColor(*(v/255 for v in color),1))
for name,a in existing.items():
    if name not in used:actors.destroy_actor(a)
bp=u.load_asset(ctx['DOOR_PATH'])
ctx['helpers']['BPS'].update(door=bp,hud=ctx['HUD'])
ctx['function'](bp,'AimObserveCam',[],ctx['AIM_OBSERVE'])
ctx['BT'].compile_blueprint(bp,warnings_as_errors=True)
assert E.save_loaded_asset(bp,False)
assert level.save_current_level()
u.log('LIGHTWELL_SAVED '+str(len(used)))
