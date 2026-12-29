"""LR3: reproduce M1/M3 and apply minimal fixes in disposable copies only.
Run from repo root with the same venv and LR3_mutations_v2.py present.
"""
import difflib
import hashlib
import json
from pathlib import Path
import tempfile
import xml.etree.ElementTree as ET

import LR3_mutations_v2 as m

TARGETS = {
    'M1': 'tests/test_issues.py::test_t09_t10_transition_matrix[CLOSED-OPEN-409]',
    'M3': "tests/test_lr3_contract.py::test_lr3_title_roundtrip[O'Brien]",
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tree_hash(folder):
    return {p.relative_to(folder).as_posix(): digest(p)
            for p in sorted(folder.rglob('*.py'))}


def targeted(folder, label, node, expected):
    xml = m.OUT / (label + '.xml')
    rc = m.run(folder, label, ['-m', 'pytest', '-q', node,
                               '--junitxml=' + str(xml)], (expected,))
    cases = ET.parse(xml).getroot().findall('.//testcase')
    assert len(cases) == 1 and cases[0].find('error') is None and cases[0].find('skipped') is None
    assert (cases[0].find('failure') is not None) == (rc == 1)
    print(label + (': expected FAIL' if rc else ': PASS'), flush=True)


def main():
    versions = json.loads((m.OUT / 'matrix-versions.json').read_text(encoding='utf-8'))
    r0, t1 = versions['R0'], versions['T1']
    assert m.revision('lab02-implemented') == r0
    assert not m.git('diff', '--name-only', r0, t1, '--', 'app').strip()
    assert not m.git('diff', '--name-only', t1, 'HEAD', '--', 'app', 'tests').strip()
    assert not m.git('status', '--porcelain', '--', 'app', 'tests').strip()
    evidence = {'R0': r0, 'T1': t1, 'fixes': {}}
    with tempfile.TemporaryDirectory(prefix='lr3-fixes-') as tmp:
        for name, node in TARGETS.items():
            folder = Path(tmp) / name
            folder.mkdir()
            m.extract(r0, folder, 'app')
            m.extract(t1, folder, 'tests')
            test_hashes = tree_hash(folder / 'tests')
            baseline_hashes = tree_hash(folder / 'app')
            targeted(folder, name + '-target-r0', node, 0)
            path, old, new = m.MUTATIONS[name]
            file = folder / path
            original_bytes = file.read_bytes()
            original = file.read_text(encoding='utf-8')
            assert original.count(old) == 1
            mutated = original.replace(old, new, 1)
            diff = ''.join(difflib.unified_diff(original.splitlines(True), mutated.splitlines(True), 'a/' + path, 'b/' + path))
            assert diff == (m.OUT / (name + '.patch')).read_text(encoding='utf-8'), 'Mutation differs from measured copy'
            file.write_text(mutated, encoding='utf-8', newline='\n')
            m.control(folder, name + '-before-fix-control', name, 'mutated')
            targeted(folder, name + '-target-before-fix', node, 1)
            # Minimal AI patch, inverse of the single controlled defect.
            # M1: CLOSED may transition only to itself. M3: bind title as SQL parameter.
            assert mutated.count(new) == 1
            fixed = mutated.replace(new, old, 1)
            assert fixed == original
            fix = ''.join(difflib.unified_diff(mutated.splitlines(True), fixed.splitlines(True), 'a/' + path, 'b/' + path))
            fixfile = m.OUT / (name + '-fix.patch')
            fixfile.write_text(fix, encoding='utf-8')
            file.write_bytes(original_bytes)
            assert tree_hash(folder / 'tests') == test_hashes
            assert tree_hash(folder / 'app') == baseline_hashes
            m.control(folder, name + '-fixed-control', name, 'original')
            targeted(folder, name + '-target-fixed', node, 0)
            for suffix in ('fixed-T1', 'fixed-T1-repeat'):
                n, failures = m.suite(folder, name + '-' + suffix)
                assert n == 105 and not failures
            m.run(folder, name + '-fixed-ruff', ['-m', 'ruff', 'check', 'app', 'tests', '--select', 'E4,E7,E9,F,I'])
            if name == 'M3':
                m.run(folder, 'bandit-m3-fixed', ['-m', 'bandit', '-r', 'app', '-f', 'json', '-o', str(m.OUT / 'bandit-m3-fixed.json')], (0, 1))
            evidence['fixes'][name] = {'file': path, 'target': node, 'mutation_patch_sha256': digest(m.OUT / (name + '.patch')), 'fix_patch_sha256': digest(fixfile), 'fixed_app_equals_R0': True, 'tests_unchanged': True}
    (m.OUT / 'fix-versions.json').write_text(json.dumps(evidence, indent=2), encoding='utf-8')
    for name in ('coverage-t0-recheck.json', 'coverage-t1.json'):
        totals = json.loads((m.OUT / name).read_text(encoding='utf-8'))['totals']
        print(f"{name}: lines {totals['covered_lines']}/{totals['num_statements']}; branches {totals['covered_branches']}/{totals['num_branches']}")
    for name in ('bandit-r0.json', 'bandit-m3.json', 'bandit-m3-fixed.json'):
        results = json.loads((m.OUT / name).read_text(encoding='utf-8'))['results']
        print(name, [(x['test_id'], x['filename'], x['line_number']) for x in results])
    print('FIXES COMPLETE. main app/ and tests/ unchanged. Evidence in reports/lr3.')


if __name__ == '__main__':
    main()
