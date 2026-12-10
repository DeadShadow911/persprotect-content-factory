"""Small, deterministic PNG operations for edits. No Pillow, browser or generator.

8-bit non-interlaced RGB/RGBA/gray PNGs only; unsupported encodings fail closed.
Perspective placement samples approved pixels (nearest neighbour), never invents UI.
"""
import math
from pathlib import Path
import struct
import zlib
import media_cache as cache

MAX_FILE_BYTES = 100 * 1024 * 1024

# L9 generative noise measured on 28.10: mean 2.7..4.8/255, >24 at
# 0.8..3.1% of exterior pixels. These are fixed tolerances, not per-image fits.
CHANGE_LEVEL = 24
ALIGN_MEAN = 8
ALIGN_FRACTION = .06
ALIGN_MARGIN = 8
CLOSE_RADIUS = 4
EXPAND_RADIUS = 8
MIN_COMPONENT = 400
SEAM_RING = 4
SEAM_WINDOW = 24
SEAM_LIMIT = 20
SUGGEST_MARGIN = 16
COMPOSITE_VERSION = 'adaptive-envelope-v2-alpha'


def _pair(a, b):
    if a[:2] != b[:2] or any(len(im[2]) != im[0]*im[1]*4 for im in (a, b)):
        raise ValueError('B смещён/перерисован: dimensions/RGBA mismatch')
    return a[0], a[1]


def _visible_diff(ap, bp, pos, other=None):
    """Worst visible RGB difference over black/white; opaque metrics are unchanged."""
    other=pos if other is None else other
    aa,ba=ap[pos+3],bp[other+3]
    if aa==ba==255:return [abs(ap[pos+c]-bp[other+c]) for c in range(3)]
    result=[]
    for c in range(3):
        black=ap[pos+c]*aa-bp[other+c]*ba
        result.append(max(abs(black),abs(black+255*(ba-aa)))/255)
    return result


def alignment(a, b, delta, search=4):
    """Compare A[x,y] with B[x+dx,y+dy]; never auto-correct a shifted B."""
    w, h = _pair(a, b)
    for box in delta:rect(box, (w, h))
    if type(search) is not int or search < 0:raise ValueError('invalid alignment search')
    # About 4096 deterministic samples, with identical support for every shift.
    step = max(1, math.ceil(math.sqrt(w*h/4096)))
    margin = ALIGN_MARGIN + search
    points = [(y*w+x)*4 for y in range(search, h-search, step)
              for x in range(search, w-search, step)
              if not any(x0-margin <= x < x0+bw+margin and y0-margin <= y < y0+bh+margin
                         for x0,y0,bw,bh in delta)]
    if not points:
        return dict(status='FAIL', reason='B смещён/перерисован: no exterior samples',
                    shift=None, mean=None, fraction=None, samples=0)
    ap, bp = a[2], b[2]
    scores = []
    for dy in range(-search, search+1):
        for dx in range(-search, search+1):
            offset=(dy*w+dx)*4;total=large=0
            for pos in points:
                diffs=_visible_diff(ap,bp,pos,pos+offset)
                total+=sum(diffs);large+=max(diffs+[abs(ap[pos+3]-bp[pos+offset+3])])>CHANGE_LEVEL
            scores.append((total/(3*len(points)), abs(dx)+abs(dy), dy, dx, large/len(points)))
    mean,_,dy,dx,fraction = min(scores)
    ok=(dx,dy)==(0,0) and mean<=ALIGN_MEAN and fraction<=ALIGN_FRACTION
    return dict(status='PASS' if ok else 'FAIL', shift=[dx,dy], mean=mean,
                fraction=fraction, samples=len(points),
                reason='' if ok else 'B смещён/перерисован')


def _box_rows(boxes, w, h):
    rows=[0]*h
    for box in boxes:
        x,y,bw,bh=rect(box,(w,h));bits=((1<<bw)-1)<<x
        for yy in range(y,y+bh):rows[yy]|=bits
    return rows


