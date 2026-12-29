# Вертикальні зрізи Mini HelpDesk — v1

Посилання на розділи документів наведені відносно кореня репозиторію. Усі правила даних і HTTP визначає документація ЛР1; тут наведено лише індекс контексту. Ідентифікатори T01–T14 відповідають розділу 5 методички ЛР2. Маршрути розміщуються в `app/routes.py`. Спільний каркас (GET /health, GET /users, ініціалізація таблиць, фабрика create_app) створюється окремим попереднім комітом.

## A. Створення й читання

- Дозволені файли: `app/schemas.py`, `app/services.py`, `app/routes.py`, `app/database.py`, `tests/conftest.py`, `tests/test_issues.py`.
- Читати: `docs/api-contract.md` §3–5 (POST /issues, GET /issues, GET /issues/{id}); `docs/requirements.md` §3 (US-01, US-02, US-07), §5, §8; `docs/architecture.md` §1–3.
- AC: AC-01-01–03, AC-02-02–03 (читання за id), AC-07-01 (збереження заявки). Фільтри залишити до D; збереження коментаря доповнити в C.
- Сценарії: T01, T02, T03, T13.

## B. Зміни й стани

- Дозволені файли: `app/schemas.py`, `app/services.py`, `app/routes.py`, `app/database.py`, `tests/test_issues.py`.
- Читати: `docs/api-contract.md` §6–7; `docs/requirements.md` §3 (US-03, US-04, US-05, US-07), §5–8; `docs/architecture.md` §1–3.
- AC: AC-03-01–03, AC-04-01–03, AC-05-01–02, AC-07-02.
- Сценарії: T07, T08, T09, T10, T14.

## C. Коментарі

- Дозволені файли: `app/schemas.py`, `app/services.py`, `app/routes.py`, `app/database.py`, `tests/test_comments.py`.
- Читати: `docs/api-contract.md` §8–9; `docs/requirements.md` §3 (US-06, US-07), §5–6, §8; `docs/architecture.md` §1–3.
- AC: AC-06-01–03, AC-07-01 (збереження коментаря).
- Сценарії: T11, T12; доповнення T13 для коментарів.

## D. Фільтри

- Дозволені файли: `app/schemas.py`, `app/services.py`, `app/routes.py`, `tests/test_issues.py`.
- Читати: `docs/api-contract.md` §4; `docs/requirements.md` §3 (US-02), §5, §8; `docs/architecture.md` §1.
- AC: AC-02-01–03 (фільтрація).
- Сценарії: T04, T05, T06.
- Предикати matches_status і matches_priority виконуються після A–C під час мікроексперименту ЛР2. Не генерувати гілку, призначену для самостійного виконання без AI.

<!-- LR4-FR08-v1 -->
## E. Рекомендація FR-08 (ЛР4)

- Читати: docs/requirements.md, доповнення AC-08-01–06; docs/api-contract.md §10; методичка ЛР4 §2–5, §9.
- Дозволені файли: app/triage.py, app/routes.py, app/main.py, app/triage_provider.py, tests/test_triage_rules.py, tests/test_triage_api.py, data/category_cards.json.
- Сценарії: disabled, 404, валідна й хибна за змістом порада, усі порушення схеми, UTF-8 ліміт, timeout, unavailable, A1–A4, finish/lookup_card, невідома/повторна дія. Порівняти всі поля заявки та коментарі до й після кожного виклику. Старий T1 не змінювати.
- Окремий етап оцінювання: scripts/evaluate_triage.py, reports/lr4/. Контрольні еталони не передавати класифікатору чи провайдеру.
