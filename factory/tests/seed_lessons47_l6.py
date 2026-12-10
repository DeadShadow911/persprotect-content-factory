"""Wave 47, iteration 3: lesson 6 statuses with AST-checked evidence. Idempotent: rewrites the L6 rows it lists.

Offline evidence like lesson 4 (fake critic, extractor, OCR, ASR; no generation): the route compiles, gates and checks; a live clip
needs Max's amount consent. L6.12 stays partial (the page's 18 example clips were not downloaded); L6.11 has no route yet.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / 'presets/lessons.json'
T = 'factory.tests.test_brief47_l6.Brief47L6.'
SCENARIO = 'vif.py emotion-hook start → lock → keyframe (ChatGPT, 0 кр.) → qc → video (review + согласие Max) → video-qc → caption'
CAT = T + 'test_catalog_is_pinned_and_offers_the_five_emotions_both_deliveries_and_both_branches'
BEATS = T + 'test_beats_open_with_the_emotion_then_consequence_then_final_point'
SPEECH = T + 'test_speech_lines_are_bank_strings_in_their_role_and_delivery'
FRAME = T + 'test_first_frame_prompt_is_the_catalog_compiler_with_no_text'
QC = T + 'test_frame_qc_derives_status_from_facts_ocr_and_size'
VIDEO = T + 'test_video_prompt_branches_review_speech_and_send_time_gates'
VQC = T + 'test_video_qc_checks_length_frames_text_speaker_and_speech'
CAP = T + 'test_caption_needs_the_source_qc_and_reads_back_exactly'
LIVECAP = 'factory.tests.test_brief47_l6.LiveCaption.test_real_caption_burned_by_ffmpeg_is_read_back_by_ocr'

START = 'vif.py emotion-hook start --angle spam_calls'
LOCK = 'vif.py emotion-hook lock --angle spam_calls --emotion breakdown --perspective first_person --speech none --ending calm'
LOCKS = 'vif.py emotion-hook lock --angle scammers --emotion crying --perspective first_person --speech speech --ending decision --context H007 --message H010 --resolution "Take the free check"'
KEY = 'vif.py emotion-hook keyframe --file card.json'
QCC = 'vif.py emotion-hook qc --file card.json --image frame.png'
VID = 'vif.py emotion-hook video --file card.json --image frame.png --qc qc.json'
VQCC = 'vif.py emotion-hook video-qc --file card.json --video clip.mp4'
CAPC = 'vif.py emotion-hook caption --file card.json --video clip.mp4 --qc video-qc.json'
VERD = 'vif.py emotion-hook verdict --file card.json --video final.mp4 --qc video-qc.json --value approve --reviewer Polina'
PRESET = ['presets/emotion_hooks.json']


def ev(test, function, assertion, observes, requirement):
    return dict(test=test, function=function, assertion=assertion, observes=observes, requirement=requirement)


QC_BAD = ev(QC, 'emotion_hook.qc', "self.assertEqual(E.qc(card, self.img, self.state, runner=bad, reader=lambda p: [])['status'], 'FIX FIRST')",
            "E.qc(card, self.img, self.state, runner=bad, reader=lambda p: [])['status']",
            'кадр с другой/слабой эмоцией, чужой камерой, мелким лицом или текстом не идёт дальше')
QC_OBS = ev(QC, 'emotion_hook.qc', "self.assertEqual(E.qc(observer, self.img, self.state, runner=critic(perspective='observer'), reader=lambda p: [])['status'], 'PASS')",
            "E.qc(observer, self.img, self.state, runner=critic(perspective='observer'), reader=lambda p: [])['status']",
            'подача наблюдателя принимается только с камерой наблюдателя')
VQC_BAD = ev(VQC, 'emotion_hook.video_qc', "self.assertEqual(self.vqc(card, bad)['status'], 'FIX FIRST')", "self.vqc(card, bad)['status']",
             'ролик без эмоции в начале, без последствия, с чужим финалом или со склейкой не проходит')
ROWS = {
    'L6.1': ([START, LOCK, QCC, VERD], PRESET, [CAT, QC], ['emotion_hook.start', 'emotion_hook.qc'],
             [ev(CAT, 'emotion_hook.start', "self.assertEqual(offered, set(cat['emotions']))", 'offered', 'все пять эмоций урока доступны в ситуациях PersProtect'),
              QC_BAD], 'implemented', True),
    'L6.2': ([LOCK, QCC], PRESET, [SPEECH, QC], ['emotion_hook.start', 'emotion_hook.qc'],
             [ev(SPEECH, 'emotion_hook.start', "self.assertEqual(E.spoken(card)[-1], 'Take the free check')", 'E.spoken(card)[-1]',
                 'реплики первого лица — строки банка в нужном порядке'), QC_BAD], 'implemented', True),
    'L6.3': ([LOCK, QCC], PRESET, [SPEECH, QC], ['emotion_hook.start', 'emotion_hook.qc'],
             [ev(SPEECH, 'emotion_hook.start', "self.assertTrue(all(E.FIRST.search(t) is None for t in [h['text'] for h in start['lines']['third_person']]))",
                 "start['lines']['third_person']", 'у наблюдателя нет реплик от лица героя'), QC_OBS], 'implemented', True),
    'L6.4': ([LOCK, VQCC], PRESET, [BEATS, VQC], ['emotion_hook.lock', 'emotion_hook.video_qc'],
             [ev(BEATS, 'emotion_hook.lock', "self.assertLessEqual(card['beats'][0]['end'], 2)", "card['beats'][0]['end']", 'эмоция — первый бит, не дольше 2 с'),
              VQC_BAD], 'implemented', True),
    'L6.5': ([LOCKS, VID], PRESET, [VIDEO], ['emotion_hook.video_spec'],
             [ev(VIDEO, 'emotion_hook.video_spec', "self.assertEqual(spec2['copy']['explain'], talk['lines']['context'])", "spec2['copy']['explain']",
                 'контекст → месседж → развязка: точные строки банка в запросе')], 'implemented', True),
    'L6.6': ([LOCK, VID, VQCC], PRESET, [VIDEO, VQC], ['video_prompts.build', 'emotion_hook.video_qc'],
             [ev(VIDEO, 'video_prompts.build', "self.assertIn('no voice, no words, no music', silent)", 'silent', 'ветка без речи запрещает любые слова'),
              ev(VQC, 'emotion_hook.video_qc', "self.assertTrue(any('speech heard' in b for b in self.vqc(card, vcritic(), words=['hello'])['blocking']))", "self.vqc(card, vcritic(), words=['hello'])['blocking']",
                 'услышанная речь в ветке без речи блокирует ролик')], 'implemented', True),
    'L6.7': ([LOCK, VQCC], PRESET, [BEATS, VQC], ['emotion_hook.lock', 'emotion_hook.video_qc'],
             [ev(BEATS, 'emotion_hook.lock', "self.assertIn(E.catalog()['situations']['spam_calls']['consequences']['breakdown'], card['beats'][1]['action'])",
                 "card['beats'][1]['action']", 'второй бит — видимое последствие из каталога'), VQC_BAD], 'implemented', True),
    'L6.8': ([LOCK, VQCC], PRESET, [BEATS, VQC], ['emotion_hook.lock', 'emotion_hook.video_qc'],
             [ev(BEATS, 'emotion_hook.lock', "self.assertEqual(card['beats'][2]['action'], E.catalog()['endings']['calm']['action'])", "card['beats'][2]['action']",
                 'финальная точка — выбранный финал каталога'), VQC_BAD], 'implemented', True),
    'L6.9': ([CAPC], PRESET, [CAP, LIVECAP], ['emotion_hook.caption', 'emotion_hook.caption_qc'],
             [ev(CAP, 'emotion_hook.caption', "self.assertEqual(wrapped.replace('\\n', ' '), text)", 'wrapped', 'подпись — ровно строка банка, перенесённая по словам'),
              ev(CAP, 'emotion_hook.caption_qc', "self.assertEqual(qc['status'], 'PASS')", "qc['status']", 'OCR кадров читает ровно подпись')], 'implemented', True),
    'L6.10': ([KEY], PRESET, [FRAME, QC], ['emotion_hook.image_prompt', 'emotion_hook.qc'],
              [ev(FRAME, 'emotion_hook.image_prompt', 'self.assertIn(part, prompt)', 'prompt', 'первый кадр: бытовой интерьер, крупное лицо, «не реклама», без текста'),
               QC_BAD], 'implemented', True),
    'L6.12': ([START], PRESET, [CAT], [], [], 'partial', False,
              'Ролики-примеры описаны по превью (urok-6/lesson.md) и учтены в каталоге постановки; 18 видеоблоков не скачивались — нужен «да» Max на загрузку со страницы Notion.'),
}


def main():
    data = json.loads(REGISTRY.read_text(encoding='utf-8'))
    by = {r['id']: r for r in data['items']}
    for iid, spec in ROWS.items():
        commands, presets, tests, functions, evidence, status, default = spec[:7]
        row = by[iid]
        row.update(status=status, default_in_mass=default, implementation=dict(commands=commands, presets=presets, tests=tests, functions=functions),
                   default_scenario=SCENARIO)
        if evidence:
            row['evidence'] = evidence
        else:
            row.pop('evidence', None)
        if len(spec) > 7:
            row['decision'] = spec[7]
        else:
            row.pop('decision', None)
    REGISTRY.write_text(json.dumps(data, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print('updated', len(ROWS))


if __name__ == '__main__':
    main()
