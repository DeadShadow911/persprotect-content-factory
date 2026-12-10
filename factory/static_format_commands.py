"""CLI for free static format research, planning and local composition."""
import json
from pathlib import Path
import sys
from core import HERE, read_json
import static_formats as S


def cmd(a):
    try:
        import static_experiments as E
        if a.action=='list':data=list(S.catalogue(a.state).values())
        elif a.action in ('tried','untried'):
            data=E.sync(a.out,a.state)
            if a.action=='untried':data=[r for r in E.rank_formats(a.state) if r['id'] not in E.tried_formats(a.state)]
        elif a.action=='next':
            E.sync(a.out,a.state)
            data=E.next_formats(a.state,a.n)
        elif a.action=='inspire':data=S.inspire(a.ad,a.state)
        elif a.action=='draft':data=S.draft(a.from_ad,a.state)
        elif a.action=='approve':data=S.approve(a.id,a.state,a.reviewer,a.reason)
        elif a.action=='plates':
            from static_format_render import prepare_plates
            data=prepare_plates(a.batch,a.out,a.state)
        elif a.action=='render':
            from static_format_render import render_batch
            data=render_batch(a.batch,plates=a.plates,state=a.state,out=a.out)
        print(json.dumps(data,ensure_ascii=False,indent=2))
        return 3 if a.action=='render' and any(r.get('status')!='PASS' for r in data.values()) else 0
    except (ValueError,OSError,KeyError) as exc:
        print(str(exc),file=sys.stderr);return 3


def register(sp,common):
    p=sp.add_parser('formats',help='static formats, novelty experiments and local compose renderer')
    sub=p.add_subparsers(dest='action',required=True)
    for action in ('list','tried','untried','next','inspire','draft','approve','plates','render'):
        s=sub.add_parser(action,help={'list':'format catalogue with gates','tried':'sync studio plans, completed QA and CP/learn evidence',
            'untried':'executions not yet reserved by studio or rendered with passing QA','next':'deterministic 70/30 recommendations',
            'inspire':'layout/style card from local corpus','draft':'draft format from local corpus; not usable until human review',
            'approve':'human approval of a reviewed safe draft','plates':'prepare textless compose plates; never generates',
            'render':'render approved plates or fully local formats through anim still'}[action])
        common(s)
        if action=='next':s.add_argument('--n',type=int,default=10,help='recommendation slots, 70 percent own concepts')
        if action=='inspire':s.add_argument('--ad',required=True,help='local corpus ad ID')
        if action=='draft':s.add_argument('--from-ad',required=True,help='local corpus ad ID')
        if action=='approve':
            s.add_argument('id',help='draft format ID');s.add_argument('--reviewer',required=True,help='human reviewer, never an agent')
            s.add_argument('--reason',required=True,help='human layout review evidence')
        if action in ('plates','render'):s.add_argument('--batch',required=True,help='static format batch')
        if action=='render':s.add_argument('--plates',help='generated textless plate batch; sources must be human approved')
        s.set_defaults(fn=cmd)
