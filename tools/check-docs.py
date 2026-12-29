# SPDX-License-Identifier: MIT
"""Offline checks for local Markdown paths, heading anchors and installer examples."""
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
docs = [*root.glob('*.md'), *root.glob('docs/*.md'), *(root/'updater').rglob('*.md')]

# Check literal examples without evaluating shell commands from documentation.
usage = subprocess.check_output([sys.executable, '-I', root/'updater/update.py', '--help'], text=True)
options = set(re.findall(r'(?<!\w)--?[\w-]+', usage))
required = {'RUNNER_A', 'RUNNER_B', 'NOTICE_EXE', 'KAKAO_INSTALLER'}
counts = {'source': 0, 'kit': 0, 'lifecycle': 0, 'paired': 0}
examples = []


def check_example(example, heading, location):
    def insist(ok, message):
        if not ok:
            raise SystemExit(f'{location}: {message}')

    for line in example.replace('\\\n', ' ').splitlines():
        words = shlex.split(line, comments=True)
        if not words:
            continue
        if words[0] == 'KW_WINE_TRACE=1':
            words = words[1:]
        if words[:2] == ['make', 'lifecycle']:
            supplied = {word.split('=', 1)[0] for word in words[2:] if '=' in word and not word.endswith('=')}
            needed = required.copy()
            paired = heading == '관리 도구 교체 시험'
            if paired:
                needed.add('PREVIOUS_SOURCE')
            insist(not needed - supplied, f'missing lifecycle inputs {sorted(needed - supplied)}')
            counts['paired' if paired else 'lifecycle'] += 1
        for i, token in enumerate(words):
            if token not in ('./install.sh', 'kakaotalk-wine'):
                continue
            args = words[i+1:]
            if '&&' in args:
                args = args[:args.index('&&')]
            # The top-level quick start always uses the downloaded kit.
            kit = location.startswith('README.md:') or heading == '관리 도구 압축을 푼 폴더에서'
            if args and args[0] in ('--check-deps', '--check-build-deps'):
                insist(set(args[1:]) <= {'--download', '--signature'}, 'unknown dependency option')
                insist(not kit, 'use python3 -I deps.py in the unpacked kit')
                continue
            if token == './install.sh' and args[:1] != ['--upgrade-tool']:
                insist(kit == (args[:1] == ['--setup']), 'check install.sh directory and --setup')
                examples.append((location, kit, args))
                if kit:
                    args = args[1:]
                counts['kit' if kit else 'source'] += 1
                insist(('--runner' in args) != ('--build-from-source' in args),
                       'choose one installation method')
            for flag in args:
                if flag.startswith('-') and flag != '--upgrade-tool':
                    insist(flag in options, f'unknown option {flag}')
            if '--runner' in args:
                insist(('--signature' in args) == ('--public-key' in args), 'incomplete signature pair')
                insist('--runner-sha256' in args or {'--signature','--public-key'} <= set(args),
                       'missing runner verification')


def exercise_installs():
    # No shell, no inherited session, no real installer. Both entry points must
    # reach the environment guard before creating a prefix or fetching inputs.
    for location, kit, args in examples:
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            entry = root/'updater/install.sh' if kit else root/'install.sh'
            mode = args[1:2] if kit else args[:1]
            if mode not in (['--runner'], ['--build-from-source']):
                raise SystemExit(f'{location}: unexpected installation mode')
            if '--installer' not in args:
                args = [*args, '--installer', str(home/'absent.exe')]
            cmd = [entry, *args]
            run = subprocess.run(cmd, cwd=entry.parent, timeout=30, capture_output=True,
                                 text=True, env=dict(HOME=tmp, PATH='/usr/bin', LANG='C.UTF-8'))
            output = run.stdout + run.stderr
            if (run.returncode == 0 or not any(x in output for x in ('디스플레이', '필요한 도구'))
                    or not (home/'.local/bin/kakaotalk-wine-update').is_symlink()
                    or (home/'.local/share/wineprefixes/kakaotalk').exists()):
                raise SystemExit(f'{location}: installer guard failed\n{output}')
    print(f'PASS {len(examples)} documented install invocations in disposable homes (preflight only)')


for file in docs:
    text = file.read_text()
    for ref in re.findall(r'\]\(([^)]+)\)', text):
        if '://' in ref:
            continue
        name, _, anchor = ref.partition('#')
        dest = (file.parent/name).resolve() if name else file
        if not dest.is_relative_to(root) or not dest.exists():
            raise SystemExit(f'{file.name}: invalid link {ref}')
        if anchor:
            headings = re.findall(r'^#+ (.+)',dest.read_text(),re.MULTILINE)
            ids = [re.sub(r'[^\w -]', '', h).replace(' ', '-').lower() for h in headings]
            if anchor not in ids:
                raise SystemExit(f'{file.name}: no heading {ref}')
    for match in re.finditer(r'^(```|~~~)(?:bash|sh)\n(.*?)^\1$', text, re.M | re.S):
        example = match[2]
        before = text[:match.start()]
        headings = re.findall(r'^#+ (.+)', before, re.M)
        location = f'{file.relative_to(root)}:{len(before.splitlines()) + 1}'
        check_example(example, headings[-1] if headings else '', location)
        subprocess.run(['bash','-n'],input=example,text=True,check=True)
        if re.search(r'>\s*SHA256SUMS\b',example):
            raise SystemExit('Use make refresh after review, never a manual kit manifest')
if not all(counts.values()):
    raise SystemExit(f'Missing documented command group: {counts}')
if sys.argv[1:] == ['--test-install']:
    exercise_installs()
print('PASS documented installer options and lifecycle inputs', counts)
print(f'PASS {len(docs)} Markdown files, local links and shell syntax')
