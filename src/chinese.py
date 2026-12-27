"""Prepare page-scoped Chinese manuscripts with original visual assets."""
import re
from collections import Counter
from difflib import SequenceMatcher

import paper_assets
from sources import UserError
import translation_skill as skill

CAPTION = re.compile(r'^(?:图|表|附图|附表|Fig(?:ure)?\.?|Table)\s*[A-Za-z]?\d+(?:\.\d+)*\s*[:：.．]',re.I)
NUMBER = re.compile(r'^(?:[A-Z]|\d{1,2})(?:\.\d{1,2})*\.?$')
HEADING = re.compile(r'^(?:摘要|引言|参考文献|致谢|结论|附录|补充材料)$|^(?:附录\s*)?(?:[A-Z]|\d{1,2})(?:\.\d+)*[.、．]?\s+\D')
REFERENCE = re.compile(r'^\[(\d{1,4})\]\s*(.+)')
ZH = re.compile('[\u3400-\u9fff]')


def is_data(s):
    # Single cells and rows dominated by numbers. Never eat captions or full sentences.
    return (not CAPTION.match(s) and not HEADING.match(s) and not re.search('[，。？！；：]',s)
            and (len(s)<=23 or '↑' in s or '↓' in s or (len(ZH.findall(s))<=9 and len(re.findall(r'\d+',s))>=4)))


def compact_cells(lines):
    """Recover legacy translations with hundreds of isolated numeric table cells."""
    i = 0
    while i<len(lines):
        j = i
        while j<len(lines) and is_data(lines[j]):
            # Stop before headings such as "4.2 / 实验结果" and "A.4.1 / …".
            if (j+1<len(lines) and NUMBER.fullmatch(lines[j]) and not lines[j].startswith('0')
                    and re.match(r'[1-9]\.|[A-Z]\.',lines[j])
                    and (j+2==len(lines) or not is_data(lines[j+2]) or re.match(r'[A-Z]\.\d',lines[j+2]))
                    and len(lines[j+1])<=48 and len(ZH.findall(lines[j+1]))>=4
                    and not re.search(r'[，。！？：↑↓]',lines[j+1])):
                break
            j += 1
        if j==i:
            yield lines[i]
            i += 1
            continue
        run = lines[i:j]
        numeric = sum(bool(re.search(r'\d',s)) and len(ZH.findall(s))<4 for s in run)
        if len(run)>=5 and numeric>=4 and numeric>=len(run)*0.24:
            yield '【图表数据】'
        else:
            yield from run
        i = j


CAP=re.compile(r'^(图|表|附图|附表|Fig(?:ure)?\.?|Table)\s*([A-Za-z]?\d+(?:\.\d+)*[a-z]?|[IVX]+)\s*[:：.．]\s*(.*)',re.I)
ID=re.compile(r'^【公式\s*([A-Za-z]?\d+(?:\.\d+)?[a-z]?)】$')
END=re.compile(r'[。？！：；.!?]([”」）】])?$')


def lines_for_page(text,page,assets,offline):
    text=re.sub(r'\\\[(.*?)\\\]',lambda m:'\n'+' '.join(m[0].splitlines())+'\n',text,flags=re.S)
    text=re.sub(r'【原件：(?:无编号式|式|插图)[A-Za-z\d.-]+】',lambda m:'\n'+m[0]+'\n',text)
    lines=[s.strip() for s in text.splitlines() if s.strip()]
    if len(lines)>1 and lines[-1]==str(page):lines.pop()
    # Join split bibliography entries without abbreviating authors or source titles.
    ids=[i for i,s in enumerate(lines) if REFERENCE.match(s)]
    if len(ids)>=3 and not any(ZH.search(s) for s in lines[ids[0]:]):
        parts=lines[:ids[0]]
        for i,j in zip(ids,ids[1:]+[len(lines)]):
            parts.append(re.sub(r'(?<=[a-z])- (?=[a-z])','-', ' '.join(lines[i:j])))
        return parts
    if offline and any(k[0] in '图表' for k in assets):
        # Only condense isolated numeric cells when the corresponding image exists.
        labels=[]
        for i,s in enumerate(lines):
            m=CAP.match(s)
            if not m:continue
            key=('表' if m[1].lower() in ('表','附表','table') else '图')+m[2]
            if key in assets:labels.append((i,key))
        for k in range(len(labels)-1,-1,-1):
            i,key=labels[k]
            if key.startswith('表'):
                end=next((j for j in range(i+1,len(lines)) if CAP.match(lines[j])),len(lines))
                body=list(compact_cells(lines[i+1:end]))
                if len(body)>1 and body[1]=='【图表数据】' and END.search(body[0]) and len(body[0])<80:
                    lines[i]+=body.pop(0)
                lines[i+1:end]=[s for s in body if s!='【图表数据】']
            else:
                # Examples embedded in a figure can contain long paragraphs.
                # Only strip chart axes, never prose, while migrating a legacy file.
                j=i
                while j and (is_data(lines[j-1]) or lines[j-1].startswith(('提示：','Prompt:'))): j-=1
                if j<i and '【图表数据】' in compact_cells(lines[j:i]):del lines[j:i]
    return lines


