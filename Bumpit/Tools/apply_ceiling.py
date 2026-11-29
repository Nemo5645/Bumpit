"""A ceiling for the workshop (map BumpitCell). Safe to run repeatedly. Run with the editor closed:
UnrealEditor-Cmd.exe Bumpit.uproject -run=pythonscript -script=<this file> -unattended -nullrhi -culture=en

The room's walls stop at z 497 and nothing covered them. The ceiling is a dark plane there, facing down, with iron
beam strips just below it. Planes are seen from one side only, so from inside the room it is a ceiling, while the
table station's camera (above it, at z 1102, looking down) sees straight through it. The planes cast shadows from
both sides, so the light in the room is the same wherever the camera is.
"""
import unreal as u

MAP = '/Game/Bumpit/Maps/BumpitCell'
PLANE = '/Engine/BasicShapes/Plane'
CEILING_Z = 497.0
ROOM_X, ROOM_Y = (-1155.0, 535.0), (-840.0, 840.0)    # the floor's extent (map actor Cell 1)
CEILING_MATERIAL = '/Game/Bumpit/Materials/MI_Cell_20_27_31'   # dark housing
BEAM_MATERIAL = '/Game/Bumpit/Materials/MI_Cell_75_85_82'      # iron
BEAMS_Y = (-600.0, -300.0, 0.0, 300.0, 600.0)
BEAM_WIDTH, BEAM_DROP = 34.0, 10.0


def plane(actors, label, x0, x1, y0, y1, z, material):
    found = [a for a in actors.get_all_level_actors() if a.get_actor_label() == label]
    a = found[0] if found else actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, 0))
    a.set_actor_label(label)
    c = a.static_mesh_component
    c.set_editor_property('static_mesh', u.load_asset(PLANE))
    c.set_material(0, u.load_asset(CEILING_MATERIAL if material is None else material))
    c.set_editor_property('cast_shadow_as_two_sided', True)
    c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    a.set_actor_location((u.Vector((x0 + x1) / 2, (y0 + y1) / 2, z)), False, True)
    a.set_actor_rotation(u.Rotator(roll=180, pitch=0, yaw=0), True)   # face down
    a.set_actor_scale3d(u.Vector((x1 - x0) / 100.0, (y1 - y0) / 100.0, 1.0))
    return a


u.EditorLoadingAndSavingUtils.load_map(MAP)
actors = u.get_editor_subsystem(u.EditorActorSubsystem)
plane(actors, 'Ceiling', ROOM_X[0], ROOM_X[1], ROOM_Y[0], ROOM_Y[1], CEILING_Z, None)
for i, y in enumerate(BEAMS_Y):
    plane(actors, 'Ceiling beam %d' % (i + 1), ROOM_X[0], ROOM_X[1], y - BEAM_WIDTH / 2, y + BEAM_WIDTH / 2, CEILING_Z - BEAM_DROP, BEAM_MATERIAL)
u.get_editor_subsystem(u.LevelEditorSubsystem).save_current_level()
u.log('BUMPIT_CEILING_APPLIED')
