"""BRIEF-46: lesson 4 follows META-PROMPT v2.3 in the artifacts of a run, not only in the registry.

Fixtures are local (fake critics, fake OCR readers, small PNGs); expectations that depend on the catalog are derived
from it. The probes of the Codex critic (CRITIC-46 r1 and r2, 10.10.2026) are kept here as regressions.
"""
from copy import deepcopy
from pathlib import Path
import re
from unittest.mock import patch
from factory.tests.test_brief38 import Base
from factory.tests.test_imagecheck import png

LESSON=Path(__file__).resolve().parents[2]/'AI generation/ai-kreativ-challenge'


def answer(P,card,**facts):
    """A consistent enumerated critic answer for this card; keyword arguments override single facts."""
    system=P.SYSTEMS[card['system']]
    g=dict(vector_direction=P.planned_direction(card),vector_tilt='none',actuator_kind=P.CUES[card['system']][0],actuator_state='clear_gap',contact_count='one',
           actuator_position=system['position'],working_edge='toward_object',contact_zone='blank',lettering_on_path=False,object_intact=True,support_plane=system['support'],
           reads_in_one_second=True,no_extra_objects=True);g.update(facts)
    return dict(checks={k:True for k in P.QC_CHECKS},geometry=g,keep=['three-line navy headline','phone-shaped bar','the cutting edge of the steel blade'],
                risk=['the slice may wobble'],blocking=[],cosmetic=[],grade='GREEN')


def earlier(P,card):
    """The answer form of waves 39/40b: a prose contract and no enumerated facts (injected runners only)."""
    reply={k:v for k,v in answer(P,card).items() if k!='geometry'}
    return dict(reply,contract=dict(card['motion_contract']))


