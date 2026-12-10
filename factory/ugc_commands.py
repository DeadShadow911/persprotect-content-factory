"""CLI for reference dependencies and local post-production of a UGC assembly."""
from core import read_json, write_json
from ugc_refs import local_path
from lesson_models import digest

IMAGE_ACTIONS=('reference-plan','reference-status','reference-qa','reference-approve','reference-derive','reference-batch','reference-export')
POST_ACTIONS=('post-start','post-stems','post-voice','post-translate-export','post-translate-import','post-music','post-subtitles')


def run(a):
    def read(path): return read_json(local_path(path))
    data=read(a.file) if a.file else None
    spec=read(a.spec) if a.spec else {}
    out=local_path(a.out)
    if a.action in IMAGE_ACTIONS:
        import ugc_images as I
        assets=(read(a.assets) or {}) if a.assets else {}
        if a.action=='reference-plan': result=I.plan(data,spec,a.model)
        elif a.action=='reference-status': return I.coordinate(data,assets)
        elif a.action=='reference-qa':
            node=next(n for n in data['nodes'] if n['id']==a.node)
            result=I.qa_asset(node,a.image,read(a.facts),panels=read(a.panels) if a.panels else None)
        elif a.action=='reference-approve':
            result=I.import_asset(data,assets,a.node,a.image,a.qa,read(a.decision))
            write_json(local_path(a.assets),result)
            return dict(assets_file=str(local_path(a.assets)),status=I.coordinate(data,result)['status'])
        elif a.action=='reference-derive': return I.derive(data,assets,a.node,a.dest)
        elif a.action=='reference-batch': return I.generation_batch(data,assets,a.node,out,a.state,spec.get('request_review'))
        else:
            result=I.export_manifest(data,assets,a.dest)
            return dict(path=str(local_path(a.dest)),assets=len(result['assets']))
    elif a.action=='examples':
        from ugc_examples import inventory
        result=inventory(data)
    else:
        import ugc_post as P
        if a.action=='post-start': result=P.begin(data,out)
        elif a.action=='post-stems': result=P.import_stems(spec['source'],spec['speech'],spec['background'],read(spec['background_asr']),out/'pcm')
        elif a.action=='post-voice':
            stems=spec.get('stems')
            if stems: stems=dict(stems,background_asr=read(stems['background_asr']))
            result=P.replace_voice(data,spec['voice'],read(spec['source_asr']),read(spec['voice_asr']),spec['approval'],out,stems)
        elif a.action=='post-translate-export':
            result=P.translation_export(data,spec,out)
            write_json(out/('pending-translation-'+result['sha256'][:12]+'.json'),result['pending_session'])
        elif a.action=='post-translate-import': result=P.translation_import(data,read(spec['export']),spec['imports'],out)
        elif a.action=='post-music': result=P.add_music(data,spec['music'],spec['approval'],out)
        else: result=P.subtitles(data,read(spec['asr']),spec['approval'],out)
    target=out/('UGC-'+a.action+'-'+digest(result)[:12]+'.json')
    write_json(target,result)
    return dict(result,path=str(target))


def register(sub,common,handler):
    for action in (*IMAGE_ACTIONS,*POST_ACTIONS,'examples'):
        p=sub.add_parser(action,help='UGC '+action+'; local files, no external service calls')
        common(p); p.set_defaults(fn=handler)
        p.add_argument('--file',required=action not in ('post-stems','examples'),help='story-card / reference-plan / assembly / post session JSON')
        p.add_argument('--spec',help='exact operation JSON; UTF-8 including Windows BOM')
        if action in IMAGE_ACTIONS:
            p.add_argument('--assets',required=action=='reference-approve',help='approved assets JSON; missing file starts an empty set')
        if action=='reference-plan': p.add_argument('--model',default='chatgpt_imagegen',choices=['chatgpt_imagegen','nano_banana_pro'],help='subscription 0 credits; paid alternative still needs review, quote and consent')
        if action in ('reference-qa','reference-approve','reference-derive','reference-batch'):
            p.add_argument('--node',required=True,help='exact dependency node ID')
        if action in ('reference-qa','reference-approve'): p.add_argument('--image',required=True,help='real local image')
        if action=='reference-qa':
            p.add_argument('--facts',required=True,help='JSON {sha256,facts}; enum observations only')
            p.add_argument('--panels',help='explicit six-panel pixel boxes; otherwise use builder layout')
        if action=='reference-approve':
            p.add_argument('--qa',required=True,help='PASS artifact from reference-qa')
            p.add_argument('--decision',required=True,help='human SHA decision JSON; not technical PASS')
        if action in ('reference-export','reference-derive'): p.add_argument('--dest',required=True,help='local manifest JSON / cropped PNG output')
