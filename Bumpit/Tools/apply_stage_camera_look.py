"""Apply the stage look on gameplay cameras. UE editor Python, safe to rerun."""
from pathlib import Path
import sys
import unreal as u

project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(project / 'Tools'))
from blueprint_graph import B, Graph, HUD, ROOT, put

def attach_after(graph, node, name):
    if any(B._get_node_info(n).type_id == '|' + name for n in graph.nodes.values()):
        return
    output = next(p for p in B._get_node_info(node).output_pins if p.name == 'then')
    targets = [B._resolve_pin(pin) for pin in output.connected_pins]
    graph.tail = node.find_then_pin()
    graph.tail.break_pin_links()
    graph.action(name)
    for target in targets:
        put(target, graph.tail)

g = Graph(HUD, 'ApplyStageCameraLook', True)
view = g.get('ViewCamera')
valid = g.call('/Script/Engine.KismetSystemLibrary:IsValid', Object=view).find_output_pin('ReturnValue')
g.reject(g.math('Not_PreBool', valid))
lens_node = g.e.add_get_member_variable_node('CameraComponent', '/Script/Engine.CameraActor')
put(lens_node.find_input_pin('self'), view)
lens = lens_node.find_output_pin('CameraComponent')
use_retro = g.math('Less_IntInt', g.get('Stage'), 5)
weight = g.call('/Script/Engine.KismetMathLibrary:SelectFloat', A=1., B=0., bPickA=use_retro).find_output_pin('ReturnValue')
g.action('/Script/Engine.CameraComponent:SetPostProcessBlendWeight', self=lens, InPostProcessBlendWeight=weight)
B.compile_blueprint(HUD, warnings_as_errors=True)
# Stage is assigned by NextStage after advancing the rules. New games start with weight 1.
g = Graph(HUD, 'NextStage')
stage = next(n for n in g.nodes.values() if B._get_node_info(n).type_id == '|SetStage')
attach_after(g, stage, 'ApplyStageCameraLook')
B.compile_blueprint(HUD, warnings_as_errors=True)

door_tools = project / 'Tools/apply_cell_door.py'
ctx = {'__file__': str(door_tools)}
exec(compile(door_tools.read_text(encoding='utf-8-sig').split("with helpers['toolset_registry'].tool_raising_exceptions():")[0], str(door_tools), 'exec'), ctx)
door = u.load_asset(ROOT + 'BP_CellDoor')
ctx['helpers']['BPS'].update(door=door, hud=HUD)
ctx['function'](door, 'PlaceSlotCam', [('Pose','Transform'),('Fov','float')], ctx['PLACE_SLOT_CAM'])
B.compile_blueprint(door, warnings_as_errors=True)
for bp in (HUD,door):
    assert u.EditorAssetLibrary.save_loaded_asset(bp,False)
u.log('STAGE_CAMERA_LOOK_SAVED')