def paragraphs(text,page,assets,offline):
    lines=lines_for_page(text,page,assets,offline)
    i=0
    while i<len(lines):
        s=lines[i]
        i+=1
        following=lines[i] if i<len(lines) else ''
        if s=='【图表数据】':
            if not assets:yield 'body',f'〔图表数据请核对原文第 {page} 页〕'
            continue
        s=s.removeprefix('**').removesuffix('**') if s.count('**')==2 and s.startswith('**') and s.endswith('**') else s
        label=CAP.match(s)
        if label:
            typ='表' if label[1].lower() in ('表','附表','table') else '图'
            yield 'caption',typ+' '+label[2]+'：'+label[3]
        elif re.fullmatch(r'【原件：(无编号式|式|插图)[A-Za-z]?\d+[a-zA-Z.0-9-]*】',s):
            yield 'formula',s[4:-1]
        elif ID.match(s):yield 'formula','式'+ID.match(s)[1]
        elif s.startswith(r'\[') and s.endswith(r'\]'):
            tag=re.search(r'\\tag\{([\w.]+)\}',s)
            if tag and '式'+tag[1] in assets and skill.check_formulas(s)[1]:
                yield 'formula','式'+tag[1]
            else:yield 'math',s
        elif (re.fullmatch(r'[(（]\d+[)）]',following) and re.search(r'=|∼|_\{|∑',s)
              and '式'+following[1:-1] in assets):
            yield 'formula','式'+following[1:-1]
            i+=1
        elif NUMBER.fullmatch(s) and following and len(following)<48 and ZH.search(following) and not following.startswith('【'):
            yield 'heading',s+'  '+following
            i+=1
        elif s.startswith('#') or len(s)<=55 and (HEADING.match(s) or s.endswith('论文检查清单')):
            yield 'heading',s.lstrip('# ')
        elif REFERENCE.match(s) and not ZH.search(s):yield 'ref',s
        elif len(s)<=22 and s.endswith('。') and not re.search('[，,。]',s[:-1]) and not s[0].isdigit():
            yield 'sub',s
        else:yield 'body',s


def join(a,b):
    for n in range(min(8,len(a),len(b)),0,-1):
        if a.endswith(b[:n]) and ZH.search(b[:n]):return a+b[n:]
    return a+(' ' if a[-1:].isascii() and b[:1].isascii() else '')+b


def clean_cache(texts,plan):
    # Old cache entries contain the translated running titles and diagram text.
    # Only discard a running title paired with a repeated dated venue line.
    pages=[[s.strip() for s in t.splitlines() if s.strip()] for t in texts]
    dates=Counter(r[1] for r in pages[1:] if len(r)>1 and re.match(
        r"^[A-Z][A-Za-z-]{1,16}\s*['’]?\d{2}.*20\d\d",r[1]))
    for r,meta in zip(pages[1:],plan['pages'][1:]):
        if len(r)>1 and dates[r[1]]>=2 and 15<len(r[0])<130 and not END.search(r[0]):
            del r[:2]
        key=meta.get('openingFigure')
        if not key:continue
        # Never elide surrounding text based on its length. Check the original
        # panel's number sequence before removing a duplicate OCR rendering.
        n=next((i for i,s in enumerate(r) if CAP.match(s) and
                '图'+CAP.match(s)[2]==key),0)
        numbers=re.findall(r'\d+', ' '.join(r[:n]))
        if n and len(numbers)>10 and SequenceMatcher(None,numbers,meta['openingNumbers']).ratio()>.94:
            del r[:n]
    return ['\n'.join(page) for page in pages]


