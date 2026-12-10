"""Credits badge on the table screen and one word for each thing (2026-12-10). Safe to run repeatedly.
Run with the editor closed:
UnrealEditor-Cmd.exe Bumpit.uproject -run=pythonscript -script=<this file> -unattended -nullrhi -culture=en

1. Terms (user): 구슬 and 공 are both "공", 코인 and 크레딧 are both "크레딧". Every string literal on a Blueprint
   graph under /Game/Bumpit is rewritten (구슬 -> 공, 코인 -> 크레딧). Older apply_*.py scripts still write the old
   words, so run this again after re-running any of them.
2. BP_BumpitHUD.DrawCreditBadge: the credits you hold, top right of the table screen (above the launch panel,
   which starts at Y 115; the live score sits in the middle at X 470-650). DrawTable calls it first.
"""
import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(__file__).parent))
helpers = {}
source = (Path(__file__).parent / 'apply_gimmicks.py').read_text(encoding='utf-8-sig')
exec(compile(source.split('with toolset_registry.tool_raising_exceptions():')[0], '<gimmick helpers>', 'exec'), helpers)
BT = helpers['BT']

TERMS = (('구슬', '공'), ('코인', '크레딧'))
HUD = u.load_asset('/Game/Bumpit/Blueprints/BP_BumpitHUD')
RULES = u.load_asset('/Game/Bumpit/Blueprints/BP_RoundRules')
helpers['BPS'].update(hud=HUD, rules=RULES)

PANEL = '(R=0.016,G=0.01,B=0.008,A=0.86)'
MUTED = '(R=0.56,G=0.46,B=0.36,A=1)'
GOLD = '(R=1.0,G=0.80,B=0.30,A=1)'
BADGE = f"""
(fn DrawCreditBadge ()
  (|Panel :X 961.0 :Y 44.0 :W 220.0 :H 52.0 :Tint "{PANEL}")
  (|Label :Caption "크레딧" :X 977.0 :Y 58.0 :Size 0.9 :Tint "{MUTED}")
  (|Label :Caption (Utilities|String|BuildString(Integer) "" "" (|GetCredits)) :X 1062.0 :Y 49.0 :Size 1.4 :Tint "{GOLD}"))
"""


def renamed(text):
    for old, new in TERMS:
        text = text.replace(old, new)
    return text


with helpers['toolset_registry'].tool_raising_exceptions():
    # 1. terms (set_pin_value returns nothing, so every Blueprint is scanned again afterwards)
    def old_words(bp):
        for graph in BT.list_graphs(bp):
            for node in BT.find_nodes(graph):
                try:
                    info = BT._get_node_info(node)
                except Exception:
                    continue
                for pin in info.input_pins:
                    value = pin.value or ''
                    if value and not value.startswith('/') and renamed(value) != value:
                        yield graph, pin, value

    changed = {}
    blueprints = [bp for bp in map(u.load_asset, u.EditorAssetLibrary.list_assets('/Game/Bumpit', recursive=True))
                  if isinstance(bp, u.Blueprint)]
    for bp in blueprints:
        hits = list(old_words(bp))
        for graph, pin, value in hits:
            BT.set_pin_value(pin.pin_id, renamed(value))
        if hits:
            changed[bp] = len(hits)
    for bp in blueprints:
        left = [(g.get_name(), v) for g, p, v in old_words(bp)]
        assert not left, (bp.get_name(), left)

    # 2. credits badge
    helpers['function'](HUD, 'DrawCreditBadge', [], BADGE)
    BT.compile_blueprint(HUD)
    helpers['insert_call'](HUD, 'DrawTable', helpers['is_entry'], 'DrawCreditBadge')
    changed.setdefault(HUD, 0)

    for bp, hits in changed.items():
        BT.compile_blueprint(bp, warnings_as_errors=True)
        assert u.EditorAssetLibrary.save_loaded_asset(bp, False), bp.get_name()
        u.log(f'BUMPIT_TERMS {bp.get_name()}: {hits} strings')
u.log('BUMPIT_CREDIT_BADGE_TERMS_APPLIED')
