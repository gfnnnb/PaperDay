"""PaperDay local edition storage and foreground/background entry point."""
from contextlib import ExitStack
import datetime as dt
import platform_io
import json
import os
from pathlib import Path
import plistlib
import sqlite3
import subprocess
import sys
import time
import traceback
import model
import reading
import intake
import removal
from sources import ROOT,CACHE,CONFERENCES,JOURNALS,UserError,collect,conference_record,norm

BASE=Path(__file__).resolve().parent
DEFAULT=dict(venues=['NeurIPS','ICLR','CVPR'],topic='多模态大模型',year='latest',count=1,auto=False,at='08:00')
LABEL='local.paperday.digest'
PLIST=Path.home()/'Library/LaunchAgents'/f'{LABEL}.plist'

def dump(value):
    return json.dumps(value,ensure_ascii=False,separators=(',',':'))

def send(event,**body):
    print(dump(dict(event=event,**body)),flush=True)

def progress(message):
    send('progress',message=message)

def connect():
    ROOT.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(ROOT/'library.sqlite3',timeout=15)
    db.executescript('''
        CREATE TABLE IF NOT EXISTS preferences(k TEXT PRIMARY KEY,v TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS issues(id INTEGER PRIMARY KEY,day TEXT NOT NULL,data TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS papers(uid TEXT PRIMARY KEY,issue INTEGER NOT NULL,content TEXT NOT NULL,
            saved INTEGER NOT NULL DEFAULT 0,finished INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS feedback(uid TEXT PRIMARY KEY,reason TEXT NOT NULL
            CHECK(reason IN ('seen','dislike')),previous INTEGER NOT NULL);
    ''')
    # Test libraries never migrate or write to the user's Documents folder.
    if not platform_io.WINDOWS and not os.getenv('PAPERDAY_HOME') and ROOT == Path.home()/'Library/Application Support/PaperDay':
        reading.ARCHIVE = archive_location(db, Path.home()/'Documents')
    return db

def archive_location(db, documents):
    # Preserve the location recorded by older editions after the last paper is removed.
    # Never take a directory from imported titles, URLs or untrusted relative paths.
    default = documents/'PaperDay'
    def valid(root):
        return root != documents and root.is_relative_to(documents) and '..' not in root.parts
    previous = pref(db,'archiveDirectory',None)
    if isinstance(previous,str) and valid(Path(previous)):
        return Path(previous)
    roots=set()
    for (raw,) in db.execute("SELECT content FROM papers"):
        paper=json.loads(raw)
        for field in ('projectRecordPath','recordPath'):
            record=Path(paper.get(field) or '')
            if (record.is_absolute() and len(record.parents)>3 and record.suffix=='.md' and record.parent.name=='文献记录'
                    and record.parents[2].name in ('项目','已归档')
                    and valid(record.parents[3])):
                roots.add(record.parents[3])
    root=next(iter(roots)) if len(roots)==1 else default
    with db: put(db,'archiveDirectory',str(root))
    return root

def pref(db,name,default):
    row=db.execute('select v from preferences where k=?',(name,)).fetchone()
    return json.loads(row[0]) if row else default

def put(db,name,value):
    db.execute('INSERT OR REPLACE INTO preferences VALUES (?,?)',(name,dump(value)))

def nowday():
    return dt.date.today().isoformat()

def profile_config(cfg):
    profile={k:cfg[k] for k in ('topic','venues','count','year')}
    if cfg.get('project'):profile['project']=cfg['project']
    return profile

def profiles(db):
    cfg=pref(db,'config',DEFAULT)
    return pref(db,'profiles',[dict(name=(cfg['topic'] or '默认方案')[:32],**profile_config(cfg))])

def save_profiles(db,items):
    if not isinstance(items,list) or len(items)>40:
        raise UserError('最多保存 40 个方案。')
    checked=[]
    for item in items:
        name=item['name'].strip()
        if not 1<=len(name)<=32 or any(x['name']==name for x in checked):
            raise UserError('方案名不能为空或重复，最长为 32 个字。')
        # The daily schedule belongs to the app, never to a stored search.
        cfg=validate(dict(DEFAULT,**profile_config(item)))
        checked.append(dict(name=name,**profile_config(cfg)))
    with db: put(db,'profiles',checked)
    return checked

