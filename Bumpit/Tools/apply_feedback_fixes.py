"""Bumpit_test only (2026-12-14). Safe to rerun. Run with the editor closed, LAST (after apply_test_tweaks.py,
apply_warp_pop.py and apply_score_combo.py, which rebuild parts of what this changes):
UnrealEditor-Cmd.exe Bumpit.uproject -run=pythonscript -script=<this file> -unattended -nullrhi -culture=en

Playtest fixes:
1. Launch-lane gate is back (apply_test_tweaks.py item 4 took it out): SetGate shows and solidifies the gate again,
   and the EventGraph closes it with the clank once the ball is out of the lane (local Y < 330); launch opens it.
2. Warp bumpers popped this shot (apply_warp_pop.py) come back for the next ball: PopWarpAt remembers the cell in
   PoppedWarps, and HUD.Settle (the ball's end) puts a warp back on each such cell that is still empty.
3. Camera shake peak lowered: top tier (combo 50+) amplitude x SHAKE_TOP_FACTOR and the in-tier growth cap
   ShakeMaxScale 1.5 -> SHAKE_MAX (peak sideways offset 54 cm -> about 26 cm at 1x speed).
4. Score box number: drawn with F_GalmuriBig (the same face cached at 52 px instead of 13 px, drawn at a quarter
   scale) so it is sharp instead of an upscaled 13 px bitmap.
5. Score box number swells and shakes with the live combo, a little more every hit (ScoreSwellTiers 2, 5, 10, 20,
   35, 50 are one size step each, with a pop), and once the combo stops (no hit for 0.85 s) it stops shaking and
   eases quietly back to its box size in ~0.4 s.
   (It used to grow with score milestones and stay big for the rest of the shot.)
"""
import sys
from pathlib import Path
import unreal as u

sys.path.insert(0, str(Path(__file__).parent))
helper = {}
source = (Path(__file__).parent / 'apply_gimmicks.py').read_text(encoding='utf-8-sig')
exec(compile(source.split('with toolset_registry.tool_raising_exceptions():')[0], '<gimmick helpers>', 'exec'), helper)
BT, fn, addvars, insert_call, is_entry = helper['BT'], helper['function'], helper['add_variables'], helper['insert_call'], helper['is_entry']
infos_of, pin = helper['infos_of'], helper['pin']
ARRAY = helper['ContainerType'].ARRAY

ROOT = '/Game/Bumpit/Blueprints/'
TABLE, HUD, RULES = (u.load_asset(ROOT + n) for n in ('BP_PinballTable', 'BP_BumpitHUD', 'BP_RoundRules'))
helper['BPS'].update(table=TABLE, hud=HUD, rules=RULES)

GATE_Y = 330.0
WARP_TYPE = 7
SHAKE_MAX = 1.2
SHAKE_TOP = 'BP_BumperCameraShake_T4'
SHAKE_TOP_BASE = ((12.0, 36.0, 24.0), (4.0, 4.0, 3.0), 4.0)   # loc cm, rot deg, fov deg (apply_combo_shake.py)
SHAKE_TOP_FACTOR = 0.6
SWELL_TIERS = [2, 5, 10, 20, 35, 50]
FONT_SRC, FONT_BIG, FONT_BIG_SIZE = '/Game/Bumpit/UI/F_Galmuri', '/Game/Bumpit/UI/F_GalmuriBig', 52
CELLS = '(|GetCellTypes :self (|GetHud :self (|GetActiveRules)))'


def set_default(bp, name, value):
    BT.compile_blueprint(bp)
    u.get_default_object(bp.generated_class()).set_editor_property(name, value)


