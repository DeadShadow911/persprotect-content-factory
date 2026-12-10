"""Reconstruct r6 defects in memory, then run public-route regressions in run38.

This is mutation evidence, NOT a claim to run an untouched historical checkout.
The source tree is never reverted. Exit 1 / FAILED is expected for this probe.
"""
import inspect
from pathlib import Path
import runpy
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
original_run=unittest.TextTestRunner.run


def with_r6_defects(runner,suite):
    # Imports happen after run38 has installed its offline/filesystem policy.
    import copy_bank as C
    import physical_hook as P
    import provider_request as G
    import video_prompts as V
    bank=C.fragments
    checks=V.reference_checks
    def without_cta(*args,**kwargs):
        return {text:sources for text,sources in bank(*args,**kwargs).items()
                if not all('AWARENESS' in source for source in sources)}
    def end_as_start(spec,media):
        result=checks(spec,media)
        if spec.get('mode','i2v')=='i2v':
            result['mode_input']['ok']=result['reference_roles']['ok'] and any(
                name.startswith('Image') for name in V.media_aliases(media or {}))
        return result
    source=inspect.getsource(P.grade)
    old="canonical=canonical_vector(vector)\n    directions=[canonical['direction']] if isinstance(canonical,dict) else []"
    assert old in source
    source=source.replace(old,"directions=['down'] if re.search(r'\\bdown(?:ward)?\\b',vector) else []")
    namespace=dict(P.__dict__)
    exec(compile(source,'<r6-direction-defect>','exec'),namespace)
    with patch.object(G,'validate',return_value='unchecked-r6-boundary'), \
         patch.object(C,'fragments',side_effect=without_cta), \
         patch.object(V,'reference_checks',side_effect=end_as_start), \
         patch.object(P,'grade',namespace['grade']):
        return original_run(runner,suite)


if __name__=='__main__':
    methods=(
        'test_clone_params_path_list_json_and_nested_atfile_never_create',
        'test_actual_argv_extra_fields_and_schema_keys_fail_closed',
        'test_raw_model_plan_has_no_unquoted_visible_text_escape_to_create',
        'test_cta_provenance_preserves_semantics_but_never_approves_composition',
        'test_canonical_force_preserves_proven_through_qc_video_and_plan',
        'test_end_frame_cannot_become_exact_start_input',
    )
    sys.argv=[str(ROOT/'tests/run38.py'),'fix3-red-r6-mutations',
              *('factory.tests.test_fix40b_r6.FinalBoundary.'+name for name in methods)]
    with patch.object(unittest.TextTestRunner,'run',with_r6_defects):
        runpy.run_path(str(ROOT/'tests/run38.py'),run_name='__main__')
