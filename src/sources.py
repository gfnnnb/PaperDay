"""Fetch bibliographic records from named conference programmes, Crossref and arXiv."""
import concurrent.futures
import datetime as dt
import hashlib
import html
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
import unicodedata
from urllib.parse import urlencode, urlparse
import xml.etree.ElementTree as ET
import platform_io

DEFAULT_ROOT = (Path(os.environ.get('LOCALAPPDATA',Path.home()/'AppData/Local'))/'PaperDay'
                if platform_io.WINDOWS else Path.home()/'Library/Application Support/PaperDay')
ROOT = Path(os.environ.get("PAPERDAY_HOME", DEFAULT_ROOT))
CACHE = ROOT / 'cache'
HOSTS = {'NeurIPS':'neurips.cc', 'ICLR':'iclr.cc', 'CVPR':'cvpr.thecvf.com', 'ICML':'icml.cc'}
CONFERENCES = (*HOSTS,'KDD')
JOURNALS = {'Nature':'0028-0836', 'Science':'0036-8075', 'Cell':'0092-8674',
            'Nature Communications':'2041-1723','Nature Medicine':'1078-8956',
            'Nature Machine Intelligence':'2522-5839', 'Medical Image Analysis':'1361-8415',
            'IEEE Transactions on Medical Imaging':'0278-0062', 'The Lancet Digital Health':'2589-7500'}
class UserError(Exception):
    pass

def text(s):
    return ' '.join(html.unescape(re.sub(r'<[^>]*>', ' ', str(s or ''))).split())

def norm(s):
    return re.sub(r'[^a-z0-9\u4e00-\u9fff]+',' ',unicodedata.normalize('NFKC',s).lower()).strip()

def key(s):
    return norm(s).replace(' ','')

def fetch(url, age=86400, timeout=28, refresh=False):
    CACHE.mkdir(parents=True, exist_ok=True)
    name = CACHE / hashlib.sha256(url.encode()).hexdigest()
    if not refresh and name.exists() and time.time()-name.stat().st_mtime < age:
        return name.read_text(encoding='utf-8')
    # Some inbox Windows curl builds do not support --compressed.
    compression=[] if platform_io.WINDOWS else ['--compressed']
    try:
        p = subprocess.run([platform_io.curl_path(),'-q','--proto','=https','-fsSL',*compression,'--max-time',str(timeout),
            '--connect-timeout','9','--max-filesize','45000000','-A',platform_io.user_agent('1.0'),url],
            capture_output=True,timeout=timeout+4)
    except OSError as exc:
        raise UserError('无法启动系统 curl，请检查安装。') from exc
    if p.returncode:
        raise UserError('未能读取 '+urlparse(url).hostname+'，请稍后重试')
    data = p.stdout.decode('utf-8',errors='replace')
    if not data.strip() or 'Challenge verification required' in data:
        raise UserError('来源暂时不可用')
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',newline='',dir=CACHE,delete=False) as tmp:
        tmp.write(data)
    os.replace(tmp.name,name)
    return data

def paper(venue,year,title,url,**fields):
    return dict(venue=venue,year=str(year),title=title,url=url,uid=hashlib.sha256(key(title).encode()).hexdigest()[:24],
                **dict(dict(authors='',abstract='',pdf='',original='',published=''),**fields))

def programme(venue,year):
    if venue=='KDD':return kdd_programme(year)
    domain='https://'+HOSTS[venue]
    url=f'{domain}/virtual/{year}/papers.html'
    content=fetch(url,age=86400*2)
    links=re.findall(r'<a\s+href="(/virtual/'+str(year)+r'/(?:poster|oral)/[0-9]+)"[^>]*>(.*?)</a>',content,re.S)
    if not links:
        raise UserError(f'{venue} {year} 暂无可读取的会议目录')
    return [paper(venue,year,text(t),domain+u) for u,t in links if text(t)]

def kdd_programme(year):
    # KDD publishes the tracks as JSON in the official programme, not MiniConf.
    url=f'https://kdd{year}.kdd.org/papers/'
    content=fetch(url,age=86400*2)
    records={}
    for match in re.finditer(r'\b(?:const|var|let)\s+\w*papers\s*=\s*(?=\[)',content,re.I):
        try:rows,_=json.JSONDecoder().raw_decode(content[match.end():])
        except ValueError:continue
        for r in rows:
            if not isinstance(r,dict) or r.get('track') not in ('rtp','ads','dtb','ais'):continue
            link=r.get('url') or ''
            title=text(r.get('title'))
            if not title or not re.fullmatch(r'https://doi\.org/10\.1145/\d+\.\d+',link):continue
            authors=' · '.join(x.split(' (')[0].strip() for x in text(r.get('authors')).split(';'))
            records[link]=paper('KDD',year,title,link,authors=authors,programme=url)
    if not records:raise UserError(f'KDD {year} 暂无可验证的正式论文目录')
    return list(records.values())