with helper['toolset_registry'].tool_raising_exceptions():
    # 1. gate
    fn(TABLE, 'SetGate', [], '''
(fn SetGate (Closed)
  (Rendering|SetVisibility (|GetLaunchGate) :bNewVisibility Closed)
  (if Closed
    (Collision|SetCollisionEnabled (|GetLaunchGate) :NewType "QueryAndPhysics")
    (else
      (Collision|SetCollisionEnabled (|GetLaunchGate) :NewType "NoCollision"))))''')
    graph = BT.get_graph(TABLE, 'EventGraph')
    infos = infos_of(graph)
    gates = [i for i in infos if i.type_id == 'Utilities|FlowControl|Branch'
             and any(BT._get_node_info(c.node).type_id == '|SetGate' for c in pin(i, 'then').connected_pins)]
    assert len(gates) == 1, len(gates)
    # "gate not solid AND ball's local Y < 330": the AND fed by NOT(IsCollisionEnabled(LaunchGate))
    def feeds(i, type_id):
        return any(BT._get_node_info(c.node).type_id == type_id for p in i.input_pins for c in p.connected_pins)
    ands = [i for i in infos if i.type_id == 'Math|Boolean|ANDBoolean' and feeds(i, 'Math|Boolean|NOTBoolean')
            and feeds(i, 'Math|Float|float<float')]
    nots = {i.node.get_name() for i in infos if i.type_id == 'Math|Boolean|NOTBoolean' and feeds(i, 'Collision|IsCollisionEnabled')}
    ands = [i for i in ands if any(c.node.get_name() in nots for p in i.input_pins for c in p.connected_pins)]
    assert len(ands) == 1, len(ands)
    cond = pin(gates[0], 'Condition')
    BT._resolve_pin(cond.pin_id).break_pin_links()
    BT.connect_pins(pin(ands[0], 'ReturnValue').pin_id, cond.pin_id)
    callers = [g.get_name() for g in BT.list_graphs(TABLE) if any(i.type_id == '|ShouldCloseGate' for i in infos_of(g))]
    if callers:
        helper['rebuild_returning'](TABLE, 'ShouldCloseGate', f'(fn ShouldCloseGate (LocalY) (return (< LocalY {GATE_Y})))')
    BT.compile_blueprint(TABLE, warnings_as_errors=True)

    # 2. popped warps come back
    addvars(TABLE, [('PoppedWarps', 'int', ARRAY)], 'Gimmicks')
    BT.compile_blueprint(TABLE)
    src = (Path(__file__).parent / 'apply_warp_pop.py').read_text(encoding='utf-8')
    pop = src[src.index("(fn PopWarpAt (TargetBall)"):src.index("''')", src.index("(fn PopWarpAt (TargetBall)"))]
    pop = pop.replace('{CELLS}', CELLS).replace('{WARP_TYPE}', str(WARP_TYPE)).replace('{WARP_POP_RANGE}', '70.0') \
             .replace('{SND}', '/Game/Bumpit/Audio/Workshop/')
    tail = '    (Utilities|Array|SetArrayElem %s (|GetWarpPopBest) 0 false)))' % CELLS
    assert pop.rstrip().endswith(tail.strip()), pop[-200:]
    pop = pop.rstrip()[:-2] + '\n    (Utilities|Array|AddUnique (|GetPoppedWarps) (|GetWarpPopBest))))'
    fn(TABLE, 'PopWarpAt', [('TargetBall', u.PrimitiveComponent)], pop)
    fn(TABLE, 'RestorePoppedWarps', [], f'''
(fn RestorePoppedWarps ()
  (for i (range (Utilities|Array|Length (|GetPoppedWarps)))
    (bind idx (Utilities|Array|Get(acopy) (|GetPoppedWarps) i))
    (if (== (Utilities|Array|Get(acopy) {CELLS} idx) 0)
      (|SetObstacle :Index idx :Type {WARP_TYPE})
      (Utilities|Array|SetArrayElem {CELLS} idx {WARP_TYPE} false)))
  (Utilities|Array|Clear (|GetPoppedWarps))
  (|ResetWarps))''')
    BT.compile_blueprint(TABLE, warnings_as_errors=True)
    fn(HUD, 'SettleWarps', [], '(fn SettleWarps () (|RestorePoppedWarps :self (|GetTable)))')
    BT.compile_blueprint(HUD)
    insert_call(HUD, 'Settle', is_entry, 'SettleWarps')

    # 3. shake
    set_default(TABLE, 'ShakeMaxScale', SHAKE_MAX)
    assert u.EditorAssetLibrary.save_loaded_asset(TABLE, False)
    shake = u.load_asset(ROOT + SHAKE_TOP)
    c = BT.get_default_object(shake)
    (loc, rot, fov) = SHAKE_TOP_BASE
    for prop, axes, amps in (('loc_oscillation', ('x', 'y', 'z'), loc), ('rot_oscillation', ('pitch', 'yaw', 'roll'), rot)):
        group = c.get_editor_property(prop)
        for axis, amp in zip(axes, amps):
            osc = group.get_editor_property(axis)
            osc.set_editor_property('amplitude', amp * SHAKE_TOP_FACTOR)
            group.set_editor_property(axis, osc)
        c.set_editor_property(prop, group)
    osc = c.get_editor_property('fov_oscillation')
    osc.set_editor_property('amplitude', fov * SHAKE_TOP_FACTOR)
    c.set_editor_property('fov_oscillation', osc)
    assert u.EditorAssetLibrary.save_loaded_asset(shake, False)

    # 4. sharp font
    big = u.load_asset(FONT_BIG) if u.EditorAssetLibrary.does_asset_exist(FONT_BIG) else u.EditorAssetLibrary.duplicate_asset(FONT_SRC, FONT_BIG)
    small = u.load_asset(FONT_SRC).get_editor_property('legacy_font_size')
    big.set_editor_property('legacy_font_size', FONT_BIG_SIZE)
    assert u.EditorAssetLibrary.save_loaded_asset(big, False)
    k = small / FONT_BIG_SIZE
    big_ref = FONT_BIG + '.' + FONT_BIG.rsplit('/', 1)[1]
    fn(HUD, 'LabelSharp', [('Caption', 'string'), ('X', 'float'), ('Y', 'float'), ('Size', 'float'), ('Tint', 'LinearColor')], f'''
(fn LabelSharp (Caption X Y Size Tint)
  (HUD|DrawText :Text Caption :TextColor Tint :ScreenX (+ (|GetOffsetX) (* X (|GetScaleHUD))) :ScreenY (+ (|GetOffsetY) (* Y (|GetScaleHUD)))
    :Font "{big_ref}" :Scale (* (* Size (|GetScaleHUD)) {k}) :bScalePosition false))''')
    BT.compile_blueprint(HUD)

    # 5. combo swell
    addvars(HUD, [('ScoreSwell', 'float', None), ('ScoreSwellFrac', 'float', None), ('ScoreSwellTiers', 'int', ARRAY)], 'Live Score')
    set_default(HUD, 'ScoreSwellTiers', SWELL_TIERS)
    fn(HUD, 'DrawLiveScore', [], f'''
(fn DrawLiveScore ()
  (if (== (|GetPhase) 1)
    (bind (balls pulse) (|LiveBallScore :self (|GetRules)))
    (bind score (+ balls (|GetComboPoints :self (|GetTable))))
    (bind s (|GetScaleHUD))
    (bind t (Utilities|Time|GetGameTimeinSeconds))
    (bind dt (/ (Utilities|Time|GetWorldDeltaSeconds) (Math|Float|Max(Float) 0.01 (Utilities|Time|GetGlobalTimeDilation))))
    ; the live combo (as the combo counter shows it: 2+ hits, the last one under 0.85 s ago)
    (bind count (|GetBumperComboCount :self (|GetTable)))
    (bind live (and (>= count 2) (< (- t (|GetLastBumperNoteTime :self (|GetTable))) 0.85)))
    (|SetScoreStepNow 0)
    (if live
      (for i (range (Utilities|Array|Length (|GetScoreSwellTiers)))
        (if (>= count (Utilities|Array|Get(acopy) (|GetScoreSwellTiers) i))
          (|SetScoreStepNow (+ i 1)))))
    (if (> (|GetScoreStepNow) (|GetScoreStepShown))
      (|SetScorePopTime t))
    (|SetScoreStepShown (|GetScoreStepNow))
    ; and how far toward the next tier, so every hit of the combo grows it a little
    (|SetScoreSwellFrac 0.0)
    (if (and live (and (> (|GetScoreStepNow) 0) (< (|GetScoreStepNow) (Utilities|Array|Length (|GetScoreSwellTiers)))))
      (bind lo (Math|Conversions|ToFloat(Integer) (Utilities|Array|Get(acopy) (|GetScoreSwellTiers) (- (|GetScoreStepNow) 1))))
      (bind hi (Math|Conversions|ToFloat(Integer) (Utilities|Array|Get(acopy) (|GetScoreSwellTiers) (|GetScoreStepNow))))
      (|SetScoreSwellFrac (Math|Float|Min(Float) 1.0 (/ (- (Math|Conversions|ToFloat(Integer) count) lo) (Math|Float|Max(Float) 1.0 (- hi lo))))))
    ; ease toward it: fast up, quietly back into the box in ~0.4 s once the combo stops
    (bind target (+ (Math|Conversions|ToFloat(Integer) (|GetScoreStepNow)) (|GetScoreSwellFrac)))
    (bind rate (select (> target (|GetScoreSwell)) 16.0 7.0))
    (|SetScoreSwell (+ (|GetScoreSwell) (* (- target (|GetScoreSwell)) (Math|Float|Min(Float) 1.0 (* rate dt)))))
    (bind sw (|GetScoreSwell))
    (bind pop (Math|Float|Max(Float) 0.0 (- 1.0 (/ (- t (|GetScorePopTime)) 0.35))))
    (bind size (+ (+ (+ 2.4 (* (|GetScoreStepSize) sw)) (* pulse 0.5)) (* pop (select live 1.0 0.0))))
    ; shakes only while the combo is live: grows with it, none on the way back
    (bind amp (select live (+ (* (|GetScoreShakeBase) (+ 0.3 (* 0.5 sw))) (* pop 5.0)) 0.0))
    (bind jx (+ (Math|Random|RandomFloatInRange (- 0.0 amp) amp) (* (* amp 0.5) (Math|Trig|Sin(Radians) (* t 47.0)))))
    (bind jy (+ (Math|Random|RandomFloatInRange (- 0.0 amp) amp) (* (* amp 0.5) (Math|Trig|Sin(Radians) (* t 39.0)))))
    (bind heat (Math|Float|Min(Float) 1.0 (/ sw 6.0)))
    (bind hot (Math|Color|Lerp(LinearColor) "(R=1.0,G=0.42,B=0.16,A=1)" "(R=1.0,G=0.93,B=0.82,A=1)" (Math|Float|Max(Float) 0.0 (- (* heat 2.0) 1.0))))
    (bind col (Math|Color|Lerp(LinearColor) (Math|Color|Lerp(LinearColor) "(R=0.92,G=0.62,B=0.22,A=1)" "(R=1.0,G=0.42,B=0.16,A=1)" (Math|Float|Min(Float) 1.0 (* heat 2.0))) hot (Math|Float|Max(Float) 0.0 (- (* heat 2.0) 1.0))))
    (bind text (Utilities|String|BuildString(Integer) "" "" score))
    (bind (tw th) (HUD|GetTextSize :Text text :Font "{big_ref}" :Scale (* (* size s) {k})))
    (bind x (+ (- 560.0 (/ tw (* 2.0 s))) jx))
    (bind y (+ (- 76.0 (/ th (* 2.0 s))) jy))
    (|Panel :X 470.0 :Y 40.0 :W 180.0 :H 72.0 :Tint "(R=0.016,G=0.010,B=0.008,A=0.86)")
    (|Frame :X 470.0 :Y 40.0 :W 180.0 :H 72.0 :Line 2.0 :Tint "(R=0.30,G=0.15,B=0.07,A=1)")
    (|LabelSharp :Caption text :X (+ x (* 0.3 size)) :Y (+ y (* 0.3 size)) :Size size :Tint "(R=0.06,G=0.018,B=0.008,A=0.8)")
    (|LabelSharp :Caption text :X x :Y y :Size size :Tint (Math|Color|Lerp(LinearColor) col "(R=1.0,G=1.0,B=1.0,A=1)" (* pulse 0.6)))
    ; no shot in flight: back to the box size for the next one
    (else
      (|SetScoreSwell 0.0)
      (|SetScoreStepShown 0))))''')
    BT.compile_blueprint(HUD, warnings_as_errors=True)
    assert u.EditorAssetLibrary.save_loaded_asset(HUD, False)
    assert u.EditorAssetLibrary.save_loaded_asset(TABLE, False)
u.log('BUMPIT_FEEDBACK_FIXES_APPLIED gate_callers=%s font_k=%.4f' % (callers, k))
