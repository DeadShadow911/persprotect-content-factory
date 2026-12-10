"""One copy gate for every spoken/shown projection, with immutable checked bindings."""
from __future__ import annotations
import re
from lint import lint_item, strings, FREE_RE, STORY_RE, STAT_RE, SUPERLATIVE
from prompt_builder import check_guardrails, GuardrailError, load_presets, allowed_number_sources
from vif_assets import digest, validate_bindings
from vif_script import project


class CopyError(ValueError):
    pass


def copy_payload(output, stages):
    resolved = output.get('effective_snapshot', {}).get('resolved', {})
    return {'script': output.get('script'), 'labels': output.get('labels', []),
            'beats': resolved.get('beats'), 'plates': resolved.get('plates', []),
            'captions_source': resolved.get('captions_source'),
            'label_requirements': resolved.get('label_requirements'),
            'dialogue': [(s['id'], s.get('params', {}).get('dialogue', [])) for s in stages],
            'display': [(s['id'], {k: s[k] for k in ('plates', 'captions_source', 'screen_text', 'labels') if k in s}) for s in stages]}


def validate_video_copy(output, stages=(), presets=None):
    presets = presets or load_presets()
    snap = output.get('effective_snapshot', {})
    resolved = snap.get('resolved', {})
    policy = resolved.get('copy_policy') or {'guardrails': presets['guardrails'],
        'number_sources': allowed_number_sources(presets['angles'].get(output.get('angle'), {}),
                                                presets['personas'].get(output.get('persona')))}
    guards = policy['guardrails']
    script = output.get('script') or {}
    labels = output.get('labels', [])
    meta = resolved.get('hook_meta') or next((h for h in presets['hooks'] if h['text'].rstrip('.!?') == output.get('hook', '').rstrip('.!?')), {})
    hook = resolved.get('spoken_hook') or output.get('hook') or meta.get('text', '')
    cta = script.get('cta')
    cta_texts = [cta] if cta else []
    if not snap:
        # Legacy scripts store the source CTA separately from the spoken recipe wrapper.
        cta_texts += [l.get('text', '') for l in script.get('lines', []) if l.get('beat') == 'cta']
    issues = []

    def block(rule, where, text, fix='Re-plan with a reviewed copy revision.'):
        issues.append(dict(level='block', rule=rule, where=where, text=text, fix=fix))

    if snap:
        expected = project(resolved.get('beats', []), snap['controls']['awareness'])
        if expected != script:
            block('projection_binding', 'script', 'AST/lines/spoken/segments differ')
        if resolved.get('captions_source') != script.get('spoken'):
            block('projection_binding', 'captions_source', 'captions differ from spoken')
        if resolved.get('labels') != labels:
            block('label_binding', 'labels', 'labels differ from snapshot')
        for requirement in resolved.get('label_requirements', []):
            if requirement not in labels:
                block('honesty_label', 'labels', requirement)
        if policy != {'guardrails': presets['guardrails'], 'number_sources': policy['number_sources']}:
            # A stored policy is allowed to differ in later revisions only with a new check.
            block('policy_revision', 'policy', 'guardrails changed; review/re-plan')
        if digest(policy) != resolved.get('policy_sha256'):
            block('policy_binding', 'policy', 'policy hash changed')
    # Walk every copy-bearing surface, including redundant projections and extra stage overlays.
    # AST metadata (source, semantic_role, etc.) is not copy. Select actual text surfaces explicitly.
    surfaces = []
    surfaces += list(strings(output.get('hook'), 'hook'))
    surfaces += list(strings(script.get('cta'), 'cta'))
    for i, line in enumerate(script.get('lines', [])):
        surfaces.append((f'lines[{i}]', line.get('text', '')))
    surfaces += list(strings(script.get('spoken'), 'spoken'))
    surfaces += list(strings(script.get('segments'), 'segments'))
    surfaces += list(strings(script.get('story'), 'story'))
    surfaces += list(strings(labels, 'labels'))
    surfaces += list(strings(resolved.get('plates'), 'plates'))
    surfaces += list(strings(resolved.get('captions_source'), 'captions_source'))
    for st in stages:
        for d in st.get('params', {}).get('dialogue', []):
            surfaces.append((f"stage.{st['id']}.dialogue", d.get('text', '')))
        for field in ('plates', 'captions_source', 'screen_text', 'labels'):
            surfaces += list(strings(st.get(field), f"stage.{st['id']}.{field}"))
        if snap and st['kind'] == 'audio':
            segment = st.get('segment')
            actual = ' '.join(d.get('text', '') for d in st.get('params', {}).get('dialogue', []))
            if actual != script.get('segments', {}).get(segment):
                block('dialogue_binding', st['id'], actual)
    seen = set()
    for where, text in surfaces:
        # Lint by sentence so frozen aggregate speech does not falsely join CTA free to body removal.
        parts = [text] if where.startswith('labels') else re.split(r'(?<=[.!?])\s+', text.strip())
        for part in parts:
            if not part or (where, part) in seen:
                continue
            seen.add((where, part))
            is_label = where.startswith('labels')
            is_hook = part.rstrip('.!?') == hook.rstrip('.!?')
            is_cta = any(part.rstrip('.!?') == t.rstrip('.!?') for t in cta_texts)
            field = 'labels' if is_label else ('hook' if is_hook else ('cta' if is_cta else 'sub'))
            normalized = {'labels': labels, field: [part] if field in ('labels', 'sub') else part}
            for issue in lint_item(normalized, meta if is_hook else {}, guards):
                issues.append(dict(issue, where=where))
            if FREE_RE.search(part) and not is_cta:
                block('cta_only_free', where, part, 'Free is permitted only in the email-check CTA.')
            if snap and FREE_RE.search(part) and is_cta and not re.search(r'\bemail\b', part, re.I):
                block('email_only_free', where, part)
            if (STAT_RE.search(part) or SUPERLATIVE.search(part)) and not any(l.startswith('Source:') for l in labels):
                block('number_source', where, part)
            # Source exceptions apply to provenance labels only, never headline/dialogue.
            if is_label and part.startswith('Source:'):
                if not meta.get('attribution') or part != 'Source: ' + meta['attribution']:
                    block('source_provenance', where, part)
            try:
                check_guardrails(normalized, meta.get('text', ''), guards, policy['number_sources'], False)
            except GuardrailError as exc:
                block('guardrails', where, part, str(exc))
    payload = copy_payload(output, stages)
    return {'status': 'fail' if any(i['level'] == 'block' for i in issues) else 'pass',
            'issues': issues, 'copy_sha256': digest(payload), 'policy_sha256': digest(policy),
            'critical_tokens': re.findall(r"\b(?:email|free|requests?|never|not|every|30|days)\b", script.get('spoken', ''), re.I)}


def require_copy(output, stages=(), presets=None, checked=False):
    result = validate_video_copy(output, stages, presets)
    if result['status'] != 'pass':
        raise CopyError('; '.join(f"{i['where']}: {i['rule']} ({i['text'][:70]})" for i in result['issues'] if i['level'] == 'block'))
    if checked and result['copy_sha256'] != (output.get('copy_check') or {}).get('copy_sha256'):
        raise CopyError('sent copy hash differs from checked copy; re-plan')
    return result


def gate_batch(batch, outputs):
    if batch.get('kind') != 'vif_gen':
        return
    if batch.get('concept_bridge'):
        validate_bindings(batch['items'])
        if digest(outputs) != batch.get('outputs_sha256'):
            raise CopyError('output snapshot binding changed; re-plan')
    for output in outputs:
        stages = [s for s in batch['items'] if s.get('output_id') == output['id']]
        require_copy(output, stages, checked=bool(batch.get('concept_bridge')))
    # Standalone legacy stage batches still need a gate, even without outputs.json.
    covered = {s['id'] for o in outputs for s in batch['items'] if s.get('output_id') == o['id']}
    for stage in batch['items']:
        if stage['id'] not in covered:
            require_copy({'id': stage['id']}, [stage])
