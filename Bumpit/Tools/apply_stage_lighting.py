"""Realistic lighting from stage 5 on. UE editor Python, safe to rerun. Run with the editor closed:
UnrealEditor-Cmd.exe Bumpit.uproject -run=pythonscript -script=<this file> -unattended -nullrhi -culture=en

Stages 1-4 keep the retro workshop look (apply_mood.py: orange/red lamps under the camera's pixel filter and grade).
From stage 5 the camera's retro post process is switched off (apply_stage_camera_look.py). Without the grade, the raw
orange/red lamps and the auto exposure made the room glow flat orange. Now, from stage 5:
  - BP_WorkshopLighting.ApplyStageLighting(true) turns the lamps to tungsten white, dims the red counter lamp and
    gives the key light a cool neutral tone;
  - its unbound RealisticLook post process (blend weight 0 -> 1) lowers exposure, adds a soft vignette, ambient
    occlusion and a light contrast, and keeps grain, fringe and the pixel filter off.
BP_BumpitHUD.ApplyStageCameraLook (called from NextStage) calls ApplyStageLighting(Stage >= 5).
"""
from pathlib import Path
import sys
import unreal as u

project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(project / 'Tools'))
from blueprint_graph import B, Graph, HUD, put

LIGHTING_PATH = '/Game/Bumpit/Blueprints/BP_WorkshopLighting'
LIGHTING_CLASS = LIGHTING_PATH + '.BP_WorkshopLighting_C'
LIGHTING = u.load_asset(LIGHTING_PATH)
REALISTIC_FROM_STAGE = 5

# component -> (retro colour, realistic colour, retro intensity or None, realistic intensity or None); colours sRGB 0-255
LAMPS = {
    'TableLamp': ((255, 176, 104), (255, 212, 168), None, None),   # intensity is driven by BP_LampFlicker
    'CounterLamp': ((255, 62, 38), (255, 198, 150), 16000.0, 8000.0),
    'KeyLight': ((130, 150, 160), (200, 212, 226), 0.22, 0.3),
}
REALISTIC_POST = {
    'auto_exposure_bias': -1.1,
    'vignette_intensity': 0.5,
    'bloom_intensity': 0.45,
    'film_grain_intensity': 0.0,
    'scene_fringe_intensity': 0.0,
    'color_saturation': u.Vector4(0.92, 0.92, 0.92, 1.0),
    'color_contrast': u.Vector4(1.08, 1.08, 1.08, 1.0),
    'ambient_occlusion_intensity': 0.8,
}


def colour_pin(rgb):
    # SetLightColor(bSRGB=true) stores NewLightColor.ToFColor(true); the inverse keeps the stored FColor equal to rgb.
    def lin(c):
        c /= 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(float(c)) for c in rgb)
    return f'(R={r:.6f},G={g:.6f},B={b:.6f},A=1.000000)'


def subobjects(bp):
    sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    lib = u.SubobjectDataBlueprintFunctionLibrary
    handles = sub.k2_gather_subobject_data_for_blueprint(bp)
    found = {}
    for handle in handles:
        obj = lib.get_associated_object(sub.k2_find_subobject_data_from_handle(handle))
        if obj:
            found.setdefault(obj.get_name().replace('_GEN_VARIABLE', ''), (handle, obj))
    return sub, handles, found


def realistic_post_component():
    sub, handles, found = subobjects(LIGHTING)
    if 'RealisticLook' in found:
        part = found['RealisticLook'][1]
    else:
        params = u.AddNewSubobjectParams(parent_handle=handles[0], new_class=u.PostProcessComponent, blueprint_context=LIGHTING)
        handle, reason = sub.add_new_subobject(params)
        if not u.SubobjectDataBlueprintFunctionLibrary.is_handle_valid(handle):
            raise RuntimeError(f'Could not add RealisticLook: {reason}')
        sub.rename_subobject(handle, u.Text('RealisticLook'))
        part = u.SubobjectDataBlueprintFunctionLibrary.get_associated_object(sub.k2_find_subobject_data_from_handle(handle))
    part.modify()
    settings = u.PostProcessSettings()
    for name, value in REALISTIC_POST.items():
        settings.set_editor_property('override_' + name, True)
        settings.set_editor_property(name, value)
    part.set_editor_property('settings', settings)
    part.set_editor_property('unbound', True)
    part.set_editor_property('priority', 1.0)
    part.set_editor_property('blend_weight', 0.0)
    return part