def revision(db):
    last=db.execute('SELECT COALESCE(MAX(id),0) FROM issues').fetchone()[0]
    return [nowday(),last,pref(db,'scheduledError',''),db.execute('select count(*) from papers').fetchone()[0],
            pref(db,'feedbackVersion',0)]

def set_reading(db,locks,uid,stamp,*,on_open=False):
    """One transaction for reading state, archive status and any feedback."""
    row=db.execute('SELECT content,finished FROM papers WHERE uid=?',(uid,)).fetchone()
    if not row:raise UserError('未找到论文。')
    paper,prior=json.loads(row[0]),row[1]
    if paper.get('uid')!=uid:raise UserError('论文编号不匹配。')
    # Opening WPS completes asynchronously. A slow callback must not reopen a finished paper.
    if on_open and prior!=0:return prior,paper
    add=stamp>0 and (prior<=0 or not paper.get('archived'))
    undo=stamp<=0 and paper.get('autoArchived')
    if add or undo:
        # Hold the file lock until after SQLite commits the receipt.
        base=locks.enter_context(reading.document_lock(uid))
        if add:reading.archive_paper(paper,base,automatic=True)
        else:reading.restore_paper(paper)
        db.execute('UPDATE papers SET content=? WHERE uid=?',(dump(paper),uid))
    db.execute('UPDATE papers SET finished=? WHERE uid=?',(stamp,uid))
    return stamp,paper

def mark(db,msg):
    uid,field=msg['uid'],msg['field']
    if field not in ('saved','finished'):raise UserError('无效操作。')
    stamp=int(time.time()*1000) if msg['value'] else 0
    with ExitStack() as locks, db:
        db.execute('BEGIN IMMEDIATE')
        if field=='saved':
            if not db.execute('UPDATE papers SET saved=? WHERE uid=?',(stamp,uid)).rowcount:
                raise UserError('未找到论文。')
            return dict(uid=uid,field=field,value=stamp)
        stamp,paper=set_reading(db,locks,uid,-1 if msg.get('reading') else stamp,on_open=msg.get('onOpen',False))
        if stamp<=0:db.execute("DELETE FROM feedback WHERE uid=? AND reason='seen'",(uid,))
        put(db,'feedbackVersion',pref(db,'feedbackVersion',0)+1)
        return dict(uid=uid,field=field,value=stamp,archived=paper.get('archived',0),
                    recordPath=paper.get('recordPath',''))

def feedback(db,uid,reason):
    """Filtering keeps the original paper, its files and its global deduplication ID."""
    if reason not in ('seen','dislike','undo'):raise UserError('未知的筛选操作。')
    with ExitStack() as locks, db:
        db.execute('BEGIN IMMEDIATE')
        row=db.execute('''SELECT p.finished,f.reason,f.previous FROM papers p
                           LEFT JOIN feedback f USING(uid) WHERE p.uid=? AND p.issue>0''',(uid,)).fetchone()
        if not row:raise UserError('未找到这篇推荐论文。')
        finished,old,previous=row
        if reason=='undo':
            if old=='seen':
                set_reading(db,locks,uid,previous)
            db.execute('DELETE FROM feedback WHERE uid=?',(uid,))
        elif old!=reason:
            if old:raise UserError('请先恢复这篇论文，再重新选择。')
            db.execute('INSERT INTO feedback VALUES(?,?,?)',(uid,reason,finished))
            if reason=='seen':
                set_reading(db,locks,uid,finished if finished>0 else int(time.time()*1000))
        put(db,'feedbackVersion',pref(db,'feedbackVersion',0)+1)

