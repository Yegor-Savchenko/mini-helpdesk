"""Assemble LR3 documentation from the actual local experiment artifacts."""
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path.cwd()
OUT = ROOT / 'reports' / 'lr3'
DOC = ROOT / 'docs'


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT).decode('utf-8').strip()


def read_json(name):
    return json.loads((OUT / name).read_text(encoding='utf-8'))


def write(path, content):
    path.write_text(content.rstrip() + '\n', encoding='utf-8', newline='\n')


def append_section(path, marker, content):
    before = path.read_text(encoding='utf-8')
    write(path, before.split(marker, 1)[0].rstrip() + '\n\n' + marker + '\n\n' + content)


def metric(name):
    t = read_json(name)['totals']
    lines = t['covered_lines'], t['num_statements']
    branches = t['covered_branches'], t['num_branches']
    def fmt(pair):
        return f'{pair[0]}/{pair[1]} ({100*pair[0]/pair[1]:.2f}%)' if pair[1] else 'N/A'
    return fmt(lines), fmt(branches)


def elapsed(name):
    text = (OUT / (name + '.txt')).read_text(encoding='utf-8')
    matches = re.findall(r'\bin\s+(\d+(?:\.\d+)?)s\b', text)
    return matches[-1] + ' с' if matches else 'не виділено з логу'


def actual(name):
    for line in (OUT / (name + '.txt')).read_text(encoding='utf-8').splitlines():
        if line.startswith('{'):
            return json.loads(line)['actual']
    raise ValueError(name + ': missing control result')


def case_names():
    import xml.etree.ElementTree as ET
    return [x.attrib['classname'] + '::' + x.attrib['name'] for x in ET.parse(OUT / 'R0-T1.xml').getroot().findall('.//testcase')]


