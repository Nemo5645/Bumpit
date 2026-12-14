"""Bumpit_test only (2026-12-13). Safe to rerun. Run with the editor closed:
UnrealEditor-Cmd.exe Bumpit.uproject -run=pythonscript -script=<this file> -unattended -nullrhi -culture=en

1. Shop draw: the five offers were five independent RandomIntegerInRange(0, 6) draws, so 85% of shops showed the
   same ball twice or more (3000-draw test, team project the same). Now ResetShop / RerollOffers shuffle the seven
   ball types (RoundRules.ShopPool) and deal the first five out: every offer in a shop is a different ball.
   A reroll keeps sold slots empty (-1) as before.
2. Left click on the table no longer zooms the camera to the clicked spot (HUD.Focus at Station 1 went
   PickCell -> MoveView Fov 48 / 40). Obstacle placement is UpdateBoard's own click handling and is unchanged.
"""
import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(__file__).parent))
helper = {}
source = (Path(__file__).parent / 'apply_gimmicks.py').read_text(encoding='utf-8-sig')
exec(compile(source.split('with toolset_registry.tool_raising_exceptions():')[0], '<gimmick helpers>', 'exec'), helper)
BT, fn, addvars, pin, infos_of = (helper[k] for k in ('BT', 'function', 'add_variables', 'pin', 'infos_of'))

ROOT = '/Game/Bumpit/Blueprints/'
HUD, RULES = (u.load_asset(ROOT + n) for n in ('BP_BumpitHUD', 'BP_RoundRules'))
helper['BPS'].update(hud=HUD, rules=RULES)
BALL_TYPES = 7
SLOTS = 5

with helper['toolset_registry'].tool_raising_exceptions():
    # 1. shop: five different balls
    addvars(RULES, [('ShopPool', 'int', helper['ContainerType'].ARRAY)], 'Shop')
    BT.compile_blueprint(RULES)
    adds = '\n'.join(f'  (Utilities|Array|Add (|GetShopPool) {t})' for t in range(BALL_TYPES))
    fn(RULES, 'FillShopPool', [], f'''
(fn FillShopPool ()
  (Utilities|Array|Clear (|GetShopPool))
{adds}
  (Utilities|Array|Shuffle (|GetShopPool)))''')
    BT.compile_blueprint(RULES)
    deal = '\n'.join(f'  (|SetShopOffer{i} (Utilities|Array|Get(acopy) (|GetShopPool) {i}))' for i in range(SLOTS))
    fn(RULES, 'ResetShop', [], f'''
(fn ResetShop ()
  (|SetRerollCost 5)
  (|FillShopPool)
{deal})''')
    redeal = '\n'.join(f'''  (if (>= (|GetShopOffer{i}) 0)
    (|SetShopOffer{i} (Utilities|Array|Get(acopy) (|GetShopPool) {i})))''' for i in range(SLOTS))
    fn(RULES, 'RerollOffers', [], f'''
(fn RerollOffers ()
  (|FillShopPool)
{redeal})''')
    BT.compile_blueprint(RULES, warnings_as_errors=True)

    # 2. no click zoom on the table
    infos = infos_of(BT.get_graph(HUD, 'Focus'))
    cut = 0
    for i in infos:
        if i.type_id != 'Utilities|FlowControl|Branch':
            continue
        for side in ('then', 'else'):
            out = pin(i, side)
            for c in out.connected_pins:
                if BT._get_node_info(c.node).type_id == '|PickCell':
                    BT._resolve_pin(out.pin_id).break_pin_links()
                    cut += 1
    picks = [i for i in infos_of(BT.get_graph(HUD, 'Focus')) if i.type_id == '|PickCell']
    assert len(picks) == 1 and not pin(picks[0], 'execute').connected_pins, (cut, len(picks))
    BT.compile_blueprint(HUD)

    for bp in (RULES, HUD):
        assert u.EditorAssetLibrary.save_loaded_asset(bp, False), bp.get_name()
u.log('BUMPIT_SHOP_DISTINCT_NO_ZOOM_APPLIED')
