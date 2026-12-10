"""Optional execution overrides; absent controls leave frozen rev1/2/3 prompts intact."""
from copy import deepcopy
import re
import static_formats as S


def profiles(presets,text_layout=None,typography=None):
    if text_layout is not None and text_layout not in S.config()['text_layouts']:raise ValueError('unknown text_layout')
    if typography is not None:S.font_profile(typography)
    result=deepcopy(presets)
    for row in result['visual_profiles']:
        if text_layout:
            row['text_layout']=text_layout
            row['composition_mode']='controlled'
            row['text_side']=None
        if typography:
            row['typography_profile']=typography
            row['typography']={'sans':'bold sans serif','serif':'editorial serif','mono':'monospaced receipt type','handwritten':'casual handwritten lettering','meme_caps':'heavy condensed meme capitals','condensed':'condensed sans serif','slab':'slab serif','outlined':'outlined bold sans serif'}[typography]
    return result


def prompt_controls(prompt,snapshot):
    row=snapshot.get('exploration_profile',{})
    if row.get('text_layout'):
        layout=S.config()['text_layouts'][row['text_layout']]
        replacement='COMPOSITION: '+snapshot['ratio']+' frame. Text layout '+row['text_layout']+', normalized text ROI '+str(layout['box'])+'. Keep the subject outside this ROI. Preserve every supplied text string, with 8% safe margins. '
        if snapshot.get('persona') and snapshot.get('framing'):
            crop='whole head and shoulders' if snapshot['framing']=='headshot' else 'whole head, torso and required hands'
            replacement+='Use '+snapshot['framing'].replace('_','-')+' framing; '+crop+' kept inside the frame. '
        prompt=re.sub(r'COMPOSITION: .*?(?=TEXT OVERLAY:)',lambda _:replacement,prompt,count=1)
    if row.get('typography_profile'):
        previous=re.search(r'TYPOGRAPHY: (.*?)(?=QUALITY:|REFERENCE IMAGES:|NEGATIVES:)',prompt)
        palette=re.search(r'; palette: .*?; high contrast',previous[1]) if previous else None
        replacement='TYPOGRAPHY: Use '+row['typography']+'; high contrast and readable hierarchy'
        if snapshot.get('brand')=='on':replacement+='; '+(palette[0].removesuffix('; high contrast').lstrip('; ') if palette else 'Own-brand palette, logo and CTA button')+'; retain the selected font. '
        else:replacement+='. '
        prompt=re.sub(r'TYPOGRAPHY: .*?(?=QUALITY:|REFERENCE IMAGES:|NEGATIVES:)',lambda _:replacement,prompt,count=1)
    return prompt


def profile_font(prompt,snapshot):
    """New Explore orders keep the profile default even with branding. Saved old
    snapshots have no execution version and retain their exact previous prompt."""
    font=(snapshot.get('exploration_profile') or {}).get('typography')
    if snapshot.get('execution_controls_version')==41 and snapshot.get('brand')=='on' and font:
        prompt=re.sub(r'TYPOGRAPHY: .*?(?=; palette:)',lambda _:'TYPOGRAPHY: '+font.rstrip('.'),prompt,count=1)
    return prompt
