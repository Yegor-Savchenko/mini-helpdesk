# Mini HelpDesk

Навчальний локальний REST-сервіс для обліку заявок технічної підтримки. Адаптація Mini Issue Tracker зі збереженням контракту ЛР1. ЛР2 реалізує FR-01–FR-07; AI-рекомендації FR-08 залишено для наступного етапу.

## Середовище та запуск

Перевірене студентом середовище: Windows, Python 3.13.5, FastAPI 0.170.2, Uvicorn 0.58.0, pytest 9.2.0, Ruff 0.17.8. Повний перелік фактичних залежностей — `requirements-lock.txt`.

Із кореня репозиторію (Windows CMD):

```cmd
python -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -r requirements-lock.txt
python -m uvicorn app.main:app --host 127.0.0.1
```

Swagger: http://127.0.0.1:8000/docs. Перевірка запуску: http://127.0.0.1:8000/health.

## Приклад API

У Swagger розгорнути `POST /issues`, натиснути Try it out, передати `{"title":"Login problem","priority":"high"}` та Execute. Очікується 201 і повна заявка зі статусом OPEN. Отримати відкриті заявки високого пріоритету можна через `GET /issues?status=OPEN&priority=high`. Повний контракт: [docs/api-contract.md](docs/api-contract.md).

## Перевірки

```cmd
python -m pytest -q
python -m ruff check app tests --select E4,E7,E9,F,I
```

На ПК студента: 98 passed, 1 warning in 3.59s; Ruff — All checks passed! Попередження Starlette стосується застарілого використання httpx у TestClient; залежності не змінювалися. Тести створюють тимчасові БД через `tmp_path`; локальна робоча БД — `data/app.db`.

Для демонстрації з запущеним сервером у другому CMD виконати `python LR2_demo.py prepare`, перезапустити сервер і виконати `python LR2_demo.py verify`. Скрипт додає синтетичні заявки, а не видаляє наявні. Лог: `docs/demo-lr2.txt`; стан демонстрації — локально у `data/`.

## Документація та версії

- [Вимоги](docs/requirements.md), [архітектура](docs/architecture.md), [API](docs/api-contract.md), [простежуваність](docs/traceability.csv).
- [Звіт ЛР2](docs/lab-02.md), [AI-журнал](docs/ai-log.md), [протокол експерименту](docs/experiment-lr2.csv).
- [Skill v1](.agents/skills/tracker-slice/SKILL.md); v0 — тег `lab02-skill-v0`, первинний патч — `lab02-ai-draft`.

Навчальні обмеження: лише локальний запуск, без автентифікації, окремого frontend, видалення, хмари й LLM-інтеграції. Не публікувати БД, .venv, архіви, ключі чи реальні дані. Режим AI — звичайний чат; автоматичний вибір Skill не перевірявся. Незалежне командне рев’ю та повноцінне порівняння AI/no-AI не проведено.

## ЛР3 — перевірена реалізація

Результати: 105/105 тестів T1; покриття рядків 223/227 (98.24%), гілок 18/20 (90.00%); контрольований Mutation Score 3/3 проти 1/3 у T0. [Звіт ЛР3](docs/lab-03.md), [матриця](reports/lr3/mutation-matrix.csv), [звіти](reports/lr3/). Запуск: `python -m pytest -q`, `python -m ruff check app tests --select E4,E7,E9,F,I`. Експериментальні патчі залишено окремо від app/. Для ЛР4 — тег lab03-verified після фінальної фіксації.

<!-- LR4-FR08-v1 -->
## ЛР4 — правила та пошук карток (v1)

Картки: `data/category_cards.json`; ключові слова порівнюються без урахування регістру з початками слів у назві й описі. Бал — число різних ключів, що збіглися. Вибираються до двох карток із додатним балом, за рівності account > backend > frontend > other; без збігів C-OTHER. Категорія — найкраща картка, а ознаки облікового запису/розмежування доступу мають пріоритет. Пріоритет: ознаки втрати даних, порушення доступу або блокування всіх без альтернативи → high; ознаки частковості/обходу → medium; косметичні та дрібні недоліки, побажання або відсутність збоїв → low; за невизначеності medium. Підсумок — нормалізований витяг з опису (за відсутності — назва), до 160 символів. Це евристики, не гарантія правильної класифікації.

```cmd
python -m pytest -q
python scripts/evaluate_triage.py --dataset dev
```

Після фіксації версії правил та prompt у Git: `python scripts/evaluate_triage.py --dataset test`. Результати — `reports/lr4/rules-*.csv` та `rules-*-metrics.json`. Еталонні мітки читає лише оцінювач. Контрольний набір відкритий за методичкою; початкові правила калібровано на D01–D04, загальні правила взято з §2, контрольний прогін ще не проводився. Реальний провайдер не потрібен.

<!-- LR4-final-readme -->
## ЛР4 — AI-компонент та агент (офлайн)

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

Щоб відтворити парні прогони агента й атаки без мережі, у чистій окремій копії репозиторію з checkout фінального коміту реалізації 794d3e1 (з копією LR4_evidence.py з фінального тегу) запустіть `python LR4_evidence.py`. Оцінювач і демонстрація перезаписують відповідні локальні звіти, тому для повторних дослідів використовуйте окрему копію, щоб зберегти початкові докази. [Звіт](docs/lab-04.md), [метрики](reports/lr4/), [тег lab04-triage](https://github.com/Yegor-Savchenko/mini-helpdesk/tree/lab04-triage).
