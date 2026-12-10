"""Offline intake contract; run with stdlib unittest (no factory executor imports)."""
import copy
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
MODULE = ROOT / 'factory' / 'creative_control' / 'module.py'
DIR = MODULE.parent


def api():
    spec = importlib.util.spec_from_file_location('creative_control', MODULE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def cli(*args):
    return subprocess.run([sys.executable, '-B', '-X', 'utf8', str(MODULE), *args],
                          cwd=ROOT, capture_output=True, text=True, encoding='utf8')


class CreativeControlTests(unittest.TestCase):
    def complete(self, media='static'):
        b = api().init(media)
        b.update(creative_family={'static':'object_text','living_static':'single_scene_micro_motion','video':'faceless_story'}[media],
                 objective='prototype', platform='Meta', placement='feed', ratios=['1:1'], angle='data_brokers',
                 new_concept=True, person_present=False, audience='US adults', visual_style='photographic',
                 composition='object on left', text_placement='right', brand=False, logo=False,
                 creative_autonomy='strict_locked', variation_mode='one_axis_test',
                 frozen_fields=['copy','ratios','model_choice','audio','rendering_route'],
                 variation_axes=['visual_style'], count=3, model_choice='user-model', quality='standard', resolution='1080')
        b['copy'].update(text_mode='none', language='en', source='approved_custom', approved=True,
                         approval_evidence='User explicitly chose no text')
        b['references']=[dict(role='composition', location='reference.png', permission='owned', evidence='user declaration')]
        if media != 'static':
            b['duration_s']=10
            b['audio']={'mode':'silent'}
        if media == 'living_static':
            b['motion']=dict(subject='breathing',camera='locked',text='none',scene='single',preserve_text=True,loop=True,forbidden=['zoom'])
        if media == 'video':
            b['video']=dict(storyboard='one scene',script='Show an object',speech='',captions='',testimonial='none')
        return b

    def test_local_zoom_wizard_fields_and_roundtrip(self):
        text=(DIR/'wizard.html').read_text(encoding='utf8')
        for path in ('image_source','static_source.path','static_source.sha256','static_source.approved',
                     'static_source.approval_evidence','static_source.copy_review_evidence',
                     'static_source.crop_review_evidence','zoom.profile','zoom.amount_percent',
                     'zoom.anchor_x','zoom.anchor_y','zoom.whole_frame','zoom.fps','zoom.width','zoom.height',
                     'zoom.duration_s','zoom.approved','zoom.approval_evidence','music.path','music.sha256',
                     'music.license_evidence','music.approved','music.approval_evidence',
                     'music.ad_license_status','music.processing_approval_evidence','music.loudness_lufs',
                     'music.true_peak_db','music.fade_in_s','music.fade_out_s','prototype_fixture'):
            self.assertIn('data-path="'+path+'"',text)
        if os.environ.get('CREATIVE_CONTROL_BROWSER')!='1': return
        from playwright.sync_api import sync_playwright
        from factory.tests.test_tixu_zoom import api as zoom_api, spec_for
        spec=spec_for(zoom_api())
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel='chrome',headless=True)
            page=browser.new_page()
            errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto((DIR/'wizard.html').as_uri())
            page.evaluate('b=>window.creativeControl.importBrief(b)',spec)
            exported=page.evaluate('window.creativeControl.collectBrief()')
            self.assertEqual(exported,spec)
            self.assertTrue(api().validate(exported)['valid'])
            self.assertEqual(zoom_api().validate_spec(exported,prototype=True),[])
            self.assertTrue(page.locator('[data-path="model_choice"]').is_disabled())
            self.assertTrue(page.locator('[data-path="money.quoted_credits"]').is_disabled())
            page.locator('[data-path="zoom.amount_percent"]').evaluate("e=>{e.value='7';e.dispatchEvent(new Event('input',{bubbles:true}));}")
            edited=page.evaluate('window.creativeControl.collectBrief()')
            self.assertIsNot(edited['zoom']['approved'],True,'Changing zoom invalidates prior creative approval')
            self.assertFalse(edited['zoom']['approval_evidence'])
            self.assertFalse(edited['local_route_approval'])
            self.assertEqual(errors,[])
            browser.close()

    def test_static_zoom_music_distinct_local_intake_no_model_quote(self):
        mod=api()
        cat=mod.catalog()
        family=next((f for f in cat['families']['living_static'] if f['id']=='static_zoom_music'),None)
        self.assertIsNotNone(family,'Missing distinct static_zoom_music family')
        self.assertEqual(family['routes'],['chatgpt_static_local_zoom'])
        self.assertTrue(family['local_compositor_available'])
        from factory.tests.test_tixu_zoom import api as zoom_api, spec_for
        b=spec_for(zoom_api())
        self.assertTrue(mod.validate(b)['valid'],mod.validate(b))
        result=mod.plan(b)
        self.assertFalse(result['paid_ready']);self.assertFalse(result['execution_integrated'])
        self.assertTrue(result['local_compositor_available'])
        self.assertEqual(result['stages']['animation']['service_credits'],0)
        self.assertEqual(result['stages']['image_source']['route'],'import_approved_static')
        self.assertNotIn('missing_price',result['blockers'])
        self.assertNotIn('missing_or_mismatched_quote',result['blockers'])
        fields=[q['field'] for q in mod.questions(b)['questions']]
        self.assertNotIn('model_choice',fields);self.assertNotIn('money.quoted_credits',fields)
        bad=copy.deepcopy(b);bad['local_route_approval']=''
        self.assertFalse(mod.validate(bad)['valid'])
        bad=copy.deepcopy(b);bad['zoom']['approved']=False
        self.assertFalse(mod.validate(bad)['valid'])
        bad=copy.deepcopy(b);bad['motion']={'subject':'blink'}
        self.assertFalse(mod.validate(bad)['valid'])

    def test_complete_brief_and_references_routes_product_ui(self):
        mod = api()
        for media in ('static','living_static','video'):
            self.assertTrue(mod.validate(self.complete(media))['valid'], mod.validate(self.complete(media)))
        b=self.complete()
        b.update(creative_family='product_demo',references=[])
        fields=[i['field'] for i in mod.validate(b)['issues']]
        self.assertIn('assets.product_ui', fields)
        self.assertIn('references', fields)
        b=self.complete('video'); b['rendering_route']='local_composite'
        self.assertIn('rendering_route', [i['field'] for i in mod.validate(b)['issues']])
        b=self.complete(); b['rendering_route']='local_composite'
        self.assertIn('local_route_approval', [i['field'] for i in mod.validate(b)['issues']])
        b=self.complete(); b['references'][0]['permission']='unknown'
        self.assertFalse(mod.validate(b)['valid'])
        b=self.complete(); b['new_concept']=False
        self.assertFalse(mod.validate(b)['valid'])
        b=self.complete(); b['creative_family']='wild_card'
        self.assertFalse(mod.validate(b)['valid'])

    def test_motion_audio_variation_and_copy_choices(self):
        mod=api()
        cases=[('sample_count',2),('count',True),('variation_axes',['visual_style','composition']),
               ('frozen_fields',['visual_style']),('ratios',['1:1','1:1']),('creative_autonomy','wild_card')]
        for key,value in cases:
            b=self.complete(); b[key]=value
            self.assertFalse(mod.validate(b)['valid'], key)
        b=self.complete(); b['copy'].update(text_mode='exact',headline='Stop all scam calls')
        self.assertTrue(mod.validate(b)['valid'])  # intake validity != claims/lint approval
        b['copy']['approved']=False
        self.assertFalse(mod.validate(b)['valid'])
        b=self.complete(); b['person_present']=True
        self.assertFalse(mod.validate(b)['valid'])
        b=self.complete('living_static'); b['motion']=None
        self.assertFalse(mod.validate(b)['valid'])
        b=self.complete('video'); b['audio']={'mode':'voice'}
        self.assertFalse(mod.validate(b)['valid'])
        b=self.complete('video'); b['audio']={'mode':'music','music':{'mood':'quiet','tempo':'slow','track_source':'track.wav','ad_license_status':'unknown'}}
        self.assertTrue(mod.validate(b)['valid'], mod.validate(b))
        b=self.complete('static'); b['audio']={'mode':'music'}
        self.assertFalse(mod.validate(b)['valid'])
        b=self.complete('video'); b['video']['testimonial']='fabricated customer'
        self.assertFalse(mod.validate(b)['valid'])

    def test_locked_plan_hash_quote_approval_scope_no_paid_readiness(self):
        self.assertTrue(hasattr(api(), 'plan'), 'Missing locked plan')
        mod=api(); b=self.complete(); b['ratios']=['1:1','9:16']
        plan=mod.plan(b)
        self.assertEqual(plan['pack_output_count'], 6)
        self.assertEqual(plan['sample_output_count'],1)
        self.assertEqual(plan['state'],'needs_quote')
        self.assertFalse(plan['paid_ready'])
        self.assertFalse(plan['execution_integrated'])
        self.assertIn('requires_external_copy_lint',plan['blockers'])
        self.assertEqual(plan['locked_brief'],b)
        self.assertIn('No substitutions',plan['prompt_draft'])
        b['money'].update(sample_approved=True,pack_authorized=True,approval_scope='pack')
        self.assertEqual(mod.plan(b)['brief_sha256'],plan['brief_sha256'])
        self.assertFalse(mod.plan(b)['authorization_binding_valid'])
        b['money'].update(cap_credits=12,quoted_credits=5,quote_model=b['model_choice'],
                         quote_params_sha256=mod.quote_hash(b),quote_timestamp=mod.now_iso(),
                         price_status='quoted',approval_evidence='User explicitly authorizes quoted sample',
                         approval_scope='sample_only',sample_approved=False,pack_authorized=False)
        b['money']['approval_brief_sha256']=mod.brief_hash(b)
        fresh=mod.plan(b)
        self.assertTrue(fresh['authorization_binding_valid'])
        self.assertFalse(fresh['paid_ready'])
        self.assertEqual(fresh['state'],'sample_review')
        b['visual_style']='new'
        self.assertFalse(mod.plan(b)['authorization_binding_valid'])
        b['money']['quote_timestamp']='2000-01-01T00:00:00+00:00'
        self.assertIn('stale_quote',mod.plan(b)['blockers'])
        with tempfile.TemporaryDirectory() as tmp:
            file=Path(tmp)/'brief.json'; out=Path(tmp)/'plan.json'
            file.write_text(json.dumps(self.complete()),encoding='utf8')
            r=cli('plan','--brief',str(file),'--out',str(out))
            self.assertEqual(r.returncode,3,r.stderr)
            self.assertEqual(json.loads(out.read_text(encoding='utf8')),json.loads(r.stdout))

    def test_state_labels_copy_license_and_untrusted_review(self):
        mod=api()
        self.assertTrue(hasattr(mod,'plan'),'Missing gated planning')
        self.assertEqual(mod.plan(mod.init('static'))['state'],'draft')
        b=self.complete(); b['objective']=None
        self.assertEqual(mod.plan(b)['state'],'needs_answers')
        b=self.complete(); b['copy']['approved']=False
        self.assertEqual(mod.plan(b)['state'],'needs_copy_approval')
        b=self.complete('video'); b['audio']={'mode':'music','music':{'mood':'quiet','tempo':'slow','track_source':'track.wav','ad_license_status':'unknown'}}
        self.assertIn('music_license_unknown',mod.plan(b)['blockers'])
        self.assertFalse(mod.plan(b)['ad_ready'])
        b=self.complete(); b['money']['paid_retry_limit']=-1
        self.assertFalse(mod.validate(b)['valid'])
        b=self.complete(); b['copy'].update(text_mode='exact',headline='Stop all scam calls')
        self.assertIn('requires_external_copy_lint',mod.plan(b)['blockers'])
        for key in ('copy','assets','motion','audio','video','money'):
            b=self.complete('video'); b[key]=None if key == 'assets' else []
            self.assertFalse(mod.validate(b)['valid'],key)

    def test_wizard_offline_catalog_conditional_export_contract(self):
        html=DIR/'wizard.html'
        self.assertTrue(html.exists(), 'Missing offline interactive wizard')
        text=html.read_text(encoding='utf8')
        self.assertIn('lang="ru"',text)
        self.assertNotIn('<script src=',text)
        self.assertNotIn('fetch(',text)
        self.assertIn('function exportBrief',text)
        self.assertIn('function applyConditional',text)
        self.assertIn('function collectBrief',text)
        self.assertIn('id="summary"',text)
        self.assertIn('id="download"',text)
        self.assertIn('<details',text)
        from html.parser import HTMLParser
        class Parse(HTMLParser):
            def __init__(self):
                super().__init__(); self.catalog=''; self.active=False; self.fields=[]
            def handle_starttag(self,tag,attrs):
                attrs=dict(attrs)
                if tag=='script' and attrs.get('id')=='catalog-data': self.active=True
                if 'data-path' in attrs: self.fields.append(attrs['data-path'])
            def handle_endtag(self,tag):
                if tag=='script': self.active=False
            def handle_data(self,data):
                if self.active: self.catalog+=data
        parsed=Parse(); parsed.feed(text)
        self.assertEqual(json.loads(parsed.catalog),api().catalog())
        for field in ('media_type','creative_family','person_present','angle','copy.source','audio.mode',
                      'motion.subject','motion.camera','motion.text','model_choice','creative_autonomy',
                      'variation_mode','money.cap_credits'):
            self.assertIn(field,parsed.fields)

    def test_no_network_or_paid_dependencies(self):
        import ast
        tree=ast.parse(MODULE.read_text(encoding='utf8'))
        allowed={'__future__','argparse','copy','json','hashlib','datetime','pathlib'}
        for node in ast.walk(tree):
            if isinstance(node,ast.Import):
                self.assertTrue(all(n.name in allowed for n in node.names))
            if isinstance(node,ast.ImportFrom):
                self.assertIn(node.module,allowed)
        b=self.complete(); before=copy.deepcopy(b)
        api().plan(b); api().validate(b)
        self.assertEqual(b,before)

    def test_chat_questions_phases_four_recommendations_other_strict_default(self):
        mod=api()
        self.assertEqual(mod.init('static')['creative_autonomy'],'strict_locked')
        self.assertTrue(hasattr(mod,'questions'),'Missing chat-phase questions')
        questions=mod.questions(mod.init('static'))
        self.assertEqual(questions['interface'],'chat_first')
        phases=questions['phases']
        self.assertEqual([p['id'] for p in phases],['intent','scene','copy','motion_audio','variations_render','money'])
        self.assertTrue(questions['requires_explicit_answers'])
        for phase in phases:
            for question in phase['questions']:
                recommendations=[o for o in question['options'] if o['value']!='other']
                self.assertLessEqual(len(recommendations),4)
                self.assertEqual(question['options'][-1]['value'],'other')
        all_fields=[q['field'] for phase in phases for q in phase['questions']]
        self.assertNotIn('audio.mode',all_fields)
        self.assertIn('money.quoted_credits',all_fields)
        self.assertIn('money.approval_scope',all_fields)
        self.assertFalse(mod.plan(self.complete())['paid_ready'])

    def test_malformed_values_fail_closed_without_traceback(self):
        mod=api()
        for key,value in [('media_type',[]),('media_type',{}),('ratios',[{}]),('assets',None),
                          ('objective',True),('model_choice',[]),('references',[None]),('money',[]),
                          ('count',float('nan'))]:
            b=self.complete();b[key]=value
            try: result=mod.validate(b)
            except Exception as exc: self.fail(f'{key} crashed instead of issue: {exc}')
            self.assertFalse(result['valid'],key)
        with tempfile.TemporaryDirectory() as tmp:
            bad=Path(tmp)/'bad.json';bad.write_text('{oops',encoding='utf8')
            r=cli('validate','--brief',str(bad))
            self.assertEqual(r.returncode,2)
            self.assertNotIn('Traceback',r.stderr)
            self.assertFalse(json.loads(r.stdout)['valid'])

    def test_product_logo_presenter_and_scope_have_real_evidence(self):
        mod=api()
        b=self.complete();b['logo']=True
        self.assertFalse(mod.validate(b)['valid'],'Logo cannot be fabricated')
        b=self.complete('living_static');b['copy'].update(text_mode='exact',headline='User copy')
        b['motion']['preserve_text']=False
        self.assertFalse(mod.validate(b)['valid'],'Exact copy must be preserved')
        b=self.complete('video');b.update(creative_family='ugc_presenter',person_present=True,
             persona={'role':'actor_presenter','age_range':'25–34','style':'casual','setting':'home','emotion':'calm'})
        b['video'].update(speech='User script',captions='Different script',testimonial='actor_portrayal')
        b['audio']={'mode':'voice','voice':{'gender':'female','language':'en','tone':'calm','script':'User script','approved_script':True,'approval_evidence':'user'}}
        self.assertFalse(mod.validate(b)['valid'],'Presenter captions bind to approved speech')
        b=self.complete();b['money'].update(cap_credits=12,quoted_credits=5,price_status='quoted',
            quote_model=b['model_choice'],quote_params_sha256=mod.quote_hash(b),quote_timestamp=mod.now_iso(),
            approval_scope='pack',approval_evidence='Pack cannot stand in for sample review',pack_authorized=True)
        b['money']['approval_brief_sha256']=mod.brief_hash(b)
        self.assertFalse(mod.plan(b)['authorization_binding_valid'],'Pack approval without bound sample review')

    def test_chat_recommends_substantial_choices_and_pending_money_exit(self):
        mod=api()
        result=mod.questions(mod.init('static'))
        question={q['field']:q for q in result['questions']}
        self.assertGreaterEqual(len(question['objective']['options']),3)
        self.assertGreaterEqual(len(question['visual_style']['options']),3)
        with tempfile.TemporaryDirectory() as tmp:
            brief=Path(tmp)/'b.json';brief.write_text(json.dumps(self.complete()),encoding='utf8')
            r=cli('questions','--brief',str(brief))
            self.assertEqual(r.returncode,3,r.stderr)
        for command in ('validate','questions','plan'):
            with tempfile.TemporaryDirectory() as tmp:
                brief=Path(tmp)/'b.json';brief.write_text('{"media_type":[],"money":[]}',encoding='utf8')
                r=cli(command,'--brief',str(brief))
                self.assertEqual(r.returncode,3,r.stderr)
                self.assertNotIn('Traceback',r.stderr)
                self.assertFalse(json.loads(r.stdout)['valid'])

    @unittest.skipUnless(os.environ.get('CREATIVE_CONTROL_BROWSER') == '1', 'Optional offline browser: existing Playwright + Chrome required')
    def test_real_browser_download_and_export_roundtrip(self):
        from playwright.sync_api import sync_playwright
        errors=[];requests=[]
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel='chrome',headless=True,args=['--disable-background-networking','--disable-component-update','--no-first-run'])
            page=browser.new_page(accept_downloads=True)
            page.on('pageerror',lambda error:errors.append(str(error)))
            page.route('**/*',lambda route: (requests.append(route.request.url), route.abort()) if route.request.url.startswith(('http:','https:')) else route.continue_())
            page.goto((DIR/'wizard.html').as_uri())
            page.evaluate('b => window.creativeControl.importBrief(b)',self.complete())
            with page.expect_download(timeout=10000) as event:
                page.locator('#download').click()
            download=event.value
            self.assertIsNone(download.failure())
            out=DIR/'browser-download'/'creative-brief.json'
            out.parent.mkdir(exist_ok=True)
            download.save_as(str(out))
            exported=json.loads(out.read_text(encoding='utf8'))
            self.assertEqual(exported,page.evaluate('window.creativeControl.collectBrief()'))
            self.assertTrue(api().validate(exported)['valid'],api().validate(exported))
            report=page.evaluate((DIR/'browser-smoke.js').read_text(encoding='utf8'))
            self.assertTrue(report['passed'])
            self.assertTrue(all(c['passed'] for c in report['checks']))
            page.screenshot(path=str(DIR/'browser-verified.png'),full_page=False)
            (DIR/'GREEN-browser.json').write_text(json.dumps(dict(report,console_errors=errors,external_requests=requests),ensure_ascii=False,indent=2),encoding='utf8')
            self.assertEqual(errors,[])
            self.assertEqual(requests,[])
            browser.close()

    def test_init_refuses_overwrite_with_json_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'brief.json';path.write_text('do not overwrite',encoding='utf8')
            r=cli('init','--media-type','video','--out',str(path))
            self.assertEqual(r.returncode,2)
            self.assertNotIn('Traceback',r.stderr)
            self.assertFalse(json.loads(r.stdout)['valid'])
            self.assertEqual(path.read_text(encoding='utf8'),'do not overwrite')

    def test_required_answers_are_conditional_and_typed(self):
        self.assertTrue(hasattr(api(), 'validate'), 'Missing brief validation')
        mod = api()
        b = mod.init('static')
        result = mod.validate(b)
        self.assertIn('objective', [i['field'] for i in result['issues']])
        self.assertNotIn('duration_s', [i['field'] for i in result['issues']])
        self.assertNotIn('audio.mode', [i['field'] for i in result['issues']])
        for media in ('living_static', 'video'):
            fields = [i['field'] for i in mod.validate(mod.init(media))['issues']]
            self.assertIn('duration_s', fields)
            self.assertIn('audio.mode', fields)
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / 'b.json'
            file.write_text(json.dumps(b), encoding='utf8')
            for command in ('validate', 'questions'):
                r = cli(command, '--brief', str(file))
                self.assertEqual(r.returncode, 3, r.stderr)
                self.assertTrue(json.loads(r.stdout)['issues'])
        malformed = dict(b, ratios='9:16', person_present='yes')
        self.assertFalse(mod.validate(malformed)['valid'])
        self.assertFalse(mod.validate([])['valid'])

    def test_catalog_init_are_local_json_not_execution(self):
        self.assertTrue(MODULE.exists(), 'Missing planning CLI module')
        cat = cli('catalog')
        self.assertEqual(cat.returncode, 0, cat.stderr)
        catalog = json.loads(cat.stdout)
        self.assertEqual(set(catalog['families']), {'static', 'living_static', 'video'})
        self.assertFalse(catalog['execution_integrated'])
        for families in catalog['families'].values():
            self.assertTrue(all(not f['runnable_executor'] for f in families))
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / 'brief.json'
            run = cli('init', '--media-type', 'static', '--out', str(dest))
            self.assertEqual(run.returncode, 0, run.stderr)
            b = json.loads(dest.read_text(encoding='utf8'))
            self.assertEqual(b['rendering_route'], 'direct_higgsfield')
            self.assertIsNone(b['money']['cap_credits'])
            self.assertEqual(b['money']['paid_retry_limit'], 0)
            self.assertFalse(b['money']['sample_approved'])
            self.assertEqual(b['sample_count'], 1)
            self.assertIsNone(b['creative_family'])
            self.assertIsNone(b['audio'])


if __name__ == '__main__':
    unittest.main()
