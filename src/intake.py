"""Manual imports never create recommendation issues or send PDF contents to a model."""
import json
import platform_io
from contextlib import ExitStack
import hashlib
import datetime
import re
import subprocess
import time
import unicodedata
from pathlib import Path
from urllib.parse import parse_qs,quote,unquote,urlsplit
import xml.etree.ElementTree as ET

import reading
import removal
import sources
from sources import UserError,text,paper


def tags(value):
    if not isinstance(value,str):raise UserError('标签格式错误。')
    result={}
    for part in re.split(r'[,，、;；\n]',value):
        s=' '.join(unicodedata.normalize('NFKC',part).lstrip(' #').split())
        if not s:continue
        if len(s)>32:raise UserError('每个标签最多 32 个字符。')
        result.setdefault(s.casefold(),s)
    if len(result)>16:raise UserError('每篇论文最多 16 个标签。')
    return list(result.values())


def identify(value):
    value=value.strip()
    if not value or len(value)>500 or re.search(r'[\x00-\x20\\]',value):
        raise UserError('请粘贴一个完整的论文链接或编号。')
    raw=re.sub('^(doi:|arxiv:)','',value,flags=re.I)
    if '://' in raw:
        try:parts=urlsplit(raw)
        except ValueError:raise UserError('无法识别这个链接。')
        host=parts.netloc.lower()
        if parts.scheme not in ('http','https'):raise UserError('仅支持论文网页链接。')
        if host in ('arxiv.org','www.arxiv.org','export.arxiv.org'):
            raw=re.sub(r'^/(?:abs|pdf|html)/','',parts.path).removesuffix('.pdf')
        elif host in ('doi.org','dx.doi.org'):
            raw=unquote(parts.path[1:])
        elif host in ('openreview.net','www.openreview.net','api2.openreview.net') and parts.path in ('/forum','/pdf'):
            key=parse_qs(parts.query).get('id',[''])[0]
            if re.fullmatch('[A-Za-z0-9_-]{3,100}',key):
                return 'OpenReview',key,'https://openreview.net/forum?id='+key
            raise UserError('OpenReview 链接缺少有效的论文 ID。')
        else:raise UserError('支持 arXiv、DOI 和 OpenReview 链接，也可以直接导入本机 PDF。')
    if re.fullmatch(r'(?:\d{4}\.\d{4,5}|[a-zA-Z][\w.-]*/\d{7})(?:v\d+)?',raw):
        return 'arXiv',raw,'https://arxiv.org/abs/'+raw
    if re.fullmatch(r'10\.\d{4,9}/[^\s?#\\]+',raw) and not set(raw.split('/'))&{'.','..'}:
        return 'DOI',raw,'https://doi.org/'+quote(raw,safe='/;:()-._')
    raise UserError('无法识别论文编号或链接。')


def metadata(kind,key,url):
    if kind=='arXiv':
        feed=ET.fromstring(sources.fetch('https://export.arxiv.org/api/query?id_list='+quote(key,safe=''),timeout=15))
        e=feed.find('{*}entry')
        if e is None or re.sub(r'v\d+$','',(e.findtext('{*}id') or '').split('/abs/')[-1])!=re.sub(r'v\d+$','',key):
            raise ValueError()
        date=(e.findtext('{*}published') or '')[:10]
        record=paper(kind,date[:4],text(e.findtext('{*}title')),url,published=date,
            authors=' · '.join(text(a.text) for a in e.findall('{*}author/{*}name')[:40]),
            pdf='https://arxiv.org/pdf/'+key,abstract=text(e.findtext('{*}summary'))[:7500])
    elif kind=='OpenReview':
        # Existing conference metadata is sufficient when its paper URL is identical.
        year=datetime.date.today().year
        for y in range(year,year-4,-1):
            address=f'https://neurips.cc/static/virtual/data/neurips-{y}-orals-posters.json'
            cache=sources.CACHE/hashlib.sha256(address.encode()).hexdigest()
            if not cache.is_file():continue
            try:
                row=next(x for x in json.loads(cache.read_text(encoding='utf-8'))['results'] if x.get('paper_url')==url)
                if text(row.get('name')):
                    return paper('NeurIPS',y,text(row['name']),url,
                          authors=' · '.join(text(a.get('fullname')) for a in (row.get('authors') or [])[:40]),
                          pdf=url.replace('/forum?','/pdf?'))
            except (ValueError,StopIteration,KeyError,AttributeError,TypeError,OSError):continue
        data=json.loads(sources.fetch('https://api2.openreview.net/notes?id='+key,timeout=15))
        entry=next(e for e in data['notes'] if e.get('id')==key)
        def field(name):
            item=entry['content'].get(name)
            return item.get('value') if isinstance(item,dict) else item
        date=time.strftime('%Y-%m-%d',time.gmtime(entry['cdate']/1000)) if entry.get('cdate') else ''
        venue=text(field('venue'))
        record=paper(venue[:80] or kind,date[:4],text(field('title')),url,
            authors=' · '.join(map(text,(field('authors') or [])[:40])),
            abstract=text(field('abstract'))[:7500],pdf=url.replace('/forum?','/pdf?'))
    else:
        data=json.loads(sources.fetch('https://api.crossref.org/works/'+quote(key,safe='/'),timeout=15))['message']
        if data['DOI'].casefold()!=key.casefold():raise ValueError()
        date=(data.get('published') or data.get('issued') or {}).get('date-parts',[[]])[0]
        record=paper(text((data.get('container-title') or ['DOI'])[0]) or kind,date[0] if date else '',
            text(data['title'][0]),url,published='-'.join(str(v).zfill(2) for v in date),
            authors=' · '.join(text(a.get('name') or (a.get('given','')+' '+a.get('family',''))) for a in data.get('author',[])[:40]),
            abstract=text(data.get('abstract'))[:7500])
    if not record['title']:raise ValueError()
    return record