def state(db, include_login=True):
    cfg=pref(db,'config',DEFAULT)
    issues=[dict(json.loads(data),id=idx,day=day) for idx,day,data in db.execute('select id,day,data from issues order by id desc')]
    papers=[dict(json.loads(body),issue=issue,saved=saved,finished=finished,feedback=reason)
            for issue,body,saved,finished,reason in db.execute('''
            select issue,content,saved,finished,reason from papers p left join feedback using(uid)
            order by (issue=0) desc,case when issue=0 then p.rowid end desc,issue desc,p.rowid''')]
    for p in papers:
        p['pdf']=reading.pdf_link(p)
        p.update(reading.availability(p))
    return dict(config=cfg,profiles=profiles(db),revision=revision(db),issues=issues,papers=papers,today=nowday(),connected=model.connected() if include_login else None,
        archiveRoot=str(reading.ARCHIVE/'已归档'),journals=list(JOURNALS),conferences=list(CONFERENCES),error=pref(db,'scheduledError',''),scheduled=not platform_io.WINDOWS and PLIST.exists() and cfg['auto'])

def validate(data):
    cfg={k:data[k] for k in DEFAULT}
    project=reading.project_name(data.get('project',''))
    if project:cfg['project']=project
    cfg['topic']=cfg['topic'].strip()
    if len(cfg['topic'])>200 or (cfg['topic'] and not norm(cfg['topic'])):
        raise UserError('请用简短的中文或英文关键词描述方向。')
    cfg['venues']=list(dict.fromkeys(v.strip() for v in cfg['venues'] if v.strip()))
    if not 1<=len(cfg['venues'])<=10 or any(len(v)>120 for v in cfg['venues']):
        raise UserError('请选择 1 至 10 个来源。')
    if cfg['year']!='latest' and str(cfg['year']) not in [str(dt.date.today().year-x) for x in range(4)]:
        raise UserError('请选择有效年份。')
    if type(cfg['count']) is not int or not 1<=cfg['count']<=10: raise UserError('推荐篇数应为 1 至 10 篇。')
    if type(cfg['auto']) is not bool: raise UserError('请确认定时开关。')
    try: dt.datetime.strptime(cfg['at'],'%H:%M')
    except ValueError: raise UserError('请选择更新时间。')
    return cfg

def daily_command():
    # A one-file build unpacks __file__ to a temporary directory on every run.
    if getattr(sys,'frozen',False):
        return [str(Path(sys.executable).resolve()),'--daily']
    return ['/usr/bin/python3','-I','-B',str(BASE/'launch.py'),'--daily']

def schedule(cfg):
    # Invoked only when the user changes the opt-in time or switch.
    if platform_io.WINDOWS: raise UserError('Windows 轻量版仅支持手动推荐。')
    if os.getenv('PAPERDAY_HOME'): raise UserError('测试环境中不会安装定时任务。')
    domain='gui/'+str(os.getuid())
    def launch(*args):
        return subprocess.run(['/bin/launchctl',*args],capture_output=True,timeout=12).returncode
    old=PLIST.read_bytes() if PLIST.exists() else None
    if old:
        if launch('bootout',domain+'/'+LABEL) and not launch('print',domain+'/'+LABEL):
            raise UserError('无法停止原定时任务，请检查系统设置中的后台项目。')
        PLIST.unlink()
    if not cfg['auto']: return
    hour,minute=map(int,cfg['at'].split(':'))
    PLIST.parent.mkdir(parents=True,exist_ok=True)
    job={'Label':LABEL,'ProgramArguments':daily_command(),
         'StartCalendarInterval':dict(Hour=hour,Minute=minute),'ProcessType':'Background',
         'StandardErrorPath':str(ROOT/'daily-error.log'),'EnvironmentVariables':{'LANG':'en_US.UTF-8'}}
    try:
        PLIST.write_bytes(plistlib.dumps(job))
        if launch('bootstrap',domain,str(PLIST)):
            raise OSError('bootstrap')
    except Exception:
        PLIST.unlink(missing_ok=True)
        if old:
            PLIST.write_bytes(old)
            launch('bootstrap',domain,str(PLIST))
        raise UserError('未能启用后台更新。请把应用保留在“应用程序”中，并检查系统后台权限。')

def save_config(db,data):
    old=pref(db,'config',DEFAULT)
    cfg=validate(data)
    if cfg['auto'] and any(v not in CONFERENCES for v in cfg['venues']):
        raise UserError('定时推荐只支持顶会论文，请只选择会议，或先在偏好设置关闭定时。')
    if old['auto']!=cfg['auto'] or (cfg['auto'] and (old['at']!=cfg['at'] or not PLIST.exists())):
        schedule(cfg)
    with db:
        if pref(db,'profiles',None) is None: put(db,'profiles',profiles(db))
        put(db,'config',cfg)
        if not cfg['auto']: put(db,'scheduledError','')

