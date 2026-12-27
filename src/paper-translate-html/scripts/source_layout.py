"""Build a page-scoped source inventory before translation. Coordinates are PDF points."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
from statistics import median

# The app injects the same engine that opened the document. Standalone use
# continues to work without importing PaperDay or its runtime configuration.
if 'fitz' not in globals():
    import pymupdf as fitz
from PIL import Image

LABEL = re.compile(r'^(?:supplement(?:ary)?\s+)?(fig(?:ure)?\.?|table|图|表|附图|附表)\s*'
                   r'([A-Z]?\d+(?:\.\d+)*[a-z]?|[IVX]+)\s*(?:[：:|．]|[.](?!\d)|[—–]|\s+-\s+|$)',re.I)
TAG = re.compile(r'[(（]([A-Za-z]?\d+(?:\.\d+)*[a-z]?)[)）]\s*$')
DISPLAY = re.compile(r'[=∈∑∫∏≡≈≤≥≔↦∝∼]')
ROW = re.compile(r'[\w\u3400-\u9fff]')
MATH_PART = re.compile(r'[{}|∑∫∏√∂±≤≥∞]')
MATHFONT = re.compile(r'math|cmmi|cmsy|txmi|symbol|stix|cmex|msam|txsy',re.I)


def digest(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for block in iter(lambda:f.read(262144),b''):
            h.update(block)
    return h.hexdigest()


def rows(page):
    data=page.get_text('dict',flags=fitz.TEXTFLAGS_DICT & ~fitz.TEXT_PRESERVE_IMAGES)
    for b in data['blocks']:
        if b['type']: continue
        for ln in b['lines']:
            spans=ln['spans']
            text=''.join(s['text'] for s in spans).strip()
            if not text: continue
            style=max(spans,key=lambda s:len(s['text']))
            fonts=' '.join(s['font'] for s in spans)
            yield (fitz.Rect(ln['bbox']),text,round(style['size'],1),bool(MATHFONT.search(fonts)),bool(style['flags']&16))


def header_id(t):
    return re.sub(r'\s+',' ',re.sub(r'\d+','#',t)).strip()


def geometry(lines,w,h):
    # Require sustained parallel prose in the two halves. Tables and title blocks
    # do not count as evidence for two columns.
    body=[(r,t,size) for r,t,size,_,_ in lines if .09*h<r.y0<.93*h and
          len(ROW.findall(t))>=19 and r.width>.22*w and r.height<26]
    left=[r for r,t,s in body if r.x1<w*.509]
    right=[r for r,t,s in body if r.x0>w*.491]
    pairs=sum(any(abs(r.y0-q.y0)<18 for q in right) for r in left)
    across=sum(r.x0<w*.40 and r.x1>w*.60 for r,_,_ in body)
    cols=2 if pairs>=4 and min(len(left),len(right))>=4 and pairs*2>=across else (1 if across>=5 else 0)
    body_size=Counter(s for _,_,s in body).most_common(1)
    return cols,(body_size[0][0] if body_size else None),[r for r,_,_ in body]


def frame(doc):
    observations=[]; repetition=Counter()
    for pg in doc:
        w,h=pg.rect.width,pg.rect.height
        lines=list(rows(pg))
        observations.append(geometry(lines,w,h))
        repetition.update(set(header_id(t) for r,t,*_ in lines if r.y1<h*.10 or r.y0>h*.91))
    votes=Counter(n for n,_,_ in observations if n)
    default=votes.most_common(1)[0][0] if votes else 1
    typical=median([size for _,size,_ in observations if size] or [10])
    result=[]
    for pg,(mode,size,body) in zip(doc,observations):
        w,h=pg.rect.width,pg.rect.height
        def clamp(value,a,b):return round(max(a,min(b,value)),1)
        cols=mode or default
        margin=min([r.x0 for r in body if .037*w<r.x0<w*.35] or [.09*w])
        if cols==2:
            # Use the most common left/right edges, not the short last lines.
            ends=sorted(r.x1 for r in body if r.x1<w*.51)
            starts=sorted(r.x0 for r in body if r.x0>w*.49)
            gap=starts[len(starts)//4]-ends[len(ends)*3//4] if starts and ends else .034*w
        else:gap=0
        result.append(dict(width=round(w,2),height=round(h,2),columns=cols,
                           margin=clamp(margin,.052*w,.18*w),gap=clamp(gap,12,28) if cols==2 else 0,
                           font=clamp(size or typical,8.6,11.5),sparse=len(body)<4))
    return result,{k for k,v in repetition.items() if v>=2 and len(k)>3}


def overlap(a,b):
    return max(0,min(a.x1,b.x1)-max(a.x0,b.x0))


def union(rects):
    box=fitz.Rect()
    for r in rects:box|=r
    return box


def side(r,bounds,cols):
    m=bounds.width/2
    if cols==2:
        if r.x1<=m+3:return fitz.Rect(0,0,m,bounds.height)
        if r.x0>=m-3:return fitz.Rect(m,0,bounds.width,bounds.height)
    return bounds


def table_box(cap, lines, rules, space, previous=()):
    # Score both sides. Stop at other captions, prose or a large empty gap;
    # a tall body of aligned cells can be arbitrarily far from its header.
    candidates=[]
    for sign in (1,-1):
        def distance(r):
            return r.y0-cap.y1 if sign>0 else cap.y0-r.y1
        nearby=[r for r in rules if r.width>max(42,cap.width*.25)
                and overlap(cap,r)>.36*min(cap.width,r.width)
                and r.x0-10<=(cap.x0+cap.x1)/2<=r.x1+10 and distance(r)>=-2]
        nearby.sort(key=distance)
        if not nearby or distance(nearby[0])>34:continue
        first=nearby[0]; group=[first]
        for r in nearby[1:]:
            if overlap(r,first)<.72*max(r.width,first.width):continue
            low,high=sorted((r.y0,group[-1].y0))
            if high-low<2:continue
            inside=[(b,t) for b,t,*_ in lines if low<(b.y0+b.y1)/2<high and overlap(b,first)>b.width*.55]
            if any(LABEL.match(t) for _,t in inside):break
            if any(b.width>first.width*.81 and len(t.split())>8 and re.search('[.!?]$',t) for b,t in inside): break
            if high-low>70 and not inside: break
            if high-low>44 and inside:
                ys=sorted({low,high,*((b.y0+b.y1)/2 for b,_ in inside)})
                if max(b-a for a,b in zip(ys,ys[1:]))>45:break
            group.append(r)
        if len(group)<2:continue
        y0,y1=sorted((first.y0,group[-1].y0))
        if y1-y0<9:continue
        x0=min(r.x0 for r in group); x1=max(r.x1 for r in group)
        area=fitz.Rect(x0-2,y0-1.1,x1+2,y1+1.1)
        # A header-only crop is never a complete table.
        if y1-y0<21 and len(group)==2:continue
        if not any(y0<(b.y0+b.y1)/2<y1 and overlap(b,area)>0 for b,t,*_ in lines):continue
        if any(b and (area & b).get_area()>.65*area.get_area() for b in previous):continue
        candidates.append((distance(first),area))
    if candidates:return min(candidates,key=lambda v:v[0])[1]
    # Borderless: require multiple aligned rows, not a nearby paragraph.
    for sign in (1,-1):
        cells=[]
        base=cap.y1 if sign>0 else cap.y0
        for r,t,*other in sorted(lines,key=lambda a:sign*a[0].y0):
            if overlap(space,r)<r.width*.7 or sign*((r.y0+r.y1)*.5-base)<1:continue
            if sign*((r.y0+r.y1)*.5-base)>26 or LABEL.match(t):break
            if len(t.split())>9 and not re.search(r'\d.*\d.*\d',t):break
            if r.width>.80*space.width and not re.search(r'\d.*\d',t):break
            cells.append(r);base=r.y1 if sign>0 else r.y0
        if len(cells)>=4 and union(cells).height>21 and sum(any(q.x0>r.x1 and abs(q.y0-r.y0)<4 for q in cells) for r in cells)>=2:
            return union(cells)+(-2,-1,2,1)


def figure_box(cap,lines,art,space):
    # Merge stacked panels, including vector-only boxes containing long text.
    # Keep the nearest region and its labels. Running heads are not part of it.
    top=max((b.y1 for b,t,*_ in lines if b.y1<cap.y0 and overlap(b,space)>0 and LABEL.match(t)),default=0)
    for sign in (-1,1):
        edge=cap.y0 if sign<0 else cap.y1
        def gap(r): return edge-r.y1 if sign<0 else r.y0-edge
        pieces=sorted([r for r in art if gap(r)>=-2 and (r.y0>=top-2 or sign==1)
                       and overlap(r,space)>.55*r.width and r.height<space.height*.88 and r.y0>=0],key=gap)
        cluster=[]
        for r in pieces:
            if gap(r)> (48 if not cluster else 24):break
            if gap(r)>8 and any((b.y0+b.y1)/2>min(edge,r.y1 if sign<0 else r.y0)
                               and (b.y0+b.y1)/2<max(edge,r.y1 if sign<0 else r.y0)
                               and overlap(b,space)>.6*b.width
                               and (LABEL.match(t) or len(t.split())>=8) for b,t,*_ in lines):break
            cluster.append(r)
            edge=min(edge,r.y0) if sign<0 else max(edge,r.y1)
        if not cluster:continue
        box=union(cluster)
        if box.width<32 or box.height<12:continue
        # Text outside the raster (axis labels, legend), possibly in a different block.
        for b,t,*_ in lines:
            if overlap(b,space)<.6*b.width or LABEL.match(t):continue
            if sign<0 and (b.y0>=cap.y0-1 or b.y1<box.y0-8):continue
            if sign>0 and (b.y1<=cap.y1+1 or b.y0>box.y1+8):continue
            if b.y1<box.y0 and len(t.split())>=6:continue
            if b.y0<box.y0-10 or b.y1>box.y1+20:continue
            if len(t.split())<10 or b.intersects(box):box|=b
        box+=(-2,-1,2,1)
        if sign<0:box.y1=min(box.y1,cap.y0-.3)
        else:box.y0=max(box.y0,cap.y1+.3)
        return box


def math_regions(lines,bounds,cols,occupied):
    items=[]; tags=[]; signals=[]
    for r,t,sz,is_math,bold in lines:
        if any((r&b).get_area()>.55*r.get_area() for b in occupied):continue
        scope=side(r,bounds,cols)
        m=TAG.search(t)
        if m and r.x1>scope.x0+scope.width*.62 and (m.start()==0 or DISPLAY.search(t) and len(t.split())<13):
            tags.append((r,'式'+m[1],scope))
        words=re.findall(r'[A-Za-z]{3,}',t)
        if len(words)>=4 and not is_math:continue
        if len(words)>=6 or (len(t)>65 and not is_math):continue
        if (is_math or DISPLAY.search(t) or TAG.fullmatch(t) or
            re.match(r'^[\d\s(){}\[\],=.+−*∏∑π_∞|/]+$',t)):
            items.append((r,t))
            if (DISPLAY.search(t) and len(words)<=2 and r.x0>scope.x0+scope.width*.14
                    and r.x1<scope.x1-scope.width*.08 and not re.match(r'^\d+\s*:',t)):
                signals.append((r,scope))
    def collect(r,scope):
        box=fitz.Rect(r);cy=(r.y0+r.y1)/2
        near=[b for b,t in items if overlap(b,scope)>.8*b.width and abs((b.y0+b.y1)/2-cy)<max(6,r.height*.65)]
        box=union([box,*near])
        for b,t in items:
            if b.x0>box.x1+2 or b.x1<box.x0-2:continue
            if abs((b.y0+b.y1)/2-cy)<17 and b.height<r.height*1.2 and (len(t)<13 or (len(t)<60 and MATH_PART.search(t) and len(re.findall(r'[A-Za-z]{3,}',t))<=3)) and not TAG.fullmatch(t):
                box|=b
        return (box+(-2,-1.5,2,1.5))&bounds
    tagged=[]
    for r,key,scope in tags:
        box=collect(r,scope)
        if box.width<=r.width+6 and TAG.fullmatch(next(t for b,t,*_ in lines if b==r)):
            box=fitz.Rect(scope.x0,r.y0-11,scope.x1,r.y1+11)&bounds
        tagged.append(box)
        yield key,box
    count=0; used=tagged
    for r,scope in signals:
        if any(b.y0-4<(r.y0+r.y1)/2<b.y1+4 and overlap(b,scope)>0 for b in used):continue
        box=collect(r,scope)
        if abs((box.x0+box.x1-scope.x0-scope.x1)/2)>scope.width*.18:continue
        if any(overlap(b,scope)>0 and abs(b.y0-r.y0)<5 and len(re.findall(r'[a-zA-Z]{2,}',t))>=4 for b,t,*_ in lines):continue
        if any(b.intersects(box) and re.match(r'^(Require|Ensure|Input|Output|Algorithm)\b',t,re.I)
               for b,t,*_ in lines):continue
        count+=1;used.append(box)
        yield '无编号式'+str(count),box


def analyze(pg,meta,repeated):
    bounds=pg.rect*pg.derotation_matrix
    lines=list(rows(pg))
    omitted=set()
    for i,(r,t,*_) in enumerate(lines):
        if ((r.y1<bounds.height*.10 or r.y0>bounds.height*.91) and
            not LABEL.match(t) and (header_id(t) in repeated or re.fullmatch(r'[-– ]*\d{1,6}[-– ]*',t))):
            omitted.add(i)
    lines=[line for i,line in enumerate(lines) if i not in omitted]
    drawings=pg.get_drawings()
    rules=[d['rect'] for d in drawings if d['rect'].height<=1.6 and d['rect'].width>42]
    rasters=[fitz.Rect(im['bbox']) for im in pg.get_image_info() if im['width']>=12 and im['height']>=12]
    rasters=[r for r in rasters if (r & bounds).get_area()>.8*r.get_area()]
    art=rasters+[d['rect'] for d in drawings if d['rect'].width>4 and d['rect'].height>3]
    entries={}
    def add(key,box):
        base=key
        for i in range(2,len(entries)+2):
            if key not in entries:break
            key=base+'-'+str(i)
        entries[key]=(box & bounds) if box else None
    for idx,(r,t,sz,_,bold) in enumerate(lines):
        m=LABEL.match(t)
        if not m:continue
        cap=fitz.Rect(r)
        space_width=side(cap,bounds,meta["columns"]).width
        for b,text,size,_,isbold in lines[idx+1:idx+12]:
            if (b.y0<cap.y1-3 or b.y0>cap.y1+5 or overlap(b,cap)<.25*b.width or
                abs(size-sz)>.6 or LABEL.match(text) or (isbold!=bold and cap.width<space_width*.58)):break
            if any(cap.y1-1<=q.y0<=b.y0+1 and overlap(q,cap)>0 for q in rules):break
            cap|=b
        space=side(cap,bounds,meta['columns'])
        table=m[1].lower() in ('表','附表','table')
        # A short left-aligned caption may still refer to a spanning figure.
        if not table and any(r.width>bounds.width*.55 and overlap(cap,r)>.5*cap.width
                             and min(abs(r.y1-cap.y0),abs(r.y0-cap.y1))<30 for r in art):
            space=bounds
        box=table_box(cap,lines,rules,space,entries.values()) if table else figure_box(cap,lines,art,space)
        if table and box is None:
            images=[r for r in rasters if overlap(r,space)>r.width*.6 and min(abs(r.y1-cap.y0),abs(r.y0-cap.y1))<18]
            if images:box=union(images)
        key=('表' if table else '图')+m[2]
        if box is None and key in entries:continue
        add(key,box)
    occupied=[v for v in entries.values() if v]
    for key,box in math_regions(lines,bounds,meta['columns'],occupied):
        add(key,box)
    for im in rasters:
        if im.width<60 or im.height<35 or im.get_area()<bounds.get_area()*.009:continue
        if not any((im&b).get_area()>.8*im.get_area() for b in occupied):
            add('插图'+str(len(entries)+1),im)
    return lines,entries


def save_box(pg,box,path):
    rect=(box*pg.rotation_matrix)&pg.rect
    if rect.is_empty or rect.width<6 or rect.height<3:return None
    gray=pg.get_pixmap(clip=rect,colorspace=fitz.csGRAY,alpha=False)
    ink=Image.frombytes('L',(gray.width,gray.height),gray.samples).point(lambda c:255 if c<240 else 0).getbbox()
    if not ink:return None
    x,y,z,w=ink
    rect=fitz.Rect(gray.x+x-2,gray.y+y-1,gray.x+z+2,gray.y+w+1)&rect
    pix=pg.get_pixmap(clip=rect,dpi=min(400,int(72*(18000000/rect.get_area())**.5)),alpha=False)
    pix.save(path)
    info=dict(source_page=pg.number+1,source_bbox_pt=list(rect),width_pt=round(rect.width,2),
              pixels=[pix.width,pix.height],sha256=digest(path))
    path.with_suffix('.layout.json').write_text(json.dumps(info),encoding='utf-8')
    return info


def reading_order(lines,meta):
    # Only adjust obviously interleaved text streams. Partition the page at
    # spanning elements so titles and full-width captions remain in place.
    if meta['columns']!=2:return lines
    mid=meta['width']/2
    result=[];run=[]
    def flush():
        sides=[b.x0>=mid for b,t,*_ in run if len(t)>20 and b.width>100]
        if sum(a!=b for a,b in zip(sides,sides[1:]))>=5:
            result.extend(sorted(run,key=lambda line:line[0].x0>=mid))
        else:result.extend(run)
        run.clear()
    for line in lines:
        b=line[0]
        if b.x0<mid-3 and b.x1>mid+3:
            flush();result.append(line)
        else:run.append(line)
    flush()
    return result


def inspect(doc,folder):
    folder=Path(folder);dest=folder/'assets';dest.mkdir(parents=True,exist_ok=True)
    pages,repeated=frame(doc)
    texts=[]
    known=set()
    for pg,meta in zip(doc,pages):
        lines,entries=analyze(pg,meta,repeated)
        # A prose reference such as "Table 1. Across ..." on a later page
        # is not a second caption. Keep the sentence for translation.
        for key,box in list(entries.items()):
            if box is None and key in known and any(
                re.match(r'^(?:Table|Fig(?:ure)?\.?)\s+'+re.escape(key[1:])+r'\.\s+[A-Z]',t)
                and not bold for b,t,sz,ma,bold in lines):
                del entries[key]
        known.update(k for k,b in entries.items() if b)
        meta['items']=[]
        for key,box in entries.items():
            prefix=next(v for k,v in [('无编号式','math'),('式','eq'),('图','fig'),('表','table'),('插图','image')] if key.startswith(k))
            suffix=re.search('[a-zA-Z0-9.-]+$',key)[0]
            file=dest/f'{prefix}-{pg.number+1:03d}-{suffix}.png'
            info=save_box(pg,box,file) if box else None
            meta['items'].append(dict(key=key,file=file.name if info else None,
                                      sha256=info['sha256'] if info else None,
                                      rect=info['source_bbox_pt'] if info else None))
        protected={it['key']:entries[it['key']] for it in meta['items'] if it['file']}
        text=[];sent=set();math_count=0
        for r,t,sz,math,bold in reading_order(lines,meta):
            # Replace only rows entirely inside a verified crop. Captions,
            # surrounding prose and overlapping footnotes still get translated.
            key=next((k for k,b in protected.items() if
                      (b&r).get_area()>.87*r.get_area()),None)
            if key and key.startswith(('式','无编号式')) and len(re.findall(r'[a-zA-Z]{3,}',t))>=4:
                key=None
            if key and not LABEL.match(t):
                if key.startswith(('式','无编号式','插图')) and key not in sent:
                    text.append(f'【原件：{key}】')
                    sent.add(key)
                continue
            if math and len(re.findall(r'[a-zA-Z]{3,}',t))>=4 and DISPLAY.search(t):
                math_count+=1
            text.append(t)
        for key in protected:
            if key.startswith(('式','无编号式','插图')) and key not in sent:
                text.append(f'【原件：{key}】')
        # Record if the page starts inside an illustrated panel, to identify
        # duplicate, detached OCR data in pre-layout translations.
        if lines:
            leading=next((k for k,b in protected.items() if k.startswith('图')
                          and b.contains(lines[0][0]) and b.y0<pg.rect.height*.22),None)
            if leading:
                meta['openingFigure']=leading
                meta['openingNumbers']=re.findall(r'\d+', ' '.join(t for b,t,*_ in lines
                          if protected[leading].contains(b)))
        meta['inlineMath']=math_count
        texts.append('\n'.join(text))
    plan=dict(version=2,pages=pages,sourceSHA256=digest(doc.name) if doc.name and Path(doc.name).is_file() else None)
    (folder/'source-layout.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2),encoding='utf-8')
    return plan,texts



def verify(pdf,plan,assets,folder):
    """Check printed image instances, not just the count in the HTML."""
    expected=Counter()
    for name in assets:
        with Image.open(Path(folder)/'assets'/name) as im:
            expected[im.size]+=1
    sizes=[(p['width'],p['height']) for p in plan['pages']]
    actual=Counter()
    with fitz.open(pdf) as doc:
        if not len(doc) or doc.needs_pass:raise ValueError('无法打开中文 PDF。')
        pages=len(doc)
        seen=set()
        for p in doc:
            bounds=p.rect
            for size in set(sizes):
                if abs(bounds.width-size[0])<1.6 and abs(bounds.height-size[1])<1.6:
                    seen.add(size)
                    break
            else:raise ValueError(f'第 {p.number+1} 页的纸张尺寸与原稿不符。')
            for im in p.get_image_info():
                r=fitz.Rect(im['bbox'])
                if r.is_empty or not (bounds+(-1,-1,1,1)).contains(r):
                    raise ValueError(f'第 {p.number+1} 页有素材越界。')
                actual[im['width'],im['height']]+=1
        if seen!=set(sizes):raise ValueError('部分原稿纸张尺寸缺失。')
    if expected-actual:raise ValueError(f'有 {sum((expected-actual).values())} 处原稿素材未完整写入 PDF。')
    return dict(sourcePages=len(sizes),outputPages=pages,columns=[p['columns'] for p in plan['pages']],
                items=sum(len(p['items']) for p in plan['pages']),embedded=sum(expected.values()),
                recoveredPages=[i for i,p in enumerate(plan['pages'],1) if p.get('fallback')],
                restored={str(i):p['restored'] for i,p in enumerate(plan['pages'],1) if p.get('restored')})


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('source',type=Path)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--verify',type=Path,help='Check the printed PDF against source-layout.json')
    parser.add_argument('--crop',nargs=6,metavar=('PAGE','KEY','LEFT','TOP','RIGHT','BOTTOM'))
    args=parser.parse_args()
    if args.crop:
        number,key,*coords=args.crop
        i=int(number)
        manifest=args.out/'source-layout.json'
        plan=json.loads(manifest.read_text(encoding='utf-8'))
        if not 1<=i<=len(plan['pages']) or digest(args.source)!=plan['sourceSHA256']:
            raise SystemExit('页码或原文与清单不符。')
        items=plan['pages'][i-1]['items']
        old=next((it for it in items if it['key']==key),None)
        name=f'crop-{i:03d}-{hashlib.sha256(key.encode()).hexdigest()[:12]}.png'
        with fitz.open(args.source) as doc:
            info=save_box(doc[i-1],fitz.Rect(list(map(float,coords))),args.out/'assets'/name)
        if not info: raise SystemExit('裁图没有内容，请核实坐标。')
        entry=dict(key=key,file=name,sha256=info['sha256'],rect=info['source_bbox_pt'])
        if old:old.update(entry)
        else:items.append(entry)
        manifest.write_text(json.dumps(plan,ensure_ascii=False,indent=2),encoding='utf-8')
        print(name)
    elif args.verify:
        plan=json.loads((args.out/'source-layout.json').read_text(encoding='utf-8'))
        if digest(args.source)!=plan['sourceSHA256']:raise SystemExit('原文已改变，请重新扫描。')
        files=[]
        for n,page in enumerate(plan['pages'],1):
            for m in page['items']:
                if not m['file'] or digest(args.out/'assets'/m['file'])!=m['sha256']:
                    raise SystemExit(f"请核实第 {n} 页的{m['key']}并更新裁图。")
                files.append(m['file'])
        print(json.dumps(verify(args.verify,plan,files,args.out),ensure_ascii=False))
    else:
        with fitz.open(args.source) as pdf:
            plan,texts=inspect(pdf,args.out)
        (args.out/'source-text.json').write_text(json.dumps(texts,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps({'pages':len(plan['pages']),'needsReview':[
            [i,m['key']] for i,p in enumerate(plan['pages'],1) for m in p['items'] if not m['file']]},ensure_ascii=False))
