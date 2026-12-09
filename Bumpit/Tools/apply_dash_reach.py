"""Dash/copy pads trigger anywhere over their hex, not only near its centre (2026-12-09). Safe to rerun.
Run with the editor closed:
UnrealEditor-Cmd.exe Bumpit.uproject -run=pythonscript -script=<this file> -unattended -nullrhi -culture=en

BP_PinballTable.ProcessActionBall fired when the ball's path came within 23 cm of the pad's centre, about a third of
the hex (inner radius 36.5 cm, see PickCell): balls running over the arrows' outer part were missed. Now:
  - trigger: path within TRIGGER cm of the centre (the hex's inner radius);
  - "still on the pad" (PadInside, no second use until the ball leaves): within INSIDE cm. It must stay larger than
    TRIGGER, or a ball lingering between the two radii would use a charge every frame.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from blueprint_graph import *

TRIGGER, INSIDE = 36.0, 40.0
OLD = {23.0: TRIGGER, 25.0: INSIDE}
assert INSIDE > TRIGGER

TABLE = u.load_asset(ROOT + 'BP_PinballTable')
graph = B.get_graph(TABLE, 'ProcessActionBall')
found = {}
for info in B.get_node_infos(B.find_nodes(graph)):
    for p in info.input_pins:
        if p.connected_pins:
            continue
        try:
            v = float(p.value)
        except ValueError:
            continue
        for old, new in OLD.items():
            if abs(v - old) < 1e-6 or abs(v - new) < 1e-6:  # a rerun finds the new values
                found.setdefault(old, []).append(p.pin_id)
assert all(len(found.get(old, [])) == 1 for old in OLD), {k: len(v) for k, v in found.items()}
for old, new in OLD.items():
    B.set_pin_value(found[old][0], str(new))
B.compile_blueprint(TABLE, warnings_as_errors=True)
assert u.EditorAssetLibrary.save_loaded_asset(TABLE, False)
u.log('BUMPIT_DASH_REACH_APPLIED')