def _morph(rows, w, radius, grow=True):
    """Square morphology on integer bit rows; O(radius * height), stdlib only."""
    full=(1<<w)-1;horizontal=[]
    for row in rows:
        value=row
        for d in range(1,radius+1):
            if grow:value|=(row<<d)|(row>>d)
            else:value&=(row<<d)&(row>>d)
        horizontal.append(value&full)
    result=[];h=len(rows)
    for y in range(h):
        value=0 if grow else full
        for yy in range(y-radius,y+radius+1):
            row=horizontal[yy] if 0<=yy<h else 0
            if grow:value|=row
            else:value&=row
        result.append(value)
    return result


def _positions(rows):
    for y, row in enumerate(rows):
        while row:
            bit=row&-row;yield bit.bit_length()-1,y;row^=bit


def _components(rows):
    """8-connected runs, without allocating a Python object for every pixel."""
    nodes=[];parents=[];previous=[]
    def root(i):
        while parents[i]!=i:
            parents[i]=parents[parents[i]];i=parents[i]
        return i
    for y,row in enumerate(rows):
        current=[]
        while row:
            x=(row&-row).bit_length()-1
            shifted=row>>x;length=(shifted^(shifted+1)).bit_length()-1
            end=x+length;i=len(nodes);nodes.append((x,end,y));parents.append(i)
            current.append(i);row^=((1<<length)-1)<<x
        start=0
        for i in current:
            x,end,_=nodes[i]
            while start<len(previous) and nodes[previous[start]][1]<x:start+=1
            for j in previous[start:]:
                px,pe,_=nodes[j]
                if px>end:break
                parents[root(j)]=root(i)
        previous=current
    groups={}
    for i,node in enumerate(nodes):groups.setdefault(root(i),[]).append(node)
    return list(groups.values())


def _diff_rows(a,b):
    w,h=_pair(a,b);ap,bp=a[2],b[2];rows=[]
    for y in range(h):
        row=0
        for x in range(w):
            pos=(y*w+x)*4
            if max(_visible_diff(ap,bp,pos))>CHANGE_LEVEL:row|=1<<x
        rows.append(row)
    return rows


def change_mask(a, b, envelope, locks):
    """An adaptive mask clipped to the approved envelope, then minus named locks."""
    w,h=_pair(a,b);allowed=_box_rows(envelope,w,h)
    seed=[r&e for r,e in zip(_diff_rows(a,b),allowed)]
    closed=_morph(_morph(seed,w,CLOSE_RADIUS),w,CLOSE_RADIUS,False)
    grown=[r&e for r,e in zip(_morph(closed,w,EXPAND_RADIUS),allowed)]
    rows=[0]*h
    for component in _components(grown):
        if sum(end-x for x,end,_ in component)<MIN_COMPONENT:continue
        for x,end,y in component:rows[y]|=((1<<(end-x))-1)<<x
    locked=_box_rows(list(locks.values()),w,h)
    rows=[r&~lock for r,lock in zip(rows,locked)]
    xs=[];ys=[]
    for y,row in enumerate(rows):
        if row:xs.extend(((row&-row).bit_length()-1,row.bit_length()-1));ys.append(y)
    return dict(size=[w,h], rows=rows, envelope=[list(b) for b in envelope],
                area=sum(r.bit_count() for r in rows),
                bbox=[min(xs),min(ys),max(xs)-min(xs)+1,max(ys)-min(ys)+1] if xs else None)


