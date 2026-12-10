"""Lesson 1 (L1.24): ready style presets of image generators — Higgsfield Soul 2.0 styles.

A Soul style is a curated `style_id` of the `soul_2` image model (catalogue and schema captured read-only on 19.10.2026,
presets/higgsfield-soul-styles-2026-10-19.json). The factory uses it for a text-free photographic plate of the chosen persona and
angle; the exact copy is laid over locally afterwards, never drawn by the generator. The plan goes through lesson_models.plan:
quote required, Max's exact request review, explicit amount consent at submit — nothing is sent or spent here.
"""
import json
from pathlib import Path
import re
import sys

from core import HERE, read_json

SNAPSHOT = HERE / 'presets/higgsfield-soul-styles-2026-10-19.json'


def catalogue():
    data = read_json(SNAPSHOT, None)
    if not isinstance(data, dict) or data.get('model') != 'soul_2' or not data.get('styles'):
        raise ValueError('Soul styles snapshot missing')
    return data


def style(value):
    cat = catalogue()
    hit = next((s for s in cat['styles'] if value in (s['id'], s['name']) or str(value).lower() == s['name'].lower()), None)
    if hit is None:
        raise ValueError('unknown Soul style; see style-preset image-list')
    return hit


def plate_prompt(presets, persona, angle):
    """A text-free photographic plate: the persona's own situation, candid; prose comes from the dossier presets only."""
    p = presets['personas'][persona]
    situation = (p.get('situations') or [''])[0]
    # quotation marks would read as text to draw ('Medicare' call): the plate carries no text, so the prose keeps the word unquoted
    situation = re.sub(r"(?<!\w)['\"“”‘’]([^'\"“”‘’]+)['\"“”‘’](?!\w)", r'\1', situation)
    label = re.sub(r'\s*\(.*?\)\s*$', '', p['label'])
    label = re.sub(r"(?<!\w)['\"“”‘’]([^'\"“”‘’]+)['\"“”‘’](?!\w)", r'\1', label)
    return (f'Candid photograph for a native social ad about {presets["angles"][angle]["label"].lower()}: {situation}. '
            f'The person: {label}, a real-looking synthetic adult. Natural light, unposed, the upper third of the frame left calm and empty '
            'for text that will be added later.')


def image_plan(spec, out, state):
    from prompt_builder import load_presets
    from lesson_models import plan
    presets = load_presets()
    cat = catalogue()
    st = style(spec.get('style'))
    persona, angle = spec.get('persona'), spec.get('angle')
    if persona not in presets['personas'] or angle not in presets['angles']:
        raise ValueError('persona and angle must be dossier IDs')
    ratio = spec.get('ratio') or '9:16'
    if ratio not in cat['factory_ratios']:
        raise ValueError(f"ratio {ratio}: {cat['factory_ratio_note']}")
    if spec.get('media') or spec.get('references'):
        raise ValueError('a Soul style cannot be combined with image references (captured schema)')
    quality = spec.get('quality') or '2k'
    if quality not in ('1.5k', '2k'):
        raise ValueError('quality: 1.5k | 2k')
    result = plan(dict(model='soul_2', prompt=plate_prompt(presets, persona, angle), params=dict(style_id=st['id'], quality=quality, aspect_ratio=ratio),
                       textless=True, ratio=ratio, recipe='soul_style_plate'), out, state)
    return dict(result, soul_style=st, ad_suitable=st['ad_suitable'],
                note=('' if st['ad_suitable'] else 'this style is an art look rather than a native phone/film look; ')
                     + 'text-free plate: the copy is laid over locally afterwards; quote, Max review and amount consent come before any send')


def cmd_list():
    cat = catalogue()
    return dict(captured_at=cat['captured_at'], schema=cat['schema'], factory_ratios=cat['factory_ratios'], ratio_note=cat['factory_ratio_note'],
                price=cat['price'], styles=cat['styles'])