def generate(db,daily=False,manual=None):
    if daily and platform_io.WINDOWS: raise UserError('Windows 轻量版仅支持手动推荐。')
    with open(ROOT/'generating.lock','a+b') as lock:
        try: platform_io.lock_exclusive(lock)
        except BlockingIOError: raise UserError('已有一期正在生成，请稍后查看。')
        cfg=pref(db,'config',DEFAULT) if daily or manual is None else manual
        if daily and (not cfg['auto'] or pref(db,'lastDaily','')==nowday() or
                      db.execute('SELECT 1 FROM issues WHERE day=?',(nowday(),)).fetchone()):
            return
        if daily:
            if not cfg['venues'] or any(v not in CONFERENCES for v in cfg['venues']):
                raise UserError('定时推荐只支持顶会论文，请检查已选择的会议。')
            cfg=dict(cfg,count=1)
        if not model.connected():
            if platform_io.WINDOWS:
                if not model.codex_command():
                    raise UserError('未找到 Codex CLI，请检查安装和 PATH，然后重启 PaperDay。')
                raise UserError('请在终端运行 codex login，使用 ChatGPT 登录后再试。')
            raise UserError('请在 Codex 中使用 ChatGPT 账号登录，再点生成。')
        terms=model.terms_for(cfg['topic'],progress)
        progress('正在读取所选会议和期刊的公开目录')
        pool,notes,volumes=collect(cfg,terms)
        conferences_only=all(v in CONFERENCES for v in cfg['venues'])
        if conferences_only:
            pool=[p for p in pool if p['venue'] in cfg['venues'] and conference_record(p)]
        if not pool:
            raise UserError('；'.join(notes) or '暂未找到该来源的论文。')
        seen={x[0] for x in db.execute('select uid from papers')}
        seen.update(pref(db,'knownPapers',{}).get(cfg.get('project',''),[]))
        if db.execute("select 1 from sqlite_master where type='table' and name='removed'").fetchone():
            seen.update(x[0] for x in db.execute('select uid from removed'))
        shortlist,total=model.shortlist(pool,terms,seen,max(12,len(cfg['venues'])*3,cfg['count']*3))
        if not shortlist:
            raise UserError('未找到尚未推荐的匹配论文。可尝试减少限定词或切换年份。'+'；'.join(notes))
        progress(f'匹配 {total} 篇未推荐的论文，正在读取 {len(shortlist)} 篇候选的摘要')
        detailed=model.enrich(shortlist)
        with_abstract=[p for p in detailed if p['abstract']]
        if conferences_only or (len(with_abstract)>=cfg['count'] and {p['venue'] for p in with_abstract}=={p['venue'] for p in detailed}):
            detailed=with_abstract
        if not detailed:
            raise UserError('暂未能读取会议摘要，请检查网络后再试。本次没有调用模型生成推荐。')
        progress(f'Codex 正在比较 {len(detailed)} 篇候选，整理推荐理由和实验结果')
        chosen=model.recommend(detailed,cfg)
        if len(chosen)<cfg['count']: notes.append('本期只保留与方向相符的 '+str(len(chosen))+' 篇。')
        if any(not p['abstract'] for p in chosen): notes.append('部分来源只提供标题，已在对应论文中标注。')
        project=cfg.get('project','')
        info=dict(topic=cfg['topic'],project=project,venues=cfg['venues'],year=cfg['year'],requested=cfg['count'],total=len(pool),matched=total,
                  candidates=len(detailed),abstracts=sum(bool(p['abstract']) for p in detailed),volumes=volumes,
                  time=dt.datetime.now().strftime('%H:%M'),notes=notes,automatic=daily)
        if 'originalCount' in cfg:info['originalCount']=cfg['originalCount']
        with db:
            db.execute('begin immediate')
            if daily and (cfg!=dict(pref(db,'config',DEFAULT),count=1) or
                          db.execute('SELECT 1 FROM issues WHERE day=?',(nowday(),)).fetchone()):return
            for paper in chosen:
                paper['project']=project
                try:reading.file_project(paper)
                except (OSError,UserError):
                    notes.append('已在 App 内分项目保存，本地副本未写入，可稍后归档。')
            idx=db.execute('insert into issues(day,data) values(?,?)',(nowday(),dump(info))).lastrowid
            for paper in chosen:
                db.execute('insert into papers(uid,issue,content) values(?,?,?)',(paper['uid'],idx,dump(paper)))
            if daily:put(db,'lastDaily',nowday())
            put(db,'scheduledError','')
        if CACHE.exists():
            for entry in CACHE.iterdir():
                if entry.is_file() and time.time()-entry.stat().st_mtime>86400*60:
                    try: entry.unlink()
                    except OSError: pass

