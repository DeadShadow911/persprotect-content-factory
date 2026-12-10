"""fix1 regressions: isolated presets, real font metrics, synthetic OCR evidence.

The font metric check is conservative and offline; the matching live DOM check
in test_wall_text_live remains mandatory for Chromium shaping/line geometry.
"""
from copy import deepcopy
import math
from pathlib import Path
import re
import subprocess
import unittest
from unittest.mock import patch

from factory.tests import test_wall_text as fixtures
import wall_text as W
import wall_text_render as R
import wall_text_qa as Q
import static_edit_pixels as P
from core import write_json
from anim_compile import Refusal, digest


def maximum_text(p):
    count = math.floor(p['reading_wps'] * p['reading_s'][1])
    words = fixtures.TEXT.split()
    return ' '.join((words * math.ceil(count/len(words)))[:count])


class MetricPage:
    """Independent TTF advance-based layout for offline preset capacity checks."""
    def __init__(self, spec, root):
        self.spec, self.root, self.sizes = spec, root, []
        self.width, self.size = 1080, 0

    def set_viewport_size(self, viewport):
        self.width = viewport['width']

    def evaluate(self, script, arg=None):
        if '--font-px' in script:
            self.size = arg
            self.sizes.append(arg)
        elif script == R.MEASURE_JS:
            return self.measure()

    def measure(self):
        from vif_brand import _font_metrics
        s, p = self.spec, W.preset(self.root)
        style = p['styles'][s['style']]
        x, y, w, h = s['zones']['safe_box']
        opening, rest = R.hand_opening(s, style)
        chunks = ([(opening, 'hand')] if opening else []) + [(rest, style['fonts'][0])]
        texts, widths = [], []
        for text, face in chunks:
            advances, units = _font_metrics(str(self.root / p['fonts'][face]['file']))
            def width(t):
                return sum(advances[ord(c)] for c in t)*self.size/units
            line = ''
            for word in text.split():
                candidate = (line+' '+word).strip()
                if line and width(candidate) > w-40:
                    texts.append(line); widths.append(width(line)); line = word
                else:
                    line = candidate
            if line:
                texts.append(line); widths.append(width(line))
        height = 40+len(texts)*self.size*1.16
        top = y+(h-height)/2 if s['placement']=='center' else y+60
        boxes = [[x+20 if s['align']=='left' else x+(w-width)/2, top+20+i*self.size*1.16, width, self.size*1.16]
                 for i,width in enumerate(widths)]
        return dict(text=s['text'], line_texts=texts, lines=boxes, box=[x,top,w,height], font_px=self.size, nominal_font_px=self.size,
                    align=s['align'], width=self.width, fonts_loaded=True, emoji=[], overflow=any(v>w-40 for v in widths),
                    style=s['style'], text_runs=R.expected_text_runs(s,p),
                    hand_opening=dict(enabled=bool(opening),text=opening))


