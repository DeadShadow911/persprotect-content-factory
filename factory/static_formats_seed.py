"""Offline, reproducible BRIEF-41 catalogue import. No network or advertising copy."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import static_format_skins as SK

HERE = Path(__file__).resolve().parent
INPUT = HERE.parent / 'outputs/static-formats-2026-10-08'

# Geometry is normalized x/y/width/height. Text is supplied by the existing copy bank.
LAYOUTS = {
    'side_column': ('Боковая колонка', [.06,.12,.42,.64], 'column'),
    'top_headline': ('Заголовок сверху', [.07,.06,.86,.33], 'top'),
    'bottom_band': ('Нижняя сплошная плашка', [.06,.51,.88,.31], 'band'),
    'center_overlay': ('Текст по центру на затемнении', [.12,.30,.76,.43], 'shade'),
    'title_card': ('Белая карточка поверх фото', [.12,.28,.76,.45], 'card'),
    'highlight_strips': ('Строки с маркером', [.07,.13,.82,.54], 'marker'),
    'magazine_cover': ('Журнальная обложка', [.06,.07,.88,.48], 'cover'),
    'notes_frame': ('Рамка заметки', [.12,.12,.76,.68], 'note'),
    'editorial_split': ('Фото и колонка статьи', [.52,.09,.42,.73], 'editorial'),
    'letter': ('Письмо абзацами', [.10,.11,.80,.70], 'letter'),
    'timeline_list': ('Вертикальная последовательность', [.15,.12,.77,.66], 'timeline'),
    'day_list': ('Карточки списка', [.10,.12,.80,.66], 'list'),
    'two_column_compare': ('Две колонки', [.07,.12,.86,.66], 'compare'),
    'held_sign': ('Табличка в руках', [.16,.42,.68,.38], 'sign'),
    'inset_card': ('Врезка-карточка', [.48,.32,.46,.49], 'inset'),
    'circle_quiz': ('Круглая врезка и вопрос', [.08,.47,.84,.35], 'circle'),
}
STYLES = {
    'engraving': ('Гравюра', 'Fine etched cross-hatching, printed ink on paper.', 'illustration'),
    'cartoon_3d': ('Объёмная мультипликация', 'Original rounded three-dimensional cartoon, tactile soft materials.', 'illustration'),
    'low_poly_3d': ('Геометрический объём', 'Faceted low-polygon three-dimensional forms and angular shadows.', 'illustration'),
    'line_sketch': ('Линейный рисунок', 'Loose expressive pen line drawing on clean paper.', 'illustration'),
    'bw_photo': ('Чёрно-белое фото', 'Monochrome documentary photography, tonal contrast and film grain.', 'photo'),
    'duotone': ('Двухцветное изображение', 'Two-tone screen print with crisp tonal separation.', 'illustration'),
    'paper_cut': ('Бумажная аппликация', 'Layered cut-paper shapes with real paper edges and soft depth shadows.', 'illustration'),
    'pop_collage': ('Поп-арт коллаж', 'Original pop-art collage, halftone dots and cutout silhouettes.', 'illustration'),
    'semi_real_illustration': ('Полуреалистичная иллюстрация', 'Hand-painted semi-realistic illustration with restrained brush texture.', 'illustration'),
    'surreal_symbol': ('Сюрреалистичный символ', 'Surreal object metaphor with physically plausible materials and impossible scale.', 'illustration'),
    'sepia_print': ('Сепийная печать', 'Sepia print, aged paper and fine ink grain; no printed letters.', 'illustration'),
}
FONTS = {
    'sans': ('Жирный гротеск', 'Geist-Bold.ttf', '', 'font-weight:700;'),
    'serif': ('Редакционная антиква', 'SourceSerif4-Regular.ttf', 'SourceSerif4-OFL.txt', 'font-weight:400;'),
    'mono': ('Моноширинный чек', 'IBMPlexMono-Regular.ttf', 'IBMPlexMono-OFL.txt', 'letter-spacing:.015em;'),
    'handwritten': ('Рукописный', 'PatrickHand-Regular.ttf', 'PatrickHand-OFL.txt', 'transform:rotate(-1deg);'),
    'meme_caps': ('Мем, капс с обводкой', 'Oswald-Regular.ttf', 'Oswald-OFL.txt', 'text-transform:uppercase;font-weight:700;letter-spacing:.02em;'),
    'condensed': ('Узкий капс', 'BarlowCondensed-Bold.ttf', 'BarlowCondensed-OFL.txt', 'text-transform:uppercase;letter-spacing:-.025em;'),
    'slab': ('Брусковая антиква', 'ZillaSlab-SemiBold.ttf', 'ZillaSlab-OFL.txt', 'font-weight:600;'),
    'outlined': ('Контурный гротеск', 'Geist-Bold.ttf', '', '-webkit-text-stroke:1px currentColor;letter-spacing:.025em;'),
}
GRIDS = {
    'equal_2x2': ('Четыре равные плитки', [(0,0,1,1),(1,0,1,1),(0,1,1,1),(1,1,1,1)],2,2),
    'equal_3x2': ('Шесть равных плиток', [(x,y,1,1) for y in range(2) for x in range(3)],3,2),
    'hero_tiles': ('Большой герой и малые плитки', [(0,0,2,3),(2,0,1,1),(2,1,1,1),(2,2,1,1)],3,3),
    'corners_center': ('Четыре угла и центр', [(0,0,1,1),(2,0,1,1),(1,1,1,1),(0,2,1,1),(2,2,1,1)],3,3),
    'bento': ('Бенто разного размера', [(0,0,2,1),(2,0,1,2),(0,1,1,1),(1,1,1,1),(0,2,3,1)],3,3),
    'calendar': ('Календарная сетка', [(x,y,1,1) for y in range(3) for x in range(3) if (x,y)!=(2,2)],3,3),
    'segment_columns': ('Колонки по сегментам', [(x,0,1,3) for x in range(3)],3,3),
    'pinboard': ('Доска с карточками', [(0,0,1,1),(1.1,.15,1,1),(.15,1.2,1,1),(1.25,1.35,1,1)],2.4,2.5),
    'product_collage': ('Коллаж предметов', [(0,0,1.5,1.6),(1.5,.2,1,1),(.3,1.6,2.2,.9)],2.7,2.7),
    'final_banner': ('Сетка и финальный баннер', [(0,0,1,1),(1,0,1,1),(0,1,1,1),(1,1,1,1),(0,2,2,.7)],2,2.7),
    'decision_map': ('Карта решений', [(1,0,1,1),(0,1,1,1),(2,1,1,1),(1,2,1,1)],3,3),
    'metaphor_story': ('Метафора по шагам', [(0,0,1,1),(1,0,1,1),(2,0,1,1),(0,1,3,1)],3,2),
}

# Execution-only staging. These are not headlines, claims, quotes or competitor copy.
PLATE_SCENES = {
    'scene':'An ordinary smartphone or package as the main object in an everyday scene; reserve the top headline band.',
    'phone':'A hand holding a generic unbranded phone with a blank screen; leave a clean central screen area for local bubbles.',
    'native':'A candid everyday photograph with no overlay, no pose of endorsement and no readable screens.',
    'quote':'Warm natural-light everyday portrait with calm negative space to the left.',
    'story':'An atmospheric domestic scene occupying the lower portion; broad quiet area above for paragraphs.',
    'story_card':'An everyday scene with a separate quiet inset reserved for the local text card.',
    'handnote':'A real sheet of blank paper on a desk; preserve its blank flat surface for locally rendered handwriting.',
    'outdoor':'A blank unbranded billboard or held cardboard sign in an ordinary outdoor setting; no other signage.',
    'object':'One tangible object symbolizing information exposure on a simple surface, with a blank reserved text card.',
    'social':'Original synthetic portrait or ordinary scene under a generic locally rendered post frame; no service identity.',
    'meme':'An expressive synthetic adult portrait with empty top space; no quote or testimonial implied.',
    'poster':'A cinematic original portrait or object on a dark background with a clear central text zone.',
    'comic':'Four distinct original illustrated panels in the supplied tile ROIs; text and bubbles are blank.',
    'blur_split':'One everyday scene suitable for a sharp/blur split; no before-after product outcome implied.',
    'mascot':'An original fictional non-brand character; requires a separate product decision before use.',
    'metaphor':'Two distinct physical object states illustrating exposure and protection, without asserting a measured outcome.',
    'hero':'An original synthetic adult and a quiet region reserved for an inset text card.',
    'sticky':'A blank yellow sticky note on a real surface, flat and legible enough for local lettering.',
    'article':'An original documentary photograph on one side and a blank editorial column on the other; no publisher logo.',
    'lesson_layout':'The selected original synthetic hero in the selected scene, positioned outside the supplied text ROI.',
    'grid':'A collage of distinct original objects or scenes, one inside each normalized grid tile; clear gutters, no letters or labels.',
}


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


def build(root=HERE):
    root = Path(root)
    corpus = json.loads((INPUT/'competitor-statics.json').read_text(encoding='utf-8'))
    # Read every input in full; preserve a fingerprint of the exact local source, not a live claim.
    sources = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in INPUT.glob('*') if p.is_file()}
    records = {r['ad_id']: r for r in corpus['records']}
    rows = []
    for line in (INPUT/'competitor-statics.md').read_text(encoding='utf-8').splitlines():
        if not re.match(r'\| F\d\d \|', line): continue
        fields = [x.strip() for x in line.strip('|').split('|')]
        fid, name, composition, slots, visuals, plate, overlay, references = fields
        rows.append(dict(id=fid, name_ru=name.replace('**',''), preview_ru=composition,
                         refs=[dict(ad_id=x, roles=['layout','style']) for x in re.findall(r'\d{12,}', references)]))
    # Same F01–F25 identities as the source. No competitor advertising copy is imported.
    definitions = [
        ('scene','top_headline','sans',True,'SCENE_HEADLINE'),
        ('phone','title_card','sans',True,'CHAT'),
        ('native','top_headline','sans',True,'NATIVE_PHOTO'),
        ('quote','side_column','serif',True,'SCAM_LINE_PHOTO'),
        ('dialog','title_card','sans',False,'SYS_ALERT'),
        ('receipt','letter','mono',False,'DATA_PRICE'),
        ('comparison','two_column_compare','sans',False,'VS_TABLE'),
        ('story','letter','serif',True,'QUOTE_STORY'),
        ('story_card','inset_card','sans',True,'SCENE_HEADLINE'),
        ('handnote','letter','handwritten',True,'HANDNOTE'),
        ('outdoor','held_sign','sans',True,'OOH_MOCKUP'),
        ('object','title_card','mono',True,'METAPHOR'),
        ('quiz','day_list','sans',False,'QUIZ_CARD'),
        ('search','top_headline','sans',False,'SEARCH_UI'),
        ('note','notes_frame','sans',False,'NOTES_APP'),
        ('social','title_card','sans',True,'SOCIAL_POST'),
        ('report','day_list','sans',False,'SCAN_RESULT'),
        ('chat','notes_frame','sans',False,'CHAT'),
        ('meme','top_headline','meme_caps',True,'PAIN_PORTRAIT'),
        ('poster','center_overlay','condensed',True,'POSTER'),
        ('diagram','timeline_list','sans',False,'ICEBERG'),
        ('comic','top_headline','sans',True,'COMIC_4PANEL'),
        ('offer','day_list','sans',False,'OBJECTION'),
        ('blur_split','two_column_compare','sans',True,'BEFORE_AFTER'),
        ('mascot','top_headline','sans',True,'MASCOT'),
    ]
    extras = [
        ('Экран звонка без системного бренда','call','title_card','sans',False,'CALL_SCREEN'),
        ('Крупный типографический хук','headline','center_overlay','sans',False,'POSTER'),
        ('Источник и следствие','metaphor','two_column_compare','sans',True,'PROBLEM_SOLUTION'),
        ('Чек-лист проверки','checklist','day_list','sans',False,'CHECKLIST'),
        ('Сравнение подходов без цены','comparison','two_column_compare','sans',False,'VS_TABLE'),
        ('Сообщение как экспонат','sms','title_card','sans',False,'NOTIF'),
        ('Герой с текстовой врезкой','hero','inset_card','sans',True,'PERSON_HEAD'),
        ('Обобщённый чат-помощник','assistant_chat','notes_frame','sans',False,'CHAT'),
        ('Интерфейс в рамке телефона','app_phone','title_card','sans',False,'APP_SCREENS'),
        ('Рейтинг приложения из банка фактов','rating','title_card','sans',False,'REVIEW'),
        ('Бейдж доверия из банка фактов','badge','title_card','sans',False,'AUTHORITY_BADGES'),
        ('Шаги процесса','process','timeline_list','sans',False,'EXPLAINER_ICONS'),
        ('Профиль данных без личных сведений','dossier','day_list','mono',False,'DOSSIER'),
        ('Стикер на поверхности','sticky','title_card','handwritten',True,'HANDNOTE'),
        ('Экран воронки в рамке','funnel_frame','notes_frame','sans',False,'QUIZ_CARD'),
        ('Уведомление продукта','push','title_card','sans',False,'SYS_ALERT'),
        ('Редакционная статья без издателя','article','editorial_split','serif',True,'NATIVE_ARTICLE'),
    ]
    for name, *definition in extras:
        rows.append(dict(id=f'F{len(rows)+1:02}', name_ru=name, preview_ru=name, refs=[]))
        definitions.append(tuple(definition))
    for key, (name, box, decoration) in LAYOUTS.items():
        rows.append(dict(id=f'F{len(rows)+1:02}', name_ru='Герой и текст: '+name.lower(), preview_ru=name+'; лицо вне зоны текста.', refs=[], lesson='L1', lesson_layout=key))
        definitions.append(('lesson_layout',key,'sans',True,'PERSON_HEAD'))
    for key,(name,tiles,cols,count) in GRIDS.items():
        rows.append(dict(id=f'F{len(rows)+1:02}',name_ru=name,preview_ru=name+'; подписи локально.',refs=[],lesson='L3',grid_layout=key))
        definitions.append(('grid','top_headline','sans',True,'COMIC_4PANEL'))
    for row, (family, layout, typography, model_plate, corpus_format) in zip(rows, definitions):
        fid=row['id']; local=not model_plate
        if not row['refs'] and not row.get('lesson'):
            refs=sorted((r for r in records.values() if r['is_static'] and r['format']==corpus_format),key=lambda r:(-(r['days_running'] or 0),r['best_rank'] or 999,r['ad_id']))[:3]
            row['refs']=[dict(ad_id=r['ad_id'],roles=['layout','style']) for r in refs]
        evidence=[records[r['ad_id']] for r in row['refs'] if r['ad_id'] in records]
        signal=dict(as_of=corpus['generated'],days_running=max((r['days_running'] or 0 for r in evidence),default=0),
                    best_rank=min((r['best_rank'] for r in evidence if r['best_rank'] is not None),default=None),
                    kind='survivorship_not_cpa', records=[{k:r[k] for k in ('ad_id','days_running','best_rank','market_note','maybe_video_frame','n_ads_same_image')} for r in evidence])
        risk=[]
        if fid in ('F05','F26','F41'): risk.append('system_ui_requires_max')
        if fid in ('F06','F07','F23'): risk.append('price_requires_max')
        if fid=='F25': risk.append('mascot_requires_max')
        if family in ('rating','badge'): risk.append('verified_fact_required')
        status='needs_max_decision' if risk and risk!=['verified_fact_required'] else 'active'
        font=FONTS[typography]; exists=(root/'assets/fonts'/font[1]).is_file() and (root/'assets/fonts'/(font[2] or 'OFL.txt')).is_file()
        if not exists and status=='active': status='needs_font'
        box=LAYOUTS[layout][1]
        # Every copy role is rendered once; body remains a single bank/concept string/list.
        zones=[dict(id='text',box=box,purpose='empty_text'),dict(id='cta',box=[.08,.86,.84,.085],purpose='empty_text')]
        if family=='native':zones=[]
        slots=[] if family=='native' else [dict(role='hook',lines=5,max_chars=240,source='hook_bank',zone='text'),
                  dict(role='body',lines=12,max_chars=650,source='concept_or_factory_gate',zone='text',optional=True),
                  dict(role='cta',lines=2,max_chars=90,source='concept_or_factory_gate',zone='cta',optional=True)]
        if SK.FAMILY.get(family) in SK.STRUCTURED_SKINS:
            slots[1].update(optional=False,min_items=2)
        row.update(family=family,funnel='w2a' if family in ('app_phone','rating','badge','push') else 'both',awareness=['UA','PA','SA','PrA','MA'],
                   ratios=['1:1','4:5','9:16'],zones=zones,text_slots=slots,corpus_format=corpus_format,
                   plate=dict(required=model_plate,scene=PLATE_SCENES.get(family,'Fully local geometry; no model plate.'),empty_zones=[z['id'] for z in zones],
                              instruction='Original scene without readable text, numbers, logos or watermarks. Reserve all normalized text ROIs; no face or hands within them.'),
                   overlay=dict(template=f'static_formats/{fid}.html',layout=layout,typography=typography,renderer='anim_still',
                                elements=[family,'bank_hook','bank_body','bank_cta'] if slots else [],generic_ui=True,visible_disclosure=''),
                   signal=signal,risk=risk,status=status,font_status='ready' if exists else 'needs_font',
                   grid_tiles=[])
        if row.get('grid_layout'):
            _,tiles,cols,count=GRIDS[row['grid_layout']]
            row['grid_tiles']=[[round(.05+x/cols*.9,4),round(.35+y/count*.46,4),round(w/cols*.9-.015,4),round(h/count*.46-.015,4)] for x,y,w,h in tiles]
        if family=='comic':row['grid_tiles']=[[.05,.37,.44,.21],[.51,.37,.44,.21],[.05,.60,.44,.21],[.51,.60,.44,.21]]
        if family=='receipt':row['factual_categories']=[dict(text=t,source='presets/brief.txt:3') for t in ('name','phone number','address')]
        if family in ('rating','badge'):row['required_fact_type']=family
        css=f'/* {fid}: {row["name_ru"]} */\n:root{{--format-seed:{int(fid[1:])};}}\n'
        css+=('.plate.split-blur{display:block;filter:blur(16px)}' if family=='blur_split' else '')
        (root/'presets/static_formats').mkdir(parents=True,exist_ok=True)
        (root/'presets/static_formats'/f'{fid}.html').write_text('<!doctype html><html lang="en"><head><meta charset="utf-8"><style>{{BASE_CSS}}\n'+css+'</style></head><body data-family="'+family+'" data-layout="{{LAYOUT}}">{{PLATE}}{{DECORATION}}{{CONTENT}}<script>{{FIT_SCRIPT}}</script></body></html>\n',encoding='utf-8')
    write(root/'presets/static_formats.json',dict(schema_version=1,source_hashes=sources,formats=rows))
    previous=json.loads((root/'presets/static_execution.json').read_text(encoding='utf-8')) if (root/'presets/static_execution.json').exists() else {}
    write(root/'presets/static_execution.json',dict(schema_version=1,novelty_min=1,min_pairwise_distance=3,own_share=.7,verified_facts=previous.get('verified_facts',{}),
          text_layouts={k:dict(id=k,name_ru=v[0],box=v[1],decoration=v[2]) for k,v in LAYOUTS.items()},
          typography={k:dict(id=k,name_ru=v[0],file=v[1],license=v[2] or 'OFL.txt',css=v[3],fallback='sans') for k,v in FONTS.items()}))
    styles=json.loads((root/'presets/styles.json').read_text(encoding='utf-8'))
    for key,(label,prompt,medium) in STYLES.items():styles[key]=dict(id=key,label=label,label_ru=label,prompt=prompt,default_model='gpt_image_2_5',medium=medium,static_execution_only=True)
    write(root/'presets/styles.json',styles)
    concepts=json.loads((root/'presets/concepts.json').read_text(encoding='utf-8'))
    for c in concepts.get('concepts',[]) if isinstance(concepts,dict) else concepts:
        if c.get('casting_presets') or c.get('editorial_variants'):
            c['visual_variants']=[dict(format=fid,text_layout=lay,render_style=style,typography=font) for fid,lay,style,font in
                                 [('F43','side_column','iphone_ugc','sans'),('F45','bottom_band','bw_photo','serif'),('F47','title_card','paper_cut','condensed'),('F48','highlight_strips','pop_collage','meme_caps')]]
    write(root/'presets/concepts.json',concepts)
    return rows


if __name__=='__main__':
    print(len(build()), 'formats imported; no generation')
