"""Shop stock counter: a wooden body and a recessed grey plinth under the floating top and drawer fronts (2026-12-09).
Safe to rerun (parts found by label are moved back into place). Run with the editor closed:
UnrealEditor-Cmd.exe Bumpit.uproject -run=pythonscript -script=<this file> -unattended -nullrhi
"""
import unreal as u

MAP = '/Game/Bumpit/Maps/BumpitCell'
CUBE = '/Engine/BasicShapes/Cube.Cube'  # 100 cm
# label, centre, size (cm), material. Top spans x -1128..-968, y -280..380, bottom z -28; floor top z -235;
# the drawer fronts stand at x -976..-966, so the body's face is at x -976.
PARTS = [
    ('Stock counter body', (-1052, 50, -121.5), (152, 652, 187), '/Game/Bumpit/Materials/MI_Cell_210_135_73'),
    ('Stock counter plinth', (-1053, 50, -225), (134, 640, 20), '/Game/Bumpit/Materials/MI_Cell_75_85_82'),
]

u.get_editor_subsystem(u.LevelEditorSubsystem).load_level(MAP)
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
existing = {a.get_actor_label(): a for a in actors.get_all_level_actors()}
for label, centre, size, material in PARTS:
    actor = existing.get(label) or actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(*centre))
    actor.set_actor_label(label)
    actor.set_actor_location(u.Vector(*centre), False, False)
    actor.set_actor_scale3d(u.Vector(*[s / 100.0 for s in size]))
    mesh = actor.static_mesh_component
    mesh.set_static_mesh(u.load_asset(CUBE))
    mesh.set_material(0, u.load_asset(material))
assert u.get_editor_subsystem(u.LevelEditorSubsystem).save_current_level()
u.log('BUMPIT_COUNTER_BODY_APPLIED')
