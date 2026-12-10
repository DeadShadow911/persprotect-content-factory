"""Static color-rule checker for this renderer's CSS subset (not a browser/DOM substitute)."""
import itertools
import re


def rgba(value):
    value={'white':'#fff','black':'#000','transparent':'#0000'}.get(value,value).lstrip('#')
    if len(value) in (3,4):value=''.join(c*2 for c in value)
    if len(value)==6:value+='ff'
    return tuple(int(value[i:i+2],16)/255 for i in (0,2,4,6))


def over(front,back):
    return tuple(front[i]*front[3]+back[i]*(1-front[3]) for i in range(3))+(1,)


def ratio(a,b):
    def lum(c):return sum(w*(v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4) for w,v in zip((.2126,.7152,.0722),c))
    lo,hi=sorted((lum(a),lum(b)));return (hi+.05)/(lo+.05)


def rules(css):
    css=re.sub(r'/\*.*?\*/','',css,flags=re.S);result=[]
    for selectors,body in re.findall(r'([^{}]+)\{([^{}]*)\}',css):
        props=dict(part.split(':',1) for part in body.split(';') if ':' in part)
        props={k.strip():v.strip() for k,v in props.items() if k.strip() in ('color','background','background-color','opacity')}
        if not props:continue
        for sel in selectors.split(','):
            if '::' in sel:continue
            weighted=re.sub(r':where\([^)]*\)','',sel)
            spec=(len(re.findall(r'\.[\w-]+|\[[^]]+\]|:(?!:)[\w-]+',weighted)),
                  len(re.findall(r'(?:^|\s)(?:body|html|mark)\b',weighted)))
            sel=re.sub(r':where\(([^)]*)\)',r'\1',sel.strip())
            result.append((sel,spec,props))
    return result


def match(token,node):
    if ':root' in token:return False
    if ':first-child' in token and node.get('index')!=1:return False
    if ':last-child' in token and node.get('index')!=2:return False
    if ':nth-child(2n)' in token and node.get('index')!=2:return False
    if ':not(' in token:return False  # only a decorative ::after in this CSS
    token=re.sub(r':(?:first-child|last-child|nth-child\(2n\))','',token)
    for name,op,value in re.findall(r'\[([\w-]+)(\^=|=)?["\']?([^]"\']*)["\']?\]',token):
        actual=node.get(name,'')
        if not op and name not in node:return False
        if op=='=' and actual!=value:return False
        if op=='^=' and not actual.startswith(value):return False
    token=re.sub(r'\[[^]]+\]','',token)
    if not set(re.findall(r'\.([\w-]+)',token))<=set(node.get('class','').split()):return False
    tag=re.match(r'^[a-z]+',token)
    return not tag or tag[0]==node['tag']


def applies(selector,chain):
    tokens=selector.split()
    if not tokens or not match(tokens[-1],chain[-1]):return False
    pos=len(chain)-2
    for token in reversed(tokens[:-1]):
        while pos>=0 and not match(token,chain[pos]):pos-=1
        if pos<0:return False
        pos-=1
    return True


def compute(ruleset,chain,color,bgs):
    props={};priority={}
    for index,(sel,spec,values) in enumerate(ruleset):
        if not applies(sel,chain):continue
        for key,value in values.items():
            key='background' if key=='background-color' else key
            if (spec,index)>=priority.get(key,((-1,-1),-1)):
                props[key]=value;priority[key]=(spec,index)
    if 'color' in props:color=rgba(props['color'])
    bg=props.get('background','transparent')
    colors=re.findall(r'#[0-9a-fA-F]{3,8}\b|\bwhite\b|\bblack\b',bg)
    if colors:bgs=[over(rgba(c),b) for c,b in itertools.product(colors,bgs)]
    alpha=float(props.get('opacity',1))
    text=tuple(color[:3])+(color[3]*alpha,)
    return color,bgs,min(ratio(over(text,b),b) for b in bgs)


def check(ruleset,row,layout,style,skin):
    body=dict(tag='body',**{'data-family':row['family'],'data-layout':layout,'data-render':style,'class':'skin-'+skin if skin else ''})
    color,bgs,_=compute(ruleset,[body],rgba('#16181b'),[rgba('#fff')])
    bg_plate=[rgba('#000'),rgba('#fff')] if row['plate']['required'] else bgs
    text=dict(tag='main',**{'class':'text'})
    tc,tbg,_=compute(ruleset,[body,text],color,bg_plate)
    failures=[]
    for role in ('hook','body'):
        node=dict(tag='div',**{'class':'role '+role})
        c,bg,value=compute(ruleset,[body,text,node],tc,tbg)
        # These wrappers contain no direct text: their mark/ln children own it.
        wrapper=(role=='hook' and layout=='highlight_strips') or (role=='body' and skin)
        if value<4.5 and not wrapper:failures.append((role,round(value,3)))
        if role=='body' and skin:
            for index in (1,2):
                leaf=dict(tag='span',index=index,**{'class':'ln'})
                _,_,value=compute(ruleset,[body,text,node,leaf],c,bg)
                if value<4.5:failures.append(('ln'+str(index),round(value,3)))
        if role=='hook' and layout=='highlight_strips':
            _,_,value=compute(ruleset,[body,text,node,dict(tag='mark')],c,bg)
            if value<4.5:failures.append(('mark',round(value,3)))
    for role in ('cta','wordmark'):
        _,_,value=compute(ruleset,[body,dict(tag='div',**{'class':role})],color,bg_plate)
        if value<4.5:failures.append((role,round(value,3)))
    return failures