def duplicate(db,link='',signature=''):
    for uid,body in db.execute('select uid,content from papers'):
        old=json.loads(body)
        if link and link in (old.get('url'),old.get('original')):return uid
        if signature:
            local=reading.folder(uid)/reading.files(old)['open']
            if local.is_file() and reading.digest(local)==signature:return uid


def ingest(db,msg):
    project=reading.project_name(msg.get('project',''))
    path=Path(msg['path']) if msg.get('path') else None
    title=' '.join(msg.get('title','').split())
    labels=tags(msg.get('tags',''))
    signature=link=''
    if path:
        if not path.is_absolute() or path.suffix.lower()!='.pdf':raise UserError('请选择本机 PDF。')
        reading.validate_pdf(path)
        signature=reading.digest(path)
        with reading.pdf_module().open(path) as doc:
            if doc.needs_pass:raise UserError('请先解锁文档，再导入 PDF。')
            info=doc.metadata or {}
            title=title or text(info.get('title')) or path.stem
            record=paper('本地 PDF','',title,'',authors=text(info.get('author'))[:500])
    else:
        kind,key,link=identify(msg.get('link',''))
        found=duplicate(db,link)
        if found:return found,False
        try:record=metadata(kind,key,link)
        except (UserError,ValueError,KeyError,TypeError,IndexError,AttributeError,StopIteration,ET.ParseError,subprocess.TimeoutExpired):
            if not title:raise UserError('暂时读不到题录。可补填标题保存链接，或直接导入 PDF。')
            record=paper(kind,'',title,link,pdf=link.replace('/abs/','/pdf/') if kind=='arXiv' else '')
    if not sources.key(record['title']) or len(record['title'])>1000:
        raise UserError('请填写有效的论文标题。')
    record.update(zh='',why='',method='',result='',tag='',evidence='',tags=labels,manual=True,project=project,
                  imported=int(time.time()*1000))
    uid=record['uid']
    with db:
        db.execute('begin immediate')
        existing=duplicate(db,link,signature) or (uid if db.execute('select 1 from papers where uid=?',(uid,)).fetchone() else None)
        if existing:return existing,False
        if path:
            base=reading.folder(uid)
            base.mkdir(exist_ok=True,parents=True)
            target=base/reading.files(record)['open']
            if not target.exists():reading.original(record,base,str(path),lambda _:None)
            if reading.digest(target)!=signature:raise UserError('文件在导入期间有改动，请检查原件。')
        reading.file_project(record)
        db.execute('insert into papers(uid,issue,content) values(?,0,?)',(uid,json.dumps(record,ensure_ascii=False)))
    return uid,True


def update_tags(db,uid,value):
    return classify(db,uid,value)['tags']

def classify(db,uid,value,project=None):
    labels=tags(value)
    base=reading.folder(uid)
    ledger=base/'archive-files.json'
    created={}
    old=[]
    protected=False
    with ExitStack() as stack:
        if base.is_symlink() or base.parent.is_symlink() or (base/'document.lock').is_symlink():
            raise UserError('请检查论文文件夹。')
        base.mkdir(exist_ok=True,parents=True)
        lock=stack.enter_context((base/'document.lock').open('a+b'))
        try:platform_io.lock_exclusive(lock)
        except BlockingIOError:raise UserError('这篇论文正在处理，请稍后再试。')
        prior=None
        changed=False
        try:
            with db:
                db.execute('begin immediate')
                row=db.execute('select content from papers where uid=?',(uid,)).fetchone()
                if not row:raise UserError('未找到论文。')
                record=json.loads(row[0])
                if record.get('uid')!=uid:raise UserError('论文编号不匹配。')
                record['tags']=labels
                current=record.get('project','')
                name=reading.project_name(project) if project is not None else current
                if name.casefold()!=current.casefold():
                    if ledger.is_symlink():raise UserError('无法核实文件记录。')
                    prior=ledger.read_bytes() if ledger.exists() else None
                    if prior is not None:
                        old,protected=removal.archive_copies(record,base)
                        # Never retire a receipt that another paper also uses.
                        if record.get('recordPath') and any(json.loads(other).get('recordPath')==record['recordPath']
                            for other, in db.execute('select content from papers where uid<>?',(uid,))):
                            old,protected=[],True
                    record.pop('projectRecordPath',None)
                    record['project']=name
                    changed=True
                    saved=reading.publish(record,base,dict(legacy=False,files=created))
                    record['recordPath']=str(saved['record'])
                db.execute('update papers set content=? where uid=?',(json.dumps(record,ensure_ascii=False),uid))
        except Exception:
            if changed:
                if prior is None:ledger.unlink(missing_ok=True)
                else:ledger.write_bytes(prior)
                for rel,fp in created.items():
                    dest=reading.ARCHIVE/rel
                    if not dest.is_symlink() and dest.is_file() and reading.digest(dest)==fp:dest.unlink()
            raise
        # Retire only byte-identical, app-owned copies after committing their replacements.
        for source,fp in old:
            try:
                if (not source.is_symlink() and not source.parent.is_symlink() and
                    any(target.parent.name==source.parent.name and not target.is_symlink() and
                        not target.samefile(source) and reading.digest(target)==fp for target in saved.values())
                    and reading.digest(source)==fp):
                    source.unlink()
                else:protected=True
            except OSError:protected=True
    return dict(tags=labels,project=record.get('project',''),recordPath=record.get('recordPath',''),protected=protected)