def run():
    os.umask(0o077)
    db=connect()
    daily=sys.argv[1:]==['--daily']
    try:
        msg={'cmd':'generate'} if daily else json.load(sys.stdin)
        op=msg.get('cmd')
        if op=='feedback':
            feedback(db,msg['uid'],msg['reason'])
            send('feedback',uid=msg['uid'],reason=msg['reason'],data=state(db,include_login=False))
            return
        if op=='remove':
            result=removal.remove(db,msg)
            send('removed',data=state(db,include_login=False),**result)
            return
        if op=='import':
            uid,created=intake.ingest(db,msg)
            send('imported',data=state(db,include_login=False),uid=uid,created=created)
            return
        if op=='tags':
            send('tagged',uid=msg['uid'],**intake.classify(db,msg['uid'],msg['tags'],msg.get('project')))
            return
        if op=='document':
            try:
                result=reading.document(db,msg,progress,lambda uid:send('sourceReady',uid=uid))
                send('document',**result)
            except reading.NeedsPDF as exc:
                send('needsPDF',uid=msg['uid'],task=msg['task'],message=str(exc))
            return
        if op=='profiles':
            send('profiles',items=save_profiles(db,msg['items']))
            return
        if op=='sync' and revision(db)==msg.get('revision'):
            send('unchanged')
            return
        if op=='save' or (op=='saveGenerate' and not msg.get('replaceOne') and not pref(db,'config',DEFAULT)['auto']):
            save_config(db,msg['config'])
        if op=='save':
            send('settings',config=pref(db,'config',DEFAULT),revision=revision(db),error=pref(db,'scheduledError',''))
            return
        if op in ('generate','saveGenerate'):
            manual=validate(msg['config']) if op=='saveGenerate' else None
            if manual and msg.get('replaceOne'):
                manual['originalCount']=manual['count']
                manual['count']=1
            if not daily:send('started',config=pref(db,'config',DEFAULT))
            generate(db,daily,manual)
        elif op=='mark':
            send('marked',**mark(db,msg))
            return
        elif op not in ('state','save','sync'):
            raise UserError('未知操作。')
        if not daily: send('state',data=state(db,include_login=op!='sync'),op=op)
    except Exception as exc:
        message=str(exc) if isinstance(exc,UserError) else '运行中断，请检查网络和存储空间后重试。'
        if not isinstance(exc,UserError):
            if os.getenv('PAPERDAY_DEBUG')=='1' and not daily: traceback.print_exc()
            else: print('PaperDay:',type(exc).__name__,file=sys.stderr)
        if daily:
            with db: put(db,'scheduledError',nowday()+' '+message)
        else:
            if 'op' in locals() and op=='remove' and not isinstance(exc,UserError):
                message='未能完成移除，请检查资料库和归档目录的权限。'
            if 'op' in locals() and op in ('mark','feedback') and isinstance(exc,OSError):
                message='未能更新阅读状态，请检查文献目录权限及存储空间。'
            if 'op' in locals() and op=='document' and isinstance(exc,OSError):
                message='无法读取或保存文件，请检查文件权限及归档目录。'
            if 'op' in locals() and op in ('tags','import') and isinstance(exc,OSError):
                message='项目文件未保存，请检查项目目录的读写权限。'
            send('error',message=message,op=op if 'op' in locals() else '')
    finally:
        db.close()