def composite(a, b, mask, feather=4):
    w,h=_pair(a,b)
    if mask['size']!=[w,h] or len(mask['rows'])!=h:raise ValueError('mask size mismatch')
    if type(feather) is not int or feather<0:raise ValueError('invalid feather')
    ap,bp=a[2],b[2];pixels=bytearray(ap);rows=mask['rows']
    # Successive inner rings: only pixels belonging to the mask can change.
    rings=[];inner=rows
    for _ in range(feather):
        eroded=_morph(inner,w,1,False)
        rings.append([r&~e for r,e in zip(inner,eroded)]);inner=eroded
    for x,y in _positions(inner):
        pos=(y*w+x)*4;pixels[pos:pos+4]=bp[pos:pos+4]
    for depth,ring in enumerate(rings,1):
        for x,y in _positions(ring):
            pos=(y*w+x)*4
            left,right=feather+1-depth,depth
            alpha=ap[pos+3]*left+bp[pos+3]*right
            for c in range(3):
                value=ap[pos+c]*ap[pos+3]*left+bp[pos+c]*bp[pos+3]*right
                pixels[pos+c]=(value+alpha//2)//alpha if alpha else 0
            pixels[pos+3]=(alpha+(feather+1)//2)//(feather+1)
    return w,h,pixels


def seam(a, b, mask):
    """Measure raw B, never the already pasted B', in the outer 1..4px ring.

    Windows are fixed 24px grid cells; only ring pixels contribute to the mean.
    Suggestions use full raw-change components touching the envelope boundary.
    """
    w,h=_pair(a,b);rows=mask['rows']
    ring=[r&~m for r,m in zip(_morph(rows,w,SEAM_RING),rows)]
    windows={};ap,bp=a[2],b[2]
    for x,y in _positions(ring):
        pos=(y*w+x)*4;key=(x//SEAM_WINDOW*SEAM_WINDOW,y//SEAM_WINDOW*SEAM_WINDOW)
        total,count=windows.get(key,(0,0))
        windows[key]=(total+sum(_visible_diff(ap,bp,pos)),count+1)
    values=[dict(x=x,y=y,value=total/(3*count),samples=count) for (x,y),(total,count) in sorted(windows.items())]
    maximum=max((v['value'] for v in values),default=0)
    allowed=_box_rows(mask['envelope'],w,h)
    boundary=[r&~e for r,e in zip(allowed,_morph(allowed,w,1,False))]
    suggested=[]
    # Closing links antialiased fragments; tiny noise components never suggest a plan.
    diff=_diff_rows(a,b)
    connected=_morph(_morph(diff,w,CLOSE_RADIUS),w,CLOSE_RADIUS,False)
    for component in _components(connected):
        if sum(end-x for x,end,_ in component)<MIN_COMPONENT:continue
        if not any(boundary[y]&(((1<<(end-x))-1)<<x) for x,end,y in component):continue
        x0=max(0,min(x for x,_,_ in component)-SUGGEST_MARGIN)
        y0=max(0,min(y for _,_,y in component)-SUGGEST_MARGIN)
        x1=min(w,max(end for _,end,_ in component)+SUGGEST_MARGIN)
        y1=min(h,max(y for _,_,y in component)+1+SUGGEST_MARGIN)
        suggested.append([x0,y0,x1-x0,y1-y0])
    return dict(status='PASS' if maximum<=SEAM_LIMIT else 'FAIL',maximum=maximum,
                windows=[v for v in values if v['value']>SEAM_LIMIT],
                suggested_delta=sorted(suggested),ring_pixels=sum(r.bit_count() for r in ring),
                window=SEAM_WINDOW,limit=SEAM_LIMIT)

def read(path):
    data=cache.read(path,MAX_FILE_BYTES)
    w,h,pixels=cache.remember('edit-png',cache.digest_bytes(data),lambda:_decode(data))
    return w,h,bytearray(pixels)  # callers may edit their copy, never cached bytes


def _decode(data):
    if data[:8] != b'\x89PNG\r\n\x1a\n':
        raise ValueError('PNG required')
    pos, compressed, header = 8, bytearray(), None
    while pos < len(data):
        size = int.from_bytes(data[pos:pos+4], 'big')
        kind, payload = data[pos+4:pos+8], data[pos+8:pos+8+size]
        end = pos + size + 12
        if end > len(data) or zlib.crc32(kind + payload) != int.from_bytes(data[end-4:end], 'big'):
            raise ValueError('invalid PNG CRC/length')
        if kind == b'IHDR':
            if header is not None or pos != 8 or size != 13:
                raise ValueError('invalid PNG header')
            header = struct.unpack('>IIBBBBB', payload)
        elif kind == b'IDAT':
            compressed.extend(payload)
        elif kind == b'IEND':
            if size or end != len(data):
                raise ValueError('invalid PNG end')
            break
        elif kind == b'tRNS':
            raise ValueError('PNG tRNS transparency unsupported; convert to RGBA')
        elif not kind or not kind[0] & 32:
            raise ValueError('unsupported critical PNG chunk: '+repr(kind))
        pos = end
    else:
        raise ValueError('missing PNG end')
    if not header:
        raise ValueError('missing PNG header')
    w, h, depth, colour, comp, filt, interlace = header
    if not 0 < w * h <= 20_000_000 or depth != 8 or colour not in (0, 2, 4, 6) or comp or filt or interlace:
        raise ValueError('edit requires 8-bit non-interlaced RGB/RGBA/gray PNG, <=20M pixels')
    channels = {0: 1, 2: 3, 4: 2, 6: 4}[colour]
    stride = w * channels
    inflater = zlib.decompressobj()
    raw = inflater.decompress(bytes(compressed), h * (stride + 1) + 1)
    if len(raw) != h * (stride + 1) or not inflater.eof or inflater.unused_data:
        raise ValueError('PNG decompressed size/stream mismatch')
    previous, pixels = bytearray(stride), bytearray()
    for y in range(h):
        start = y * (stride + 1)
        filter_type, row = raw[start], bytearray(raw[start+1:start+1+stride])
        if filter_type > 4:
            raise ValueError('invalid PNG filter')
        for x in range(stride) if filter_type else ():
            left = row[x-channels] if x >= channels else 0
            up, ul = previous[x], previous[x-channels] if x >= channels else 0
            if filter_type == 4:
                p = left + up - ul
                distances = [abs(p-left), abs(p-up), abs(p-ul)]
                predictor = (left, up, ul)[distances.index(min(distances))]
            else:
                predictor = (0, left, up, (left+up)//2)[filter_type]
            row[x] = (row[x] + predictor) & 255
        if channels == 4:
            pixels.extend(row)
        else:
            for x in range(0, stride, channels):
                rgb = row[x:x+3] if colour == 2 else bytes([row[x]]) * 3
                pixels.extend(rgb + bytes([row[x+1] if colour == 4 else 255]))
        previous = row
    return w, h, bytes(pixels)


def encode(image):
    """Canonical PNG bytes, shared by the writer and pixel-evidence verification."""
    w, h, pixels = image
    if len(pixels) != w * h * 4:
        raise ValueError('RGBA length mismatch')
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind+data))
    rows = b''.join(b'\0' + pixels[y*w*4:(y+1)*w*4] for y in range(h))
    data = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0))
    data += chunk(b'IDAT', zlib.compress(rows)) + chunk(b'IEND', b'')
    return data


