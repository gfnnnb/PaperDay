"""Create or refresh one managed excerpt, retaining the user's own text verbatim."""
from pathlib import Path
from html import escape
import json
import os
import re
import tempfile
import hashlib
import reports
from sources import UserError


def safe(s):
    return re.sub(r'([\\|*_\[\]' + chr(96) + r'!#~])',r'\\\1',escape(' '.join(s.split()),quote=False))


def brief(p):
    parts=[]
    if p.get('highlights'):
        parts.extend(['## 论文亮点','\n'.join('- '+safe(item) for item in p['highlights'])])
    if p.get('zhAbstract'):
        parts.extend(['## 中文摘要',safe(p['zhAbstract'])])
    return parts


def content(p,base,paths):
    title=p.get('zh') or p['title']
    parts=['# '+safe(title)]
    summary=brief(p)
    if not summary and title!=p['title']:parts.append(safe(p['title']))
    parts.append(safe(' · '.join(x for x in [p['venue'],p['year'],p.get('authors')] if x)))
    if p.get('tags'):parts.append('标签　'+' · '.join(safe(t) for t in p['tags']))
    links=['['+name+']('+file.as_uri()+')' for name,file in paths if file.is_file()]
    if p.get('url','').startswith('https://') and not re.search(r'[\s<>]',p['url']):
        links.append('[来源](<'+p['url']+'>)')
    if links:parts.append('　·　'.join(links))
    if summary:parts.extend(summary)
    elif p.get('why'):parts.extend(['## 推荐理由',safe(p['why'])])
    data=base/'report.json'
    if data.is_file():
        report=json.loads(data.read_text(encoding='utf-8'))
        parts.append(reports.markdown(report))
        parts.append('> 精读由 Codex 辅助整理，页码对应原始 PDF。')
    elif not summary:
        for heading,key in [('方法概览','method'),('摘要结果','result'),('原始摘要','abstract')]:
            if p.get(key):parts.extend(['## '+heading,safe(p[key])])
    return '\n\n'.join(x for x in parts if x)+'\n'


def write(vault,p,base,paths,stem,refresh=False):
    root=Path(vault)
    if not root.is_absolute() or not (root/'.obsidian').is_dir():
        raise UserError('请在偏好设置中选择包含 .obsidian 的笔记库根目录。')
    dest=root/'PaperDay'
    if dest.is_symlink():raise UserError('请使用笔记库内的普通 PaperDay 文件夹。')
    out=dest/(stem+' · '+p['uid'][:8]+'.md')
    if refresh and not out.exists():return None
    dest.mkdir(exist_ok=True)
    if out.is_symlink():raise UserError('目标笔记为链接，未写入。')
    body=content(p,base,paths)
    fingerprint=lambda s:hashlib.sha256(s.encode()).hexdigest()
    start='<!-- PaperDay '+p['uid']+' '
    end='<!-- /PaperDay -->'
    block=start+fingerprint(body)+' -->\n'+body+end
    old=out.read_bytes() if out.exists() else None
    if old is not None:
        current=old.decode('utf-8')
        found=re.search(re.escape(start)+r'([0-9a-f]{64}) -->\n(.*?)'+re.escape(end),current,re.S)
        if not found or fingerprint(found[2])!=found[1] or current.count(start)!=1:
            raise UserError('笔记的自动整理区域已被编辑，已保留你的内容。')
        full=current[:found.start()]+block+current[found.end():]
        if full==current:return out
    else:
        full=block+'\n\n## 我的思考\n\n'
    with tempfile.TemporaryDirectory(dir=dest) as temp:
        stage=Path(temp)/'note'
        stage.write_bytes(full.encode())
        if old is None:
            if os.name=='nt':os.rename(stage,out)
            else:os.link(stage,out)
        elif out.is_symlink() or out.read_bytes()!=old:raise UserError('笔记正在编辑，未覆盖现有内容。')
        else:stage.replace(out)
    return out
