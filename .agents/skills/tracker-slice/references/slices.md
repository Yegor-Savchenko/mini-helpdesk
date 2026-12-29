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