def write(path, image):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(encode(image))
    return path


def rect(box, size):
    if not isinstance(box, list) or len(box) != 4 or any(type(n) is not int for n in box):
        raise ValueError('rectangle must be integer [x,y,width,height]')
    x, y, w, h = box
    if min(x, y) < 0 or min(w, h) <= 0 or x+w > size[0] or y+h > size[1]:
        raise ValueError('rectangle outside image')
    return box


def inside(x, y, box):
    a, b, w, h = box
    return a <= x < a+w and b <= y < b+h


def crop(image, box):
    w, h, pixels = image
    x, y, cw, ch = rect(box, (w, h))
    return cw, ch, bytearray().join(pixels[((y+j)*w+x)*4:((y+j)*w+x+cw)*4] for j in range(ch))


def resample(image, size):
    """Separable bilinear resampling in premultiplied alpha; no new details."""
    sw,sh,pixels=image
    key=(sw,sh,cache.digest_bytes(bytes(pixels)),tuple(size))
    def calculate():
        w,h,output=_resample(image,size)
        return w,h,bytes(output)
    w,h,output=cache.remember('resample',key,calculate)
    return w,h,bytearray(output)


def _resample(image, size):
    sw, sh, pixels = image
    dw, dh = size
    if any(type(n) is not int or n <= 0 for n in size) or dw*dh > 20_000_000:
        raise ValueError('invalid target dimensions')
    opaque = pixels[3::4] == bytes([255])*(sw*sh)
    xs=[]
    for x in range(dw):
        sx=min(sw-1,max(0,(x+.5)*sw/dw-.5));x0=int(sx)
        xs.append((x0*4,min(sw-1,x0+1)*4,sx-x0))
    rows={}
    def row(y):
        if y in rows:return rows[y]
        start=y*sw*4;result=[]
        for x0,x1,f in xs:
            i,j=start+x0,start+x1;left,right=1-f,f
            if not opaque:left*=pixels[i+3]/255;right*=pixels[j+3]/255
            result.extend((pixels[i]*left+pixels[j]*right,pixels[i+1]*left+pixels[j+1]*right,
                           pixels[i+2]*left+pixels[j+2]*right,255 if opaque else 255*(left+right)))
        rows[y]=result
        return result
    output=bytearray(dw*dh*4)
    for y in range(dh):
        sy=min(sh-1,max(0,(y+.5)*sh/dh-.5));y0=int(sy);y1=min(sh-1,y0+1);f=sy-y0
        top,bottom=row(y0),row(y1);start=y*dw*4
        for i in range(0,dw*4,4):
            alpha=255 if opaque else top[i+3]*(1-f)+bottom[i+3]*f
            scale=1 if opaque else 255/alpha if alpha else 0
            output[start+i]=max(0,min(255,round((top[i]*(1-f)+bottom[i]*f)*scale)))
            output[start+i+1]=max(0,min(255,round((top[i+1]*(1-f)+bottom[i+1]*f)*scale)))
            output[start+i+2]=max(0,min(255,round((top[i+2]*(1-f)+bottom[i+2]*f)*scale)))
            output[start+i+3]=round(alpha)
        rows={key:value for key,value in rows.items() if key>=y0}
    return dw, dh, output