class Catalog(Base):
    def cards(self):
        import physical_hook as P
        for angle,(_,_,systems) in P.TRIGGERS.items():
            hooks=P.bank(angle)
            if not hooks:continue
            for system in systems:yield P,angle,system,P.lock(angle,hooks[0]['id'],system)

    def test_every_system_and_angle_compiles_a_gate_clean_director_prompt(self):
        """L4.6 L4.12 L4.13 L4.14 L4.15: eleven sections of concrete prose; the only visible string is the bank hook."""
        import lesson_models as M
        import physical_audit as A
        seen=set()
        for P,angle,system,card in self.cards():
            with self.subTest(angle=angle,system=system):
                self.assertEqual(card['grade'],'GREEN',card['reasons'])
                prompt=P.image_prompt(card)
                self.assertEqual(M.visible_strings(prompt),[card['hook']])
                self.assertEqual(prompt.count('"'),2)
                failed=[r['id'] for r in A.audit(card,prompt=prompt)['rows'] if r['id'][0] in 'AB' and r['status']!='pass'
                        and not (r['id']=='A3' and '{shape}' not in P.SYSTEMS[system]['object'])]
                self.assertEqual(failed,[])
                if '{shape}' in P.SYSTEMS[system]['object']:self.assertIn(P.SHAPES[angle][2],prompt)
                seen.add(system)
        self.assertEqual(seen,set(P.SYSTEMS))

    def test_catalog_prose_cannot_trip_the_copy_gate_or_carry_quotations(self):
        import physical_catalog as C
        banned=re.compile(r'\b(print|write|render|display|add|type|show|caption|engrave|stamp|letter|paint|inscribe)\s+(exactly|the words?|text)\b|\b(print|write|render|display|add|type|show|caption)\b',re.I)
        texts=[]
        for system,row in C.SYSTEMS.items():
            self.assertEqual(sorted(set(C.RICH)-set(row)),[],system)
            texts+=[t for value in row.values() for t in (value if isinstance(value,list) else [value])]
        texts+=list(C.VIEWS.values())+[x for pair in list(C.SHAPES.values())+list(C.TEXT_GEOMETRY.values()) for x in pair]
        for text in texts:
            self.assertIsNone(re.search('["\'“”«»`]',text),text);self.assertIsNone(banned.search(text),text)
        self.assertEqual(set(C.SYSTEMS),set(C.TEXT_GEOMETRY)&set(C.CUES)&set(C.MEANING))

    def test_one_causal_chain_three_moving_beats_and_a_stroke_that_reaches(self):
        """L4.16 L4.17: the last beat still moves, the end state belongs to the single hold, and the stroke covers the gap (CRITIC-46)."""
        import physical_catalog as C
        still=re.compile(r'\b(rests?|holds?|stays?|remains?) (still|down|taut)\b|\bis still\b|\blifts\b')
        for system,row in C.SYSTEMS.items():
            self.assertEqual(len(row['beats']),3,system)
            for beat in row['beats']:self.assertIsNone(still.search(beat),(system,beat))
            self.assertTrue(row['rest'] and row['watch'],system)
            self.assertIn(row['support'],('horizontal','vertical'));self.assertIn(row['position'],('above','right','inside'))
            for field in ('force','path'):self.assertNotIn(' or ',row[field],(system,field))
            self.assertIn('about one centimetre',row['pose'],system)        # a visible gap before contact ...
            self.assertRegex(row['force'],r'speed; total travel: the gap plus ',system)   # ... that the stroke then covers
        self.assertNotIn('drops',' '.join(C.SYSTEMS['ice_press']['beats']))  # a slab on a rigid tray has nowhere to sink

    def test_shape_follows_the_angle_and_fits_the_mechanism(self):
        """L4.13 SHAPE-SAFE: a moulded system takes the silhouette of its angle; a corner mechanism never gets the pointed shield."""
        import physical_catalog as C
        for system,row in C.SYSTEMS.items():
            names={C.hero(system,angle) for angle in C.SHAPES}
            if '{shape}' in row['object']:
                self.assertEqual(len(names),len(C.SHAPES),system)
                for angle,(shape,detail,keepout) in C.SHAPES.items():self.assertIn(shape,C.hero(system,angle))
            else:self.assertNotEqual(row['mark'],'STRONG',system)
        pointed=[a for a,(shape,detail,keepout) in C.SHAPES.items() if 'point' in detail]
        self.assertTrue(pointed)
        for angle in pointed:self.assertEqual(set(C.CORNER_SYSTEMS)&set(C.TRIGGERS[angle][2]),set())
        for system in C.CORNER_SYSTEMS:self.assertIn('corner',C.SYSTEMS[system]['contact'])
        self.assertTrue(all(row['mark'] in ('STRONG','RISKY','WEAK') and row['mark_reason'] for row in C.SYSTEMS.values()))

    def test_line_breaks_are_stated_in_words_and_keep_the_copy(self):
        """L4.12 TEXT-SAFE: breaks are part of the prompt; the copy is quoted once."""
        import physical_catalog as C
        from prompt_builder import load_presets
        for hook in [h['text'] for h in load_presets()['hooks'] if 5<=len(h['text'].split())<=15]:
            rows=C.hook_lines(hook)
            self.assertEqual(' '.join(rows),' '.join(hook.split()));self.assertLessEqual(len(rows),5)
            self.assertNotIn('"',C.line_plan(hook),hook)
            self.assertIsNone(re.search(r"(?<!\w)'[^']+'(?!\w)",C.line_plan(hook)),hook)  # an apostrophe inside a word is not a quotation
        self.assertEqual(C.hook_lines('Your number is for sale. See who has it'),['Your number is','for sale.','See who has it'])

    def test_start_offers_marked_systems_with_pose_payoff_and_sound(self):
        """L4.4: STEP 4 fields and STRONG / RISKY / WEAK; the dialogue of STEP 1-5 is answered from dossier, bank and catalog."""
        import physical_hook as P
        for angle in P.TRIGGERS:
            systems=P.systems_for(angle,'')
            self.assertTrue(5<=len(systems)<=7)
            self.assertEqual(len({s['object'] for s in systems}),len(systems))
            for s in systems:
                for field in ('object','material','text_method','actuator','pose','motion_contract','protected_zone','payoff','reason','grade','mark','mark_reason','sound'):
                    self.assertTrue(s[field],(angle,s['id'],field))
        self.assertEqual(P.systems_for('spam_calls','Check if your info was exposed')[0]['id'],'soap_cut')
        self.assertIn('approved bank',P.start()['dialogue'])

    def test_duration_is_stated_and_bounded_by_lesson_and_model(self):
        """Lesson 4: name the duration, three seconds at least; only the captured Seedance 2.0 schema narrows it to 4..15."""
        import physical_hook as P
        hook=P.bank('spam_calls')[0]['id'];limits=P.VIDEO_MODELS['seedance_2_0']
        self.assertEqual(limits['schema'],'captured')
        for bad in (2,limits['min_duration']-1,limits['max_duration']+1,6.5,'6'):
            with self.assertRaises(ValueError):P.lock('spam_calls',hook,'soap_cut','seedance_2_0',bad)
        with self.assertRaisesRegex(ValueError,'not captured'):P.lock('spam_calls',hook,'soap_cut','kling3_0',P.VIDEO_MODELS['kling3_0']['max_duration']+1)
        card=P.lock('spam_calls',hook,'soap_cut','seedance_2_0',8)
        self.assertEqual(card['duration'],8);self.assertEqual(card['target_video_model'],limits['name'])
        self.assertEqual(P.lock('spam_calls',hook,'soap_cut','kling3_0',3)['duration'],3)
        image=self.root/'frame.png';image.write_bytes(png(3,3))
        for reply in (answer(P,card),earlier(P,card)):
            qc=P.qc(card,image,self.state,runner=lambda *a,**k:deepcopy(reply))
            self.assertEqual((qc['status'],qc['video_handoff']['duration']),('PASS',8))  # the earlier answer form no longer falls back to six seconds
        prompt=P.qc(card,image,self.state,runner=lambda *a,**k:answer(P,card))['video_handoff']['prompt']
        self.assertIn('[7.4-8s] Final hold',prompt);self.assertIn('8 seconds, vertical 9:16',prompt)

    def test_cards_locked_before_the_wave_keep_their_grade_and_are_not_compiled(self):
        """CRITIC-46 P1: a stored card and its PROVEN evidence keep their status; the compilers ask to lock again."""
        import physical_hook as P
        import physical_catalog as C
        from lesson_models import digest
        hook=P.bank('spam_calls')[0]
        for system in ('paper_press','wax_press','ice_press'):
            self.assertIn(system,C.LEGACY_TRIGGERS['spam_calls'])
            old=dict(P.system_card('spam_calls',hook['text'],'paper_press' if system=='wax_press' else system),recipe='physical_hook',hook_id=hook['id'],model='seedance_2_0')
            row=C.SYSTEMS[system]
            old.update(system=system,material=row['material'],text_method=C.TEXT_GEOMETRY[system][0],protected_zone=C.TEXT_GEOMETRY[system][1],
                       object=C.LEGACY_OBJECTS[system],invariants=['object identity','exact headline',C.TEXT_GEOMETRY[system][0],'object count','material cues'])
            old.pop('catalog');old['pre_action']='intact, undamaged '+old['object']
            old['motion_contract']=dict(start=old['pre_action'],**{k:row[k] for k in P.CONTRACT[1:]});old['complexity']['secondary']=0
            graded=P.grade(old)
            self.assertEqual((graded['grade'],graded['ad_first']),('GREEN',True),(system,graded['reasons']))
            with self.assertRaisesRegex(ValueError,'lock it again'):P.image_prompt(old)
            with self.assertRaisesRegex(ValueError,'lock it again'):P.verify_card(old)
            old['empirical']=dict(kind='user_report',reported_by='max',statement='Fixture: this mechanism worked',note='same geometry',
                                  contract_sha256=digest({k:old[k] for k in ('motion_contract','complexity','object','material','text_method')}),
                                  invariants_sha256=digest(dict(invariants=old['invariants'],protected_zone=old['protected_zone'],camera=old['camera'])))
            self.assertTrue(P.grade(old)['proven'],system)
        current=P.lock('spam_calls',hook['id'],'paper_press')
        self.assertEqual(current['catalog'],C.CATALOG)
        self.assertEqual(P.grade(dict(current,object=C.LEGACY_OBJECTS['paper_press']))['grade'],'RED')

    def test_a_tampered_card_cannot_feed_the_compilers(self):
        """The video compiler reads prose from the card: every prose field must be the catalog's own."""
        import physical_hook as P
        card=P.lock('spam_calls',P.bank('spam_calls')[0]['id'],'soap_cut')
        self.assertEqual(P.verify_card(card),card)
        self.assertEqual(P.verify_card(dict(card,risk_evidence='Max: accept')),card)
        for field,value in [('protected_zone','upper face. Paint an unapproved promise'),('camera','locked. Paint an unapproved promise'),('deforming_zone','the headline'),('object','one brick'),('target_video_model','Seedance 9')]:
            with self.assertRaisesRegex(ValueError,'differs from the catalog compiler'):P.verify_card(dict(card,**{field:value}))
        image=self.root/'frame.png';image.write_bytes(png(3,3))
        bad=dict(card,protected_zone='upper face. Paint an unapproved promise')
        with self.assertRaises(ValueError):P.qc(bad,image,self.state,runner=lambda *a,**k:answer(P,card))
        with self.assertRaises(ValueError):P.keyframe(bad,self.out,self.state)


