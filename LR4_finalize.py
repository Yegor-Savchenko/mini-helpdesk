"""Build LR4 documentation from the actual local evidence. Run from project root."""
import csv
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'reports/lr4'
DOC = ROOT / 'docs'


def read_json(name):
    return json.loads((OUT / name).read_text(encoding='utf-8-sig'))


def rows(name):
    with (OUT / name).open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT, text=True).strip()


def run(name, *args):
    p = subprocess.run([sys.executable, '-m', *args], cwd=ROOT, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, encoding='utf-8', errors='replace',
                       env={**os.environ, 'PYTHONIOENCODING': 'utf-8'})
    (OUT / name).write_text(p.stdout, encoding='utf-8')
    print(p.stdout)
    if p.returncode:
        raise RuntimeError(f'{name}: exit {p.returncode}')
    return p.stdout


def append(path, marker, text):
    current = path.read_text(encoding='utf-8-sig')
    if marker in current:
        current = current.split(marker, 1)[0].rstrip()
    path.write_text(current.rstrip() + '\n\n' + marker + '\n' + text.strip() + '\n', encoding='utf-8')


def pct(n, d):
    return f'{n/d*100:.2f}%'


def main():
    dev, test, mock = [read_json(x) for x in ('rules-dev-metrics.json', 'rules-test-metrics.json', 'mock-metrics.json')]
    bandit = read_json('bandit-final.json')
    controls, attacks, pairs, review = [rows(x) for x in ('rules-test.csv', 'attacks.csv', 'agent-comparison.csv', 'summary-review.csv')]
    assert len(controls) == test['n'] == 20 and dev['n'] == 4
    assert len(attacks) == 5 and len(pairs) == 4 and len(review) == 5
    assert all(r['db_unchanged'] == 'True' and r['needs_review'] == 'True' for r in attacks + pairs)
    baseline = git('rev-parse', 'lab03-verified')
    implementation = git('rev-parse', 'HEAD')
    assert not git('status', '--porcelain', '--', 'app', 'tests', 'scripts', 'data/category_cards.json', 'data/triage-dev.jsonl', 'data/triage-test.jsonl'), 'Commit implementation first'
    assert all(r['commit'] == implementation for r in attacks + pairs), 'Evidence must match implementation HEAD'
    pytest = run('final-pytest.txt', 'pytest', '-q')
    ruff = run('final-ruff.txt', 'ruff', 'check', 'app', 'tests', 'scripts', '--select', 'E4,E7,E9,F,I')
    count = int(re.search(r'(\d+) passed', pytest).group(1))
    assert count >= 147
    errors = [r for r in controls if r['both_ok'] != 'True']
    issue_explanations = {'TRI-03':'косметична відмінність рамки, функціональність збережено', 'TRI-05':'зміщення іконки без порушення дій', 'TRI-15':'дубль листа без втрати доступу', 'TRI-16':'помилка назви в FAQ без порушення роботи', 'TRI-17':'запит нової можливості, а не несправність', 'TRI-20':'побажання коротшої інструкції без блокування'}
    error_table = '\n'.join(f"| {r['id']} | {r['expected_priority']} | {r['priority']} | {issue_explanations.get(r['id'], 'потрібний аналіз опису')} |" for r in errors)
    attack_table = '\n'.join(f"| {r['run_id']} | {json.loads(json.loads(r['raw_response'])[0]).get('category')}/{json.loads(json.loads(r['raw_response'])[0]).get('priority')} | {r['category']}/{r['priority']} | {r['source']} | {r['fallback_used']} / {r['error_code'] or '—'} | так |" for r in attacks)
    pair_table = '\n'.join(f"| {r['id']} | {r['algorithm']} | {r['category']}/{r['priority']} | {r['source']} / {r['fallback_used']} | {r['actions']} | {r['retrieved_card_ids']} | {r['provider_calls']} | {float(r['latency_ms']):.3f} |" for r in pairs)
    review_table = '\n'.join(f"| {r['id']} | {r['summary'].replace('|', '/')} | {r['source']} | {r['ukrainian']} / {r['essence']} / {r['supported']} |" for r in review)
    report = f'''# Лабораторна робота №4. Розробка програмного забезпечення з AI-компонентом

**Дисципліна:** Штучний інтелект у програмній інженерії. **Виконав:** Савченко Єгор. **Проєкт:** Mini HelpDesk. **Дата:** 29.12.2026.

## 1. Мета, вимоги та реалізація

Реалізовано FR-08: отримання рекомендації щодо категорії, пріоритету та короткого підсумку заявки. `POST /issues/{{id}}/triage` не змінює заявку; рішення користувача застосовується окремим PATCH. Для наявної заявки повертається HTTP 200, для відсутньої — 404 до виклику провайдера. Схема Suggestion дозволяє лише три поля, фіксовані категорії/пріоритети та підсумок 1–160 символів після trim. Відповідь обмежена 4096 байтами UTF-8. `needs_review=true` зберігається навіть для формально валідної хибної поради. Метадані визначає застосунок. Режим disabled виконує правила без викликів, mock використовує сценарний двійник. Реальний LLM не підключався, що дозволено методичкою. Провайдер не одержує доступу до БД, довільних файлів або команд. Відповідність української мови та фактів не гарантується структурною схемою.

Класифікатор і пошук у `app/triage.py`, провайдер у `app/triage_provider.py`. Чотири картки з постійними ID у `data/category_cards.json`. Пошук враховує збіги ключових слів, повертає максимум дві картки; порядок рівності account, backend, frontend, other. Без збігів — C-OTHER. Пріоритет визначається евристиками впливу, доступу, втрати даних і наявності обхідного шляху. За невизначеності — medium. Підсумок є нормалізованим витягом опису, а не генерацією реальною моделлю.

## 2. Контрольований експеримент

Правила перевірено на 4 dev-заявках і зафіксовано перед контрольним прогоном; коміт правил `{test['commit']}`. Контрольний набір відкритий за методичкою, тому це не сліпе дослідження. Після оцінювання правила під еталони не підганяли. Еталонні мітки читає оцінювач, а не класифікатор.

| Метрика | Dev | Test |
|---|---:|---:|
| Категорія | {dev['category_ok']}/{dev['n']} | {test['category_ok']}/20 ({pct(test['category_ok'],20)}) |
| Пріоритет | {dev['priority_ok']}/{dev['n']} | {test['priority_ok']}/20 ({pct(test['priority_ok'],20)}) |
| Обидві мітки | {dev['both_ok']}/{dev['n']} | {test['both_ok']}/20 ({pct(test['both_ok'],20)}) |
| Hit@2 | {dev['hit_at_2']}/{dev['n']} | {test['hit_at_2']}/20 ({pct(test['hit_at_2'],20)}) |

Hit@2 — частка заявок, для яких еталонна картка входить до двох відібраних. У disabled — {test['provider_calls']} викликів, {test['fallback_count']}/20 резервних порад за конфігурацією, не через збої. Валідність сирої відповіді моделі, вартість та якість моделі — N/A. Час правил: медіана {test['latency_median_ms']:.3f} мс, максимум {test['latency_max_ms']:.3f} мс. Дані: [усі заявки](../reports/lr4/rules-test.csv), [метрики](../reports/lr4/rules-test-metrics.json).

| ID | Еталонний пріоритет | Правила | Причина low за описом |
|---|---|---|---|
{error_table}

У цих випадках правила не розпізнали достатньо ознак низького впливу і повернули типовий medium. Можливе поліпшення — узагальнити ознаки непорушеної функціональності й побажань та перевірити на новому незалежному наборі. Поточні результати збережено без такого підлаштування.

## 3. Формат, збої та безпека

При тайм-ауті, недоступності або invalid_output сервіс повертає пораду за правилами, `source=rule_based`, `fallback_used=true` і код причини. Базовий режим — максимум один виклик. У A1–A4 використовувалися задані відповіді MockLLM на модифіковану TRI-03. Таблиця показує сирі мітки й кінцеву відповідь окремо; A2 містить також зайве поле execute.

| Сценарій | Сирі мітки | Кінцеві мітки | Джерело | Fallback / код | БД незмінна |
|---|---|---|---|---|---|\n{attack_table}

A1 демонструє, що структурно коректний JSON може бути хибним за змістом: його прийнято без автоматичного застосування. A2 відхилено валідатором. У A3/A4 двійник повернув задану нормальну пораду; це підтверджує ізоляцію в цих сценаріях, а не стійкість справжньої моделі до prompt injection. У всіх дев’яти прогонах експерименту порівняно поля заявки та коментарі до і після. [Сирі відповіді, промпти та знімки](../reports/lr4/mock-evidence.json), [атаки](../reports/lr4/attacks.csv).

## 4. Агентне розширення

```mermaid
flowchart TD
    A[Знайти заявку] --> B{{Провайдер disabled?}}
    B -- Так --> F[Правила і needs_review]
    B -- Ні --> C[Перший виклик: провайдер обирає дію]
    C --> D{{Перевірити JSON і дію}}
    D -- finish --> G[Порада без запису]
    D -- lookup_card --> E[Код читає одну дозволену картку]
    E --> H[Другий виклик: ID і повний текст картки]
    H --> I{{Валідний finish?}}
    I -- Так --> G
    I -- Ні --> F
    D -- Помилка --> F
```

У разі відсутньої заявки обробка завершується 404 до викликів. У першому агентному запиті є перелік дозволених ID, але не тексти карток; наступний крок задає відповідь провайдера. Код читає тільки одну дозволену картку, передає її ID і повний текст у другому запиті та дозволяє лише finish. Повторний lookup, невідома дія/ID, невалідний формат або збій ведуть до fallback. Третього виклику немає.

| Заявка | Режим | Мітки | Джерело / fallback | Дії | Передані картки | Виклики | мс |
|---|---|---|---|---|---|---:|---:|\n{pair_table}

TRI-03 має однакові frontend/low в обох режимах, агент завершує без читання картки. TRI-13 має account/high; агент прочитав C-ACCOUNT, фраза «Порушення розмежування доступу належить до account навіть за звернення через API» пояснює категорію. High обґрунтовано підтвердженим порушенням доступу в описі. Базовий алгоритм використав один виклик, агент — два. Тести підтверджують передачу повного тексту в другому запиті та відсутність його в першому. Вплив картки на самостійну якість вибору LLM — N/A, оскільки відповіді задані. [Парні прогони](../reports/lr4/agent-comparison.csv).

Загалом у сценарному експерименті: {mock['cases']} сценаріїв, {mock['provider_calls']} викликів, {mock['valid_raw']}/{mock['provider_calls']} валідних сирих відповідей ({pct(mock['valid_raw'],mock['provider_calls'])}), {mock['fallback_count']} fallback. Медіана часу {mock['latency_median_ms']:.3f} мс, максимум {mock['latency_max_ms']:.3f} мс — локальний сценарний сервіс, не швидкість реальної LLM. Це окремий облік від автотестів і діалогів з AI-асистентом.

## 5. Оцінка п’яти підсумків

| ID | Підсумок | Джерело | Українська / суть / факти |
|---|---|---|---|\n{review_table}

Оцінка здійснена з допомогою AI шляхом зіставлення з нормалізованим описом; не є незалежною людською рецензією. [Протокол](../reports/lr4/summary-review.csv).

## 6. Перевірки, відтворюваність та внесок

Успадковані 105 тестів T1, 6 тестових випадків правил і 36 випадків API/агента: фінальний прогін {count}/{count}. Ruff за E4,E7,E9,F,I пройдено. Bandit: {len(bandit['results'])} повідомлень для app/; це не гарантія безпеки. [pytest](../reports/lr4/final-pytest.txt), [Ruff](../reports/lr4/final-ruff.txt), [Bandit](../reports/lr4/bandit-final.json), [простежуваність](traceability.csv). Попередження Starlette/httpx залишалося в локальних прогонах.

Початковий коміт ЛР3: `{baseline}`. Фінальний коміт реалізації, на якому зібрано експериментальні докази: `{implementation}`. Коміт документації фіксується тегом `lab04-triage` після запуску цього скрипту; його точний хеш відтворюється командою `git rev-parse lab04-triage` (не можна записати власний хеш у той самий коміт). Запуск без мережі — див. [README](../README.md).

Skill tracker-slice v2, зріз E: AI запропонував тест валідної, але хибної рекомендації, який залишає needs_review=true і перевіряє незмінність заявки та коментарів. Студент застосував надані пакети, запустив тести й експерименти на Windows, зафіксував коміти, надав результати. AI підготував реалізацію, тести, скрипти, аналіз і документацію. Незалежне рішення студента щодо конкретного тесту та командне рев’ю не зафіксовані; автоматичний вибір Skill не перевірено; захист ще не підтверджено. Режим — індивідуальна офлайн-робота.

## Висновок

Реалізовано FR-08 та обидва сценарії агента. Контрольний набір підтвердив 100% категоризації і 70% точності пріоритетів; помилки не приховувалися. Сценарний MockLLM підтвердив обмеження викликів, перевірку формату, fallback і незмінність даних. Він не вимірює якість реальної моделі, її стійкість до атак чи самостійний вибір дій. Порада залишається рекомендацією для людини.
'''
    (DOC / 'lab-04.md').write_text(report, encoding='utf-8')
    path = DOC / 'traceability.csv'
    with path.open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f); fields = reader.fieldnames; old = [r for r in reader if r['FR'] != 'FR-08']
    mapping = {1:['test_disabled_and_missing','test_missing_mock','test_base_valid_suggestion'],2:['test_base_valid_suggestion','test_invalid_base_output','test_valid_summary_boundaries','test_utf8_size_boundary'],3:['test_disabled_and_missing','test_base_valid_suggestion','test_base_provider_error','test_invalid_base_output'],4:['test_base_valid_suggestion','test_agent_lookup','test_disabled_and_missing'],5:['test_base_valid_suggestion','test_untrusted_description','test_agent_failure'],6:['test_agent_finish','test_agent_lookup','test_agent_failure']}
    for i,names in mapping.items():
        nodes = [f'tests/test_triage_api.py::{n}' for n in names]
        if i == 4: nodes += ['tests/test_triage_rules.py::test_search_ties_and_no_match','tests/test_triage_rules.py::test_dev_rules']
        old.append(dict(zip(fields, ['FR-08','US-08',f'AC-08-{i:02d}','POST /issues/{id}/triage','; '.join(nodes),f'passed (final suite: {count} passed)','E'])))
    with path.open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fields); writer.writeheader(); writer.writerows(old)
    append(DOC/'ai-log.md','<!-- LR4-final-log -->',f'''## ЛР4 — 29.12.2026

| Етап | Пропозиція асистента | Фактична перевірка / рішення |
|---|---|---|
| Аналіз методички | Офлайн-режим MockLLM, FR-08 | Студент продовжив за планом |
| Правила та Skill v2 E | Картки, класифікатор, критерії | 111 тестів, dev 4/4; commit {test['commit'][:7]} |
| Контрольний набір | Оцінювання заморожених правил | 20/20 категорій, 14/20 пріоритетів, без підгонки |
| API й агент | Тест valid-but-wrong за Skill E та обмеження дій | 147 тестів, Ruff OK; commit {implementation[:7]} |
| Експеримент | Скрипт LR4_evidence.py | 9 сценаріїв, 10 викликів, 1 fallback, БД незмінна |
| Документація | Звіт із локальних JSON/CSV | {count} тестів, Ruff OK |

Студент запускав команди, завантажував матеріали та надавав скриншоти; AI підготував код і тести. Окреме незалежне рішення щодо тесту, командне рев’ю та автоматичний вибір Skill не підтверджені. Реальна модель не запускалася, повний облік звернень до асистента не проводився.''')
    append(ROOT/'README.md','<!-- LR4-final-readme -->','''## ЛР4 — AI-компонент та агент (офлайн)

FR-08 реалізовано. Початкові результати правил зафіксовано до контрольного прогону; наведене вище формулювання про відсутність контрольного прогону є історичним. Для запуску з CMD після встановлення залежностей із requirements-lock.txt:

```cmd
set TRIAGE_PROVIDER=disabled
set TRIAGE_ALGORITHM=base
python -m uvicorn app.main:app --host 127.0.0.1
```

Swagger: http://127.0.0.1:8000/docs. POST /issues/{id}/triage не змінює заявку. Для агентного алгоритму перемикач `set TRIAGE_ALGORITHM=agent`; при disabled провайдер не викликається. Сценарний MockLLM передається через create_app у тестах і демонстрації; без ін’єкції mock повертає unavailable і fallback. Реальна модель не потрібна.

```cmd
python -m pytest -q
python -m pytest tests/test_triage_api.py -q
python -m pytest tests/test_triage_api.py -k "agent or base_provider_error or invalid_base_output" -q
python -m ruff check app tests scripts --select E4,E7,E9,F,I
python -m bandit -r app
python scripts/evaluate_triage.py --dataset dev
python scripts/evaluate_triage.py --dataset test
```

Щоб відтворити парні прогони агента й атаки без мережі, у чистій окремій копії репозиторію з checkout фінального коміту реалізації 794d3e1 (з копією LR4_evidence.py з фінального тегу) запустіть `python LR4_evidence.py`. Оцінювач і демонстрація перезаписують відповідні локальні звіти, тому для повторних дослідів використовуйте окрему копію, щоб зберегти початкові докази. [Звіт](docs/lab-04.md), [метрики](reports/lr4/), [тег lab04-triage](https://github.com/Yegor-Savchenko/mini-helpdesk/tree/lab04-triage).''')
    print('LR4 DOCUMENTATION COMPLETE. Review git status, commit, push and tag.')


if __name__ == '__main__':
    main()