def manuscript(p,texts,assets,offline):
    rows=[]
    for n,(text,images) in enumerate(zip(texts,assets),1):
        page=list(paragraphs(text,n,images,offline))
        # In older translations, qualitative examples sometimes precede the actual
        # figure caption. Keep them with their figure instead of splicing them into prose.
        if offline and n>1:
            idx=next((i for i,(kind,txt) in enumerate(page) if kind=='caption' and txt.startswith('图')),0)
            if idx and all(k=='body' and re.match(r'^.{1,35}[：:]',v) for k,v in page[:idx]):
                page[:idx+1]=[page[idx]]+[('example',v) for _,v in page[:idx]]
        if n==1:
            # Prefer the translated title printed in the paper over the digest headline.
            title=p.get('zh') or p['title']
            if (page and len(page[0][1])<=130 and not HEADING.match(page[0][1])
                    and (page[0][1]==title or any(v=='摘要' for _,v in page[1:14]))):
                title=page.pop(0)[1]
            rows.append(('title',title,n))
            before=next((j for j,(k,_) in enumerate(page) if k=='heading'),0)
            if before and all(k=='body' and len(t)<130 for k,t in page[:before]):
                page[:before]=[('byline','  ·  '.join(s for _,s in page[:before]))]
        if not text:
            page.append(('body',f'〔原文第 {n} 页没有可提取的文字〕'))
        # Keep source page associations intact, especially around full-width figures.
        for k,v in page:
            if (offline and k=='body' and rows and rows[-1][0]=='body' and rows[-1][2]==n
                and not re.match(r'^(系统|用户（.+）|System|User \(.*\))$',rows[-1][1])
                and not re.match(r'^(系统|用户（.+）|System|User \(.*\))$',v)
                and not END.search(rows[-1][1]) and not re.match(r'^.{1,12}[：:]',v) and not v.startswith(('•','●','*'))
                and (len(v)<16 or len(rows[-1][1])<20)):
                v=join(rows.pop()[1],v)
            rows.append((k,v,n))
    return rows


def markdown(rows,assets):
    parts=[]
    included=[]
    def insert(n,key):
        file=assets[n-1].get(key)
        if not file:
            raise UserError(f'原文第 {n} 页的{key}没有可用素材，已停止导出。')
        elif file.name not in included:
            parts.append('!['+key+'](assets/'+file.name+')')
            included.append(file.name)
    checklist=False
    page=0
    for kind,value,n in rows:
        if n!=page:
            parts.append(f'<!-- source-page: {n} -->')
            page=n
        if not value: continue
        line=skill.inline(value)
        if kind=='title':parts.append('# '+line)
        elif kind=='heading':
            level=min(4,2+value.split()[0].strip('.').count('.'))
            if checklist and re.match(r'^\d+\. ',value):level=3
            if value.endswith('论文检查清单'):checklist=True
            parts.append('#'*level+' '+line)
        elif kind=='caption':
            m=CAP.match(value)
            key=m[1]+m[2]
            if key[0]=='图' and key in assets[n-1]:insert(n,key)
            parts.append(line)
            if key[0]=='表' and key in assets[n-1]:insert(n,key)
        elif kind=='formula':insert(n,value)
        elif kind=='sub':parts.append('**'+line.rstrip('。')+'**')
        elif kind in ('ref','example'):parts.append('*'+line+'*')
        elif kind=='math':parts.append(line)
        elif checklist and value.startswith(('•','●','指南：')):parts.append('*'+line+'*')
        else:parts.append('&#8203;'+line)
    return '\n\n'.join(parts)+'\n',included


def compose(out,p,texts,assets,folder,source,signature,progress,offline,plan):
    from reading import pdf_module
    fitz=pdf_module()
    if len(texts)!=len(assets):raise UserError('译稿不完整，已保留原文。')
    if offline:texts=clean_cache(texts,plan)
    rows=manuscript(p,texts,assets,offline)
    rows=paper_assets.restore(rows,assets,plan,folder,source,offline)
    draft,included=markdown(rows,assets)
    path=skill.build(folder,p,draft,source,signature,progress,offline,included,plan)
    with fitz.open(path) as translated:
        if (not translated.get_toc() or not any(ZH.search(pg.get_text()) for pg in translated)
            or any('\ufffd' in pg.get_text()
                   for pg in translated)):
            raise UserError('中文 PDF 的文字、书签或页面校验未通过。已保留译稿。')
        out.insert_pdf(translated)
        out.set_toc(translated.get_toc())
