"""Lesson-media inventory: filenames/descriptions alone never count as viewing."""
from lesson_models import sha
from ugc_refs import local_path

SOURCE='../AI generation/ai-kreativ-challenge/urok-8/lesson.md'


def inventory(viewed=None):
    names=[('reference-'+str(i),'video',None) for i in range(1,13)]
    names += [('image-'+n,'image',n+'.png') for n in ['Links','Char_1','Product_1','Char_2','Product_2','Char_3','Product_3']]
    names += [('result-'+n,'video',n+'.mp4') for n in ['vid_1','vid_3','vid_2','veoStory_2','veoStory_2-English_1']]
    rows={i:dict(id=i,kind=k,filename=n,source=SOURCE,status='unavailable',reason='Медиа не скачаны и не просмотрены.') for i,k,n in names}
    for record in viewed or []:
        if record.get('id') not in rows: raise ValueError('unknown lesson example')
        file=local_path(record['file'])
        if (not file.is_file() or sha(file)!=record.get('sha256') or record.get('reviewer') not in ('human','max')
                or not record.get('evidence') or not record.get('observations') or record.get('source')!=SOURCE):
            raise ValueError('actual file and SHA-bound viewing evidence required')
        kind=rows[record['id']]['kind']
        if kind=='image':
            from imagecheck import verify_image
            if not verify_image(file)['ok']: raise ValueError('decoded image required')
        else:
            from vif_edit import probe
            if not probe(file).get('video'): raise ValueError('real video required')
        rows[record['id']].update(record,status='viewed',reason=None,identity_use='forbidden; analysis only')
    return dict(status='partial',items=list(rows.values()),viewed=sum(r['status']=='viewed' for r in rows.values()))
