import os
import re
import subprocess
from pathlib import Path

version = Path('VERSION').read_text().strip()
html = Path('index.html').read_text()
pattern = r'<title>DEPS / SOFIA — MASTER v(\d+\.\d+\.\d+) CAPEX LIVE</title>'
if re.findall(pattern, html) != [version] or Path('index.html.html').exists():
    raise SystemExit('Check entry point and MASTER version')
entries = re.split(r'^## (\d+\.\d+\.\d+)$', Path('CHANGELOG.md').read_text(), flags=re.M)
if len(entries)<3 or entries[1]!=version or not entries[2].strip():
    raise SystemExit('Add release notes for VERSION')
base = os.getenv('BASE_SHA')
if base and base != '0'*40:
    def git(*args):
        return subprocess.check_output(['git', *args], text=True)
    files = git('ls-tree','--name-only',base).splitlines()
    old = git('show',base+(':'+('index.html' if 'index.html' in files else 'index.html.html')))
    if old != html:
        previous = re.search(pattern,old)[1]
        if tuple(map(int,version.split('.'))) <= tuple(map(int,previous.split('.'))):
            raise SystemExit('Increment VERSION for HTML changes')
print('MASTER', version)