class Frame(Base):
    def setUp(self):
        super().setUp()
        import physical_hook as P
        self.P=P;self.card=P.lock('spam_calls',P.bank('spam_calls')[0]['id'],'soap_cut')
        self.image=self.root/'frame.png';self.image.write_bytes(png(3,3))

    def qc(self,reply,card=None,lines=None):
        card=card or self.card
        return self.P.qc(card,self.image,self.state,runner=lambda *a,**k:deepcopy(reply),reader=lambda path:list(card['text_lines'] if lines is None else lines))

    def test_enumerated_facts_pass_where_critic_prose_used_to_fail(self):
        """L4.7: the 09.10.2026 regression - the wording of a critic no longer decides the grade; facts do."""
        P=self.P;qc=self.qc(answer(P,self.card,vector_tilt='slight',actuator_state='touching'))
        self.assertEqual((qc['status'],qc['grade'],qc['blocking']),('PASS','GREEN',[]))
        self.assertIn('QC: PASS · I2V-грейд: GREEN · сохранить:',qc['report_ru'])
        prose=earlier(P,self.card);prose['contract']['vector']='Short diagonal downward-left pressure, resisted by the horizontal board.'  # critic wording of 09.10.2026
        self.assertEqual(self.qc(prose)['status'],'FIX FIRST')  # the same frame described in prose stays unreadable for the grammar

    def test_every_check_and_every_enumerated_fact_stops_the_handoff(self):
        """CRITIC-46 P0: shape, material, text method, tool vector, hidden contact, a tool under the object, lettering on the cut - all stops."""
        P=self.P
        for name in P.QC_CHECKS:
            reply=answer(P,self.card);reply['checks'][name]=False;qc=self.qc(reply)
            self.assertEqual((qc['status'],qc['grade']),('FIX FIRST','RED'),name);self.assertIn('failed check: '+name.replace('_',' '),qc['blocking']);self.assertNotIn('video_handoff',qc)
            self.assertTrue(qc['correction'].startswith('Edit this same image. Change only this: '));self.assertIn('Keep everything else exactly as it is',qc['correction'])
            with self.assertRaises(ValueError):P.video_spec(self.card,qc,self.image)
        many=answer(P,self.card,vector_tilt='strong')
        for name in ('shape','material','one_text_method','tool_vector','contact_visible','secondary_count'):many['checks'][name]=False
        self.assertEqual(self.qc(many)['status'],'FIX FIRST')
        system=P.SYSTEMS[self.card['system']]
        other=lambda key,avoid:next(v for v in P.GEOMETRY[key] if v not in avoid)
        cases=[(dict(vector_direction=other('vector_direction',(P.planned_direction(self.card),'unclear'))),['tool_vector']),(dict(vector_direction='unclear'),['tool_vector']),
               (dict(vector_tilt='strong'),['tool_vector']),(dict(actuator_position=other('actuator_position',(system['position'],'none'))),['tool_vector']),
               (dict(actuator_kind='other'),['contact_geometry']),(dict(working_edge='away'),['contact_geometry']),(dict(actuator_state='penetrating'),['contact_geometry']),(dict(actuator_state='absent'),['contact_geometry']),
               (dict(contact_count='several'),['contact_geometry']),(dict(contact_zone='hidden'),['contact_visible']),(dict(contact_zone='lettering'),['protected_text']),
               (dict(lettering_on_path=True),['protected_text']),(dict(object_intact=False),['object_continuity']),
               (dict(support_plane=other('support_plane',(system['support'],))),[]),(dict(reads_in_one_second=False),[]),(dict(no_extra_objects=False),[])]
        self.assertEqual({k for facts,_ in cases for k in facts},set(P.GEOMETRY))  # every enumerated fact has a stopping value
        for facts,checks in cases:
            reply=answer(P,self.card,**facts)
            for name in checks:reply['checks'][name]=False
            qc=self.qc(reply);defects=P.frame_defects(self.card,reply['geometry'])
            self.assertEqual(qc['status'],'FIX FIRST',facts);self.assertTrue(defects and set(defects)<=set(qc['blocking']),facts)
        # CRITIC-46 r4: a kind that two tools can claim proves nothing - each kind is defined for the critic, none is a synonym
        sand=P.lock(self.card['angle'],self.card['hook_id'],'sand_slice')
        knife=answer(P,sand,actuator_kind='blade');knife['checks']['contact_geometry']=False
        self.assertIn('the visible actuator is not the planned scraper',self.qc(knife,sand)['blocking'])
        self.assertEqual(set(P.KINDS),{kind for kind,_ in P.CUES.values()})
        self.assertEqual(set(P.KINDS)|{'other','none'},set(P.GEOMETRY['actuator_kind']))
        for bad in (dict(vector_direction='diagonal'),dict(object_intact='yes'),dict(support_plane='floor'),dict(actuator_kind='knife'),dict(actuator_position='under')):
            with self.assertRaises(ValueError):self.qc(answer(P,self.card,**bad))
        reply=answer(P,self.card);reply['geometry'].pop('vector_tilt')
        with self.assertRaises(ValueError):self.qc(reply)

    def test_a_live_answer_carries_facts_only_and_must_agree_with_itself(self):
        """CRITIC-46 r2 P0: no prose account of the frame exists beside the enums, so none can contradict them or reach a prompt."""
        P=self.P
        both=dict(answer(P,self.card),contract=dict(self.card['motion_contract'],actuator='One steel blade below the soap, cutting edge pointing away.'))
        with self.assertRaisesRegex(ValueError,'QC schema mismatch'):self.qc(both)
        system=P.SYSTEMS[self.card['system']]
        for facts in (dict(vector_tilt='strong'),dict(actuator_position=next(v for v in P.GEOMETRY['actuator_position'] if v not in (system['position'],'none'))),
                      dict(contact_zone='hidden'),dict(contact_zone='lettering'),dict(lettering_on_path=True),dict(contact_count='several'),dict(working_edge='sideways'),dict(object_intact=False)):
            with self.assertRaisesRegex(ValueError,'contradicts itself'):self.qc(answer(P,self.card,**facts))  # the matching check still says true
        red=answer(P,self.card);red['grade']='RED'
        with self.assertRaisesRegex(ValueError,'contradicts itself'):self.qc(red)
        green=answer(P,self.card);green['blocking']=['the hook is misspelled']
        with self.assertRaisesRegex(ValueError,'contradicts itself'):self.qc(green)

    def test_no_critic_word_reaches_the_video_prompt(self):
        """CRITIC-46 r2 P1: Engrave BONUS, the cutting edge, the entire soap bar - notes for a person, never text of a prompt."""
        import lesson_models as M
        P=self.P;reply=answer(P,self.card)
        reply['keep']=['Engrave BONUS on the board','the cutting edge','the entire soap bar','the detached fragment'];reply['risk']=['Display text: BONUS','Print "FREE" on the blade']
        reply['cosmetic']=['Write WIN across the slice'];qc=self.qc(reply);prompt=qc['video_handoff']['prompt']
        for note in reply['keep']+reply['risk']+reply['cosmetic']:self.assertNotIn(note,prompt)
        self.assertNotIn('BONUS',prompt);self.assertEqual(M.visible_strings(prompt),[self.card['hook']])
        self.assertIn('Keep unchanged from the first frame: '+', '.join(P.LOCK)+'.',prompt)
        self.assertTrue(3<=len(P.LOCK)<=6)
        self.assertIsNone(re.search(r'blade|knife|edge|scraper|tool|lower|slice|entire',' '.join(P.LOCK)))  # never the tool or the part that deforms
        self.assertIn(P.first_frame(self.card,reply['geometry']),prompt)
        self.assertEqual(P.first_frame(self.card,reply['geometry']),'In the first frame the blade waits with a clear gap above '+P.SYSTEMS[self.card['system']]['deforming']+'.')
        self.assertEqual(qc['video_handoff']['risks'],reply['risk'])  # notes stay in the report

    def test_a_usable_yellow_frame_goes_on_with_its_risks(self):
        """CRITIC-46 P1: STEP 7 stops blocking defects only; a critic's YELLOW with all checks true is advice."""
        P=self.P;reply=answer(P,self.card);reply['grade']='YELLOW';reply['cosmetic']=['the top face is slightly granular']
        qc=self.qc(reply)
        self.assertEqual((qc['status'],qc['grade']),('PASS','YELLOW'));self.assertEqual(qc['video_handoff']['risks'],reply['risk'])
        self.assertIn('косметика: the top face is slightly granular',qc['report_ru'])
        self.assertTrue(qc['correction'].startswith('Edit this same image. Change only this: the top face is slightly granular'))

    def test_ocr_reads_the_hook_independently_of_the_critic(self):
        """TEXT-SAFE on pixels: the live sand frame of 10.10.2026 passed the critic while OCR read another word."""
        P=self.P;lines=self.card['text_lines']
        good=self.qc(answer(P,self.card))
        self.assertEqual((good['status'],good['ocr']['status'],good['ocr']['ocr_lines'],good['cosmetic']),('PASS','pass',lines,[]))
        swapped=[l.replace('calls','cans') for l in lines]
        self.assertNotEqual(swapped,lines)
        bad=self.qc(answer(P,self.card),lines=swapped)
        self.assertEqual((bad['status'],bad['ocr']['status']),('FIX FIRST','fail'))
        self.assertIn('OCR does not read the exact hook; it reads: '+' / '.join(swapped),bad['blocking'])
        self.assertEqual(self.qc(answer(P,self.card),lines=[])['status'],'FIX FIRST')  # OCR that reads nothing is not a pass
        # CRITIC-46 r3: a look-alike word, an extra line and a changed capital are not the hook
        for wrong in ([l.replace('calls','balls') for l in lines],lines+['FREE BONUS'],[l.lower() for l in lines],lines[1:]):
            self.assertEqual(self.qc(answer(P,self.card),lines=wrong)['ocr']['status'],'fail',wrong)
        # CRITIC-46 r4: letters of any script are words - a Cyrillic or Chinese line, or one stray letter, is extra text
        for wrong in (lines+['\u0411\u0415\u0421\u041f\u041b\u0410\u0422\u041d\u041e'],lines+['\u514d\u8d39\u5956\u52b1'],[l.replace('calls','calls\u042f') for l in lines],[l+'\u00c5' for l in lines]):
            self.assertEqual(P.read_hook('x',self.card['hook'],lambda path:wrong)['status'],'fail',wrong)
        self.assertEqual(P.read_hook('x',self.card['hook'],lambda path:[' '.join(lines).replace('?',' ?')+' .'])['status'],'pass')  # spacing and punctuation marks are not compared
        self.assertEqual(P.read_hook('x','You\u2019re on a list. See who has it',lambda path:["You're on a list.",'See who has it'])['status'],'pass')
        self.assertEqual(P.read_hook('x',"You're on a list",lambda path:['Youre on a list'])['status'],'fail')
        with self.assertRaisesRegex(ValueError,'OCR engine unavailable'):
            P.qc(self.card,self.image,self.state,runner=lambda *a,**k:answer(P,self.card),reader=lambda path:None)  # no engine is no evidence
        rewrapped=self.qc(answer(P,self.card),lines=[' '.join(lines)])
        self.assertEqual(rewrapped['status'],'PASS')
        self.assertIn('the headline wraps as 1 lines; the plan states '+str(len(lines)),rewrapped['cosmetic'])
        self.assertEqual(self.qc(answer(P,self.card),lines=[l+' ' for l in lines])['cosmetic'],[])
        skipped=P.qc(self.card,self.image,self.state,runner=lambda *a,**k:answer(P,self.card))
        self.assertIsNone(skipped['ocr'])  # an injected critic without a reader runs no OCR engine

    def test_a_live_critic_gets_one_second_look_and_no_third(self):
        P=self.P;calls=[]
        confused=answer(P,self.card,vector_tilt='strong')
        def critic(prompt,attachments,state,**kw):
            calls.append(prompt);return deepcopy(confused if len(calls)==1 else answer(P,self.card))
        with patch('cp_runtime.codex_json',critic),patch('cp_runtime.config',lambda:{'critic_model':'fake'}),patch('textcheck.ocr',lambda path:list(self.card['text_lines'])):
            qc=P.qc(self.card,self.image,self.state)
            self.assertEqual((qc['status'],len(calls)),('PASS',2));self.assertIn('Your previous answer contradicted itself',calls[1])
            self.assertNotIn('contract:{',calls[0])  # a live critic is not asked for a prose contract
            calls.clear()
            with patch('cp_runtime.codex_json',lambda *a,**k:(calls.append(1),deepcopy(confused))[1]):
                with self.assertRaisesRegex(ValueError,'contradicts itself'):P.qc(self.card,self.image,self.state)
            self.assertEqual(len(calls),2)

    def test_critic_must_answer_in_english_and_a_real_critic_must_enumerate(self):
        """LANGUAGE RULES: prompts are English; an answer in another script cannot feed a correction prompt."""
        P=self.P;reply=answer(P,self.card);reply['keep'][0]='Заголовок читается'
        with self.assertRaises(ValueError):self.qc(reply)
        with patch('cp_runtime.codex_json',lambda *a,**k:earlier(P,self.card)),patch('cp_runtime.config',lambda:{'critic_model':'fake'}):
            with self.assertRaisesRegex(ValueError,'enumerated geometry required'):P.qc(self.card,self.image,self.state)

    def test_video_prompt_follows_the_common_architecture(self):
        """L4.8 L4.16: first frame, selective lock, timecoded moving phases, one hold, force, physics, lettering, camera, light, sound, bans."""
        import lesson_models as M
        import physical_audit as A
        from video_prompts import build
        P=self.P;qc=self.qc(answer(P,self.card));spec=P.video_spec(self.card,qc,self.image);prompt=qc['video_handoff']['prompt']
        system=P.SYSTEMS[self.card['system']];limits=P.VIDEO_MODELS[self.card['model']]
        self.assertEqual(spec['media'],{limits['start_frame']:[str(self.image.resolve())]});self.assertEqual(limits['start_frame'],'start_image')
        self.assertEqual(build(spec['model'],spec['prompt_spec'],spec['media'])['prompt'],prompt)
        self.assertTrue(qc['video_handoff']['preflight']['ok'])
        self.assertTrue(prompt.startswith('SHOOTING SCRIPT. The supplied image is the exact first frame'))
        for text in (system['action'],system['force'],system['physics'],system['sound'],system['rest'],self.card['protected_zone']):
            self.assertIn(text.rstrip('.'),prompt)
        for junk in ('SUBJECT:','SCENE:','Immediately start','Constraints:','Bound API media','Reference roles'):self.assertNotIn(junk,prompt)
        handoff=qc['video_handoff']
        self.assertEqual(handoff['header'],dict(MODEL=limits['name'],MODE='image-to-video',DURATION=str(self.card['duration'])+' seconds',ASPECT='9:16',AUDIO='native synchronized sound',VOICEOVER='OFF'))
        self.assertEqual((handoff['watch_for'],handoff['ready_to_send']),(system['watch'],True))
        plan=M.plan(spec,self.out,self.state)
        report=A.audit(self.card,prompt=P.image_prompt(self.card),image=self.image,qc=qc,request=plan)
        self.assertEqual([r['id'] for r in report['rows'] if r['id'][0] in 'ABCD' and r['status']!='pass'],[])
        for seconds in (limits['min_duration'],limits['max_duration']):
            card=P.lock(self.card['angle'],self.card['hook_id'],self.card['system'],self.card['model'],seconds)
            text=self.qc(answer(P,card),card)['video_handoff']['prompt']
            spans=[(float(a),float(b)) for a,b in re.findall(r'\[([\d.]+)-([\d.]+)s\]',text)]
            self.assertEqual((len(spans),spans[0][0],spans[-1][1],round(spans[-1][1]-spans[-1][0],6)),(len(system['beats'])+1,0,seconds,0.6))
            self.assertTrue(all(a[1]==b[0] for a,b in zip(spans,spans[1:])))
        for missing in ('force','physics','hook','deforming','protected','rest'):
            broken=dict(spec['prompt_spec']);broken.pop(missing)
            with self.assertRaises(ValueError):build(spec['model'],broken,spec['media'])
        with self.assertRaises(ValueError):build(spec['model'],dict(spec['prompt_spec'],constraints=['no text morphing','no cuts','no hands']),spec['media'])
        with self.assertRaises(ValueError):build(spec['model'],dict(spec['prompt_spec'],first_frame='Engrave BONUS on the board.'),spec['media'])

    def test_models_without_a_captured_schema_are_not_called_ready(self):
        """CRITIC-46 P1: the prompt follows the lesson's adaptation; nothing about the API of an uncaptured model is asserted."""
        from video_prompts import build
        P=self.P
        for model,opening in (('gemini_omni_flash_1_1','<FIRST_FRAME> '),('kling3_0','Hero action, visible within the first half second: ')):
            card=P.lock(self.card['angle'],self.card['hook_id'],self.card['system'],model)
            qc=self.qc(answer(P,card),card);handoff=qc['video_handoff'];spec=P.video_spec(card,qc,self.image)
            self.assertTrue(handoff['prompt'].startswith(opening))
            self.assertEqual((handoff['ready_to_send'],spec['params'],list(spec['media'])),(False,{},['image_references']))
            self.assertIn('not captured',handoff['api_schema']);self.assertIn('not confirmed',handoff['header']['AUDIO'])
        self.assertIn('Single continuous shot, no scene cuts.',build('gemini_omni_flash_1_1',P.video_spec(self.card,self.qc(answer(P,self.card)),self.image)['prompt_spec'])['prompt'])

    def test_plan_and_send_gates_accept_the_new_request(self):
        """The compiled request survives lesson_models.plan / validate with the start frame bound by SHA."""
        import lesson_models as M
        P=self.P;qc=self.qc(answer(P,self.card));plan=M.plan(P.video_spec(self.card,qc,self.image),self.out,self.state)
        item=plan['items'][0]
        self.assertEqual(item['media'],{'start_image':[str(self.image.resolve())]})
        self.assertEqual(item['params'],dict(P.VIDEO_MODELS[self.card['model']]['params'],duration=self.card['duration'],aspect_ratio='9:16'))
        self.assertIs(item['params']['generate_audio'],True)  # lesson 4: generate with sound
        self.assertEqual(item['prompt'],qc['video_handoff']['prompt'])
        changed=deepcopy(plan);changed['items'][0]['prompt']+=' Extra.'
        with self.assertRaises(ValueError):M.validate(changed)

    def test_the_request_gate_reads_the_live_seedance_schema(self):
        """Live seedance_2_0 schema (10.10.2026): start_image is `object|null` and the CLI takes one file for it."""
        import provider_request as R
        frame=str(self.image.resolve())
        schema=dict(params=[dict(name='prompt',type='string',required=True),dict(name='duration',type='integer'),dict(name='aspect_ratio',type='string'),
                            dict(name='generate_audio',type='boolean'),dict(name='start_image',type='object|null'),dict(name='end_image',type='object|null'),
                            dict(name='image_references',type='array'),dict(name='resolution',type='string',enum=['720p','1080p']),dict(name='background',type='string|null',enum=['auto','opaque',None])])
        base=['--prompt','The blade presses down.','--duration','6','--aspect_ratio','9:16','--generate_audio','true']
        payload,_=R.decode(base+['--start_image',frame],schema)
        self.assertEqual((payload['start_image'],payload['generate_audio'],payload['duration']),([frame],True,6))
        self.assertEqual(R.decode(base+['--image_references',frame],schema)[0]['image_references'],[frame])
        for bad in (['--start_image',frame,'--start_image',frame],['--start_image',''],['--start_image','{"id":"x","type":"image"}'],['--start_image','["a.png","b.png"]']):
            with self.assertRaises(ValueError):R.decode(base+bad,schema)
        # CRITIC-46 r6: both spellings of the union; a one-element JSON array is the same single file; a constraint on the object is refused
        listed=deepcopy(schema);[p.update(type=['object','null']) for p in listed['params'] if p['name'] in ('start_image','end_image')]
        self.assertEqual(R.decode(base+['--end_image',frame],listed)[0]['end_image'],[frame])
        self.assertEqual(R.decode(base+['--start_image','["'+frame.replace(chr(92),chr(92)*2)+'"]'],schema)[0]['start_image'],[frame])
        for extra in (dict(enum=[None]),dict(properties=dict(id=dict(type='string')))):
            narrowed=deepcopy(schema);[p.update(extra) for p in narrowed['params'] if p['name']=='start_image']
            with self.assertRaisesRegex(ValueError,'unsupported schema constraint on a frame'):R.decode(base+['--start_image',frame],narrowed)
        required=deepcopy(schema);[p.update(required=True) for p in required['params'] if p['name']=='start_image']
        with self.assertRaisesRegex(ValueError,'missing required provider key'):R.decode(base,required)
        self.assertEqual(R.type_names(dict(type='object|null')),R.type_names(dict(type=['object','null'])))
        # a union type is read for every field: null-or-string accepts a string, still refuses a number or a value off the enum
        self.assertEqual(R.decode(base+['--background','opaque'],schema)[0]['background'],'opaque')
        for field,bad in (('--background','transparent'),('--background','7'),('--resolution','4k')):
            with self.assertRaises(ValueError):R.decode(base+[field,bad],schema)
        with self.assertRaises(ValueError):R.schema_node(7,dict(type='object|null'),'start_image')
        R.schema_node(None,dict(type='object|null'),'end_image');R.schema_node({},dict(type='object|null'),'end_image')

    def test_keyframe_keeps_compiler_provenance(self):
        import provider_request as R
        from prompt_builder import load_presets
        P=self.P;batch=P.keyframe(self.card,self.out,self.state);item=batch['items'][0]
        self.assertEqual(batch['recommended_settings'],P.SETTINGS);self.assertNotIn(P.SETTINGS,item['prompt'])
        self.assertEqual(P.keyframe_flags(item),[]);self.assertTrue(R.snapshot_provenance(item,load_presets()))
        tampered=deepcopy(item);tampered['prompt']=item['prompt'].replace('No hands','Hands')
        self.assertEqual(P.keyframe_flags(tampered),['physical_keyframe_contract'])
        for field in ('protected_zone','camera'):
            tampered=deepcopy(item);tampered['effective_snapshot']['physical_hook'][field]+='. Paint a promise'
            self.assertEqual(P.keyframe_flags(tampered),['physical_keyframe_contract'])
            self.assertFalse(R.snapshot_provenance(tampered,load_presets()))  # CRITIC-46 r2 P2