def quad(points, size):
    if not isinstance(points, list) or len(points) != 4:
        raise ValueError('screen needs four clockwise corners: TL,TR,BR,BL')
    for point in points:
        if (not isinstance(point, list) or len(point) != 2 or
                any(type(n) not in (int, float) or not math.isfinite(n) for n in point) or
                not 0 <= point[0] < size[0] or not 0 <= point[1] < size[1]):
            raise ValueError('screen corner outside image')
    for i in range(4):
        a, b, c = points[i], points[(i+1)%4], points[(i+2)%4]
        if (b[0]-a[0])*(c[1]-b[1])-(b[1]-a[1])*(c[0]-b[0]) <= 0:
            raise ValueError('screen must be a convex clockwise quadrilateral')
    return points


def homography(points):
    rows = []
    for (x, y), (u, v) in zip(points, ((0, 0), (1, 0), (1, 1), (0, 1))):
        rows.extend([[x,y,1,0,0,0,-u*x,-u*y,u], [0,0,0,x,y,1,-v*x,-v*y,v]])
    for i in range(8):
        pivot = max(range(i, 8), key=lambda j: abs(rows[j][i]))
        rows[i], rows[pivot] = rows[pivot], rows[i]
        divisor = rows[i][i]
        if abs(divisor) < 1e-10:
            raise ValueError('singular screen perspective')
        rows[i] = [v/divisor for v in rows[i]]
        for j in range(8):
            if j != i:
                factor = rows[j][i]
                rows[j] = [a-factor*b for a,b in zip(rows[j], rows[i])]
    return [r[-1] for r in rows]