def build_lighting_function():
    g = Graph(LIGHTING, 'ApplyStageLighting', True)
    g.e.add_graph_input_parameter('Realistic', B._make_variable_type('bool'))
    realistic = g.arg('Realistic')
    for name, (retro, real, retro_i, real_i) in LAMPS.items():
        lamp = g.get(name)
        colour = g.call('/Script/Engine.KismetMathLibrary:SelectColor', A=colour_pin(real), B=colour_pin(retro), bPickA=realistic)
        g.action('/Script/Engine.LightComponent:SetLightColor', self=lamp, NewLightColor=colour.find_output_pin('ReturnValue'), bSRGB=True)
        if retro_i is not None:
            power = g.call('/Script/Engine.KismetMathLibrary:SelectFloat', A=real_i, B=retro_i, bPickA=realistic)
            g.action('/Script/Engine.LightComponent:SetIntensity', self=g.get(name), NewIntensity=power.find_output_pin('ReturnValue'))
    weight = g.call('/Script/Engine.KismetMathLibrary:SelectFloat', A=1.0, B=0.0, bPickA=realistic).find_output_pin('ReturnValue')
    setter = g.e.add_set_member_variable_node('BlendWeight', '/Script/Engine.PostProcessComponent')
    put(setter.find_input_pin('self'), g.get('RealisticLook'))
    put(setter.find_input_pin('BlendWeight'), weight)
    g.exec(setter)
    B.compile_blueprint(LIGHTING, warnings_as_errors=True)


def build_hud():
    g = Graph(HUD, 'ApplyStageCameraLook', True)
    use_retro = g.math('Less_IntInt', g.get('Stage'), REALISTIC_FROM_STAGE)
    find = g.action('/Script/Engine.GameplayStatics:GetActorOfClass', ActorClass=LIGHTING_CLASS)
    lighting = find.find_output_pin('ReturnValue')
    valid = g.call('/Script/Engine.KismetSystemLibrary:IsValid', Object=lighting).find_output_pin('ReturnValue')
    yes, no = g.branch(valid)
    apply = g.call(LIGHTING_CLASS + ':ApplyStageLighting', self=lighting, Realistic=g.math('Not_PreBool', use_retro))
    put(apply.find_execute_pin(), yes)
    join = apply.find_then_pin()
    # Both branches continue to the camera part.
    view = g.get('ViewCamera')
    camera_valid = g.call('/Script/Engine.KismetSystemLibrary:IsValid', Object=view).find_output_pin('ReturnValue')
    branch = g.e.add_branch_node()
    put(branch.find_input_pin('Condition'), camera_valid)
    put(branch.find_execute_pin(), join)
    assert no.try_create_connection(branch.find_execute_pin()), 'else -> camera branch'
    g.tail = branch.find_output_pin('then')
    lens_node = g.e.add_get_member_variable_node('CameraComponent', '/Script/Engine.CameraActor')
    put(lens_node.find_input_pin('self'), view)
    weight = g.call('/Script/Engine.KismetMathLibrary:SelectFloat', A=1., B=0., bPickA=use_retro).find_output_pin('ReturnValue')
    g.action('/Script/Engine.CameraComponent:SetPostProcessBlendWeight', self=lens_node.find_output_pin('CameraComponent'), InPostProcessBlendWeight=weight)
    B.compile_blueprint(HUD, warnings_as_errors=True)


realistic_post_component()
build_lighting_function()
build_hud()
for bp in (LIGHTING, HUD):
    assert u.EditorAssetLibrary.save_loaded_asset(bp, False)
u.log('STAGE_LIGHTING_SAVED')
