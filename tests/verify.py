"""Offline package validation, repeatable archive generation and routing scoring."""
import argparse
import csv
import hashlib
from pathlib import Path
import re
import subprocess
import sys
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / 'medical-science-commercial-writing'
VERSION = '2.1.1'
PACKAGE = ROOT / 'dist' / f'{SKILL.name}-v{VERSION}.zip'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def bundle():
    main = SKILL / 'SKILL.md'
    meta = main.read_text(encoding='utf-8').split('---', 2)
    require(len(meta) == 3 and not meta[0], '缺少文件头')
    # Project uses plain one-line values for the two portable fields.
    values = dict(line.split(': ', 1) for line in meta[1].strip().splitlines())
    require(set(values) == {'name', 'description'} and values['name'] == SKILL.name,
            '名称与目录须一致')
    require(0 < len(values['description'].strip()) <= 1024, '描述不符合长度要求')
    require(len(main.read_text(encoding='utf-8')) <= 3000, '检查主文件是否重新引入冗长步骤')
    sources = [main, *sorted((SKILL / 'references').glob('*.md'))]
    direct = set()
    for source in sources:
        body = source.read_text(encoding='utf-8')
        require(not re.search(r'/Users/|/private/tmp/|/tmp/|[A-Z]:\\',body), f'本地路径 {source.name}')
        for target in re.findall(r'\]\(([^)]+)\)',body):
            if target.startswith(('https://','http://','#')):
                continue
            file = (source.parent / target.split('#')[0]).resolve()
            require(SKILL in file.parents and file.is_file(), f'链接越界或丢失 {target}')
            if source == main:
                direct.add(file)
    require(direct == set(sources[1:]), '所有参考文件都应从主入口可发现')
    ui = SKILL / 'agents/openai.yaml'
    require('$' + SKILL.name in ui.read_text(encoding='utf-8'), '示例调用名称错误')
    audit = SKILL / 'scripts/audit_draft.py'
    require(audit.is_file(), '缺少交接预检脚本')
    return {p.relative_to(ROOT).as_posix():p.read_bytes() for p in [*sources, ui, audit]}


def check_package(files, build):
    if build:
        PACKAGE.parent.mkdir(exist_ok=True)
        tmp = PACKAGE.with_suffix('.zip.tmp')
        with ZipFile(tmp,'w') as z:
            for name, data in sorted(files.items()):
                info = ZipInfo(name, date_time=(2026,12,17,0,0,0))
                info.create_system = 3
                info.external_attr = (0o100755 if name.endswith('.py') else 0o100644) << 16
                z.writestr(info,data,compress_type=ZIP_DEFLATED)
        tmp.replace(PACKAGE)
    with ZipFile(PACKAGE) as z:
        require(len(z.namelist()) == len(files) and set(z.namelist()) == set(files),
                '压缩包多出文件、重复条目或缺少文件')
        require(z.testzip() is None and all(z.read(k) == v for k,v in files.items()),
                '压缩包与工作区不一致')
    print('Archive', len(files), 'files, SHA-256', hashlib.sha256(PACKAGE.read_bytes()).hexdigest())


def score(path):
    with (ROOT/'tests/routing.tsv').open(encoding='utf-8-sig',newline='') as f:
        truth = {r['id']:r['expect'] for r in csv.DictReader(f,delimiter='\t')}
    with path.open(encoding='utf-8-sig',newline='') as f:
        pairs = list(csv.reader(f,delimiter='\t'))
    require(all(len(p)==2 and p[1] in ('yes','no') for p in pairs),'每行仅用两位编号与 yes 或 no')
    pred = dict(pairs)
    require(set(pred)==set(truth) and len(pairs)==len(truth),'预测编号缺失或重复')
    missed = [i for i in truth if truth[i]=='yes' and pred[i]=='no']
    extra = [i for i in truth if truth[i]=='no' and pred[i]=='yes']
    print(path.name, len(pred)-len(missed)-len(extra), '/', len(pred), '漏选', missed, '误选', extra)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build',action='store_true',help=f'根据当前技能生成并校验 v{VERSION} 分发包')
    parser.add_argument('--routing',type=Path,nargs='+')
    args=parser.parse_args()
    files=bundle()
    subprocess.run([sys.executable, '-B', str(ROOT/'tests/test_audit.py')], check=True)
    print('SKILL.md characters',len((SKILL/'SKILL.md').read_text(encoding='utf-8')))
    print('All Markdown characters',sum(len(data.decode('utf-8')) for name,data in files.items()
                                       if name.endswith('.md')))
    check_package(files,args.build)
    for path in args.routing or ():
        score(path)


if __name__=='__main__':
    main()
