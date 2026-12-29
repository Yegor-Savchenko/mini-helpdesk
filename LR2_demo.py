"""Local REST API demonstration; run before and after restarting Uvicorn."""
import json
import sys
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4

BASE = 'http://127.0.0.1:8000'
ROOT = Path(__file__).resolve().parent
STATE = ROOT / 'data' / 'demo-lr2-state.json'
LOG = ROOT / 'docs' / 'demo-lr2.txt'


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def record(message):
    print(message)
    with LOG.open('a', encoding='utf-8') as out:
        out.write(message + '\n')


def call(method, path, expected, body=None):
    data = None if body is None else json.dumps(body).encode('utf-8')
    req = Request(BASE + path, data=data, method=method,
                  headers={'Content-Type': 'application/json'})
    try:
        with urlopen(req, timeout=10) as response:
            code, payload = response.status, json.load(response)
    except HTTPError as exc:
        code, payload = exc.code, json.load(exc)
    require(code == expected, f'{method} {path}: expected {expected}, got {code}: {payload!r}')
    record(f'{method} {path} -> {code}')
    return payload


def prepare():
    LOG.write_text('Mini HelpDesk - LR2 live API demonstration\n', encoding='utf-8')
    require(call('GET', '/health', 200)['status'] == 'ok', 'Health check failed')
    users = call('GET', '/users', 200)
    require({u['id'] for u in users} == {1, 2}, 'Unexpected users')
    prefix = 'LR2 demo ' + uuid4().hex[:8] + ' '
    first = call('POST', '/issues', 201, {'title': prefix + 'Login problem', 'priority': 'high'})
    second = call('POST', '/issues', 201, {'title': prefix + 'Display problem', 'priority': 'high'})
    third = call('POST', '/issues', 201, {'title': prefix + 'Minor problem', 'priority': 'low'})
    path = f"/issues/{first['id']}"
    require(call('PATCH', path, 200, {'assignee_id': 1})['assignee_id'] == 1, 'Assignment failed')
    comment = call('POST', path + '/comments', 201, {'author_id': 2, 'text': 'Problem confirmed'})
    require(comment in call('GET', path + '/comments', 200), 'Comment missing')
    require(call('PATCH', path + '/status', 200, {'status': 'IN_PROGRESS'})['status'] == 'IN_PROGRESS', 'Transition failed')
    closed = call('PATCH', path + '/status', 200, {'status': 'CLOSED'})
    require(closed['status'] == 'CLOSED', 'Close failed')
    call('PATCH', path + '/status', 409, {'status': 'OPEN'})
    require(call('GET', path, 200) == closed, 'Rejected transition changed data')
    for query, expected in [('status=OPEN', {second['id'], third['id']}),
                            ('priority=high', {first['id'], second['id']}),
                            ('status=OPEN&priority=high', {second['id']})]:
        results = call('GET', '/issues?' + query, 200)
        actual = {r['id'] for r in results if r['title'].startswith(prefix)}
        require(actual == expected, f'Filter failed: {query}')
        record(f'  Demo IDs: {sorted(actual)} (expected {sorted(expected)})')
    STATE.parent.mkdir(exist_ok=True)
    STATE.write_text(json.dumps({'issue': closed, 'comment': comment}), encoding='utf-8')
    record('PHASE 1 PASSED. Restart Uvicorn, then run LR2_demo.py verify.')


def verify():
    state = json.loads(STATE.read_text(encoding='utf-8'))
    path = f"/issues/{state['issue']['id']}"
    record('Phase 2: persistence check (run after restarting Uvicorn).')
    require(call('GET', path, 200) == state['issue'], 'Issue changed or missing')
    require(state['comment'] in call('GET', path + '/comments', 200), 'Comment missing')
    require({u['id'] for u in call('GET', '/users', 200)} == {1, 2}, 'Users changed')
    record('PHASE 2 PASSED. Issue and comment persisted; two users remain.')


if __name__ == '__main__':
    if len(sys.argv) != 2 or sys.argv[1] not in {'prepare', 'verify'}:
        sys.exit('Usage: python LR2_demo.py prepare|verify')
    try:
        (prepare if sys.argv[1] == 'prepare' else verify)()
    except Exception as exc:
        record(f'FAILED: {exc}')
        sys.exit(1)