def conference_record(p):
    venue,year=p['venue'],str(p['year'])
    if not re.fullmatch(r'\d{4}',year):return False
    if re.search(r'\b(?:withdrawn|retracted)\b',p['title'],re.I):return False
    if venue=='KDD':
        return (p.get('programme')==f'https://kdd{year}.kdd.org/papers/' and
                bool(re.fullmatch(r'https://doi\.org/10\.1145/\d+\.\d+',p['url'])))
    return venue in HOSTS and bool(re.fullmatch('https://'+re.escape(HOSTS[venue])+
                        '/virtual/'+year+r'/(poster|oral)/[0-9]+',p['url']))

def kdd_detail(p):
    # Only enrich a programme entry, never use a general index as proof of acceptance.
    try:
        record=json.loads(fetch('https://api.openalex.org/works/'+p['url'],86400*45,14))
        if record.get('doi')!=p['url'] or key(record.get('title') or '')!=key(p['title']):return p
        index=record.get('abstract_inverted_index') or {}
        words=sorted((i,w) for w,ids in index.items() for i in ids)
        if words and [i for i,_ in words]==list(range(len(words))):
            return dict(p,abstract=' '.join(w for _,w in words)[:7500])
    except (UserError,ValueError,TypeError,AttributeError,subprocess.TimeoutExpired):
        pass
    return p

def venue_papers(venue,choice):
    now=dt.date.today().year
    for year in ([now,now-1] if choice=='latest' else [int(choice)]):
        try:
            return programme(venue,year)
        except (UserError,subprocess.TimeoutExpired):
            continue
    raise UserError(venue+' 未找到对应年份的公开目录')

def first(pattern,s):
    found=re.search(pattern,s,re.I|re.S)
    return found.group(1) if found else ''

def detail(p):
    if p['venue']=='KDD':return kdd_detail(p)
    if p['venue'] not in HOSTS:
        return p
    p=p.copy()
    try:
        page=fetch(p['url'],age=86400*45,timeout=14)
        title=text(first(r'<h1[^>]*class="event-title"[^>]*>(.*?)</h1>',page))
        kind=first(r'class="hero-card\s+([^"]+)"',page).lower()
        if (not title or key(title)!=key(p['title']) or
                (kind and kind.split()[0] not in ('poster','oral','spotlight'))):
            return p
        p['authors']=text(first(r'<div[^>]+class="event-organizers"[^>]*>(.*?)</div>',page)).replace('⋅', '·')
        p['abstract']=text(first(r'<div[^>]+class="abstract-text-inner"[^>]*>(.*?)</div>',page) or
            first(r'<div[^>]*id="abstractText"[^>]*>(.*?)</div>',page) or first(r'<div[^>]*id="abstract"[^>]*>(.*?)</div>',page))[:7500]
        cvf=first(r'href="(https://openaccess\.thecvf\.com/content/[^"]+\.html)"',page)
        forum=first(r'href="(https://openreview\.net/forum\?id=[A-Za-z0-9_-]+)"',page)
        if cvf and not re.search(r'/content[/_]CVPR'+p['year']+r'/html/',cvf,re.I):
            return dict(p,abstract='')
        if cvf:
            p['original']=html.unescape(cvf)
            p['pdf']=p['original'].replace('/html/','/papers/').replace('.html','.pdf')
        elif forum:
            p['original']=forum
            p['pdf']=forum.replace('/forum?', '/pdf?')
    except (UserError,subprocess.TimeoutExpired):
        pass
    return p