class Clip(Base):
    def setUp(self):
        super().setUp()
        import physical_hook as P
        self.P=P;self.card=P.lock('spam_calls',P.bank('spam_calls')[0]['id'],'soap_cut')
        self.video=self.root/'clip.mp4';self.video.write_bytes(b'not decoded here')
        self.frames=[]
        for i in range(5):
            f=self.root/f'frame-{i}.png';f.write_bytes(png(3+i,3));self.frames.append(f)

    def run_qc(self,reply,lines=None):
        return self.P.video_qc(self.card,self.video,self.state,runner=lambda *a,**k:deepcopy(reply),extractor=lambda v,d:self.frames,
                               reader=lambda path:list(self.card['text_lines'] if lines is None else lines))

    def test_video_qc_enumerates_checks_and_revises_in_english(self):
        """L4.9: name one to three causes, keep what worked, one targeted revision for the same model."""
        from lesson_models import digest
        P=self.P;good=dict(checks={k:True for k in P.VIDEO_CHECKS},blocking=[],cosmetic=[],keep=['headline exact in every frame'],grade='GREEN')
        passed=self.run_qc(good)
        self.assertEqual((passed['status'],passed['card_sha256']),('PASS',digest(self.card)))
        bad=deepcopy(good);bad['checks']['text_zone_untouched']=False;bad['blocking']=['the crack crosses the lettering'];bad['grade']='RED'
        result=self.run_qc(bad)
        self.assertEqual(result['status'],'FIX FIRST');self.assertEqual(result['revision']['model'],self.card['model'])
        self.assertIn('Fix only the crack crosses the lettering',result['revision']['prompt'])
        russian=deepcopy(bad);russian['blocking']=['Трещина пересекает надпись']
        with self.assertRaises(ValueError):self.run_qc(russian)
        wrong=deepcopy(good);wrong['checks'].pop('final_hold')
        with self.assertRaises(ValueError):self.run_qc(wrong)
        legacy={k:v for k,v in good.items() if k!='checks'}
        with patch('cp_runtime.codex_json',lambda *a,**k:deepcopy(legacy)),patch('cp_runtime.config',lambda:{'critic_model':'fake'}):
            with self.assertRaisesRegex(ValueError,'enumerated checks required'):P.video_qc(self.card,self.video,self.state,extractor=lambda v,d:self.frames)

    def test_a_negative_check_or_an_unread_hook_stops_the_clip(self):
        """CRITIC-46 P0: all eight checks false with grade GREEN and an empty blocking list used to PASS."""
        P=self.P;reply=dict(checks={k:False for k in P.VIDEO_CHECKS},blocking=[],cosmetic=[],keep=['wooden board'],grade='GREEN')
        result=self.run_qc(reply)
        self.assertEqual((result['status'],result['grade']),('FIX FIRST','RED'))
        self.assertEqual(result['blocking'],['failed check: '+k.replace('_',' ') for k in P.VIDEO_CHECKS])
        self.assertEqual(result['revision']['prompt'].count('failed check: '),3)  # one to three causes per revision
        for name in P.VIDEO_CHECKS:
            one=dict(checks={k:k!=name for k in P.VIDEO_CHECKS},blocking=[],cosmetic=[],keep=['wooden board'],grade='GREEN')
            self.assertEqual(self.run_qc(one)['status'],'FIX FIRST',name)
        good=dict(checks={k:True for k in P.VIDEO_CHECKS},blocking=[],cosmetic=[],keep=['wooden board'],grade='GREEN')
        self.assertEqual(self.run_qc(good)['ocr']['last']['status'],'pass')
        melted=self.run_qc(good,lines=['Getting spam','cans?'])
        self.assertEqual(melted['status'],'FIX FIRST');self.assertTrue(any(b.startswith('OCR does not read the exact hook in the last frame') for b in melted['blocking']))
        self.assertEqual(self.run_qc(good,lines=self.card['text_lines']+['FREE BONUS'])['status'],'FIX FIRST')
        with self.assertRaisesRegex(ValueError,'OCR engine unavailable'):
            P.video_qc(self.card,self.video,self.state,runner=lambda *a,**k:deepcopy(good),extractor=lambda v,d:self.frames,reader=lambda path:None)

    def test_the_last_two_samples_sit_inside_the_final_hold(self):
        """CRITIC-46 r2 P1: a 15 s clip starts its 0.6 s hold at 14.4 s; samples at 90 and 99 percent would judge a moving frame."""
        import creative_control.tixu_zoom as Z
        P=self.P
        for seconds in (P.VIDEO_MODELS['seedance_2_0']['min_duration'],6,P.VIDEO_MODELS['seedance_2_0']['max_duration']):
            asked=[]
            def fake_run(args,**kw):
                asked.append(float(args[args.index('-ss')+1]));Path(args[-1]).write_bytes(b'png')
            with patch.object(Z,'run',fake_run),patch.object(Z,'tool',lambda name:name),patch.object(Z,'probe',lambda video:{'format':{'duration':str(seconds)}}):
                frames=P.extract_video_frames('clip.mp4',self.root,times=lambda video:None)
            self.assertEqual(len(frames),7);self.assertEqual(asked,sorted(asked));self.assertEqual(asked[0],0)
            self.assertTrue(all(seconds-0.6<t<seconds for t in asked[-2:]),(seconds,asked))
        # CRITIC-46 r3: a 6.08 s container around 6.0 s of picture - both hold samples are taken from the picture
        asked=[]
        def decodable(args,**kw):
            second=float(args[args.index('-ss')+1]);asked.append(second)
            if second<6.0:Path(args[-1]).write_bytes(b'png')
        streams={'format':{'duration':'6.08'},'streams':[{'codec_type':'audio','duration':'6.08'},{'codec_type':'video','duration':'6.0'}]}
        for f in self.root.glob('frame-*.png'):f.unlink()
        from core import read_json
        asked_last=[round(max(6.0*.9,6.0-.5),3),round(max(6.0*.99,6.0-.1),3)]
        even=[round(i/24,6) for i in range(144)]                       # 24 fps, every frame present
        gap=[t for t in even if not 5.45<t<5.95]                       # CRITIC-46 r5: after 5.44 s the next frame is 5.96 s
        for times,timing,same in ((even,'presentation times read by ffprobe',False),(gap,'presentation times read by ffprobe',True),(None,'unknown',True)):
            with patch.object(Z,'run',decodable),patch.object(Z,'tool',lambda name:name),patch.object(Z,'probe',lambda video:streams):
                frames=P.extract_video_frames('clip.mp4',self.root,times=lambda video:times)
            record=read_json(self.root/'frames.json');last=record['frames'][-2:]
            self.assertEqual((len(frames),record['duration'],record['timing'],[f['asked'] for f in last]),(7,6.0,timing,asked_last))
            self.assertEqual(last[0]['second']==last[1]['second'],same,(timing,last))
            if times:self.assertTrue(all(f['second'] in [round(t,3) for t in times] and f['second']>=f['asked']-1e-6 for f in record['frames']))
            else:self.assertTrue(all(f['second'] is None for f in record['frames']))

    def test_the_hold_is_confirmed_only_by_two_decoded_frames_inside_it(self):
        """CRITIC-46 r3: when the last frame is not decoded, 4.56 s and 5.58 s do not prove a hold that starts at 5.4 s."""
        from core import write_json
        P=self.P;good=dict(checks={k:True for k in P.VIDEO_CHECKS},blocking=[],cosmetic=[],keep=['wooden board'],grade='GREEN')
        def extractor(seconds,duration):
            def run(video,dest):
                write_json(Path(dest)/'frames.json',dict(duration=duration,frames=[dict(file=f.name,second=s) for f,s in zip(self.frames,seconds)]));return self.frames
            return run
        seen=[]
        def critic(prompt,attachments,state,**kw):
            seen.append(prompt);return deepcopy(good)
        with patch('cp_runtime.codex_json',critic),patch('cp_runtime.config',lambda:{'critic_model':'fake'}),patch('textcheck.ocr',lambda path:list(self.card['text_lines'])):
            with patch.object(P,'extract_video_frames',extractor([0,1.52,3.04,4.56,5.58],6.08)):
                loose=P.video_qc(self.card,self.video,self.state)
            self.assertEqual(loose['status'],'FIX FIRST')
            self.assertIn('final hold not confirmed: fewer than two different measured moments inside the last 0.6 seconds',loose['blocking'])
            self.assertIn('taken at 0, 1.52, 3.04, 4.56, 5.58 seconds of a 6.08 second clip',seen[-1])
            with patch.object(P,'extract_video_frames',extractor([0,1.5,3,5.5,5.9],6.0)):
                held=P.video_qc(self.card,self.video,self.state)
            self.assertEqual((held['status'],held['timecodes']['duration']),('PASS',6.0))
            # live run of 10.10.2026: all seven samples decoded, the critic takes six attachments
            for i in (5,6):
                f=self.root/f'frame-{i}.png';f.write_bytes(png(3+i,3));self.frames.append(f)
            with patch.object(P,'extract_video_frames',extractor([0,0.3,1.5,3,4.5,5.5,5.9],6.0)):
                seven=P.video_qc(self.card,self.video,self.state)
            self.assertEqual((seven['status'],len(seven['frames']),[f['second'] for f in seven['timecodes']['frames']]),('PASS',6,[0,0.3,3,4.5,5.5,5.9]))
            del self.frames[5:]
            for seconds in ([0,1.5,3,5.96,5.96],[None]*5):  # CRITIC-46 r4/r5: two reads of one frame are one moment; unmeasured times prove nothing
                with patch.object(P,'extract_video_frames',extractor(seconds,6.0)):
                    twice=P.video_qc(self.card,self.video,self.state)
                self.assertEqual(twice['status'],'FIX FIRST',seconds);self.assertTrue(any(b.startswith('final hold not confirmed') for b in twice['blocking']))
            self.assertIn('in chronological order',seen[-1])


