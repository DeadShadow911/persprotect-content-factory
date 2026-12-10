"""Explicit integration marks for the isolated BRIEF-38 suite.

Unit tests which mock probe/render remain enabled. These tests decode/render
real synthetic media, including fixtures in setUpClass, so they need ffmpeg.
"""
import os
import unittest

METHODS = {
    'test_hf_cli.FetchTests.test_fetch_verifies_media_and_rejects_corrupt',
    'test_studio.AnimatedRoute.test_chatgpt_zoom_route',
    'test_studio.AnimatedRoute.test_higgsfield_image_feeds_the_zoom',
    'test_tixu_zoom.ZoomTests.test_real_jpeg_source_inspection',
    'test_tixu_zoom.ZoomTests.test_source_inspection_and_strict_approval_rights_hash_gates',
    'test_tixu_zoom.ZoomTests.test_real_cli_render_decode_provenance_no_overwrite',
    'test_tixu_zoom.ZoomTests.test_silent_mode_needs_no_track_rights_and_renders_digital_silence',
    'test_vif_assemble.AssembleTests.test_chat_without_backdrop_uses_plain_background',
    'test_vif_assemble.AssembleTests.test_montage_uses_voice_and_broll',
    'test_vif_assemble.AssembleTests.test_talking_presenter_from_fetched_stages',
    'test_vif_assemble.AssembleTests.test_text_only_recipe_needs_no_media',
    'test_vif_render_contract.RenderedROI.test_windows_ocr_clean_and_duplicated_rendered_frame',
    'test_vif_preflight_safety.Safety.test_preview_real_raster_ocr',  # Claude 07.10: runs real ffmpeg when it is on PATH
    'test_vif_preflight_review18.ExactReplay.test_original_review18_exact_script_with_new_guards',
    'test_vif_sandwich.SandwichPlanAndAssemble.test_montage_splits_long_lines_into_short_shots_using_all_stills',
    'test_vif_sandwich.SandwichPlanAndAssemble.test_sandwich_assembles_aroll_inserts_aroll_with_continuous_audio',
    'test_vif_sandwich.SandwichPlanAndAssemble.test_sandwich_refuses_without_lipsync_media',
}
CLASSES = {'test_vif_edit.PackageTests', 'test_vif_edit.TimelineTests'}
REASON = 'marked ffmpeg-dependent integration; disabled in offline staging'

def mark(suite):
    if os.environ.get('FACTORY_TEST_FFMPEG')=='1':
        return
    for test in suite:
        if isinstance(test,unittest.TestSuite):
            mark(test)
            continue
        name=test.id().removeprefix('factory.tests.')
        cls=test.__class__
        if name.rsplit('.',1)[0] in CLASSES:
            unittest.skip(REASON)(cls)
        elif name in METHODS:
            setattr(cls,test._testMethodName,unittest.skip(REASON)(getattr(cls,test._testMethodName)))
