"""Dash/copy pads also fire for slow balls (2026-12-10). Run once after apply_dash_reach.py; refuses to run twice.
Run with the editor closed:
UnrealEditor-Cmd.exe Bumpit.uproject -run=pythonscript -script=<this file> -unattended -nullrhi -culture=en

BP_PinballTable.ProcessActionBall set "still on the pad" (PadInside) to `distance < 40` every frame, but only fired
when PadInside was off and the path came within 36. A ball rolling in slower than ~4 cm per frame crosses the 40 ring
first, at 36-40 cm, so PadInside turned on without firing and the pad never fired afterwards. Only fast balls that
jumped from outside 40 to inside 36 in one frame dashed.

PadInside now has hysteresis instead:
    PadInside = distance < 40 AND (PadInside OR path within 36)
It turns on only when the ball actually reaches the trigger radius (with or without charges left) and turns off as
soon as the ball is outside the 40 ring, so a ball resting at the edge still uses one charge, not one per frame, and
a ball that leaves and comes back fires again.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from blueprint_graph import *

TABLE = u.load_asset(ROOT + 'BP_PinballTable')
graph = B.get_graph(TABLE, 'ProcessActionBall')
infos = {i.node.get_path_name(): i for i in B.get_node_infos(B.find_nodes(graph))}

def info_of(pin_id): return infos[pin_id.node.get_path_name()]
def kind(info): return info.type_id
def inp(info, name): return next(p for p in info.input_pins if p.name == name)
def out(info, name): return next(p for p in info.output_pins if p.name == name)
def source(info, name):
    links = inp(info, name).connected_pins
    assert len(links) == 1, (kind(info), name, len(links))
    return info_of(links[0])
def literal(info):
    return float(inp(info, 'Value').value) if 'MakeLiteralFloat' in kind(info) else None

# The SetArrayElem that writes PadInside, and the comparison it currently stores.
setter = [i for i in infos.values() if 'SetArrayElem' in kind(i) and 'GetPadInside' in kind(source(i, 'TargetArray'))]
assert len(setter) == 1, len(setter)
setter = setter[0]
stored = source(setter, 'Item')
assert 'float<float' in kind(stored), 'Already applied? PadInside is no longer a plain distance check: ' + kind(stored)
assert literal(source(stored, 'B')) == 40.0, literal(source(stored, 'B'))

# Current PadInside read (the "not yet on the pad" check) and the path-within-trigger comparison.
reads = [i for i in infos.values() if 'Array|Get' in kind(i) and 'GetPadInside' in kind(source(i, 'Array'))]
assert len(reads) == 1, len(reads)
was_inside = reads[0]
trigger = [i for i in infos.values() if 'float<float' in kind(i) and literal(source(i, 'B')) == 36.0]
assert len(trigger) == 1, len(trigger)
trigger = trigger[0]
assert 'GetPointDistanceToSegment' in kind(source(trigger, 'A')), kind(source(trigger, 'A'))

g = Graph(TABLE, 'ProcessActionBall')
pin = lambda p: B._resolve_pin(p.pin_id)
reached = g.call('/Script/Engine.KismetMathLibrary:BooleanOR',
                 A=pin(out(was_inside, 'Output')), B=pin(out(trigger, 'ReturnValue'))).find_output_pin('ReturnValue')
now = g.call('/Script/Engine.KismetMathLibrary:BooleanAND',
             A=pin(out(stored, 'ReturnValue')), B=reached).find_output_pin('ReturnValue')
put(pin(inp(setter, 'Item')), now)

B.compile_blueprint(TABLE, warnings_as_errors=True)
assert u.EditorAssetLibrary.save_loaded_asset(TABLE, False)
u.log('BUMPIT_DASH_HYSTERESIS_APPLIED')