class Fix1(unittest.TestCase):
    setUp = fixtures.WallText.setUp
    draft = fixtures.WallText.draft
    approved = fixtures.WallText.approved
    spec = fixtures.WallText.spec
    layout = fixtures.WallText.layout

    def test_reading_float_boundary_65_and_adjacent_words(self):
        p = W.preset(self.root)
        p['reading_wps'] = 65/p['reading_s'][1]
        self.assertGreater(65/p['reading_wps'], p['reading_s'][1])
        write_json(self.root/'presets/wall_text.json', p)
        got = W.validate_paragraph(' '.join(['phone']*65), 'D', 'spam_calls', root=self.root)
        self.assertEqual(got['words'], 65)
        for count in (W.reading_word_bounds(p)[0]-1, 66):
            with self.assertRaisesRegex(Refusal, 'reading_time'):
                W.validate_paragraph(' '.join(['phone']*count), 'D', 'spam_calls', root=self.root)
        # The lower edge also uses the same count-space rule.
        p['reading_wps'] = 35/p['reading_s'][0]
        write_json(self.root/'presets/wall_text.json', p)
        self.assertEqual(W.validate_paragraph(' '.join(['phone']*35),'D','spam_calls',root=self.root)['words'],35)

    def test_preset_max_reading_words_fit_all_styles_platforms(self):
        p = W.preset(self.root)
        for platform in p['platforms']:
            self.a['platform'] = platform
            record = self.approved(maximum_text(p))
            for style in p['styles']:
                for place in p['placements']:
                    with self.subTest(platform=platform, style=style, placement=place):
                        s = W.pack(self.art['art_id'], [record['id']], style=style, placement=place, root=self.root)['specs'][0]
                        page = MetricPage(s, self.root)
                        layout = R.fit_layout(page, s, self.root)
                        chosen = layout['desktop']['font_px']
                        self.assertGreaterEqual(chosen, p['min_font_px'])
                        self.assertLessEqual(chosen, p['styles'][style]['font_px'])
                        self.assertEqual(layout['mobile']['font_px'], chosen)
                        self.assertEqual(R.layout_issues(s, layout, self.root), [])
                        self.assertEqual(page.sizes, list(range(p['styles'][style]['font_px'], chosen-1, -1)))

    def test_outline_41_words_chooses_largest_fitting_size(self):
        s = self.spec(style='outline')
        page = MetricPage(s, self.root)
        got = R.fit_layout(page, s, self.root)
        self.assertEqual(R.layout_issues(s, got, self.root), [])
        chosen = got['desktop']['font_px']
        self.assertGreaterEqual(chosen, W.preset(self.root)['min_font_px'])
        if chosen < W.preset(self.root)['styles']['outline']['font_px']:
            page.size = chosen+1
            self.assertTrue(R.layout_issues(s, dict(desktop=page.measure(), mobile=dict(page.measure(),width=360)), self.root))

    def test_font_fit_honors_mobile_rejects_minimum_overflow(self):
        s = self.spec()
        p = W.preset(self.root)
        page = MetricPage(s, self.root)
        original = page.measure
        def measure():
            result = original()
            if page.width == p['mobile_width'] and page.size > p['min_font_px']:
                result['overflow'] = True
            return result
        page.measure = measure
        self.assertEqual(R.fit_layout(page,s,self.root)['desktop']['font_px'], p['min_font_px'])
        s['text'] = 'w'*220+' '+s['text']
        with self.assertRaisesRegex(Refusal, 'paragraph_overflow'):
            R.fit_layout(MetricPage(s,self.root),s,self.root)

    def test_editorial_hand_is_off_by_default(self):
        s = self.spec(style='editorial')
        self.assertFalse(W.preset(self.root)['styles']['editorial']['hand_enabled'])
        self.assertNotIn('class="hand"', R.html_document(s, self.root))
        self.assertEqual(R.hand_opening(s, W.preset(self.root)['styles']['editorial']), ('', s['text']))

    def test_editorial_whole_sentence_threshold_and_no_sentence(self):
        p = W.preset(self.root)
        p['styles']['editorial']['hand_enabled'] = True
        write_json(self.root / 'presets/wall_text.json', p)
        s = self.spec(style='editorial')
        limit = p['styles']['editorial']['hand_sentence_max_words']
        opening = s['text'].split('. ')[0]+'.'
        self.assertEqual(R.editorial_parts(s['text'], limit), (opening, s['text'][len(opening):]))
        self.assertIn('<span class="hand">'+opening+'</span>', R.html_document(s,self.root))
        self.assertIn('display:block', R.html_document(s,self.root))
        for length, wanted in ((limit, True), (limit+1, False)):
            s['text']=' '.join(['phone']*length)+'. Another sentence.'
            self.assertEqual('class="hand"' in R.html_document(s,self.root), wanted)
        s['text']='An unfinished sentence without punctuation'
        self.assertNotIn('class="hand"',R.html_document(s,self.root))
        self.assertEqual(R.editorial_parts('“A phone?” More words.',limit)[0], '“A phone?”')
        self.assertEqual(R.editorial_parts('Dr. Jones left a phone. More words.',limit)[0], 'Dr. Jones left a phone.')
        self.assertEqual(R.editorial_parts('A U.S. phone listing. More words.',limit)[0], 'A U.S. phone listing.')

    def test_align_default_explicit_cli_and_frozen_pack(self):
        from factory import factory as F
        p = W.preset(self.root)
        for style in p['styles']:
            s = self.spec(style=style)
            self.assertEqual(s['align'], p['align'])
            self.assertIn('text-align:'+p['align'],R.html_document(s,self.root))
        s = self.spec(align='left')
        self.assertEqual(W.validate_spec(s,self.root),s)
        self.assertIn('text-align:left',R.html_document(s,self.root))
        a,b = self.approved(), self.approved(fixtures.TEXT.replace('quiet','small'))
        pack = W.pack(self.art['art_id'],[a['id'],b['id']],root=self.root)
        pack['specs'][1]['align']='left'
        pack['pack_sha256']=digest({k:v for k,v in pack.items() if k!='pack_sha256'})
        folder=self.root/'frozen';write_json(folder/'pack.json',pack)
        with self.assertRaisesRegex(Refusal,'pack_constants_changed'):W.load_pack(folder,self.root)
        args = F.build_parser().parse_args(['wall-text','pack','--background','fixture','--texts','H001','--align','left'])
        self.assertEqual(args.align,'left')
        with self.assertRaisesRegex(Refusal,'unknown_alignment'):self.spec(align='right')

    def test_source_sensitive_noise_never_hides_word_replacement(self):
        for text, actual in [('caller and', 'caller-and'), ('questions about the caller', '•questions about the— caller'),
                             ('the caller and questions','the |caller and ·questions')]:
            self.assertEqual(Q.text_issues(text,[actual]),[])
        for actual in ['caller-or','caller-caller-and','caller-and more','cafrbecomeä','caller äand','kitdheri']:
            self.assertIn('paragraph_ocr_mismatch',Q.text_issues('caller and',[actual]))
        self.assertIn('paragraph_ocr_mismatch',Q.text_issues('caller-and',['caller and']))
        self.assertIn('extra_hashtag',Q.text_issues('caller and',['caller and #']))

    def attempts(self, values):
        from wall_text_ocr import VARIANTS
        return [dict(variant=VARIANTS[n][0],ocr_lines=None if v is None else [v]) for n,v in enumerate(values)]

    def test_ocr_dropout_recovers_only_with_exact_full_line(self):
        for first in ('', 'noticing'):
            result=Q.reconcile_ocr('noticing the caller',self.attempts([first]+['noticing the caller']*4))
            self.assertEqual(result['status'],'PASS')
            self.assertTrue(result['recovered'])
        for values in (['noticing th'], ['noticing the'], [None,None]):
            self.assertEqual(Q.reconcile_ocr('noticing the caller',self.attempts(values))['status'],'FAIL')

    def test_ocr_extra_duplicate_substitution_conflict_survives_exact_retry(self):
        for wrong in ('caller or','caller caller and','caller and more','cafrbecomeä', 'caller and #privacy'):
            # fix2: repeated alternate readings remain conflicts even after
            # two exact reads; isolated spelling noise is covered separately.
            for values in ([wrong,wrong,'caller and','caller and'], ['caller and',wrong,'caller and',wrong]):
                got=Q.reconcile_ocr('caller and',self.attempts(values))
                self.assertEqual(got['status'],'FAIL')
                self.assertFalse(got['recovered'])
                self.assertIn('ocr_conflict',got['issues'])

    def fake_transform(self,args):
        source = Path(args[args.index('-i')+1]).read_bytes()
        for index, arg in enumerate(args):
            if arg == '-map': Path(args[index+6]).write_bytes(source)
        return subprocess.CompletedProcess(args,0,b'',b'')

    def test_retry_journal_variants_and_transform_errors(self):
        file=self.root/'crop.png';P.write(file,(20,20,bytearray([0,0,0,255]*400)))
        result=Q.read_crop(file,'caller and',lambda p:['caller'] if p==file else ['caller-and'],self.fake_transform)
        self.assertEqual(result['status'],'PASS')
        self.assertTrue(result['recovered'])
        self.assertEqual({a['variant'] for a in result['ocr_attempts']}, {'original','x2','inv_x2','binary_x2','binary_inv_x2'})
        self.assertTrue(all(a['image_sha256'] and a['transform'] for a in result['ocr_attempts']))
        def failing(args):raise subprocess.CalledProcessError(1,args)
        result=Q.read_crop(file,'caller and',lambda p:['caller'],failing)
        self.assertEqual(result['status'],'FAIL')
        self.assertTrue(all(a['error'] for a in result['ocr_attempts'][1:]))

    def test_line_bands_mask_exact_complement_and_catch_extras(self):
        file=self.root/'frame.png';P.write(file,(108,192,bytearray([90,100,110,255]*(108*192))))
        layout=dict(box=[100,300,800,300],lines=[[120,340,730,90],[120,460,650,90]],line_texts=['caller and','questions remain'],nominal_font_px=56)
        def engine(p):
            if '.outside' in p.stem:return []
            return ['caller and'] if '.line-0' in p.stem else ['questions remain']
        got=Q.paragraph_ocr(file,'caller and questions remain',layout,engine,self.fake_transform)
        self.assertEqual(got['status'],'PASS')
        masked=P.read(file.with_name('frame.outside.png'))
        self.assertEqual(got['masked_boxes'],[r['box'] for r in got['lines']])
        self.assertLess(got['lines'][1]['box'][2],got['lines'][0]['box'][2])
        for yy in range(192):
            for xx in range(108):
                start=(yy*108+xx)*4
                masked_pixel=any(x<=xx<x+w and y<=yy<y+h for x,y,w,h in got['masked_boxes'])
                self.assertEqual(masked[2][start:start+4],bytes([0,0,0,255] if masked_pixel else [90,100,110,255]))
        for extra in ('Actor portrayal', '#privacy','caller'):
            bad=lambda p: [extra] if '.outside' in p.stem else engine(p)
            self.assertIn('extra_text_or_ocr_unavailable',Q.paragraph_ocr(file,'caller and questions remain',layout,bad,self.fake_transform)['issues'])

    def test_low_percentile_under_glyph_catches_bright_patch_and_backdrop(self):
        w=h=60
        mask=bytearray([0,0,0,0]*(w*h));frame=bytearray([0,0,0,255]*(w*h))
        background=bytearray(frame);backdrop=bytearray(mask)
        for y in range(6,54):
            for x in range(6,54):
                q=(y*w+x)*4;mask[q:q+4]=bytes([255]*4);frame[q:q+4]=bytes([255]*4)
                if x>38:background[q:q+4]=bytes([255]*4)
        p=W.preset(self.root);style=p['styles']['shadow']
        kw=dict(percentile=p['contrast_percentile'], background=(w,h,background),backdrop=(w,h,backdrop),darken=0)
        got=Q.contrast((w,h,frame),(w,h,mask),[[0,0,w,h]],p['contrast_min'],**kw)
        self.assertEqual(got['status'],'FAIL')
        self.assertEqual(got['background_method'],'under_glyph')
        for q in range(0,len(backdrop),4):backdrop[q+3]=round(255*style['backdrop_opacity'])
        kw['darken']=style['darken']
        self.assertEqual(Q.contrast((w,h,frame),(w,h,mask),[[0,0,w,h]],p['contrast_min'],**kw)['status'],'PASS')
        s=self.spec(style='shadow');html=R.html_document(s,self.root)
        self.assertIn('rgba(0,0,0,'+str(style['backdrop_opacity'])+')',html)
        self.assertIn('body.mask #paragraph{background:transparent!important;box-shadow:none',html)

    def test_outline_contrast_uses_nearest_ring_and_its_worst_pixels(self):
        w=h=60
        mask=bytearray([0,0,0,0]*(w*h));frame=bytearray([255]*(w*h*4))
        for y in range(5,55):
            for x in range(24,36):
                q=(y*w+x)*4;frame[q:q+4]=bytes([0,0,0,255])
        for y in range(9,51):
            for x in range(28,32):
                q=(y*w+x)*4;mask[q:q+4]=bytes([255]*4);frame[q:q+4]=bytes([255]*4)
        p=W.preset(self.root)
        self.assertEqual(Q.contrast((w,h,frame),(w,h,mask),[[0,0,w,h]],p['contrast_min'],p['contrast_percentile'])['status'],'PASS')
        # Remove one side of the stroke: a good opposite side cannot hide it.
        for y in range(5,55):
            for x in range(32,36):
                q=(y*w+x)*4;frame[q:q+4]=bytes([255]*4)
        self.assertEqual(Q.contrast((w,h,frame),(w,h,mask),[[0,0,w,h]],p['contrast_min'],p['contrast_percentile'])['status'],'FAIL')


if __name__=='__main__':unittest.main()
