"""Fix-1 regressions. Bank copy only; no browser, media tools or generation."""
from copy import deepcopy
from html.parser import HTMLParser
import itertools
import re
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from factory.tests import test_static_formats41 as fixtures
from factory.tests.test_static_formats41 import HERE, P, R, S, E, read_json, write_json
import static_format_skins as SK
import studio_formats as ST


class Fix41(unittest.TestCase):
    setUpClass=classmethod(fixtures.Formats41.setUpClass.__func__)
    setUp=fixtures.Formats41.setUp
    base=fixtures.Formats41.base
    def bank(self, **changes):
        return P.base_snapshot(self.p, 'C05', changes, state=self.state)

    def context(self, **answers):
        values=dict(format='showcase',ratio='9:16',pack_axis='showcase',pack_size=4,**answers)
        return SimpleNamespace(order={},presets=self.p,out=self.out,state=self.state,
                               answer=values.get,concept_id=lambda:'C27')

    def test_fix_local_styles_change_html(self):
        batch=P.plan_pack(self.p,'C05',{'format':'F13'},'9:16',4,vary='render_style',write=False,
                          out=self.out,state=self.state)['batch']
        # Removing the metadata leaves actual style effects on the document.
        docs=[re.sub(r'data-render="[^"]+"','',R.html_document(it)) for it in batch['items']]
        self.assertEqual(len(set(docs)),4)
        for it in batch['items']:
            self.assertNotEqual(self.p['styles'][it['render_style']].get('medium'),'photo')

    def test_fix_local_style_options_and_explicit_refusal(self):
        for fid in ('F13','F14','F15','F21','F27','F29','F30','F34'):
            s=self.bank(format=fid)
            self.assertNotIn('iphone_ugc',P.options(self.p,s,'render_style'))
            with self.assertRaisesRegex(ValueError,'render_style'):
                self.bank(format=fid,render_style='iphone_ugc')
        self.assertIn('iphone_ugc',P.options(self.p,self.base(),'render_style'))

    def test_fix_ineffective_axes_do_not_add_distance(self):
        a=self.bank(format='F13');b=deepcopy(a)
        a['render_style']='iphone_ugc';b['render_style']='editorial'
        self.assertEqual(P.distance(a,b),0)
        a=self.base(format='F03');b=deepcopy(a)
        b['text_layout']='bottom_band';b['typography']='mono'
        self.assertEqual(P.distance(a,b),0)
        p=deepcopy(self.p);p['styles']['same_style']=deepcopy(p['styles']['iphone_ugc'])
        a=self.base();b=deepcopy(a);b['render_style']='same_style'
        self.assertEqual(P.distance(a,b,p),0)

    def test_fix_fixed_local_showcase_has_effective_diversity(self):
        result=P.plan_pack(self.p,'C05',{'format':'F13'},'9:16',4,mode='showcase',write=False,
                           out=self.out,state=self.state)
        snapshots=[it['effective_snapshot'] for it in result['batch']['items']]
        self.assertTrue(all(P.distance(a,b)>=3 for a,b in itertools.combinations(snapshots,2)))

    def test_fix_studio_sync_before_new_plan_only(self):
        ctx=self.context()
        original=E.sync
        with patch.object(E,'sync',wraps=original) as sync:
            ST.plan(ctx)
            self.assertEqual(sync.call_count,1)
            frozen=deepcopy(ctx.order['format_plan'])
            ST.plan(ctx)
            self.assertEqual(sync.call_count,1)
            self.assertEqual(ctx.order['format_plan'],frozen)

    def test_fix_two_studio_orders_and_frozen_pack(self):
        ctx=self.context();ST.plan(ctx)
        frozen=deepcopy(ctx.order['format_plan'])
        batch=ST.plan(ctx,size=4,write=True)['batch']
        first={it['format'] for it in batch['items']}
        self.assertTrue(first<=E.tried_formats(self.state))
        records=E.registry(self.state)['experiments']
        self.assertTrue(all(r.get('status')=='planned' and not r.get('media_sha256') for r in records))
        ST.plan(ctx,size=4)
        self.assertEqual(ctx.order['format_plan'],frozen)
        second=self.context();ST.plan(second,size=4)
        self.assertTrue(first<=E.tried_formats(self.state))
        self.assertTrue({it['format'] for it in second.order['format_plan']['batch']['items']}-first)
        self.assertEqual(len(E.registry(self.state)['experiments']),len(first))

    def test_fix_skin_keeps_explicit_layout(self):
        styles=[]
        for layout in ('side_column','editorial_split'):
            s=self.bank(format='F13',text_layout=layout)
            doc=R.html_document(P.item(self.p,s))
            style=re.search(r'<main[^>]+style="([^"]+)"',doc)[1]
            self.assertIn(f"left:{S.config()['text_layouts'][layout]['box'][0]*100:.4f}%",style)
            styles.append(style)
        self.assertNotEqual(*styles)

    def test_fix_skin_rules_have_explicit_contrasting_colors(self):
        for skin in set(SK.FAMILY.values()):
            with self.subTest(skin=skin):
                rules=re.findall(r'([^{}]+)\{([^{}]*)\}',SK.CSS)
                rule=next(body for sel,body in rules if '.skin-'+skin+' .text' in sel)
                self.assertRegex(rule,r'(?:^|;)color:#[0-9a-f]+(?:;|$)')
                colors=re.findall(r'(?:^|;)(color|background):(#\w+)',rule)
                values=dict(colors)
                if 'background' in values:
                    self.assertGreaterEqual(contrast(values['color'],values['background']),4.5)

    def test_fix_static_color_rules_across_axes(self):
        from factory.tests import static_css41 as CSS
        errors=[]
        for row in S.catalogue().values():
            if row['status']!='active' or row['family']=='native':continue
            skin=SK.skin_of(row)
            styles=[k for k in self.p['styles'] if k!='screenshot_ui'] if row['plate']['required'] else SK.local_styles(row)
            for style in styles:
                for brand in ('on','off'):
                    css=R.BASE_CSS.replace('var(--accent)','#0e93b8' if brand=='on' else '#8c4b34')
                    css+='body{background-color:#f4f6f8}.cta{background:#0e93b8}' if brand=='on' else '.cta{color:#fff}'
                    if skin:css+=SK.CSS
                    css+=SK.style_css(row,style)
                    rules=CSS.rules(css)
                    for layout in S.config()['text_layouts']:
                        bad=CSS.check(rules,row,layout,style,skin)
                        if bad:errors.append((row['id'],layout,style,brand,bad))
        examples=list({(row,layout,tuple(bad)): (row,layout,style,brand,bad) for row,layout,style,brand,bad in errors}.values())
        self.assertEqual(examples[:30],[],f'{len(errors)} conflicting combinations: {examples[:30]}')

    def test_fix_missing_slots_are_not_offered_or_planned(self):
        ids=('F13','F17','F18','F21','F29','F30','F31','F33','F37','F38')
        for fid in ids:
            with self.subTest(format=fid):
                with self.assertRaisesRegex(ValueError,'missing_slots'):
                    P.plan_pack(self.p,'C27',{'format':fid},None,1,write=False,out=self.out,state=self.state)
                self.assertNotIn(fid,P.options(self.p,self.base(),'format'))
                self.assertEqual(P.validate(self.p,self.bank(format=fid))['id'],fid)
        ctx=self.context();rows,notes=ST.options(ctx,'format')
        self.assertFalse(set(ids)&{r['value'] for r in rows})
        self.assertIn('F14',{r['value'] for r in rows})
        self.assertIn('missing_slots',' '.join(notes))

    def test_fix_one_body_line_is_not_two_slots(self):
        with self.assertRaisesRegex(ValueError,'missing_slots'):
            P.base_snapshot(self.p,'C01',{'format':'F13'})

    def test_fix_grid_captions_belong_to_tiles(self):
        # Existing bank lines used as a grid fixture, without altering the bank.
        s=self.bank(format='F22');lines=R.visible_copy(P.item(self.p,s))['body']
        cp=deepcopy(s['copy']);cp.pop('story',None)
        cp['tiles']=[dict(title=line,lines=[]) for line in lines]
        s.update(copy=cp,approved_copy=deepcopy(cp),copy_source_sha256=P.digest(cp))
        with patch.object(P,'bank_copy',return_value=cp):
            for fid in ['F22']+[f'F{i}' for i in range(59,71)]:
                s['format']=fid;s['static_format']=S.get(fid)
                it=P.item(self.p,s)
                # html_document only needs plate bytes; this is not an image QA test.
                plate=self.root/'plate.png';plate.write_bytes(b'fixture')
                doc=R.html_document(it,plate)
                parsed=Tiles();parsed.feed(doc)
                self.assertEqual(parsed.captions[:len(lines)],lines)
                self.assertEqual(R.visible_copy(it)['body'],[])
                self.assertTrue(all(R.expected(it).count(line)==1 for line in lines))

    def test_fix_actual_grid_bank_reaches_tile_html(self):
        s=P.base_snapshot(self.p,'C17',{'format':'F60'},state=self.state)
        item=P.item(self.p,s);plate=self.root/'plate.png';plate.write_bytes(b'fixture')
        doc=R.html_document(item,plate);parsed=Tiles();parsed.feed(doc)
        wanted=['\n'.join([t['title'],*t['lines']]) for t in s['copy']['tiles']]
        self.assertEqual(parsed.captions[:len(wanted)],wanted)
        self.assertEqual(R.visible_copy(item)['body'],[])
        with self.assertRaisesRegex(ValueError,'missing_slots.*tile capacity'):
            P.base_snapshot(self.p,'C17',{'format':'F59'},state=self.state)

    def test_fix_f24_blur_rule_is_specific(self):
        template=(HERE/'presets/static_formats/F24.html').read_text(encoding='utf-8')
        self.assertRegex(template,r'\.plate\.split-blur\s*\{[^}]*filter:\s*blur\(16px\)')
        self.assertNotRegex(template,r'\.plate\s*\{[^}]*filter:\s*blur\(0\)')

    def test_fix_approved_copy_is_not_a_novel_format(self):
        row=fixtures.draft_from_local_fixture('1813478173189545',self.state)
        self.assertEqual(row['derived_from'],'F13')
        S.approve(row['id'],self.state,'Max','Test fixture review')
        write_json(self.state/'experiments.json',dict(experiments=[dict(format='F13')]))
        self.assertIn(row['id'],E.tried_formats(self.state))
        next_ids={r['format'] for r in E.next_formats(self.state,100,self.p)['items']}
        self.assertNotIn(row['id'],next_ids)
        a=self.bank(format='F13');b=self.bank(format=row['id'])
        self.assertEqual(P.distance(a,b),0)
        with self.assertRaisesRegex(ValueError,'novelty quota'):
            P.showcase(self.p,b,1,self.state,{'format':row['id']})

    def test_fix_report_current_inventory(self):
        report=(HERE/'REPORT-41.md').read_text(encoding='utf-8')
        self.assertIn('## Fix-1',report)
        self.assertIn('## Проверки Claude',report)
        self.assertNotIn('active: 54',report)
        self.assertNotIn('Физически установлен только Geist',report)
        self.assertNotIn('| needs_font |',report)


def contrast(a,b):
    def luminance(value):
        value=value.lstrip('#')
        if len(value)==3:value=''.join(c*2 for c in value)
        rgb=[int(value[i:i+2],16)/255 for i in (0,2,4)]
        return sum(w*(v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4) for w,v in zip((.2126,.7152,.0722),rgb))
    lo,hi=sorted((luminance(a),luminance(b)))
    return (hi+.05)/(lo+.05)


class Tiles(HTMLParser):
    def __init__(self):
        super().__init__();self.stack=[];self.captions=[]
    def handle_starttag(self,tag,attrs):
        if tag in ('meta','img','br','link'):return
        tile='tile' in dict(attrs).get('class','').split()
        self.stack.append(tile)
        if tile:self.captions.append('')
    def handle_endtag(self,tag):
        if self.stack:self.stack.pop()
    def handle_data(self,data):
        if any(self.stack):self.captions[-1]+=data
