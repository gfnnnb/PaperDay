"""Freeze only the application and its Python runtime, never the user's data."""
from pathlib import Path
import argparse
import subprocess
import sys


ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('stage', type=Path)
    stage=parser.parse_args().stage.resolve()
    win=sys.platform=='win32'
    name='PaperDay' if win else 'PaperDayCore'
    args=['--clean','--noconfirm','--onefile','--console','--name',name,
          '--python-option','X utf8','--paths','src','--distpath',str(stage/'bin'),
          '--specpath',str(stage),'--workpath',str(stage/'work')]
    for excluded in ('fitz','pymupdf','tkinter','fontTools','numpy','pytest'):
        args.extend(['--exclude-module',excluded])
    for module in ('pypdfium2_raw','pypdfium2','pdfminer','reportlab','PIL'):
        args.extend(['--collect-all',module])
    for module in ('statistics','argparse','json','portable_pdf','check_documents'):
        args.extend(['--hidden-import',module])
    if win:
        args.extend(['--icon',str(ROOT/'windows/icon.png')])
        for f in ('index.html','app.js','styles.css','icon.png'):
            args.extend(['--add-data',f'{ROOT}/windows/{f}:windows'])
        args.extend(['--add-data',f'{ROOT}/Art/Day.png:Art','windows/server.py'])
    else:
        args.extend(['--target-arch','arm64','src/launch.py'])
    subprocess.run([sys.executable,'-m','PyInstaller',*args], cwd=ROOT,check=True)


if __name__ == '__main__':
    main()
