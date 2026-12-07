"""Copy balls stuck against a bumper (2026-12-06). Safe to run repeatedly. Run with the editor closed:
UnrealEditor-Cmd.exe Bumpit.uproject -run=pythonscript -script=<this file> -unattended -nullrhi -culture=en

The bug: a copy ball resting against a bumper (a magnet bumper holds it there) counted a bumper hit on every
physics contact, i.e. every frame. The round never ended (CopyActiveCount stayed above 0) and the combo grew by
10 x (combo - 1) per frame until ComboPoints overflowed and the round scored a negative number.

BP_PinballTable.CopyHit now handles bumpers the way the main ball and the split ball already do:
  - a hit only counts when the contact impulse is over mass x 35 (resting contact is ignored)
  - round bumpers bounce the copy with ReflectBumper (pushed out of the bumper at 450-900 cm/s, and only when
    the copy was moving into it), instead of mirroring the stored velocity, which could send it back in
  - a gold bumper adds its extra hits at most once every 0.1 s (LastGimmickTime, as ApplyGimmick does)
BP_PinballTable.TickCopies now treats a copy as stalled when it has stayed within COPY_STILL_RADIUS cm for 5 s
(CopyAnchor), like the main ball's stall watch, instead of when its speed is under 6 cm/s - a copy shaking
against a magnet moves at ~46 cm/s without going anywhere.
Before: Saved/Backups/before_copy_fix_20261206.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from blueprint_graph import *

helper = {}
exec(compile((Path(__file__).parent / 'apply_gimmicks.py').read_text(encoding='utf-8-sig').split('with toolset_registry.tool_raising_exceptions():')[0], '<gimmick_helpers>', 'exec'), helper)
TABLE = u.load_asset(ROOT + 'BP_PinballTable')
helper['BPS'].update(table=TABLE, hud=HUD, rules=RULES)
error_scope = helper['toolset_registry'].tool_raising_exceptions(); error_scope.__enter__()
fn, addvars, CT = helper['function'], helper['add_variables'], helper['ContainerType']

COPY_STILL_RADIUS = 6.0      # cm, the main ball's StillRadius
HIT_IMPULSE_PER_KG = 35.0    # the main ball's and split ball's hit threshold

native = {
    'Native|BreakHit': '/Script/Engine.GameplayStatics:BreakHitResult',
    'Native|Reflect': '/Script/Engine.KismetMathLibrary:GetReflectionVector',
    'Native|GetMass': '/Script/Engine.PrimitiveComponent:GetMass',
    'Native|WorldLocation': '/Script/Engine.SceneComponent:K2_GetComponentLocation',
    'Native|WorldDelta': '/Script/Engine.GameplayStatics:GetWorldDeltaSeconds',
    'Native|Distance': '/Script/Engine.KismetMathLibrary:Vector_Distance',
    'Native|GameTime': '/Script/Engine.KismetSystemLibrary:GetGameTimeInSeconds',
}
old_factory = helper['make_node']
def factory(graph, type_id, pos, declaring_class=None):
    if type_id in native:
        n = u.BlueprintGraphEditor.get_graph_editor(graph).add_call_function_node(native[type_id]); n.set_node_pos(pos); return n
    return old_factory(graph, type_id, pos, declaring_class)
helper['make_node'] = factory

def getarr(name, index): return f'(Utilities|Array|Get(acopy) (|Get{name}) {index})'
def setarr(name, index, value, fit='false'): return f'(Utilities|Array|SetArrayElem (|Get{name}) {index} {value} {fit})'

# names for BreakHitResult's outputs, in pin order
probe = u.BlueprintGraphEditor.get_graph_editor(B.get_graph(TABLE, 'CopyHit')).add_call_function_node(native['Native|BreakHit'])
outs = [p.name for p in B._get_node_info(probe).output_pins if p.type_id != 'Exec']
B.delete_node(probe)
need = ['ImpactPoint', 'ImpactNormal', 'HitItem']
assert all(n in outs for n in need), outs
last = max(outs.index(n) for n in need)
hit_names = ' '.join(('h_' + n.lower()) for n in outs[:last + 1])

addvars(TABLE, [('CopyAnchor', 'Vector', CT.ARRAY)], 'Action Tiles')
B.compile_blueprint(TABLE)
B.get_default_object(TABLE).set_editor_property('CopyAnchor', [u.Vector()] * 48)

fn(TABLE, 'CopyHit', [], f'''
(fn CopyHit (Index Other Impulse Hit)
 (if (== {getarr('CopyStates', 'Index')} -1)
  (bind target {getarr('CopyBalls', 'Index')})
  (bind oldv {getarr('CopyVelocities', 'Index')})
  (bind normal (Math|Vector|Normalize Impulse))
  (bind ({hit_names}) (Native|BreakHit Hit))
  (if (Components|ComponentHasTag Other "Bumper")
   (if (> (Math|Vector|VectorLength Impulse) (* (Native|GetMass target) {HIT_IMPULSE_PER_KG}))
    {setarr('CopyHits', 'Index', f'(+ {getarr("CopyHits", "Index")} 1)')}
    (|SpawnBumperHitFX :OtherComp Other :Impulse Impulse :Hit Hit)
    (|PlayBumperNote)
    (|ShowBumperImpact :Contact h_impactpoint)
    (if (Components|ComponentHasTag Other "RoundBumper")
     (|ReflectBumper :Point h_impactpoint :Normal h_impactnormal :Index h_hititem :TargetBall target :VelocityIn oldv))
    (if (Components|ComponentHasTag Other "Gold")
     (if (> (- (Native|GameTime) (|GetLastGimmickTime)) 0.1)
      (|SetLastGimmickTime (Native|GameTime))
      {setarr('CopyHits', 'Index', f'(+ {getarr("CopyHits", "Index")} (|GetGoldHits))')}
      (Audio|PlaySound2D "/Game/Bumpit/Audio/Workshop/S_15_Gold.S_15_Gold" 0.85))
     (else (|ApplyGimmick :Comp Other :TargetBall target :Split false))))
   (else (|WorkshopRailHit :Other Other :Impulse Impulse :Normal h_impactnormal)))
  (|SpinnerHit :Target target :Other Other :Normal normal :Velocity oldv)
  (if (and (== (|GetActiveBallType :self (|GetActiveRules)) 5) (not (Components|ComponentHasTag Other "Bumper")))
   (if (< (Math|Float|Absolute(Float) (Math|Vector|DotProduct normal (Transformation|GetActorUpVector))) 0.7)
    (Physics|SetPhysicsLinearVelocity target (* (Native|Reflect oldv normal) 0.95) false)))))''')
B.compile_blueprint(TABLE)

fn(TABLE, 'TickCopies', [], f'''
(fn TickCopies ()
 (|SetCopyLivePoints 0)
 (for i (range (Utilities|Array|Length (|GetCopyBalls)))
  (if (== {getarr('CopyStates', 'i')} -1)
   (bind ball {getarr('CopyBalls', 'i')})
   (bind world (Native|WorldLocation ball))
   (bind pos (Math|Transform|InverseTransformLocation (Transformation|GetActorTransform) world))
   (bind status (|BallStatus :Position pos))
   (if (!= status -1)
    {setarr('CopyStates', 'i', 'status')}
    (|SetCopyPoints (+ (|GetCopyPoints) (|ScoreBall :self (|GetActiveRules) :Hits {getarr('CopyHits', 'i')} :Lane status)))
    (|SetCopyActiveCount (- (|GetCopyActiveCount) 1))
    (|WorkshopPocket :Lane status)
    (|StopCopyBall :Target ball)
    (else
     (|PullBall :TargetBall ball)
     (|ProcessActionBall :Target ball :Slot (+ i 2))
     (bind v (Physics|GetPhysicsLinearVelocity ball))
     {setarr('CopyVelocities', 'i', 'v')}
     (if (> (Native|Distance world {getarr('CopyAnchor', 'i')}) {COPY_STILL_RADIUS})
      {setarr('CopyAnchor', 'i', 'world', 'true')}
      {setarr('CopyStill', 'i', '0.0')}
      (else {setarr('CopyStill', 'i', f'(+ {getarr("CopyStill", "i")} (Native|WorldDelta))')}))
     (if (> {getarr('CopyStill', 'i')} 5.0)
      {setarr('CopyStill', 'i', '0.0')}
      (Physics|AddImpulse ball (Math|Transform|TransformDirection (Transformation|GetActorTransform) (Math|Vector|MakeVector -750.0 220.0 120.0)) "None" true))
     (|SetCopyLivePoints (+ (|GetCopyLivePoints) (+ 100 (* {getarr('CopyHits', 'i')} (* 25 (|BallScoreMultiplier :self (|GetActiveRules))))))))))))''')
B.compile_blueprint(TABLE, warnings_as_errors=True)
assert u.EditorAssetLibrary.save_loaded_asset(TABLE, False)
u.log('BUMPIT_COPY_BALL_FIX_APPLIED')
