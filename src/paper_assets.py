"""Bridge to the same source scanner used by standalone paper-translate-html."""
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_file_location
import re

import translation_skill as skill
from sources import UserError


class _ReadOnlyScanner(SourceFileLoader):
    def set_data(self, path, data, **kwargs):
        # Never write __pycache__ inside a signed app or read-only installation.
        pass


def scanner():
    from reading import pdf_module
    skill.check()
    path=skill.SKILL/'scripts/source_layout.py'
    name='paperday_source_layout'
    spec=spec_from_file_location(name,path,loader=_ReadOnlyScanner(name,str(path)))
    module=module_from_spec(spec)
    module.fitz=pdf_module()
    spec.loader.exec_module(module)
    return module


def extract(doc,folder):
    scan=scanner()
    plan,texts=scan.inspect(doc,folder)
    assets=[]
    for n,page in enumerate(plan['pages'],1):
        items={}
        for item in page['items']:
            if not item['file']:
                # Do not let a partial crop stand in for a whole figure. A single
                # original page backs all unresolvable objects on this page.
                page.setdefault('fallback',[]).append(item['key'])
                continue
            items[item['key']]=folder/'assets'/item['file']
        assets.append(items)
    return assets,plan,texts


def include_recovery(source,n,folder,meta,page_assets):
    scan=scanner()
    name=f'source-{n:03d}.png'
    path=folder/'assets'/name
    with scan.fitz.open(source) as pdf:
        pg=pdf[n-1]
        info=scan.save_box(pg,pg.rect*pg.derotation_matrix,path)
    if not info:raise UserError(f'原文第 {n} 页无法读取，已保留原件和译稿。')
    # One full source image covers every unidentified object on the page.
    key='原页'+str(n)
    meta['items'].append(dict(key=key,file=name,sha256=info['sha256'],rect=info['source_bbox_pt']))
    page_assets[key]=path
    return key


def restore(rows,assets,plan,folder,source,offline=False):
    """Reconcile independently detected regions with the *actual* draft, by page."""
    result=[]
    for n,meta in enumerate(plan['pages'],1):
        page=[(k,v,n) for k,v,i in rows if i==n]
        files=assets[n-1]
        used=set()
        unnumbered=[]
        for i,(kind,value,_) in enumerate(page):
            if kind=='caption':
                match=re.match(r'([表图])\s*([a-zA-Z0-9.]+)',value)
                if match:
                    key=''.join(match.groups())
                    if key not in files:meta.setdefault('fallback',[]).append(key)
                    used.add(key)
            if kind=='formula':
                if value not in files:
                    meta.setdefault('fallback',[]).append(value)
                    page[i]=('body','',n)
                used.add(value)
            if kind=='math':
                tag=re.search(r'\\tag\*?\s*\{([A-Za-z\d.]+)\}',value)
                if tag:
                    key='式'+tag[1]
                    if key in files:
                        page[i]=('formula',key,n)
                        used.add(key)
                else:unnumbered.append(i)
        # A count alone does not prove a math expression survived. Always
        # preserve every detected original; only replace legacy math when
        # the full sequence of unnumbered displays still matches the source.
        displays=[key for key in files if key.startswith('无编号式') and key not in used]
        if offline and len(unnumbered)==len(displays):
            for i,key in zip(unnumbered,displays):
                page[i]=('formula',key,n)
                used.add(key)
        for key in files:
            if key in used:continue
            page.append(('formula',key,n))
            meta.setdefault('restored',[]).append(key)
        # Never silently reduce a math-dense source to plain prose.
        if not offline and sum(v.count(r'\(') for _,v,_ in page)<meta.get('inlineMath',0):
            meta.setdefault('fallback',[]).append('行内公式')
        if any(v.count(r'\(')!=v.count(r'\)') or v.count(r'\[')!=v.count(r'\]') for _,v,_ in page):
            meta.setdefault('fallback',[]).append('公式定界符')
        if any('图表数据请核对' in v for _,v,_ in page):
            meta.setdefault('fallback',[]).append('图表数据')
        if not any(v for _,v,_ in page) or any('没有可提取的文字' in v for _,v,_ in page):
            meta.setdefault('fallback',[]).append('无文字层')
        if meta.get('fallback'):
            key=include_recovery(source,n,folder,meta,files)
            page.append(('formula',key,n))
        result.extend(page)
    return result
