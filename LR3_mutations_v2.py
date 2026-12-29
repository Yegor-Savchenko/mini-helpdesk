"""LR3 controlled mutation matrix. Run from the repository root after freezing T1."""
import csv
import difflib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile
import xml.etree.ElementTree as ET

ROOT = Path.cwd()
OUT = ROOT / 'reports' / 'lr3'
PY = sys.executable


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT)


def revision(ref):
    return git('rev-parse', ref).decode().strip()


def extract(ref, target, *paths):
    data = git('archive', '--format=zip', ref, *paths)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        archive.extractall(target)


def run(folder, name, args, allowed=(0,)):
    env = os.environ.copy()
    env.pop('PYTHONPATH', None)
    result = subprocess.run([PY, *args], cwd=folder, env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            encoding='utf-8', errors='replace')
    (OUT / (name + '.txt')).write_text(result.stdout, encoding='utf-8')
    if result.returncode not in allowed:
        raise RuntimeError(f'{name}: exit {result.returncode}. Read reports/lr3/{name}.txt')
    return result.returncode


def patch(folder, name, path, old, new, *more):
    file = folder / path
    before = file.read_text(encoding='utf-8')
    after = before
    for old, new in [(old, new), *more]:
        if after.count(old) != 1:
            raise RuntimeError(f'{name}: unexpected source, refusing to modify')
        after = after.replace(old, new, 1)
    file.write_text(after, encoding='utf-8')
    diff = ''.join(difflib.unified_diff(before.splitlines(True), after.splitlines(True),
                                       'a/' + path, 'b/' + path))
    (OUT / (name + '.patch')).write_text(diff, encoding='utf-8')


# Each replacement changes one contract behavior in a disposable copy only.
MUTATIONS = {
    'M1': ('app/services.py', '    "CLOSED": {"CLOSED"},',
           '    "CLOSED": {"CLOSED", "OPEN"},'),
    # A route dependency runs before Pydantic validates the endpoint body.
    # Deliberately persist the otherwise valid priority when an unknown positive
    # assignee is supplied, then leave the normal 422 validation untouched.
    # Only the disposable M2 copy contains this faulty write ordering.
    'M2': ('app/routes.py',
           'from fastapi import APIRouter, HTTPException, Path, Request',
           'from fastapi import APIRouter, Depends, HTTPException, Path, Request',
           ('@router.patch("/issues/{id}", response_model=IssueOut)',
            'async def _m2_premature_priority(id: IssueId, request: Request):\n'
            '    try:\n'
            '        body = await request.json()\n'
            '    except ValueError:\n'
            '        return\n'
            '    if not isinstance(body, dict):\n'
            '        return\n'
            '    assignee = body.get("assignee_id")\n'
            '    priority = body.get("priority")\n'
            '    if type(assignee) is not int or assignee <= 2:\n'
            '        return\n'
            '    if priority not in ("low", "medium", "high"):\n'
            '        return\n'
            '    try:\n'
            '        patch_issue(request.app.state.db_path, id, IssuePatch(priority=priority))\n'
            '    except (IssueNotFound, IssueConflict):\n'
            '        pass\n\n\n'
            '@router.patch("/issues/{id}", response_model=IssueOut,\n'
            '              dependencies=[Depends(_m2_premature_priority)])')),
    'M3': ('app/database.py',
           '            "INSERT INTO issues (title, description, priority, created_at) VALUES (?, ?, ?, ?)",\n'
           '            (title, description, priority, created_at),',
           '            f"INSERT INTO issues (title, description, priority, created_at) VALUES (\'{title}\', ?, ?, ?)",\n'
           '            (description, priority, created_at),'),
}

# Independent control requests; temporary SQLite file, no network or production DB.
CONTROL = r'''
import json, sys, tempfile
from pathlib import Path
from fastapi.testclient import TestClient
from app.main import create_app
mode = sys.argv[1]
with tempfile.TemporaryDirectory() as tmp:
    with TestClient(create_app(Path(tmp) / 'control.db'), raise_server_exceptions=False) as c:
        r = c.post('/issues', json={'title':'Save button'})
        assert r.status_code == 201, r.text
        url = '/issues/' + str(r.json()['id'])
        assert c.get(url).json()['title'] == 'Save button'
        if mode == 'M1':
            assert c.patch(url+'/status',json={'status':'CLOSED'}).status_code == 200
            response = c.patch(url+'/status',json={'status':'OPEN'})
            actual = {'http':response.status_code,'status':c.get(url).json()['status']}
            expected = {'http':200,'status':'OPEN'} if sys.argv[2]=='mutated' else {'http':409,'status':'CLOSED'}
        elif mode == 'M2':
            assert c.patch(url,json={'assignee_id':1}).status_code == 200
            before = c.get(url).json()
            response = c.patch(url,json={'priority':'high','assignee_id':999})
            after = c.get(url).json()
            actual = {'http':response.status_code,'before':[before['priority'],before['assignee_id']], 'after':[after['priority'],after['assignee_id']]}
            expected = {'http':422,'before':['medium',1],'after':['high' if sys.argv[2]=='mutated' else 'medium',1]}
        else:
            title = "O'Brien"
            response = c.post('/issues',json={'title':title})
            stored = c.get('/issues/'+str(response.json()['id'])).json()['title'] if response.status_code==201 else None
            actual = {'http':response.status_code,'title':stored}
            expected = {'http':500,'title':None} if sys.argv[2]=='mutated' else {'http':201,'title':title}
        print(json.dumps({'mode':mode,'actual':actual,'expected':expected},ensure_ascii=True))
        assert actual == expected, (actual,expected)
'''


