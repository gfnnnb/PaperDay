"""Offline release check. No external input, login, network, or library operations."""
import json
import os
from pathlib import Path
import subprocess
import tempfile


QUOTE='The model selects frames before answering.'


def sample(path):
    from reportlab.pdfgen.canvas import Canvas
    page=Canvas(str(path),pagesize=(612,792))
    for number in (1,2):
        page.setFont('Helvetica',9)
        for x,side in [(50,'Left'),(320,'Right')]:
            for y in range(240,392,13):
                page.drawString(x,792-y,side+' passage has enough prose for column detection.')
        if number==1:
            for y in range(78,186,22):
                page.rect(50,792-y-20,512,20)
                page.drawString(65,792-y-13,'A vector panel with a data label.')
            page.drawString(50,590,'Figure 1: Sample data.')
            page.drawString(50,355,'Table 1: Scores by method.')
            for y in (445,466,615):
                page.line(50,792-y,280,792-y)
            for y in range(459,614,17):
                page.drawString(65,792-y,'Method')
                page.drawString(240,792-y,'0.427')
            page.drawString(382,301,'a = b')
            page.drawString(540,301,'(1)')
        else:
            page.drawString(50,630,QUOTE)
        page.showPage()
    page.save()


def stub(prompt,schema,timeout):
    if 'translations' in schema['properties']:
        paragraphs={1:'摘要\n图 1：数据示例。\n表 1：方法对比。\n【原件：式1】\n双栏测试。',
                    2:'结论\n模型在作答前选择视频帧。'}
        return dict(translations=[dict(id=i['id'],text=paragraphs[i['page']])
                    for i in json.loads(prompt.rsplit('\n',1)[1])])
    return dict(findings=[dict(section='方法',body='模型先选帧。',page=2,quote=QUOTE)],comparisons=[])


def check(root):
    import model
    import reading
    import tools_runtime
    if tools_runtime.FROZEN:
        cli=tools_runtime.TOOLS/'codex'/('codex.exe' if os.name=='nt' else 'codex')
        if not tools_runtime.BUNDLED or model.codex_command()!=[str(cli)]:
            raise RuntimeError('Missing bundled Codex CLI')
        version=subprocess.run([str(cli),'--version'],env=model.env(),cwd=root,timeout=30,
                               stdin=subprocess.DEVNULL,capture_output=True,check=True)
        if not version.stdout.startswith(b'codex-cli '):
            raise RuntimeError('Unexpected Codex CLI version response')
        print('Bundled Codex CLI OK',flush=True)
    pdf=reading.pdf_module()
    if pdf.__name__!='portable_pdf':
        raise RuntimeError('Expected the portable PDF engine')
    original=root/'source.pdf'
    sample(original)
    paper=dict(title='Two columns',zh='双栏样例',venue='Demo',year='2026')
    previous=model.infer
    model.infer=stub
    try:
        def render(kind):
            path=reading.process(paper,root,original,kind,lambda _:None)
            with pdf.open(path) as doc:
                return ''.join(''.join(page.get_text().split()) for page in doc)
        translated=render('translate')
        manifest=next(root.rglob('layout.json'))
        audit=json.loads(manifest.read_text(encoding='utf-8'))['audit']
        plan=json.loads(manifest.with_name('source-layout.json').read_text(encoding='utf-8'))
        keys={item['key'] for item in plan['pages'][0]['items'] if item['file']}
        if (audit['columns']!=[2,2] or not {'图1','表1','式1'}<=keys or audit['embedded']<3
                or '双栏测试' not in translated or '作答前选择视频帧' not in translated):
            raise RuntimeError(f'Translation layout or text check failed: {audit}, {keys}')
        print('Chinese PDF OK: two columns, figure, table, equation, searchable text',flush=True)
        review=render('review')
        if '模型先选帧' not in review or '原文第2页' not in review or QUOTE.replace(' ','') not in review:
            raise RuntimeError('Review evidence check failed')
        print('Review PDF OK: Chinese finding and page 2 source evidence',flush=True)
    finally:
        model.infer=previous


def main():
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)
        for key in ('HOME','USERPROFILE','APPDATA','LOCALAPPDATA','PAPERDAY_HOME','XDG_CACHE_HOME','CODEX_HOME'):
            os.environ[key]=temp
        check(root)