def project(base, ui, points, occlusions=()):
    w, h, pixels = base
    uw, uh, source = ui
    quad(points, (w,h))
    for box in occlusions:
        rect(box, (w,h))
    a,b,c,d,e,f,g,k = homography(points)
    output, changed = bytearray(pixels), 0
    for y in range(max(0, math.floor(min(p[1] for p in points))), min(h, math.ceil(max(p[1] for p in points))+1)):
        for x in range(max(0, math.floor(min(p[0] for p in points))), min(w, math.ceil(max(p[0] for p in points))+1)):
            denominator = g*x+k*y+1
            if abs(denominator) < 1e-10:
                continue
            u,v = (a*x+b*y+c)/denominator, (d*x+e*y+f)/denominator
            if -1e-8 <= u <= 1+1e-8 and -1e-8 <= v <= 1+1e-8 and not any(inside(x,y,r) for r in occlusions):
                sx,sy = round(max(0,min(1,u))*(uw-1)), round(max(0,min(1,v))*(uh-1))
                off,src=(y*w+x)*4,(sy*uw+sx)*4
                sa,da=source[src+3],pixels[off+3]
                alpha=sa*255+da*(255-sa)
                if sa:
                    for channel in range(3):
                        output[off+channel]=round((source[src+channel]*sa*255+pixels[off+channel]*da*(255-sa))/alpha)
                    output[off+3]=round(alpha/255)
                changed += 1
    if not changed:
        raise ValueError('screen is fully occluded')
    return w,h,output


def check_screen_locks(points, locks, occlusions):
    """Every screen pixel inside a named lock must be explicitly occluded."""
    a,b,c,d,e,f,g,k=homography(points)
    for box in locks.values():
        x,y,w,h=box
        for py in range(y,y+h):
            for px in range(x,x+w):
                den=g*px+k*py+1
                if abs(den)<1e-10:continue
                u,v=(a*px+b*py+c)/den,(d*px+e*py+f)/den
                if -1e-8<=u<=1+1e-8 and -1e-8<=v<=1+1e-8 and not any(inside(px,py,r) for r in occlusions):
                    raise ValueError('screen intersects protected region without explicit occlusion')


# Fixed instruction alphabet. Annotation is generated from the operation enum,
# not arbitrary text supplied on a reference image.
GLYPHS = dict(zip(' ACEILNOPRSTUWXY', [
    '00000000000000000000000000000000000',
    '01110100011000111111100011000110001',
    '01111100001000010000100001000001111',
    '11111100001000011110100001000011111',
    '11111001000010000100001000010011111',
    '10000100001000010000100001000011111',
    '10001110011010110011100011000110001',
    '01110100011000110001100011000101110',
    '11110100011000111110100001000010000',
    '11110100011000111110101001001010001',
    '01111100001000001110000010000111110',
    '11111001000010000100001000010000100',
    '10001100011000110001100011000101110',
    '10001100011000110101101011101110001',
    '10001100010101000100010101000110001',
    '10001100010101000100001000010000100',
]))
ANNOTATION_COLOUR = bytes((255, 0, 64, 255))
LABELS = {'replace-text':'REPLACE TEXT', 'wardrobe':'WEAR', 'person':'PERSON', 'ui':'UI'}


def annotate(base, box, operation):
    if operation not in LABELS:
        raise ValueError('annotation instruction outside finite operation list')
    w,h,pixels = base
    x,y,bw,bh = rect(box,(w,h))
    label = LABELS[operation]
    if bw < len(label)*6 or bh < 12:
        raise ValueError('annotation rectangle too small for instruction')
    output = bytearray(pixels)
    def put(px,py):
        output[(py*w+px)*4:(py*w+px+1)*4] = ANNOTATION_COLOUR
    for px in range(x,x+bw):
        put(px,y);put(px,y+bh-1)
    for py in range(y,y+bh):
        put(x,py);put(x+bw-1,py)
    for i,char in enumerate(label):
        for j,on in enumerate(GLYPHS[char]):
            if on == '1':
                put(x+2+i*6+j%5,y+2+j//5)
    return w,h,output
