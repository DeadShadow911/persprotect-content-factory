"""Offline synthetic before/after timing; no files read, network or generators."""
import json
from time import perf_counter
import static_edit_pixels as P
from static_edit_qa import text_blocks,compare

# Original pre-fix1 algorithms, retained only for reproducible timing.
def resample_before(image, size):
    """Bilinear resampling. More samples, no recovered/new details."""
    sw, sh, pixels = image
    dw, dh = size
    if any(type(n) is not int or n <= 0 for n in size) or dw*dh > 20_000_000:
        raise ValueError('invalid target dimensions')
    output = bytearray(dw*dh*4)
    for y in range(dh):
        sy = min(sh-1, max(0, (y+.5)*sh/dh-.5))
        y0, y1 = int(sy), min(sh-1, int(sy)+1)
        fy = sy-y0
        for x in range(dw):
            sx = min(sw-1, max(0, (x+.5)*sw/dw-.5))
            x0, x1 = int(sx), min(sw-1, int(sx)+1)
            fx = sx-x0
            for c in range(4):
                top = pixels[(y0*sw+x0)*4+c]*(1-fx)+pixels[(y0*sw+x1)*4+c]*fx
                bottom = pixels[(y1*sw+x0)*4+c]*(1-fx)+pixels[(y1*sw+x1)*4+c]*fx
                output[(y*dw+x)*4+c] = round(top*(1-fy)+bottom*fy)
    return dw, dh, output



def compare_before(a, b, contract, evidence, expected_pixels=None):
    """The complement of delta is protected, even when no explicit locks are given.

    Explicit face/pose/UI locks stay protected *inside* a broad delta too. Thresholds
    are bounded in the planner; exact local operations use byte equality.
    """
    aw,ah,ap = a
    bw,bh,bp = b
    checks = dict(dimensions=dict(status='PASS' if [bw,bh]==contract['size'] else 'FAIL'),
                  text=text_blocks(contract['blocks'], evidence, (bw,bh)))
    if expected_pixels is not None:
        checks['pixels'] = dict(status='PASS' if b==expected_pixels else 'FAIL', method='deterministic reconstruction')
    elif (aw,ah) != (bw,bh):
        checks['protected'] = dict(status='UNVERIFIED',reason='no geometric comparison for generative resize')
    else:
        changed, protected = 0, 0
        locks = contract.get('protected', {})
        named = {key: 0 for key in locks}
        tolerance = contract.get('pixel_tolerance', 0)
        for y in range(ah):
            for x in range(aw):
                offset = (y*aw+x)*4
                different = any(abs(ap[offset+c]-bp[offset+c]) > tolerance for c in range(4))
                for key,box in locks.items():
                    if different and P.inside(x,y,box):named[key] += 1
                if not any(P.inside(x,y,box) for box in contract['delta']):
                    protected += 1
                    changed += different
        fraction = changed/protected if protected else 1
        checks['protected'] = dict(status='PASS' if fraction <= contract.get('changed_fraction',0) and not any(named.values()) else 'FAIL',
                                   changed=changed,total=protected,changed_fraction=fraction,locks=named)
    if contract.get('annotation'):
        colour = P.ANNOTATION_COLOUR
        residual = sum(bp[i:i+4]==colour and ((aw,ah)!=(bw,bh) or ap[i:i+4]!=colour) for i in range(0,len(bp),4))
        checks['annotation'] = dict(status='FAIL' if residual else 'PASS',residual_pixels=residual)
    statuses = [c['status'] for c in checks.values()]
    status = 'FAIL' if 'FAIL' in statuses else 'UNVERIFIED' if 'UNVERIFIED' in statuses else 'PASS'
    return dict(status=status,checks=checks,human_verdict='pending')

def timed(fn,*args):
    start=perf_counter();result=fn(*args)
    return result,perf_counter()-start

def main():
    w,h=540,960
    pixels=bytearray(w*h*4)
    for y in range(h):
        for x in range(w):
            off=(y*w+x)*4
            pixels[off:off+4]=bytes((x%256,y%256,(x+y)%256,255))
    source=(w,h,pixels)
    old,old_time=timed(resample_before,source,[1080,1920])
    new,new_time=timed(P.resample,source,[1080,1920])
    assert old==new
    changed=(1080,1920,bytearray(new[2]))
    for y in range(500,900):
        changed[2][(y*1080+300)*4:(y*1080+600)*4]=bytes((20,130,70,255))*300
    contract=dict(size=[1080,1920],blocks={},delta=[[300,500,300,400]],protected={},effective_operation='replace-text')
    evidence=dict(schema='windows.ocr-geometry/v1',width=1080,height=1920,lines=[])
    before,qa_before=timed(compare_before,new,changed,contract,evidence)
    after,qa_after=timed(compare,new,changed,contract,evidence)
    assert before['checks']['protected']==after['checks']['protected']
    assert before['status']==after['status']=='PASS'
    print(json.dumps(dict(input='synthetic opaque gradient 540x960',output=[1080,1920],
        resample_before_seconds=old_time,resample_after_seconds=new_time,identical_pixels=True,
        qa_before_seconds=qa_before,qa_after_seconds=qa_after,identical_protected_checks=True,
        changed_rectangle=[300,500,300,400],scope='algorithms only, excluding disk/OCR/approval checks'),indent=2))

if __name__=='__main__':main()