def control(folder, name, mode, state):
    run(folder, name, ['-c', CONTROL, mode, state])


def suite(folder, name, coverage=None):
    xml = OUT / (name + '.xml')
    args = ['-m', 'pytest', '-q', 'tests', '--junitxml=' + str(xml)]
    if coverage:
        args += ['--cov=app', '--cov-branch', '--cov-report=term-missing',
                 '--cov-report=json:' + str(OUT / coverage)]
    rc = run(folder, name, args, allowed=(0, 1))
    cases = ET.parse(xml).getroot().findall('.//testcase')
    errors = [x.attrib.get('name') for x in cases if x.find('error') is not None]
    skips = [x.attrib.get('name') for x in cases if x.find('skipped') is not None]
    failures = [x.attrib.get('classname','') + '::' + x.attrib['name']
                for x in cases if x.find('failure') is not None]
    if not cases or errors or skips or (rc == 1 and not failures):
        raise RuntimeError(f'{name}: invalid run; errors={errors}, skips={skips}')
    print(f'{name}: {len(cases)-len(failures)}/{len(cases)} passed; failures={failures}', flush=True)
    return len(cases), failures


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    r0 = revision('lab02-implemented')
    t1 = revision('HEAD')
    if r0 == t1 or git('diff', '--name-only', r0, t1, '--', 'app').strip():
        raise RuntimeError('Freeze T1 in a separate commit with app/ unchanged first.')
    if git('status', '--porcelain', '--', 'app', 'tests').strip():
        raise RuntimeError('Uncommitted app/ or tests/ changes; freeze T1 first.')
    if git('diff', '--name-only', r0, t1, '--', 'tests/conftest.py', 'tests/test_issues.py',
           'tests/test_comments.py', 'tests/test_scaffold.py').strip():
        raise RuntimeError('Inherited tests changed; review before matrix.')
    (OUT / 'matrix-versions.json').write_text(json.dumps({'R0':r0,'T0':r0,'T1':t1},indent=2),encoding='utf-8')
    # Preserve evidence of the unsuccessful first preparation, if present.
    for filename in ('M2-control.txt', 'M2.patch'):
        old = OUT / filename
        saved = OUT / ('initial-' + filename)
        if old.exists() and not saved.exists():
            shutil.copyfile(old, saved)
    rows = []
    with tempfile.TemporaryDirectory(prefix='lr3-') as temp:
        base = Path(temp)
        for name in ('R0', *MUTATIONS):
            folder = base / name
            folder.mkdir()
            extract(r0, folder, 'app', 'tests')
            if name != 'R0':
                patch(folder, name, *MUTATIONS[name])
                control(folder, name+'-control', name, 'mutated')
            else:
                for mode in MUTATIONS:
                    control(folder, 'R0-'+mode+'-control', mode, 'original')
            if name == 'M3':
                run(folder, 'bandit-m3', ['-m','bandit','-r','app','-f','json','-o',str(OUT/'bandit-m3.json')], (0,1))
            n0, f0 = suite(folder, name+'-T0', 'coverage-t0-recheck.json' if name=='R0' else None)
            shutil.rmtree(folder / 'tests')  # only the disposable copy's tests
            extract(t1, folder, 'tests')
            n1, f1 = suite(folder, name+'-T1', 'coverage-t1.json' if name=='R0' else None)
            if name == 'R0':
                if f0 or f1 or n1 <= n0:
                    raise RuntimeError('Baseline suites must pass before mutation measurements')
                counts = (n0,n1)
            else:
                if (n0,n1) != counts:
                    raise RuntimeError('Test counts differ from R0')
                rows.append([name,r0,t1,n0,n1,bool(f0),bool(f1),'; '.join(f0),'; '.join(f1)])
    with (OUT/'mutation-matrix.csv').open('w',encoding='utf-8',newline='') as file:
        writer = csv.writer(file)
        writer.writerow(['mutation','R0/T0 commit','T1 commit','T0 collected','T1 collected','T0 detected','T1 detected','T0 failing cases','T1 failing cases'])
        writer.writerows(rows)
    print('T0 mutation score:',sum(x[5] for x in rows),'/ 3')
    print('T1 mutation score:',sum(x[6] for x in rows),'/ 3')
    print('MATRIX COMPLETE. Patches and evidence in reports/lr3. main is unchanged.')


if __name__ == '__main__':
    main()