def neurips_links(records):
    # Match the conference's own OpenReview pointers by both event ID and title.
    for y in set(p['year'] for p in records if p['venue']=='NeurIPS' and not p['original']):
        try:
            data=json.loads(fetch('https://neurips.cc/static/virtual/data/neurips-'+y+'-orals-posters.json',86400*21,45))
            by_id={str(r['id']):r for r in data['results']}
            for p in records:
                if p['venue']!='NeurIPS' or p['year']!=y: continue
                r=by_id.get(p['url'].split('/')[-1],{})
                link=r.get('paper_url') or ''
                if key(text(r.get('name')))==key(p['title']) and re.fullmatch(r'https://openreview\.net/forum\?id=[A-Za-z0-9_-]+',link):
                    p['original']=link
                    p['pdf']=link.replace('/forum?', '/pdf?')
        except (UserError,ValueError,KeyError,subprocess.TimeoutExpired):
            pass

def journal_id(name):
    if re.fullmatch(r'\d{4}-\d{3}[\dXx]',name): return name.upper()
    for v,issn in JOURNALS.items():
        if key(name)==key(v): return issn
    data=json.loads(fetch('https://api.crossref.org/journals?'+urlencode({'query':name,'rows':15}),86400*30))
    for item in data['message']['items']:
        if key(item.get('title',''))==key(name) and item.get('ISSN'):
            return item['ISSN'][0]
    raise UserError('未精确匹配期刊“'+name+'”，请改用完整英文刊名或 ISSN')

def journal(name,choice,terms):
    issn=journal_id(name)
    now=dt.date.today()
    a=(now-dt.timedelta(days=365)).isoformat() if choice=='latest' else choice+'-01-01'
    b=now.isoformat() if choice=='latest' else min(now.isoformat(),choice+'-12-31')
    opt={'filter':f'issn:{issn},type:journal-article,from-pub-date:{a},until-pub-date:{b}','rows':65,
         'select':'title,container-title,author,abstract,DOI,ISSN,published'}
    if terms:
        opt['query.title']=' '.join(terms[:4])
    else:
        opt.update(sort='published',order='desc')
    items=json.loads(fetch('https://api.crossref.org/works?'+urlencode(opt),21600))['message']['items']
    papers=[]
    for r in items:
        if not r.get('title') or issn not in (r.get('ISSN') or []) or not r.get('DOI'): continue
        pub=r['published']['date-parts'][0]
        if not pub: continue
        authors=' · '.join((' '.join([x.get('given',''),x.get('family','')])).strip() for x in r.get('author',[])[:35])
        papers.append(paper(text((r.get('container-title') or [name])[0]),pub[0],text(r['title'][0]),'https://doi.org/'+r['DOI'],
            abstract=text(r.get('abstract',''))[:7500],authors=authors,published='-'.join(str(x).zfill(2) for x in pub)))
    return papers

def arxiv(choice,terms):
    query=' OR '.join('ti:"'+norm(w)+'"' for w in terms[:8]) or 'cat:cs.AI'
    if choice!='latest':
        query='('+query+') AND submittedDate:['+choice+'01010000 TO '+choice+'12312359]'
    opts=dict(search_query=query,max_results=80,sortBy='submittedDate',sortOrder='descending')
    feed=ET.fromstring(fetch('https://export.arxiv.org/api/query?'+urlencode(opts),21600))
    papers=[]
    for r in feed.findall('{*}entry'):
        ident=(r.findtext('{*}id') or '').split('/abs/')[-1]
        if not re.fullmatch(r'[0-9.]+(?:v\d+)?',ident): continue
        date=r.findtext('{*}published')[:10]
        papers.append(paper('arXiv',date[:4],text(r.findtext('{*}title')),'https://arxiv.org/abs/'+ident,published=date,
            authors=' · '.join(text(a.text) for a in r.findall('{*}author/{*}name')[:35]),
            pdf='https://arxiv.org/pdf/'+ident,abstract=text(r.findtext('{*}summary'))[:7500]))
    return papers

def collect(cfg,terms):
    def source(v):
        if v in CONFERENCES: return venue_papers(v,cfg['year'])
        if v=='arXiv': return arxiv(cfg['year'],terms)
        return journal(v,cfg['year'],terms)
    pool=[]; notes=[]; volumes=[]
    with concurrent.futures.ThreadPoolExecutor(4) as ex:
        jobs={v:ex.submit(source,v) for v in cfg['venues']}
        for v,job in jobs.items():
            try:
                records=job.result()
                pool.extend(records)
                if records:
                    volumes.append({'name':v, 'year':records[0]['year'] if v in CONFERENCES else '', 'count':len(records)})
                else: notes.append(v+' 暂无检索结果')
            except UserError as e:
                notes.append(str(e))
            except Exception:
                notes.append(v+' 返回异常，请稍后重试')
    return pool,notes,volumes
