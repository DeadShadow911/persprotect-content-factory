"""Authored sets for a synthetic hero; surroundings never establish credentials."""
from copy import deepcopy
import json
import re
import sys
from pathlib import Path
from core import read_json

SETTINGS = {
    'podcast': 'Podcast studio set with an unbranded microphone, soft key light, rug and acoustic wall panels.',
    'stage': 'Small presentation stage with soft spotlights, plain backdrop and an unbranded lectern.',
    'interview': 'Interview set with two neutral chairs, soft cross lighting and a plain background.',
    'workspace': 'Quiet workspace with a desk, blank notebook and warm practical lamp.'
}
GUARD = ('Visual setting only. Synthetic adult in everyday clothes. No uniforms, name badges, diplomas, '
         'awards, press logos, testimonial graphics or professional props. Do not state or imply any '
         'profession, qualification, credential, media appearance or customer endorsement in visible or spoken content. '
         'Only the exact approved advertising copy may be visible or spoken.')


def require_clean(value):
    from lint import authority_findings
    if authority_findings(value):
        raise ValueError('authority_claim: profession, credentials, media appearances and testimonials are forbidden')


def direction(setting):
    if setting not in SETTINGS:
        raise ValueError('unknown hero setting')
    return SETTINGS[setting]+' '+GUARD


def render(presets, snapshot):
    from prompt_builder import build_concept_prompt
    base = deepcopy(snapshot)
    setting = base.pop('hero_setting')
    if not base.get('persona'):
        raise ValueError('hero setting requires a human hero')
    if base.get('edit_prompt') or base.get('physical_hook') or base.get('static_execution'):
        raise ValueError('hero setting needs an ordinary or exploration static plan')
    require_clean(base.get('copy', {}))
    prompt = build_concept_prompt(presets, base)
    environment = ('ENVIRONMENT: '+SETTINGS[setting]+' Props: unmarked ceramic cup, folded linen cloth; '
                   'matte wooden surfaces and plain paper with no legible markings. Soft light falls from the left '
                   'with gentle shadows and realistic texture. Leave a clear empty area for the exact bank copy, '
                   'keep the adult face unobstructed and all equipment free of logos. ')
    prompt = re.sub(r'ENVIRONMENT:.*?(?=COMPOSITION:|LIGHTING AND RENDER:|TEXT OVERLAY:|$)',
                    lambda m: environment, prompt, count=1, flags=re.S)
    return prompt+'\nHERO SET: '+direction(setting)


def static_item(item, setting):
    from prompt_builder import load_presets, build_concept_prompt
    result = deepcopy(item)
    require_clean(result.get('copy', {}))
    direction(setting)
    snapshot = result['effective_snapshot']
    snapshot['hero_setting'] = setting
    result['prompt'] = build_concept_prompt(load_presets(), snapshot)
    result['hero_setting'] = setting
    return result


def cmd(a):
    from lessons_static import save_items
    try:
        if a.index < 0:raise ValueError('source index must be non-negative')
        item = read_json(Path(a.batch)/'batch.json')['items'][a.index]
        result = save_items([static_item(item, a.setting)], a.out, a.state, 'hero_stage')
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (ValueError, KeyError, IndexError, TypeError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 3


def register(sp, common):
    p = sp.add_parser('hero-stage', help='plan a static hero in an authored set without authority claims')
    common(p); p.set_defaults(fn=cmd)
    p.add_argument('--batch', required=True, help='source static plan directory')
    p.add_argument('--index', type=int, default=0, help='source plan item index')
    p.add_argument('--setting', choices=SETTINGS, required=True, help='visual set only, no credentials')
