"""One provenance registry for approved fragments; composition is not approval."""
def fragments(presets=None):
    from prompt_builder import load_presets, AWARENESS
    from lint import strings
    p = presets or load_presets()
    bank = {}
    for hook in p['hooks']:
        if hook.get('route') != 'wall_text' and hook.get('use', True) and hook.get('status') != 'draft':
            bank.setdefault(hook['text'], []).append('hooks.json:' + hook['id'])
    for angle, values in p['angles'].items():
        for field, value in strings(values, ''):
            if value:
                bank.setdefault(value, []).append('angles.json:' + angle + ':' + field)
    for awareness, values in AWARENESS.items():
        bank.setdefault(values['cta'], []).append('prompt_builder.AWARENESS:' + awareness + ':cta')
    for concept in p.get('concepts', []):
        for key in ('sub', 'story', 'chat', 'cta', 'copy_labels', 'static_formula_roles', 'static_formula_story_roles'):
            for field, value in strings(concept.get(key), key):
                if value:
                    bank.setdefault(value, []).append('concepts.json:' + concept['id'] + ':' + field)
    from comparisons import label_fragments
    try:
        comparison_labels = label_fragments()
    except (ValueError, OSError, KeyError, TypeError):
        comparison_labels = {}  # broken L11 catalogue closes its own flags gate, not unrelated routes
    for text, sources in comparison_labels.items():
        bank.setdefault(text, []).extend(sources)
    return bank


def copy_strings(copy):
    """Every string leaf is copy except the finite, non-rendered awareness control."""
    from lint import strings
    from prompt_builder import AWARENESS
    if isinstance(copy, dict) and 'awareness' in copy:
        if copy['awareness'] not in AWARENESS:raise ValueError('invalid copy awareness')
        copy = {k:v for k,v in copy.items() if k != 'awareness'}
    return {text for _,text in strings(copy, '') if text}


def approved_fragments(approval):
    """Human approval grants only these exact strings, never a whole arbitrary item."""
    if approval is None:return set()
    from lesson_models import digest
    if (not isinstance(approval, dict) or approval.get('reviewer') != 'max' or
            not isinstance(approval.get('evidence'), str) or not approval['evidence'].strip() or
            not isinstance(approval.get('copy'), (dict, list)) or
            approval.get('sha256') != digest(approval['copy'])):
        raise ValueError('copy approval requires exact text, SHA and evidence from reviewer=max')
    return copy_strings(approval['copy'])


def compiled_fragments(item, p):
    """Recreate preset-derived lines without trusting either stored copy dictionary."""
    from prompt_builder import make_copy, AWARENESS
    import concepts as C
    s = item.get('effective_snapshot') or {}
    if s.get('comparison'):
        return set()  # hooks/CTA and dated label pairs have independent bank provenance
    if s.get('broll_image'):
        from broll_refs import validate_image_item
        return set(validate_image_item(item)['exact_text'])
    if s.get('ugc_image'):
        from ugc_images import compiled_copy
        return set(compiled_copy(item))
    # Physical keyframes and lesson-5 surfaces carry one bank hook and nothing compiled.
    if not s or s.get('physical_hook') or s.get('surface') or s.get('emotion_hook'):return set()
    # Lesson-7 previews: the quiz rows and CTA are rebuilt from selector IDs (quiz snapshot, bank, funnel buttons).
    if s.get('diagnostic'):
        from diagnostics import compile_copy
        try:return copy_strings(compile_copy(p, s))
        except (ValueError, KeyError, StopIteration):return set()
    hook = next((h for h in p['hooks'] if h.get('route') != 'wall_text' and h['text'] == s.get('hook') and
                 h.get('use', True) and h.get('status') != 'draft'), None)
    if not hook:return set()
    if s.get('ordinary_prompt_inputs'):
        angle = p['angles'][s['angle']];fmt = p['formats'][s['format']]
        labels = list(fmt.get('fixed_labels', []))
        if hook.get('attribution'):labels.append('Source: ' + hook['attribution'])
        return set().union(*(copy_strings(make_copy(angle, hook['text'], p['personas'].get(s.get('persona')),
            fmt.get('text_slots', ['hook', 'sub', 'cta']), fmt.get('story_style', 'paragraph'), labels,
            level, sub_override=hook.get('recipe', {}).get('sub'))) for level in AWARENESS))
    c = next((c for c in p.get('concepts', []) if c['id'] == item.get('concept_ref')), None)
    if c is None:c = {'awareness': (hook.get('awareness') or ['PA'])[0]}
    # Only selectors reach the compiler; no copy, custom recipe or frozen prose.
    values = {k:s[k] for k in (*C.PLANNING_AXES, 'angle') if k in s}
    # Packs opt into the authored formula projection with a separate boolean.
    # Rebuild its joined lines from presets, never from the stored formula AST.
    values['_static_formula'] = bool(s.get('_static_formula'))
    from production import configure
    authored = C.resolve_snapshot(configure(p, prompt_rev=s.get('prompt_rev', 2),
        disclosure=s.get('disclosure', 'omit'), refs=[]), c, values, 'copy provenance')
    return copy_strings(authored['copy'])


def allowed_copy(item, presets=None):
    """Shared planning/final gate: bank or exact Max approval for every copy leaf."""
    from prompt_builder import load_presets
    p = presets or load_presets()
    allowed = set(fragments(p)) | approved_fragments(item.get('copy_approval'))
    if item.get('ugc_reference_contract'):
        from ugc_images import validate_paid
        allowed.update(validate_paid(item).get('exact_text',[]))
    if item.get('effective_snapshot'):allowed.update(compiled_fragments(item, p))
    if item.get('source'):
        from lessons_static import approved_source
        from textcheck import expected_strings
        source = item['source']
        parent, _, _, sha = approved_source(source['id'], source['out'], source['state'])
        if source.get('sha256') != sha:raise ValueError('reviewed source copy changed')
        allowed.update(copy_strings(parent.get('copy')))
        allowed.update(expected_strings(parent))
    copy = item.get('copy') or (item.get('copy_approval') or {}).get('copy')
    if any(text not in allowed for text in copy_strings(copy)):
        raise ValueError('copy is neither bank-authored nor exactly Max-approved')
    return allowed
