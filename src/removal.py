"""Remove one paper. Move files as one recoverable group, never unlink a PDF."""
from contextlib import ExitStack
import platform_io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import reading
from sources import UserError


def trash(stage):
    helpers=(Path(sys.executable).resolve().parent if getattr(sys,'frozen',False)
             else Path(__file__).resolve().parent.parent/'Helpers')
    helper=helpers/'PaperDayTrash'
    result=subprocess.run([str(helper),str(stage)],capture_output=True)
    if result.returncode or stage.exists():
        raise UserError('无法移到废纸篓。请检查文件权限后重试。')
    return Path(os.fsdecode(result.stdout)) if result.stdout else None


def archive_names(p,base):
    names=reading.files(p)
    orig=names['open']
    stem=Path(orig).stem
    return {
        '文献记录':[(stem+'.md',base/'文献记录.md')],
        '论文原文':[(orig,base/orig)],
        '翻译PDF':[(reading.legacy_pdf(p,base).name,base/names['translate'])],
        '精读笔记':[(name,base/name) for name in (names['review'],stem+'_精读.pdf')]
    }


def matches(name,expected):
    # copy_unique only ever appends " (2)" through " (999)".
    stem,suffix=os.path.splitext(expected)
    return name==expected or bool(re.fullmatch(re.escape(stem)+r' \((?:[2-9]|[1-9]\d{1,2})\)'+re.escape(suffix),name))


def archive_copies(p,base):
    """Never use a database path as a deletion target. Older versions only stored recordPath."""
    ledger=base/'archive-files.json'
    if not p.get('recordPath') and not ledger.exists():return [],False
    # The configured root can itself be a link (e.g. Documents -> Desktop).
    # Resolve it once. Never follow a linked category or individual file below it.
    if ledger.is_symlink():return [],True
    root=reading.ARCHIVE
    if root.is_symlink() and not any(parent.resolve() in root.resolve().parents for parent in (Path.home(),reading.ROOT)):
        return [],True
    try:
        project=p.get('project','')
        folders=[reading.project_root(project),reading.archive_root(project)]
    except UserError:return [],True
    # Entries may span the active project and its archived copy after a restore.
    roots={path.relative_to(root).parts:path.resolve() for path in folders}
    names=archive_names(p,base)
    manifest=json.loads(ledger.read_text(encoding='utf-8')) if ledger.is_file() else dict(legacy=True,files={})
    found={}
    protected=False
    for rel,fingerprint in manifest['files'].items():
        parts=Path(rel).parts
        if (len(parts)<2 or parts[:-2] not in roots or
                not any(matches(parts[-1],name) for name,_ in names.get(parts[-2],[]))):
            protected=True
            continue
        path=roots[parts[:-2]].joinpath(*parts[-2:])
        if path.parent.is_symlink() or path.is_symlink():
            protected=True
        elif path.is_file():
            if reading.digest(path)==fingerprint:found[path]=fingerprint
            else:protected=True
    if manifest['legacy']:
        # Require the old archive receipt, the expected name AND byte-identical contents.
        receipt=Path(p.get('recordPath') or '')
        archive=next((r for r in folders if receipt.parent==r/'文献记录'),None)
        if archive is None or not matches(receipt.name,names['文献记录'][0][0]):
            return list(found.items()),True
        physical=archive.resolve()
        receipt=physical/'文献记录'/receipt.name
        for kind,choices in names.items():
            directory=physical/kind
            if directory.is_symlink():
                protected=True
                continue
            if not directory.is_dir():continue
            for expected,source in choices:
                candidates=[receipt] if kind=='文献记录' else [f for f in directory.iterdir() if matches(f.name,expected)]
                if not candidates:continue
                if source.is_symlink() or not source.is_file():
                    protected=True
                    continue
                fingerprint=reading.digest(source)
                valid=[f for f in candidates if not f.is_symlink() and f.is_file() and reading.digest(f)==fingerprint]
                if len(valid)==1:found[valid[0]]=fingerprint
                if len(valid)!=1 or len(candidates)>1:protected=True
    return list(found.items()),protected


def restore(stage,moves):
    # Never overwrite a replacement file, even when a rollback itself hits a conflict.
    for source,relative in reversed(moves):
        path=stage/relative
        if os.path.lexists(source) or not path.exists():
            raise UserError('文件位置发生变化，资料库记录已保留。请检查废纸篓和 '+str(stage))
        path.rename(source)
    archive=stage/'归档'
    if archive.is_dir():
        for folder,_,_ in os.walk(archive,topdown=False):Path(folder).rmdir()
    stage.rmdir()


def remove(db,msg):
    if platform_io.WINDOWS:raise UserError('Windows 轻量版不支持移除本地文件。')
    if msg.get('confirmed') is not True:raise UserError('请先确认移除论文。')
    uid=msg['uid']
    base=reading.folder(uid)
    root=base.parent.parent
    holding=root/'removing'
    if base.parent.is_symlink() or base.is_symlink() or holding.is_symlink():
        raise UserError('资料目录是链接，未执行移除。')
    moves=[]
    stage=None
    protected=False
    try:
        with ExitStack() as locks, db:
            db.execute('begin immediate')
            row=db.execute('select issue,content from papers where uid=?',(uid,)).fetchone()
            if not row:raise UserError('论文已不存在，请重新打开论文库。')
            issue,body=row
            p=json.loads(body)
            if p.get('uid')!=uid:raise UserError('论文编号不匹配。')
            if base.exists():
                lockpath=base/'document.lock'
                if not base.is_dir() or lockpath.is_symlink():raise UserError('论文文件夹异常，未执行移除。')
                lock=locks.enter_context(lockpath.open('a+b'))
                try:platform_io.lock_exclusive(lock)
                except BlockingIOError:raise UserError('这篇论文正在处理，请稍后再试。')
            copies,protected=archive_copies(p,base)
            # A shared archive record must stay available to the other entry.
            if copies and any(json.loads(other).get('recordPath')==p.get('recordPath') and p.get('recordPath')
                              for other, in db.execute('select content from papers where uid<>?',(uid,))):
                copies,protected=[],True
            db.execute('delete from feedback where uid=?',(uid,))
            db.execute('delete from papers where uid=?',(uid,))
            if issue:
                db.execute('delete from issues where id=? and not exists (select 1 from papers where issue=?)',(issue,issue))
            # Keep only the identifier for recommendation deduplication. Import is still allowed.
            db.execute('create table if not exists removed(uid text primary key)')
            db.execute('insert or ignore into removed values(?)',(uid,))
            if base.exists() or copies:
                holding.mkdir(exist_ok=True)
                label=reading.clean(p.get('zh') or p['title'],96)
                stage=Path(tempfile.mkdtemp(dir=holding,prefix='PaperDay - '+label+' - '))
                for source,fingerprint in copies:
                    relative=Path('归档')/source.relative_to(reading.ARCHIVE.resolve())
                    target=stage/relative
                    target.parent.mkdir(parents=True,exist_ok=True)
                    source.rename(target)
                    moves.append((source,relative))
                    if target.is_symlink() or reading.digest(target)!=fingerprint:
                        raise UserError('移除期间归档文件有改动，请重试。')
                if base.exists():
                    base.rename(stage/'论文文件')
                    moves.append((base,Path('论文文件')))
                result=trash(stage)
                if result is not None:stage=result
    except Exception:
        if stage is not None and stage.exists():
            try:restore(stage,moves)
            except OSError as exc:raise UserError('未完成移除，请检查保留的文件夹 '+str(stage)) from exc
        raise
    return dict(uid=uid,trashed=bool(moves),protected=protected)
