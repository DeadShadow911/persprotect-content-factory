"""Versioned composition, capability and semantic policies. No I/O effects."""
import re

from anim_compile import Refusal, RATIOS, UI_TEMPLATES, digest, profiles, template

# BRIEF-30 opt-in UI layouts of legacy templates (never offered to a legacy base by rotation).
UI_LAYOUTS = (('A02', 'photo_scenario'), ('A04', 'message'))


def layers(tmpl, ratio, cp, formula, art, layout, timing, duration, motion):
    tid = tmpl['id']
    layout = layout or tmpl['default_layout']
    if layout not in tmpl['layout_variants']:
        raise Refusal('incompatible_layout', tid + '/' + str(layout))
    if ratio not in tmpl.get('layout_ratios',{}).get(layout,tmpl['ratios']):
        raise Refusal('capacity',tid+'/'+layout+'/'+ratio+' is not supported at approved text sizes')
    if ratio not in tmpl['ratios'] or formula not in tmpl['role_map']:
        raise Refusal('incompatible_cell', tid + '/' + ratio + '/' + formula)
    if tid in UI_TEMPLATES or (tid, layout) in UI_LAYOUTS:
        return ui_layers(tmpl, ratio, cp, formula, art, layout, timing, duration, motion)
    if tid in ('A04', 'A06') and not art and layout != 'text_only':
        raise Refusal('missing_surface', tid + '/' + ratio)
    if layout=='text_only' and art:
        raise Refusal('incompatible_layout','text_only needs a separate no-art pack')
    requirement=tmpl.get('art_requirements',{}).get(layout)
    if requirement:
        from anim_art import record
        if not art or record(art['art_id'])['kind']!=requirement['kind']:
            raise Refusal('missing_'+('hero' if requirement['kind']=='hero' else 'art'),layout)
    roles = [r for r in tmpl['role_map'][formula] if r in cp]
    if tid in ('A05', 'A10'):
        if formula != 'PAS' or not all(r in cp for r in ('mechanism', 'offer')):
            raise Refusal('semantic_roles')
        if 'proof' in roles and not tmpl.get('service_proof', {}).get(cp['proof']):
            raise Refusal('semantic_proof', 'proof must be a registered service re-check')
        if len(roles) < 3:
            raise Refusal('missing_role', 'three approved nodes/tiles required')
    if tid == 'A13' and (formula != 'PAS' or not tmpl.get('panel_semantics', {}).get(cp.get('problem'))):
        raise Refusal('panel_semantics', 'blocking label needs approved blocking problem')
    w, h = RATIOS[ratio]
    top = {'9:16':320, '4:5':140, '1:1':100}[ratio]
    bottom = {'9:16':1556, '4:5':1230, '1:1':988}[ratio]
    out=[]
    def add(iid, typ, box, ref=None, group='overlay', **extra):
        out.append(dict(id=iid, type=typ, group=group, bbox=box, z=len(out),
                        copy_ref=ref, motion={'preset':'none'}, **extra))
        return out[-1]
    add('background','shape',[0,0,w,h],group='world')
    if tid=='L0':
        add('source','image',[0,0,w,h],group='world')
        return out
    sg = 'surface:'+art['art_id'] if art and tid in ('A04','A06') else 'world'
    hero_layout=layout in ('hero_fullbleed','hero_editorial_overlay','hero_top_band')
    photo=layout=='photo_band' or layout in ('hero_split','photo_editorial','photo_sidebar') or hero_layout
    if art and not photo:
        ib=[0,300,w,770] if tid=='A06' and ratio=='9:16' else [0,0,w,h]
        if tid=='A04':
            from anim_art import record
            item=record(art['art_id']);iw,ih=item['size'];nx,ny,nw,nh=item['surface_norm']
            maxw,maxh=(760,940) if ratio=='9:16' else (760,850) if ratio=='4:5' else (760,620)
            sc=min(maxw/(nw*iw),maxh/(nh*ih));surface_y={'9:16':410,'4:5':240,'1:1':250}[ratio]
            ib=[(w-nw*iw*sc)/2-nx*iw*sc,surface_y-ny*ih*sc,iw*sc,ih*sc]
        add('art','image',ib,
            group=sg,art_id=art['art_id'],sha256=art['sha256'])
    label_refs=[r for r in cp if r.startswith('label_')]
    cta_y=bottom-len(label_refs)*62-112
    band=ratio!='1:1' and not (tid=='A06' and art)
    if band:
        add('kicker','label',[110,top,420,60],'kicker','labels',content_width=True)
        add('wordmark','label',[704,top,266,60],'ui_wordmark','labels')
    hook_y=top+65 if band else top
    hook_h={'9:16':280,'4:5':210,'1:1':190}[ratio]
    surface=art and tid in ('A04','A06')
    if surface:
        from anim_art import surface_box
        ib=next(l['bbox'] for l in out if l['id']=='art')
        x,y,sw,sh=surface_box(art,w,h,ib)
        add('hook','text',[x+40,y+50,sw-80,min(370,sh*(.53 if tid=='A06' else .43))],
            'hook',sg,surface=True)
        if tid=='A04':
            add('body_0','text',[x+40,y+sh*.53,sw-80,sh*.19],roles[0],sg,surface=True)
            add('cta','cta',[x+40,y+sh*.79,sw-80,max(132,sh*.12)],'cta',sg,surface=True)
    else:
        add('hook','text',[110,hook_y,860,hook_h],'hook',dynamic_height=True,
            marker_rule=tmpl.get('marker_rule'))
    y=hook_y+hook_h+32
    end=cta_y-24
    if hero_layout:
        from anim_art import record,hero_mapping
        item=record(art['art_id'])
        zone=[0,0,w,{'9:16':1000,'4:5':730,'1:1':590}[ratio]] if layout=='hero_top_band' else [0,0,w,h]
        crop=hero_mapping(item,zone,layout)
        add('art','image',zone,group='world',art_id=art['art_id'],sha256=art['sha256'],hero_crop=crop)
        # Put the image below existing hook/masthead layers, local opaque scrims only.
        out[-1]['z']=1
        for l in out:
            if l['copy_ref']:l['z']+=3
        hook=next(l for l in out if l['id']=='hook');hook['local_scrim']=True;hook['marker_rule']=None
        hook.pop('dynamic_height',None)
        if layout=='hero_fullbleed':
            y={'9:16':720,'4:5':470,'1:1':320}[ratio]
        elif layout=='hero_top_band':y=zone[3]+24
        else:y={'9:16':1044,'4:5':790,'1:1':660}[ratio]
    if photo and not hero_layout:
        from anim_art import record
        item=record(art['art_id'])
        roi=read_photo_roi(item,layout)
        ph=({'A05':300,'A10':330,'A14':320}.get(tid,240)) if ratio=='9:16' else 220
        split=layout in ('hero_split','photo_sidebar')
        ib=[650,y,320,end-y] if layout=='hero_split' else [110,y,320,end-y] if split else [110,y,860,ph]
        add('art','image',ib,group='overlay',art_id=art['art_id'],sha256=art['sha256'],
            crop_norm=roi,flow=True,photo_band=True,hero_contain=item['kind']=='hero')
        if not split:y+=ph+(8 if tid=='A10' else 24)
    content=[]
    def blocks(prefix, refs, boxes, typ='card', icons=None):
        for i,(r,b) in enumerate(zip(refs,boxes)):
            l=add(f'{prefix}_{i}',typ,b,r,flow=True)
            if icons:l['icon']=icons[i]
            content.append(l)
    if tid=='A03':
        step=(end-y)/len(roles)
        blocks('row',roles,[[110,y+i*step,860,step-10] for i in range(len(roles))],
               'list_item' if layout=='list' else 'card')
        if layout=='list':
            for i,l in enumerate(content):
                add(f'number_{i}','label',[134,l['bbox'][1]+(l['bbox'][3]-64)/2,64,64],
                    f'ui_number_{i}',ocr='structural',flow=True)
    elif tid=='A02':
        card_h=200 if ratio=='9:16' else 150
        add('notification','card',[110,y,860,card_h],'ui_notification',flow=True,icon='phone')
        refs=['sub'] if layout=='plain_sub' else ['mechanism','offer'] if formula=='PAS' else roles[-2:]
        yy=y+card_h+24;step=(end-yy)/len(refs)
        blocks('body',refs,[[110,yy+i*step,860,step-12] for i in range(len(refs))])
    elif tid=='A13':
        columns=layout=='columns'
        step=(end-y)/2
        for i,r in enumerate(roles[:2]):
            xx=110+i*444 if columns else 110; yy=y if columns else y+i*step
            bw=416 if columns else 860;bh=end-y if columns else step-16
            panel=add(f'panel_{i}','card',[xx,yy,bw,bh],r,flow=True,panel_theme='light' if i==0 else 'ink')
            panel['inset_top']=150 if columns else 88
            add(f'panel_label_{i}','label',[xx+24,yy+16,bw-48,120 if columns else 64],
                'ui_'+('blocking' if i==0 else 'requests'),flow=True,panel_theme=panel['panel_theme'])
            content.append(panel)
    elif tid in ('A05','A10'):
        grid=(tid=='A05' and layout in ('map','serpentine') and ratio!='9:16') or (tid=='A10' and layout=='two_plus_one')
        if grid:
            cw=416;ch=(end-y-28)/2
            boxes=[[110+(i%2)*444,y+(i//2)*(ch+28),cw,ch] for i in range(len(roles))]
            if tid=='A10':boxes[2]=[110,y+ch+28,860,ch]
        else:
            gap=36 if ratio=='9:16' else 18;ch=(end-y-gap*(len(roles)-1))/len(roles)
            snake=tid=='A05' and layout in ('map','serpentine')
            boxes=[[110+(116*(i%2) if snake else 0),y+i*(ch+gap),744 if snake else 860,ch] for i in range(len(roles))]
        blocks('node' if tid=='A05' else 'tile',roles,boxes,'card',
               ['phone','list','form','refresh'] if tid=='A05' else ['search','form','refresh'])
        if layout=='photo_band':
            for l in content:
                l.update(compact_card=True,content_height=True,content_padding=16,content_gap=8)
                if tid=='A10':l['bbox'][0]=100;l['bbox'][2]=880;l['card_padding']=7
        if tid=='A05':
            numbered=layout in ('numbered_stack','serpentine')
            for i,l in enumerate(content):
                l['icon_px']=88
                if layout=='photo_band':
                    l.pop('icon',None);l['content_height']=True;l['content_padding']=16
                if numbered:
                    l.pop('icon',None);l['inset_left']=176
                    add(f'number_{i}','label',[l['bbox'][0]+16,l['bbox'][1]+(l['bbox'][3]-144)/2,144,144],
                        f'ui_number_{i}',ocr='structural',structural_style='margin',font_px=96 if ratio=='1:1' else 104,flow=True)
            for i,l in enumerate(content[:-1]):
                if layout=='photo_band':continue
                # Decorative own SVG, never a completed-status glyph.
                bx,by,bw,bh=l['bbox'];nx,ny,_,_=content[i+1]['bbox']
                if grid and i%2==0:
                    box=[bx+bw+4,by+bh/2-10,20,20];icon='arrow_right'
                elif grid:
                    # Row-major transfer: upper-right -> lower-left, with a
                    # routed connector in the horizontal gutter.
                    box=[312,by+bh+2,456,24];icon='row_turn'
                elif layout in ('map','serpentine'):
                    box=[780 if i%2==0 else 166,by+bh+2,80,32];icon='elbow_right' if i%2==0 else 'elbow_left'
                else:box=[520,by+bh+2,40,32];icon='arrow_down'
                add(f'connector_{i}','decoration',box,icon=icon,flow=True)
        else:
            for i,l in enumerate(content):
                l['icon_px']=128;l['safe_spans']=['re-check']
                if layout=='photo_band':l['icon_px']=80;l['content_height']=True;l['content_padding']=14
                if layout=='two_plus_one' and i<2:l['icon_above']=True
    elif tid=='A14':
        step=(end-y)/len(roles)
        sidebar=layout=='sidebar';paper=layout=='paper_editorial'
        boxes=[[470 if layout=='photo_sidebar' else 294 if (sidebar or paper) and i>0 else 110,y+i*step,
                500 if layout=='photo_sidebar' else 676 if (sidebar or paper) and i>0 else 860,step-24]
               for i in range(len(roles))]
        blocks('editorial',roles,boxes,'editorial')
        if hero_layout:
            for l in content:
                l.update(content_height=True,content_padding=16,content_gap=12,editorial_compact=True,local_scrim=True)
                if l['copy_ref']=='problem':l['panel_theme']='ink'
        if sidebar or paper:
            for i,l in enumerate(content[1:]):
                add(f'number_{i}','label',[110,l['bbox'][1]+12,144,160],f'ui_number_{i}',
                    ocr='structural',structural_style='margin',font_px=112,flow=True,parent_id=l['id'])
            add('rule','decoration',[270,y+step,3,end-y-step],editorial_rule=True,flow=True)
        if paper:
            out[0]['paper_grain']=True
            content[0]['panel_theme']='ink';content[0]['ink_band']=True
            for l in content:l['content_height']=True
        if layout=='photo_band':
            for l in content:l['content_height']=True;l['content_padding']=20;l['editorial_compact']=True
    elif tid in ('A01','A04','A06') and not (tid=='A04' and surface):
        yy=max(y,cta_y-len(roles)*146-18) if surface else y
        step=(end-yy)/len(roles)
        blocks('body',roles,[[110,yy+i*step,500 if layout=='hero_split' else 860,step-10] for i in range(len(roles))])
        if layout=='hero_fullbleed':
            for l in content:l.update(bbox=[110,y,500,160],content_height=True,content_padding=16,content_gap=24,local_scrim=True,hero_body=True)
    if not (tid=='A04' and surface):add('cta','cta',[110,cta_y,860,100],'cta')
    for i,r in enumerate(label_refs):
        add(r,'label',[110,bottom-len(label_refs)*62+i*62,860,64],r,'labels',content_width=True,
            honesty_chip=True,font_px=44)
    timing_data=profiles()['timing_profile'][timing]
    order=[l['id'] for l in content]
    ats=[timing_data['highlight_first_s']+i*timing_data['step_s'] for i in range(len(order))]
    for i,l in enumerate(content):
        if tid in ('A03','A05','A10','A13'):
            l['motion']=dict(preset='sequential_highlight',order=order,at_s=ats,fade_s=.3,retain=True)
            l['reveal_at_s']=0 if timing_data['overview'] or tid=='A10' else timing_data['first_s']+i*timing_data['step_s']
            l['highlight_retain']=False
        elif not timing_data['overview']:
            l['motion']=dict(preset='text_slide',at_s=timing_data['first_s']+i*timing_data['step_s'],offset_px=20)
        if motion and motion['preset'] in ('pop','slide'):
            l['motion']=dict(preset='text_pop' if motion['preset']=='pop' else 'text_slide',at_s=max(.1,l.get('reveal_at_s',timing_data['first_s'])))
            if motion['preset']=='slide':l['motion']['offset_px']=20
    for l in out:
        if l.get('ocr')=='structural':
            parent=next((c for c in content if c['id']==l.get('parent_id')),None) or content[int(l['id'].split('_')[-1])]
            l['motion']=dict(parent['motion'])
            if parent['motion']['preset']=='sequential_highlight':
                l['motion']['order']=[f'number_{i}' for i in range(len(content))]
            l['reveal_at_s']=parent.get('reveal_at_s',0)
    if hero_layout and timing!='overview':
        for i,l in enumerate(content):l['motion']=dict(preset='text_slide',at_s=.5+i*2,offset_px=20)
    if timing_data.get('cta_at_s') is not None:
        next(l for l in out if l['id']=='cta')['motion']=dict(preset='text_pop',at_s=timing_data['cta_at_s'])
    return out


def ui_layers(tmpl, ratio, cp, formula, art, layout, timing, duration, motion):
    """Opt-in UI compositions. All glyphs reference gated copy; bars are shapes."""
    if tmpl['id'] == 'A17':
        return board_layers(tmpl, ratio, cp, formula, art, layout, timing, duration, motion)
    if tmpl['id'] in UI_TEMPLATES or layout == 'message':
        return native_ui_layers(tmpl, ratio, cp, formula, art, layout, timing, duration, motion)
    from anim_art import record, surface_box, hero_mapping
    tid = tmpl['id']; w, h = RATIOS[ratio]
    top, bottom = (320, 1556) if ratio == '9:16' else (140, 1230)
    requirement = tmpl.get('art_requirements', {}).get(layout)
    item = record(art['art_id']) if art else None
    if requirement and not requirement.get('optional') and not item:
        raise Refusal('missing_surface' if requirement['kind']=='surface' else 'missing_art', tid+'/'+layout)
    if item and (not requirement or item['kind'] not in requirement.get('kinds', [requirement['kind']])
                 or ('art_ids' in requirement and item['art_id'] not in requirement['art_ids'])):
        # flat/dark/paper-without-art take no carrier; a locked art never relabels them.
        raise Refusal('incompatible_art', layout)
    refs = tmpl.get('layout_role_maps', {}).get(layout, tmpl['role_map'])[formula]
    if any(r not in cp for r in refs):
        raise Refusal('missing_role', refs)
    labels = [r for r in cp if r.startswith('label_')]
    out = []
    def add(iid, typ, box, ref=None, group='overlay', **extra):
        out.append(dict(id=iid, type=typ, group=group, bbox=box, z=len(out), copy_ref=ref,
                        motion={'preset':'none'}, **extra))
        return out[-1]
    dark = layout in ('dark', 'photo_scenario')
    add('background', 'shape', [0,0,w,h], group='world', panel_theme='ink' if dark else 'light',
        **({'paper_grain': True} if layout == 'paper' and not item else {}))
    if layout == 'photo_scenario':
        extra = {'hero_crop':hero_mapping(item, [0,0,w,h], layout)} if item['kind']=='hero' else {}
        add('art','image',[0,0,w,h],group='world',art_id=art['art_id'],sha256=art['sha256'],**extra)
        add('photo_scrim','shape',[0,0,w,h],group='world',photo_scrim=True)
    add('wordmark','label',[704,top,266,50],'ui_wordmark','labels')
    hy = top+62; hh = 250 if ratio=='9:16' and layout!='message' else 220
    hook=add('hook','text',[110,hy,860,hh],'hook',local_scrim=layout=='photo_scenario')
    cy = bottom-len(labels)*62-112
    add('cta','cta',[110,cy,860,100],'cta')
    for i,ref in enumerate(labels):
        add(ref,'label',[110,bottom-len(labels)*62+i*62,860,60],ref,'labels',honesty_chip=True,font_px=44,content_width=True)
    start = hy+hh+20
    body_h = 176 if tid in ('A15','A04') else 136
    body_y = cy-body_h-20
    content = []
    if layout=='photo_scenario':
        # A single question and conditional line, with no notification UI. The
        # opaque line box hugs its text (content_height), like hero overlays.
        content.append(add('scenario_line','text',[110,start+24,860,body_y+body_h-start-24],'sub',local_scrim=True,
                           content_height=True,content_padding=24))
    else:
        region = [110,start,860,body_y-start-20]
        sg = 'surface:'+art['art_id'] if item else 'overlay'
        if item:
            # BRIEF-30 carrier fix: the registered photo is full-bleed (cover), as in
            # every photo layout; the card sits on the registered blank surface where
            # it meets the free band between hook and body line (16 px inset), so the
            # art is never shrunk into a floating thumbnail with canvas margins.
            add('art','image',[0,0,w,h],group=sg,art_id=art['art_id'],sha256=art['sha256'])
            sx,sy,sw,sh=surface_box(art,w,h,[0,0,w,h])
            x0,y0=max(sx+16,region[0]),max(sy+16,region[1])
            x1,y1=min(sx+sw-16,region[0]+region[2]),min(sy+sh-16,region[1]+region[3])
            card_box=[x0,y0,max(0,x1-x0),max(0,y1-y0)]
        else:
            card_box=region
        x,y,bw,bh=card_box
        if bw < 220 or bh < 270:
            raise Refusal('capacity',tid+'/'+layout+' carrier too small')
        theme='ink' if layout=='dark' else 'light'
        add('note_card','shape',card_box,group=sg,panel_theme=theme,note_card=True)
        def text(iid,box,ref,**extra):
            return add(iid,'text',box,ref,sg,surface=bool(item),font_px=46,panel_theme=theme,**extra)
        if tid=='A15':
            text('record_title',[x+24,y+12,bw-48,112],'ui_title')
            step=(bh-144)/3
            for i,ref in enumerate(('ui_field_name','ui_field_phone','ui_field_address')):
                text('field_'+str(i),[x+24,y+136+i*step,min(220,bw-96),step-8],ref)
                bx=x+min(250,bw*.68)
                add('mask_'+str(i),'shape',[bx,y+136+i*step+(step-32)/2,max(24,x+bw-24-bx),32],group=sg,mask_bar=True)
        elif tid=='A16':
            step=(bh-32)/3
            for i,ref in enumerate(refs):
                add('bullet_'+str(i),'shape',[x+28,y+16+i*step+(step-18)/2,18,18],group=sg,neutral_bullet=True,panel_theme=theme)
                content.append(text('item_'+str(i),[x+64,y+16+i*step,bw-88,step-8],ref))
        else:
            # The sender and bubble live on the registered phone-screen surface;
            # hook, scope and ad CTA are outside the phone.
            text('sender',[x+24,y+20,bw-48,116],'sender')
            content.append(text('message',[x+24,y+152,bw-48,bh-176],'message',message_bubble=True))
        # Over a photo the body line gets the same opaque local scrim as hero overlays.
        content.append(add('body_line','text',[110,body_y,860,body_h],'sub',
                           **({'local_scrim':True,'content_height':True,'content_padding':16} if item else {})))
    # Hyphenated words never break at the hyphen (same `safe_spans` mechanism as
    # A10's re-check): a split word would belong to two DOM lines and make the
    # spatial OCR check fail on correct pixels. Only [A-Za-z]+(-[A-Za-z]+)+ tokens.
    for l in out:
        if l['copy_ref'] and l['type'] in ('text','cta'):
            spans=sorted(set(re.findall(r'[A-Za-z]+(?:-[A-Za-z]+)+',cp[l['copy_ref']])),key=lambda x:(-len(x),x))
            if spans:l['safe_spans']=spans
    data=profiles()['timing_profile'][timing]
    for i,l in enumerate(content):
        if not data['overview'] or (motion and motion['preset'] in ('pop','slide')):
            l['motion']=dict(preset='text_pop' if motion and motion['preset']=='pop' else 'text_slide',at_s=data['first_s']+i*data['step_s'])
            if l['motion']['preset']=='text_slide':l['motion']['offset_px']=20
    if data.get('cta_at_s') is not None:
        next(l for l in out if l['id']=='cta')['motion']=dict(preset='text_pop',at_s=data['cta_at_s'])
    # Large physical carriers may extend outside their text rectangle; always
    # keep every overlay above the art, with the plain note beneath its glyphs.
    for l in out:
        if l['id']=='art':l['z']=1
        elif l['id']=='photo_scrim':l['z']=2
        elif l.get('note_card'):l['z']=3
        elif l['id']!='background':l['z']+=10
    return out


def native_ui_layers(tmpl, ratio, cp, formula, art, layout, timing, duration, motion):
    """BRIEF-31: one material per carrier; exact authored text, no inner cards."""
    from anim_art import record, surface_box
    tid = tmpl['id']; w, h = RATIOS[ratio]
    requirement = tmpl.get('art_requirements', {}).get(layout)
    item = record(art['art_id']) if art else None
    if requirement and not requirement.get('optional') and not item:
        raise Refusal('missing_surface', tid+'/'+layout)
    if item and (not requirement or item['kind'] != requirement['kind']
                 or item['art_id'] not in requirement.get('art_ids', [item['art_id']])):
        raise Refusal('incompatible_art', layout)
    refs = tmpl.get('layout_role_maps', {}).get(layout, tmpl['role_map'])[formula]
    if any(ref not in cp for ref in refs):
        raise Refusal('missing_role', refs)
    labels = [ref for ref in cp if ref.startswith('label_')]
    if len(labels) > (2 if layout == 'message' else 1):
        raise Refusal('capacity', 'native footer labels')
    out = []; content = []
    theme = 'ink' if layout == 'dark' else 'light'
    sg = 'surface:'+art['art_id'] if item else 'overlay'
    def add(iid, typ, box, ref=None, group='overlay', **extra):
        layer = dict(id=iid, type=typ, group=group, bbox=box, z=len(out)+10,
                     copy_ref=ref, motion={'preset':'none'}, **extra)
        out.append(layer)
        return layer
    def text(iid, box, ref, on_surface=False, px=46, weight=600, **extra):
        return add(iid, 'label' if iid == 'wordmark' or ref.startswith('label_') else 'text', box,
                   ref, sg if on_surface else 'labels' if iid == 'wordmark' or ref.startswith('label_') else 'overlay',
                   native_text=True, panel_theme=theme, surface=on_surface, font_px=px,
                   font_weight=weight, **extra)
    def hook(box, on_surface=False):
        return text('hook', box, 'hook', on_surface, px=88, weight=700)
    def footer(cbox, label_y):
        add('cta', 'cta', cbox, 'cta', font_px=48)
        for i, ref in enumerate(labels):
            text(ref, [110,label_y+i*60,860,60], ref, px=44, weight=400,
                 **({'honesty_chip':True, 'content_width':True} if item else {}))
    def image(box, viewport=None):
        return add('art', 'image', box, group=sg, art_id=art['art_id'], sha256=art['sha256'],
                   **({'clip_viewport':viewport} if viewport else {}))
    def record_fields(x, title_y, width, row_y, step, row_h, on_surface=False):
        text('record_title', [x,title_y,width,64], 'ui_title', on_surface)
        lengths = [width-294, width-258, width-318]
        for i, ref in enumerate(('ui_field_name','ui_field_phone','ui_field_address')):
            text('field_'+str(i), [x,row_y+i*step,210,row_h], ref, on_surface, px=50)
            add('mask_'+str(i), 'shape', [x+234,row_y+i*step+(row_h-25)/2,lengths[i],25],
                group=sg if on_surface else 'overlay', mask_bar=True)
    add('background', 'shape', [0,0,w,h], group='world', panel_theme=theme, native_canvas=True,
        **({'paper_grain':True} if tid == 'A16' and layout == 'paper' else {}))['z'] = 0
    if tid == 'A15' and layout in ('flat','flat_record_first'):
        tall = ratio == '9:16'
        add('document', 'shape', [90,300 if tall else 110,900,1000 if tall else 906],
            panel_theme='light', native_document=True)
        text('wordmark', [126,326 if tall else 140,828,50], 'ui_wordmark', px=36)
        if layout == 'flat_record_first':
            record_fields(126,400 if tall else 212,828,488 if tall else 292,86,72)
            hook([126,790 if tall else 574,828,250 if tall else 210])
        else:
            hook([126,390 if tall else 200,828,250 if tall else 220])
            record_fields(126,680 if tall else 450,828,780 if tall else 534,86,72)
        # Room for a four-line `sub` (e.g. C02) inside the document; text is centred.
        content.append(text('body_line', [126,1052 if tall else 790,828,216], 'sub'))
        footer([126,1330 if tall else 1026,828,90],1470 if tall else 1160)
    elif tid == 'A15' and layout == 'paper' or tid == 'A16' and layout == 'notebook':
        image([0,0,w,h])
        sx,sy,sw,sh = surface_box(art,w,h,[0,0,w,h])
        # Geometry derives from the registered page, not the photo's canvas ROI.
        x,y,bw = sx+34,sy+76,sw-82
        if bw < 650 or sh < 920:
            raise Refusal('capacity', tid+'/'+layout+' page cannot hold full copy')
        text('wordmark', [sx+sw-274,sy+28,226,48], 'ui_wordmark', True, px=36)
        hook([x,y,bw,294], True)
        if tid == 'A15':
            record_fields(x,sy+390,bw,sy+478,78,65,True)
            content.append(text('body_line', [x,sy+720,bw,178], 'sub', True))
        else:
            # One-line items (46 px) on a 100 px pitch leave the full three-line
            # `sub` (Geist line rects ~163 px) room on the page, inset >=24.
            for i, ref in enumerate(refs):
                content.append(text('item_'+str(i), [x,sy+392+i*100,bw,72], ref, True))
            content.append(text('body_line', [x,sy+704,bw,168], 'sub', True))
        footer([110,1430,860,70],1500)
    elif tid == 'A15' and layout == 'laptop':
        image([0,0,w,h])
        sx,sy,sw,sh = surface_box(art,w,h,[0,0,w,h])
        # The art's plant reaches under a plain hook (rendered contrast < 3:1), so the
        # whole band above the lid becomes one calm material (REVIEW-31 §3: change the
        # material of the area, no floating plate); the lid edge (~y386) stays visible.
        add('header_material','shape',[0,0,w,350],panel_theme='light')
        hook([110,124,860,206])
        record_fields(sx+32,sy+38,sw-64,sy+128,90,76,True)
        # Continuous calm footer below the physical base, never over the screen;
        # the full three-line `sub` needs ~164 px of Geist line rects.
        add('footer_material','shape',[0,904,w,h-904],panel_theme='light')
        content.append(text('body_line',[110,906,860,168],'sub'))
        footer([110,1082,860,82],1170)
        text('wordmark',[w-90-206,1176,206,48],'ui_wordmark',px=36)
    elif tid == 'A16':
        tall = ratio == '9:16'; shift = 180 if tall else 0
        text('wordmark',[110,140+shift,240,50],'ui_wordmark',px=36)
        if layout == 'dark':
            add('process_line','shape',[135,250+shift,2,290],process_line=True)
            for i,ref in enumerate(refs):
                add('bullet_'+str(i),'shape',[117,230+shift+i*136,38,38],
                    neutral_bullet=True,open_circle=True,panel_theme=theme)
                content.append(text('item_'+str(i),[190,224+shift+i*136,780,92],ref,px=52))
            hook([110,620+shift,860,232])
            content.append(text('body_line',[110,882+shift,860,136],'sub'))
            footer([110,1048+shift,860,88],1170+shift)
        else:  # flat; `paper` is its style-only alias (same boxes + paper grain)
            hook([110,202+shift,860,220])
            for i,ref in enumerate(refs):
                # Dot centred on the glyph mid-line (box centre +2): a dot riding high
                # reads as an apostrophe to Windows OCR (orphan word -> UNVERIFIED).
                add('bullet_'+str(i),'shape',[110,513+shift+i*130,18,18],neutral_bullet=True,panel_theme=theme)
                content.append(text('item_'+str(i),[154,470+shift+i*130,816,100],ref,px=52))
            content.append(text('body_line',[110,900+shift,860,136],'sub'))
            footer([110,1056+shift,860,100],1168+shift)
    else:  # A04/message: uniform affine phone crop, bubble first, ad footer outside.
        iw,ih = item['size']; nx,ny,nw,nh = item['surface_norm']
        viewport = [0,300,w,660]
        # One uniform scale (never sx != sy): screen >= 400 px wide (REVIEW-31 §3)
        # and the photo always covers the full-width viewport (no canvas strips).
        scale = max(400/(nw*iw), w/iw)
        ox = min(0, max(w-iw*scale, w/2-(nx+nw/2)*iw*scale))
        box = [ox,350-ny*ih*scale,iw*scale,ih*scale]
        image(box, viewport)
        sx,sy,sw,sh = surface_box(art,w,h,box)
        text('sender',[sx+24,400,sw-48,70],'sender',True)
        # The bubble hugs its lines (content_height): one light bubble, no card.
        content.append(text('message',[sx+24,490,sw-48,300],'message',True,weight=400,
                            message_bubble=True,max_lines=5,clip_viewport=viewport,
                            content_height=True,content_padding=40))
        hook([110,972,860,204])
        content.append(text('body_line',[110,1182,860,168],'sub'))
        footer([110,1356,860,80],1440)
        # Brand sits right-aligned on the last label row, off the phone frame.
        text('wordmark',[w-90-206,1506,206,48],'ui_wordmark',px=36)
    data = profiles()['timing_profile'][timing]
    if tid == 'A15' and not data['overview']:
        # Fields stay visible from frame zero; only the emphasis advances.
        # Masks are separate, unchanged shape layers (never detected/deleted values).
        order = tmpl['field_highlight']['order']
        ats = [data['highlight_first_s'] + i*data['step_s'] for i in range(len(order))]
        for layer in out:
            if layer['id'] in order:
                layer.update(field_highlight=True, reveal_at_s=0, highlight_retain=False,
                             motion=dict(preset='sequential_highlight', order=list(order), at_s=ats,
                                         fade_s=tmpl['field_highlight']['fade_s'], retain=True))
    for i,layer in enumerate(content):
        if not data['overview'] or (motion and motion['preset'] in ('pop','slide')):
            layer['motion'] = dict(preset='text_pop' if motion and motion['preset']=='pop' else 'text_slide',
                                   at_s=data['first_s']+i*data['step_s'])
            if layer['motion']['preset']=='text_slide':layer['motion']['offset_px']=20
    if data.get('cta_at_s') is not None:
        next(l for l in out if l['id']=='cta')['motion']=dict(preset='text_pop',at_s=data['cta_at_s'])
    for layer in out:
        if layer['copy_ref']:
            spans=sorted(set(re.findall(r'[A-Za-z]+(?:-[A-Za-z]+)+',cp[layer['copy_ref']])),key=lambda x:(-len(x),x))
            if spans:layer['safe_spans']=spans
        if layer['id']=='art':layer['z']=1
        elif layer.get('native_document'):layer['z']=2
        elif layer['id'] in ('header_material','footer_material'):layer['z']=3
    return out


def board_layers(tmpl, ratio, cp, formula, art, layout, timing, duration, motion):
    """A17: two task areas, authored mechanism, independent email CTA; no ranking."""
    if art:
        raise Refusal('incompatible_art', 'A17/board has no carrier')
    refs = tmpl['role_map'][formula]
    for ref in refs:
        if ref not in cp:
            raise Refusal('missing_role', ref)
    if not tmpl['panel_semantics'].get(cp['left_item']):
        raise Refusal('panel_semantics', 'board needs authored blocking scope')
    labels = [ref for ref in cp if ref.startswith('label_')]
    if len(labels) > 1:
        raise Refusal('capacity', 'board footer labels')
    w, h = RATIOS[ratio]
    shift = 180 if ratio == '9:16' else 0
    out = []
    def add(iid, typ, box, ref=None, group='overlay', **extra):
        layer = dict(id=iid, type=typ, group=group, bbox=box, z=len(out), copy_ref=ref,
                     motion={'preset':'none'}, **extra)
        out.append(layer)
        return layer
    def text(iid, box, ref, **extra):
        return add(iid, 'text', box, ref, native_text=True, panel_theme='light',
                   font_px=46, font_weight=600, **extra)
    add('background', 'shape', [0,0,w,h], group='world', panel_theme='light', native_canvas=True)
    add('kicker','label',[110,140+shift,420,50],'kicker','labels',content_width=True)
    add('wordmark','label',[704,140+shift,266,50],'ui_wordmark','labels',font_px=36)
    add('hook','text',[110,196+shift,860,296],'hook',native_text=True,panel_theme='light',
        font_px=88,font_weight=700)
    text('mechanism',[110,512+shift,860,120],'mechanism')
    text('area_left',[110,638+shift,416,76],'ui_blocking')
    text('area_right',[554,638+shift,416,76],'ui_requests')
    add('area_rule','shape',[538,642+shift,2,394],board_rule=True)
    for iid, ref, box in (('left_item','left_item',[110,722+shift,416,150]),
                          ('right_item_0','right_item_0',[554,722+shift,416,150]),
                          ('right_item_1','right_item_1',[554,892+shift,416,150])):
        add(iid,'card',box,ref,native_text=True,panel_theme='light',font_px=46,
            font_weight=600,board_card=True,max_lines=3)
    # Full-width gutter/rule separates the email action from both task areas.
    cy = 1330 if ratio == '9:16' else 1082
    add('cta_rule','shape',[110,cy-22,860,2],board_rule=True)
    add('cta','cta',[110,cy,860,84],'cta',font_px=48)
    for label in labels:
        add(label,'label',[110,1470 if ratio=='9:16' else 1170,860,60],label,
            'labels',native_text=True,panel_theme='light',font_px=44,font_weight=400)
    # R5's schedule is template-owned, scaled by duration, including overview.
    # Unlike the old templates, this board always accumulates its task cards.
    schedule = tmpl['board_timing']
    for iid, at in zip(schedule['order'], schedule['at_s_20']):
        layer = next(l for l in out if l['id']==iid)
        layer['motion'] = dict(preset='text_pop' if motion and motion['preset']=='pop' else 'text_slide',
                               at_s=at*duration/20)
        if layer['motion']['preset']=='text_slide':
            layer['motion']['offset_px']=20
    for layer in out:
        if layer['copy_ref']:
            spans=sorted(set(re.findall(r'[A-Za-z]+(?:-[A-Za-z]+)+',cp[layer['copy_ref']])),key=lambda x:(-len(x),x))
            if spans:layer['safe_spans']=spans
    return out


def read_photo_roi(item, layout):
    from anim_compile import read, PRESETS
    roi=item.get('hero_bbox') if layout!='photo_band' else read(PRESETS/'art_selection.json').get('photo_bands',{}).get(item['art_id'])
    if not roi:raise Refusal('missing_art_roi',layout)
    return roi


def metadata(spec):
    ls=spec['layers'];art=spec['art'];dur=spec['canvas']['duration_s']
    groups={g:dict(camera=g=='world' or g.startswith('surface:'),matrix='canvas-centre-affine/v1',
                   layer_ids=[l['id'] for l in ls if l['group']==g]) for g in ('world','overlay','labels')}
    rois={};anchor=None
    if art:
        from anim_art import record, surface_box
        item=record(art['art_id']);ib=next(l['bbox'] for l in ls if l['id']=='art')
        if item['kind']=='hero':
            al=next(l for l in ls if l['id']=='art')
            if al.get('hero_crop'):
                rois['hero']=al['hero_crop']['visible_hero'];rois['face']=al['hero_crop']['face']
            else:
                rois['hero']=ib
                nx,ny,nw,nh=item['hero_bbox'];iw,ih=item['size'];bx,by,bw,bh=ib
                scale=min(bw/(iw*nw),bh/(ih*nh));ox=bx+(bw-iw*nw*scale)/2-iw*nx*scale;oy=by+(bh-ih*nh*scale)/2-ih*ny*scale
                fx,fy,fw,fh=item['face_roi'];rois['face']=[ox+fx*iw*scale,oy+fy*ih*scale,fw*iw*scale,fh*ih*scale]
        if item.get('surface_norm'):
            box=surface_box(art,spec['canvas']['width'],spec['canvas']['height'],ib)
            g='surface:'+art['art_id'];rois['carrier']=box
            anchor=dict(art_id=art['art_id'],group=g,bbox=box,registration_tolerance_px=2,inset_px=16)
            groups[g]=dict(camera=True,matrix='canvas-centre-affine/v1',layer_ids=[l['id'] for l in ls if l['group']==g])
    entries=[]
    for l in ls:
        ref=l['copy_ref']
        if not ref:continue
        m=l['motion'];start=l.get('reveal_at_s',m.get('at_s',0)) if m['preset']=='sequential_highlight' else m.get('at_s',0)
        if isinstance(start,list):start=start[m['order'].index(l['id'])]
        settled=start+(.3 if m['preset']=='sequential_highlight' and start else .25 if m['preset']=='text_pop' else .35 if m['preset']=='text_slide' else 0)
        entries.append(dict(source_key=ref,source_sha256=digest(spec['copy'][ref]),rendered_string=spec['copy'][ref],
                            semantic_type='service_recheck' if ref=='proof' else ref,layer_ids=[l['id']],
                            full_visible_from_s=settled,full_visible_to_s=dur,settled_hold_s=dur-settled))
    visible={e['source_key'] for e in entries}
    roles=set(spec['copy_sources']['roles'])
    return dict(transform_groups=groups,art_rois=rois,surface_anchor=anchor,
                visible_role_manifest=dict(entries=entries,visible_roles=sorted(roles & visible),omitted_roles=sorted(roles-visible),
                                           reason='template_role_map',service_scope='email'),
                effective_capabilities=dict(requested_template=spec['template']['id'],effective_layout=spec['layout_variant'],
                    ratio=spec['canvas']['ratio'],surface_art=art['art_id'] if anchor else None,
                    hero_art=art['art_id'] if art and item['kind']=='hero' else None,
                    photo_band=spec['layout_variant'] in ('photo_band','hero_split','photo_editorial','photo_sidebar'),
                    supported_layout_ratios=__import__('anim_compile').template(spec['template']['id']).get('layout_ratios',{}).get(spec['layout_variant'],__import__('anim_compile').template(spec['template']['id'])['ratios']),
                    fallback_reason='explicit_text_only' if spec['layout_variant']=='text_only' else None,
                    style=spec['style_profile'],content_ready=spec['effective_snapshot']['concept_ref'] in ('C01','C02')))


def style_tokens(spec):
    p=profiles();style=p['style_profile'][spec['style_profile']]
    colors=dict(p['color_profile'][spec['color_profile']],**style['colors'])
    fonts=dict(p['font_profile'][spec['font_profile']])
    fonts['body_px']=max(fonts['body_px'],template(spec['template']['id']).get('body_target_px',46))
    return dict(colors=colors,font=fonts,chrome=style['chrome'],weights=style['weights'])


def visual_style_signature(spec):
    """Only tokens used by visible layers; e.g. a flat poster ignores card colours."""
    t=style_tokens(spec);ls=spec['layers'];used={}
    if not any(l['id']=='art' and l['bbox']==[0,0,spec['canvas']['width'],spec['canvas']['height']] for l in ls):used['background']=t['colors']['background']
    for l in ls:
        if l['copy_ref']:
            role='hook' if l['id']=='hook' else 'cta' if l['type']=='cta' else 'label' if l['type']=='label' else 'body'
            color=spec['brand']['palette']['ink' if spec['template']['id']=='A04' else 'white'] if l.get('surface') and l['type']!='cta' else t['colors']['text']
            chrome={}
            if l['id']=='kicker':chrome['kicker']=t['chrome']['kicker']
            if l.get('ocr')=='structural':chrome['badge']=t['chrome']['badge']
            if l['id']=='hook' and l.get('marker_rule'):chrome['marker']=t['chrome']['marker']
            if l['type']=='cta':chrome.update(cta=t['chrome']['cta'],cta_shape=t['chrome']['cta_shape'])
            used[l['id']]=dict(text=color,weight=t['weights'].get(role,t['font']['weight']),chrome=chrome)
            if l['type'] in ('card','list_item','label') and not l.get('surface'):
                used[l['id']]['card']=t['colors']['card']
    return digest(used)