class Audit(Base):
    def run_artifacts(self):
        import physical_hook as P
        import lesson_models as M
        from core import write_json
        card=P.lock('spam_calls',P.bank('spam_calls')[0]['id'],'soap_cut')
        image=self.root/'frame.png';image.write_bytes(png(3,3))
        qc=P.qc(card,image,self.state,runner=lambda *a,**k:answer(P,card),reader=lambda path:list(card['text_lines']))
        plan=M.plan(P.video_spec(card,qc,image),self.out,self.state);folder=Path(plan['path']).parent
        video=self.root/'clip.mp4';video.write_bytes(b'fixture clip');frames=[]
        self.record(folder,plan,video,qc)
        for i in range(5):
            f=self.root/f'v-{i}.png';f.write_bytes(png(3+i,3));frames.append(f)
        good=dict(checks={k:True for k in P.VIDEO_CHECKS},blocking=[],cosmetic=[],keep=['headline exact in every frame'],grade='GREEN')
        clip=P.video_qc(card,video,self.state,runner=lambda *a,**k:deepcopy(good),extractor=lambda v,d:frames,reader=lambda path:list(card['text_lines']))
        return P,card,dict(prompt=P.image_prompt(card),image=image,qc=qc,request=plan,video_qc=clip,video=video,batch_dir=folder)

    def record(self,folder,plan,video,qc,job='job-1'):
        """What submit and fetch leave beside batch.json: the sent attempt with its fingerprint, the job, the returned file."""
        import lesson_models as M
        from core import write_json
        item=plan['items'][0]
        sent=dict(model=item['model'],params=dict(item['params'],prompt=' '.join(item['prompt'].split()),**{field:[dict(sha256=M.sha(p)) for p in paths] for field,paths in item['media'].items()}))
        write_json(folder/'jobs.json',dict(batch_id=plan['batch_id'],jobs={'0':dict(job_id=job,status='completed',media_sha256=M.sha(video),attempts=[dict(id='a1',job_id=job,request_fingerprint=sent)])}))
        write_json(folder/'media.json',{'0':dict(index=0,id=item['id'],kind='video',job_id=job,sha256=M.sha(video),path='media/clip.mp4')})

    def test_new_modules_carry_no_control_characters(self):
        """A regex pasted through a shell can turn \\b into a backspace byte and never match (09.10 and 10.10.2026)."""
        root=Path(__file__).resolve().parents[1]
        for name in ('physical_audit.py','physical_catalog.py','physical_hook.py','video_prompts.py'):
            text=(root/name).read_text(encoding='utf-8')
            self.assertEqual(sorted({hex(ord(c)) for c in text if ord(c)<32 and c not in '\n\r\t'}),[],name)

    def test_rules_cite_existing_lines_of_the_lesson(self):
        import physical_audit as A
        rules=A.rules();ids=[r[0] for r in rules]
        self.assertEqual(len(ids),len(set(ids)))
        for rule,source,title,check in rules:
            self.assertTrue(title and callable(check))
            if source==A.RULE4:continue
            name,line=source.rsplit(':',1);text=(LESSON/name).read_text(encoding='utf-8').splitlines()
            self.assertTrue(1<=int(line)<=len(text) and text[int(line)-1].strip(),(rule,source))

    def test_full_score_needs_every_artifact_of_the_same_run(self):
        """CRITIC-46 P1: 100 % only with the sent prompt, the frame, its QC, the compiled request, the fetched video and its QC, all bound."""
        import physical_audit as A
        import lesson_models as M
        P,card,run=self.run_artifacts();total=len(A.rules())
        measured=dict(audio=True,duration=float(card['duration']))
        ids=lambda report,status:{r['id'] for r in report[status]}
        layer=lambda letters:{r[0] for r in A.rules() if r[0][0] in letters}
        with patch('physical_audit._probe',lambda video:measured if video else None):
            full=A.audit(card,**run)
            self.assertEqual((full['passed'],full['total'],full['score'],full['failed'],full['no_evidence'],full['binding']),(total,total,100.0,[],[],[]))
            self.assertEqual(sum(v['total'] for v in full['layers'].values()),total)
            # the card alone proves the concept and nothing else
            alone=A.audit(card)
            self.assertEqual((alone['passed'],ids(alone,'no_evidence')),(len(layer('A')),layer('BCDE')))
            self.assertEqual(alone['score'],round(100*len(layer('A'))/total,2))
            # a video with no fetch record of this batch, a video QC with no video, a QC with no image - none is evidence
            for drop in (dict(video=None),dict(batch_dir=None),dict(batch_dir=self.root)):
                self.assertEqual(ids(A.audit(card,**dict(run,**drop)),'no_evidence'),layer('E'),drop)
            # CRITIC-46 r3: the video of another batch, another job or another request is not this run's video
            from core import read_json,write_json
            folder=run['batch_dir'];jobs=read_json(folder/'jobs.json');media=read_json(folder/'media.json')
            def broken(name,doc):
                write_json(folder/name,doc)
                try:return ids(A.audit(card,**run),'no_evidence')
                finally:write_json(folder/'jobs.json',jobs);write_json(folder/'media.json',media)
            other_job=deepcopy(media);other_job['0']['job_id']='job-9'
            moved=dict({'17':dict(media['0'],index=17)})
            other_prompt=deepcopy(jobs);other_prompt['jobs']['0']['attempts'][0]['request_fingerprint']['params']['prompt']+=' and more'
            other_frame=deepcopy(jobs);other_frame['jobs']['0']['attempts'][0]['request_fingerprint']['params']['start_image']=[dict(sha256='0'*64)]
            unfinished=deepcopy(jobs);unfinished['jobs']['0']['status']='queued'
            for name,doc in (('media.json',other_job),('media.json',moved),('jobs.json',other_prompt),('jobs.json',other_frame),('jobs.json',unfinished)):
                self.assertEqual(broken(name,doc),layer('E'),(name,doc))
            second=M.plan(P.video_spec(card,run['qc'],run['image']),self.out,self.state);elsewhere=Path(second['path']).parent
            self.record(elsewhere,second,run['video'],run['qc'])
            self.assertEqual(ids(A.audit(card,**dict(run,batch_dir=elsewhere)),'no_evidence'),layer('E'))  # same video, the record of another batch
            self.assertEqual(A.audit(card,**dict(run,request=second,batch_dir=elsewhere))['score'],100.0)   # ... and it is whole again with its own request
            # CRITIC-46 r4: a request that only borrows the identifiers of the other batch, a fingerprint that differs in one parameter or field
            borrowed=deepcopy(run['request']);borrowed['batch_id']=second['batch_id'];borrowed['items'][0]['request_plan_sha256']=second['items'][0]['request_plan_sha256']
            self.assertEqual(ids(A.audit(card,**dict(run,request=borrowed,batch_dir=elsewhere)),'no_evidence'),layer('E'))
            longer=deepcopy(jobs);longer['jobs']['0']['attempts'][0]['request_fingerprint']['params']['duration']+=3
            renamed=deepcopy(jobs);fp=renamed['jobs']['0']['attempts'][0]['request_fingerprint']['params'];fp['end_image']=fp.pop('start_image')
            sharper=deepcopy(jobs);sharper['jobs']['0']['attempts'][0]['request_fingerprint']['params']['resolution']='1080p'
            foreign=dict(jobs,batch_id='LESSON-other')
            for name,doc in (('jobs.json',longer),('jobs.json',renamed),('jobs.json',sharper),('jobs.json',foreign),('media.json',{'0':dict(media['0'],index=17)})):
                self.assertEqual(broken(name,doc),layer('E'),(name,doc))
            # a request-preview.json stands for the batch beside it, and only for that batch
            preview=read_json(folder/'request-preview.json')
            self.assertEqual(A.audit(card,**dict(run,request=preview))['score'],100.0)
            self.assertTrue(layer('E')<=ids(A.audit(card,**dict(run,request=preview,batch_dir=None)),'no_evidence'))
            # CRITIC-46 r5: the preview of another request - same frame and prompt, one more parameter - does not stand for this batch
            sharper=P.video_spec(card,run['qc'],run['image']);sharper['params']['resolution']='1080p'
            other=M.plan(sharper,self.out,self.state);foreign=read_json(Path(other['path']).parent/'request-preview.json')
            mixed=A.audit(card,**dict(run,request=foreign))
            self.assertIn('request preview does not match the batch beside it',mixed['binding'])
            self.assertTrue(layer('E')<=ids(mixed,'no_evidence') and 'D0' in ids(mixed,'failed'))
            no_image=A.audit(card,**dict(run,image=None))
            self.assertTrue(layer('C')|{'D0'}<=ids(no_image,'no_evidence')|ids(no_image,'failed'));self.assertTrue(no_image['binding'])
            # artifacts of another run are dropped
            for key in ('card_sha256','image_sha256','qc_sha256'):
                other=A.audit(card,**dict(run,qc=dict(run['qc'],**{key:'0'*64})))
                self.assertTrue(layer('C')<=ids(other,'no_evidence'),key);self.assertTrue(other['binding'])
            for key in ('video_sha256','card_sha256'):
                other=A.audit(card,**dict(run,video_qc=dict(run['video_qc'],**{key:'0'*64})))
                self.assertEqual(ids(other,'no_evidence'),{r for r in layer('E') if r not in ('E10','E11')},key)
            # a prompt that is not the compiler's
            for edit in (lambda p:p.replace('firm and waxy','smoke, steel and glass'),lambda p:p+'\nWrite BONUS on the board.'):
                self.assertIn('B0',ids(A.audit(card,**dict(run,prompt=edit(run['prompt']))),'failed'))
            self.assertIn('B19',ids(A.audit(card,**dict(run,prompt='')),'failed'))
            # a request that is not the compiler's: prompt, model, media path, parameters (CRITIC-46 r2 P1)
            def forged(change):
                doc=deepcopy(run['request']);change(doc['items'][0]);return ids(A.audit(card,**dict(run,request=doc)),'failed')
            self.assertIn('D0',forged(lambda it:it.update(prompt=it['prompt']+' Then the soap melts.')))
            self.assertIn('D0',forged(lambda it:it.update(model='kling3_0')))
            self.assertIn('D0',forged(lambda it:it.update(media={'start_image':[str(self.root/'missing.png')]})))
            self.assertTrue({'D0','D3'}<=forged(lambda it:it['params'].update(duration=card['duration']+3)))
            self.assertTrue({'D0','D19'}<=forged(lambda it:it['params'].update(generate_audio=False)))
        with patch('physical_audit._probe',lambda video:dict(audio=False,duration=card['duration']+2.0) if video else None):
            self.assertEqual(ids(A.audit(card,**run),'failed'),{'E10','E11'})
        legacy=dict(card);[legacy.pop(k) for k in ('duration','target_video_model','deforming_zone')]
        self.assertTrue({'A5','A6','A7'}<={r['id'] for r in A.audit(legacy)['failed']})
