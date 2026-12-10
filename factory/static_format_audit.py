"""Audit new axes alongside the unchanged legacy concept audit."""
from copy import deepcopy
import static_format_plan as P
import static_formats as S


def audit(presets):
    import concepts as C
    coverage=[];errors=[];pairs=0
    for cid in ('C01','C23','C24','C25','C26','C27'):
        try:base=P.base_snapshot(presets,cid)
        except (ValueError,SystemExit) as exc:
            errors.append(dict(concept=cid,error=str(exc)));continue
        first=P.item(presets,base)
        for axis in S.EXECUTION_AXES:
            checked=refused=0
            for value in P.options(presets,base,axis):
                if value==base.get(axis):continue
                target=deepcopy(base);target[axis]=value
                if axis=='format':target['static_format']=S.get(value)
                try:other=P.item(presets,target)
                except ValueError:refused+=1;continue
                checked+=1;pairs+=1
                flags=C.conflict_flags(presets,other)+C.attribution_flags(first,other)
                if flags:errors.append(dict(concept=cid,axis=axis,value=value,flags=flags))
            coverage.append(dict(concept=cid,axis=axis,checked=checked,refused=refused))
    return dict(pairs=pairs,coverage=coverage,conflicts=len(errors),records=errors)