def main():
    v = read_json('matrix-versions.json')
    f = read_json('fix-versions.json')
    r0, t1 = v['R0'], v['T1']
    assert git('rev-parse', 'lab02-implemented') == r0
    assert f['R0'] == r0 and f['T1'] == t1
    assert not git('diff', '--name-only', r0, 'HEAD', '--', 'app')
    assert not git('diff', '--name-only', t1, 'HEAD', '--', 'tests')
    assert not git('status', '--porcelain', '--', 'app', 'tests')
    for m in ('M1', 'M3'):
        assert f['fixes'][m]['fixed_app_equals_R0'] and f['fixes'][m]['tests_unchanged']
        for name, key in ((m+'.patch','mutation_patch_sha256'),(m+'-fix.patch','fix_patch_sha256')):
            assert hashlib.sha256((OUT/name).read_bytes()).hexdigest() == f['fixes'][m][key]
    with (OUT/'mutation-matrix.csv').open(encoding='utf-8', newline='') as file:
        rows = list(csv.DictReader(file))
    assert [r['mutation'] for r in rows] == ['M1','M2','M3']
    assert all(r['R0/T0 commit']==r0 and r['T1 commit']==t1 for r in rows)
    scores = [sum(r[k]=='True' for r in rows) for k in ('T0 detected','T1 detected')]
    assert scores == [1,3]
    lines0, branches0 = metric('coverage-t0-recheck.json')
    lines1, branches1 = metric('coverage-t1.json')
    b0,bm,bf = [read_json(x)['results'] for x in ('bandit-r0.json','bandit-m3.json','bandit-m3-fixed.json')]
    assert not b0 and not bf and len(bm)==1 and bm[0]['test_id']=='B608'
    b = bm[0]
    controls = {n: actual(n) for n in ('R0-M1-control','M1-control','M1-fixed-control','R0-M2-control','M2-control','R0-M3-control','M3-control','M3-fixed-control')}
    cases = case_names()
    assert len(cases)==105
    names = git('ls-files').splitlines()
    suspect = [n for n in names if Path(n).name.lower() in ('.env','id_rsa','id_ed25519') or n.lower().endswith(('.pem','.key','.db','.sqlite','.sqlite3'))]
    write(OUT/'tracked-file-review.txt', 'Перевірка назв відстежуваних файлів (не повний пошук секретів).\n' + ('Підозрілі шляхи: '+str(suspect) if suspect else 'Файлів .env, приватних ключів за типовими назвами та БД за типовими розширеннями не виявлено.') + '\n\n' + '\n'.join(names))
    result = subprocess.run([sys.executable,'-m','pytest','-q'], capture_output=True, text=True, encoding='utf-8', errors='replace')
    write(OUT/'final-pytest.txt', result.stdout+result.stderr)
    print(result.stdout, result.stderr, sep='')
    if result.returncode: raise SystemExit(result.returncode)
    result = subprocess.run([sys.executable,'-m','ruff','check','app','tests','--select','E4,E7,E9,F,I'], capture_output=True, text=True, encoding='utf-8', errors='replace')
    write(OUT/'final-ruff.txt',result.stdout+result.stderr)
    print(result.stdout,result.stderr,sep='')
    if result.returncode: raise SystemExit(result.returncode)
    links = 'https://github.com/Yegor-Savchenko/mini-helpdesk'
    report = f'''# Лабораторна робота №3 — Тестування, діагностика та виправлення дефектів

**Дисципліна:** Штучний інтелект у програмній інженерії. **Виконав:** Савченко Єгор. **Проєкт:** Mini HelpDesk. **Дата:** 29.12.2026.

## 1. Мета та відтворюваність

Оцінити силу успадкованих тестів і додаткових AI-тестів, підтвердити причини контрольованих порушень контракту, перевірити виправлення і результати статичного аналізу. Використано локальний Python 3.13.5, FastAPI, SQLite, pytest, pytest-cov, Bandit та Ruff у середовищі ЛР2; фактичні версії у [baseline.txt](../reports/lr3/baseline.txt). Експеримент відкритий: картки дефектів відомі. Код R0 = тег `lab02-implemented`: `{r0}`. T0 — 98 випадків із цього тегу; T1 — `{t1}`, 105 випадків. Код app/ на R0 та T1 однаковий. Нові тести зафіксовано до першого прогону на мутаціях. Первинна AI-пропозиція — [t-ai-draft.txt](../reports/lr3/t-ai-draft.txt). Реалізація й старі тести не послаблювалися.

Три копії створено з одного R0 через git archive у тимчасових каталогах, тестові набори переносилися окремо з відповідних комітів. У кожного тесту власний SQLite-файл через tmp_path; контрольні запити використовують окремі тимчасові БД. Робоча data/app.db не використовувалася. Патчі та хеші зафіксовані у [matrix-versions.json](../reports/lr3/matrix-versions.json) і [fix-versions.json](../reports/lr3/fix-versions.json). Для відтворення матриці на чистому checkout T1 виконати `python LR3_mutations_v2.py`, потім `python LR3_fixes.py` (скрипти з фінальної версії; після створення додаткових комітів запуск матриці потребує саме checkout T1, оскільки вона бере HEAD як T1).

## 2. Рев'ю оракулів і походження тестів

T1 = T0 + 7 випадків у 6 функціях. Усі запропоновані AI тести прийняті для експерименту без зміни очікувань після перевірки контракту асистентом і успішного запуску студентом. Окремого незалежного студентського рев'ю та власного сценарію не зафіксовано. Деталі для кожного випадку — [test-origin.csv](../reports/lr3/test-origin.csv), зв'язки з FR/AC — [traceability.csv](traceability.csv). Для двох назв вимога точності походить з контракту title (розділ 5) та картки M3; AC-01-03 визначає межі довжини, а не саму точність апострофа. Нові випадки перевіряють також наявність і незмінність усіх полів після PATCH, атомарність після перезапуску, великий додатний ID і коментар до CLOSED від автора 1. Тест із 422 без повторного GET не доводив би атомарності. Слабкі AI-оракули не були встановлені у прийнятому пакеті; окремо виявлено неточність першого генератора мутації M2, а не тесту.

## 3. Матриця виявлення і метрики

| Версія | T0 пройдено | T1 пройдено | Виявлення T0 → T1 |
|---|---:|---:|---|
| R0 | 98/98 | 105/105 | базова перевірка |
| M1 | 97/98 | 104/105 | так → так |
| M2 | 98/98 | 103/105 | ні → так |
| M3 | 98/98 | 104/105 | ні → так |

| Метрика | T0 | T1 |
|---|---|---|
| Рядки app/ | {lines0} | {lines1} |
| Гілки app/ | {branches0} | {branches1} |
| Час прогону з покриттям (однакові параметри) | {elapsed('R0-T0')} | {elapsed('R0-T1')} |
| Mutation score | 1/3 (33,33%) | 3/3 (100%) |

Джерела: [матриця](../reports/lr3/mutation-matrix.csv), [T0 coverage](../reports/lr3/coverage-t0-recheck.json), [T1 coverage](../reports/lr3/coverage-t1.json), [T0 log](../reports/lr3/R0-T0.txt), [T1 log](../reports/lr3/R0-T1.txt). Початковий coverage-t0.json також збережено. Покриття рядків і гілок обчислено окремо, а не з агрегованого відсотка pytest-cov. MS зріс на 66,67 відсоткового пункту; висновок стосується саме трьох карток. Зростання покриття невелике, але нові оракули виявляють порушення цілісності й обробки допустимого рядка.

## 4. Картки дефектів і виправлень

### M1 — повторне відкриття CLOSED (FR-04, AC-04-02, T10)

Симптом: замість 409 та CLOSED контрольний запит повернув 200 і OPEN. Контроль R0: `{controls['R0-M1-control']}`; M1: `{controls['M1-control']}`. Причина за аналізом AI — зайвий OPEN у ALLOWED_TRANSITIONS для CLOSED у app/services.py. Самостійна гіпотеза студента до AI не зафіксована. Застосовано правила tracker-slice v1 для зрізу B в чат-режимі: контракт станів, мінімальний diff одного дозволеного файлу, незмінні тести, локальна перевірка студентом. Автоматичне завантаження Skill агентом та окреме попереднє формальне погодження плану не перевірені. Відновлено множину переходів лише з CLOSED. Той самий test_t09_t10_transition_matrix[CLOSED-OPEN-409] пройшов на R0, впав на M1 і пройшов після патча. Повний T1 двічі 105/105; Ruff пройдено. Повторний GET після виправлення: `{controls['M1-fixed-control']}`. [Дефект](../reports/lr3/M1.patch), [виправлення](../reports/lr3/M1-fix.patch), [fail](../reports/lr3/M1-target-before-fix.txt), [pass](../reports/lr3/M1-target-fixed.txt), [повтор](../reports/lr3/M1-fixed-T1-repeat.txt).

### M2 — часткове збереження (FR-05/FR-07, AC-05-02/AC-07-02)

Контроль R0: `{controls['R0-M2-control']}`. M2: `{controls['M2-control']}`. Пріоритет змінюється medium → high попри 422; виконавець залишається 1. Перша спроба підготувати дефект у service не спрацювала: Pydantic відхиляв 999 раніше. Це збій підготовки, не результат вимірювання. [Перший контроль](../reports/lr3/initial-M2-control.txt). Для придатної M2 окрема залежність маршруту навмисно виконувала передчасне збереження валідного пріоритету до штатної валідації тіла. Нові test_lr3_rejected_priority_and_assignee та test_lr3_atomicity_after_restart виявили розбіжність. У справній реалізації необхідно завершити валідацію всіх полів до запису або виконувати їх у єдиній транзакції з відкатом. Реалізація R0 вже відповідає цьому очікуванню; окремий патч виправлення M2 не вимагався. [Дефект](../reports/lr3/M2.patch), [контроль](../reports/lr3/M2-control.txt), [T1](../reports/lr3/M2-T1.txt).

### M3 — назва з апострофом (FR-01/FR-02, AC-02-03, контракт title)

SQL-варіант картки. Save button зберігається, а O'Brien у M3 повертає 500 замість 201. R0: `{controls['R0-M3-control']}`; M3: `{controls['M3-control']}`. AI локалізував причину в app/database.py: title передається як частина тексту запиту замість параметра. Виправлення повертає штатне зв'язування значень SQLite. Самостійна гіпотеза до AI не зафіксована. Той самий test_lr3_title_roundtrip[O'Brien] пройшов на R0, впав на M3 і пройшов після патча; повний T1 двічі 105/105, Ruff успішний. Після виправлення: `{controls['M3-fixed-control']}`. [Дефект](../reports/lr3/M3.patch), [виправлення](../reports/lr3/M3-fix.patch), [fail](../reports/lr3/M3-target-before-fix.txt), [pass](../reports/lr3/M3-target-fixed.txt), [повтор](../reports/lr3/M3-fixed-T1-repeat.txt).

## 5. Аналіз безпеки та реєстр висновків

Bandit: R0 — 0; M3 — B608, {b['filename']}:{b['line_number']}, severity {b['issue_severity']}, confidence {b['issue_confidence']}; M3 після виправлення — 0. У коді R0 та виправленій копії title передається через параметр драйвера, а не підстановкою в текст SQL. Тест з апострофом підтверджує конкретну поведінку, не універсальну відсутність SQL-ін'єкцій. Звіти: [R0](../reports/lr3/bandit-r0.json), [M3](../reports/lr3/bandit-m3.json), [fixed](../reports/lr3/bandit-m3-fixed.json). Однакові параметри сканування, без глобальних виключень. Версія коду для M3 та fixed ідентифікується R0 і відповідними патчами, не вигаданими комітами.

| Джерело | Версія | Твердження | Статус і доказ |
|---|---|---|---|
| AI | M1 | CLOSED дозволяє OPEN через матрицю | Підтверджено: контроль 200/OPEN, T10 fail, патч → 409/CLOSED |
| AI | M2, перша копія | Запис у service до перевірки виконавця дасть часткову зміну | Спростовано для цієї копії: Pydantic відхилив до service, medium збережено |
| AI | M2, друга копія | Передчасний запис до валідації порушує атомарність | Підтверджено: 422 і high після GET, два тести падають |
| AI | M3 | Підстановка title порушує збереження апострофа | Підтверджено: 500, той самий тест після патча пройшов |
| Bandit | M3 | B608, небезпечне конструювання SQL | Підтверджено оглядом коду та зникненням повідомлення після патча |
| AI/сканер | R0 | Повна відсутність усіх вразливостей | Не перевірено; такого висновку з нуля знахідок не робимо |

Межі довіри: author_id не є підтвердженням особи; сервіс навчальний і локальний. Тести T0/T1 перевіряють надмірну довжину, невідомі поля, enum і незмінність стану після відхилення. Для великого ID перевірено відсутність Traceback у відповіді. Перевірка назв tracked-файлів: [лог](../reports/lr3/tracked-file-review.txt). Це не повноцінний аудит секретів або історії, тому відсутність секретів у всьому репозиторії окремо не доведена. Тестові дані синтетичні; тимчасові БД і робочу БД не додаємо до Git.

## 6. Висновок та обмеження

Фінальна бізнес-логіка збігається з R0; експериментальні дефекти та їх виправлення збережено як патчі поза app/. Фінальний набір T1 — 105 успішних тестів; [pytest](../reports/lr3/final-pytest.txt), [Ruff](../reports/lr3/final-ruff.txt). Підготовлено матеріали для фіксації `lab03-verified`. Під час запуску залишилося попередження Starlette щодо httpx, яке не зриває тести. Роботу виконано індивідуально, AI надав додаткові тести, скрипти і діагностику, студент застосував матеріали та виконав перевірки на Windows. Власний новий сценарій, незалежні первинні гіпотези й командне рев'ю відсутні; усний захист не підтверджено. FR-08 залишається для ЛР4. Підвищення MS демонструє користь доповненого набору для конкретних контрольованих дефектів, а не універсальну точність AI.
'''
    write(DOC/'lab-03.md', report)
    new_cases = [x for x in cases if x.startswith('tests.test_lr3_contract::')]
    assert len(new_cases)==7
    mapping = {'test_lr3_title_roundtrip':('FR-01/02; AC-02-03; title §5','Допустима назва і точне читання (M3).'), 'test_lr3_rejected_priority_and_assignee':('FR-05/07; AC-05-02/07-02','422 та порівняння всього запису (M2).'), 'test_lr3_atomicity_after_restart':('FR-07; AC-07-02','Відсутність часткового запису після перезапуску.'), 'test_lr3_priority_only':('FR-03; AC-03-01','Змінюється лише пріоритет.'), 'test_lr3_large_issue_id':('FR-02; AC-02-02','404 для відсутнього додатного ID, без traceback.'), 'test_lr3_closed_comment_author_one':('FR-06; AC-06-01','Коментар автора 1 до CLOSED і незмінність заявки.')}
    with (OUT/'test-origin.csv').open('w',encoding='utf-8-sig',newline='') as file:
        w=csv.writer(file); w.writerow(['pytest case','origin','decision','FR/AC','reason'])
        for case in cases:
            if case in new_cases:
                key=case.split('::')[1].split('[')[0]
                ac,reason=mapping[key]; w.writerow([case,'AI','accepted unchanged',ac,reason])
            else: w.writerow([case,'T0','retained','','Успадкований тест ЛР2; див. traceability.csv'])
    tr=DOC/'traceability.csv'
    with tr.open(encoding='utf-8-sig',newline='') as file:
        reader=csv.DictReader(file); fields=reader.fieldnames; rr=list(reader)
    adds={'AC-02-03':['test_lr3_title_roundtrip'],'AC-02-02':['test_lr3_large_issue_id'],'AC-03-01':['test_lr3_priority_only'],'AC-05-02':['test_lr3_rejected_priority_and_assignee'],'AC-06-01':['test_lr3_closed_comment_author_one'],'AC-07-02':['test_lr3_rejected_priority_and_assignee','test_lr3_atomicity_after_restart']}
    for row in rr:
        for name in adds.get(row['AC'],[]):
            node='tests/test_lr3_contract.py::'+name
            if node not in row['Actual tests (pytest node IDs)']: row['Actual tests (pytest node IDs)']+='; '+node
        row['Status']='passed on R0 (T1: 105 passed)'
    with tr.open('w',encoding='utf-8-sig',newline='') as file:
        w=csv.DictWriter(file,fieldnames=fields); w.writeheader(); w.writerows(rr)
    append_section(DOC/'ai-log.md','## ЛР3 — 29.12.2026',f'''Режим: ChatGPT, звичайний чат; студент запускав перевірки локально та надавав скриншоти. R0 `{r0}`, T1 `{t1}`.

| ID | Запит/контекст | Пропозиція AI | Фактична перевірка / рішення |
|---|---|---|---|
| AI-17 | Методичка ЛР3 | План і базові команди | T0 98/98, Bandit 0 |
| AI-18 | Прогалини T0 | 7 випадків pytest | 105/105, Ruff OK; прийнято без змістовних змін; див. reports/lr3/test-origin.csv та t-ai-draft.txt |
| AI-19 | Контрольовані копії M1–M3 | Перший скрипт матриці | M1 виявлено; контроль M2 не пройшов |
| AI-20 | Лог M2-control | Діагностика ранньої валідації Pydantic; зміна механізму підготовки | Контроль M2 підтверджено; T0 1/3, T1 3/3 |
| AI-21 | Матриця, контракт, Skill v1 B | Відновлення матриці станів у services.py; відновлення параметризації в database.py | M1/M3 fail → fix → pass; 105/105 двічі; Ruff OK; Bandit B608 → 0 |
| AI-22 | Фактичні логи | Підсумковий звіт і простежуваність | Зібрано з локальних JSON/XML/логів, фінальні pytest і Ruff пройдено |

Внесок студента: застосування файлів, локальні запуски, фіксація Git, надання доказів. Власний сценарій, первинні незалежні гіпотези та перехресне людське рев'ю не зафіксовані. Автоматичний вибір Skill не перевірено. Реєстр висновків у docs/lab-03.md. Помилка першої мутації M2 збережена окремо, а не прихована. Повний облік AI-квоти не проводився.''')
    append_section(ROOT/'README.md','## ЛР3 — перевірена реалізація',f'''Результати: 105/105 тестів T1; покриття рядків {lines1}, гілок {branches1}; контрольований Mutation Score 3/3 проти 1/3 у T0. [Звіт ЛР3](docs/lab-03.md), [матриця](reports/lr3/mutation-matrix.csv), [звіти](reports/lr3/). Запуск: `python -m pytest -q`, `python -m ruff check app tests --select E4,E7,E9,F,I`. Експериментальні патчі залишено окремо від app/. Для ЛР4 — тег lab03-verified після фінальної фіксації.''')
    print('LR3 DOCUMENTATION COMPLETE. Review git status, then commit and tag.')


if __name__ == '__main__':
    main()
