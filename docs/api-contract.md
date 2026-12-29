# Mini HelpDesk — API-контракт

Базовий URL для майбутнього локального запуску: `http://127.0.0.1:8000`. JSON; авторизація відсутня. Специфікація, а не результати виконання. Правила валідації, null, атомарності й переходів визначені у [requirements.md](requirements.md), розділи 5–8. Path `id` — додатне ціле число; некоректний формат дає 422. Для запитів без body тіло не потрібне. Невідомі параметри body заборонені. Усі приклади незалежні, із зазначеним початковим станом.

Успішні відповіді Issue: id, title, description, status, priority, assignee_id, created_at. Comment: id, issue_id, author_id, text, created_at. User: id, name. Помилки 404/409 мають `detail` (рядок), 422 — `detail` (список об’єктів із `loc`, `msg`, `type`; додаткові службові поля допустимі). Порядок перевірок наведено у розділі 7 специфікації. Помилки не змінюють даних.

## 1. `GET /health`

**Призначення:** Перевірка запуску.

**Вхід:** Немає path/query/body.

**Успіх:** 200: об’єкт status.

**Помилки:** Немає доменних помилок 404/409/422.

Приклад запиту: GET /health.

Приклад відповіді: 200 `{"status":"ok"}`.

## 2. `GET /users`

**Призначення:** Довідник користувачів.

**Вхід:** Немає path/query/body.

**Успіх:** 200: масив User, за ID.

**Помилки:** Немає доменних помилок.

Приклад запиту: GET /users.

Приклад відповіді: 200 `[{"id":1,"name":"Agent A"},{"id":2,"name":"Agent B"}]`.

## 3. `POST /issues`

**Призначення:** Створення заявки (FR-01, FR-07).

**Вхід:** Body: title обов’язкове; description і priority необов’язкові. Інші поля заборонені; path/query немає.

**Успіх:** 201: Issue.

**Помилки:** 422 — некоректні/відсутні обов’язкові дані, заборонені поля.

Приклад запиту: POST /issues `{"title":"Помилка входу"}`.

Приклад відповіді: 201 `{"id":1,"title":"Помилка входу","description":"","status":"OPEN","priority":"medium","assignee_id":null,"created_at":"2026-12-29T10:00:00Z"}`.

Приклад помилки: POST /issues `{"title":"ab"}` → 422 `{"detail":[{"loc":["body","title"],"msg":"Довжина назви має бути 3–120 символів","type":"value_error"}]}`.

## 4. `GET /issues`

**Призначення:** Список та фільтрація (FR-02).

**Вхід:** Query: status, priority (обидва optional, enum); path/body немає.

**Успіх:** 200: масив Issue, включно з []; порядок за контрактом.

**Помилки:** 422 — недопустимі значення фільтрів.

Приклад запиту: GET /issues?status=OPEN&priority=medium.

Приклад відповіді: 200 `[{"id":1,"title":"Помилка входу","description":"","status":"OPEN","priority":"medium","assignee_id":null,"created_at":"2026-12-29T10:00:00Z"}]`.

## 5. `GET /issues/{id}`

**Призначення:** Читання заявки (FR-02).

**Вхід:** Path: id; query/body немає.

**Успіх:** 200: Issue.

**Помилки:** 404 — заявки немає; 422 — некоректний id.

Приклад запиту: GET /issues/1.

Приклад відповіді: 200 `{"id":1,"title":"Помилка входу","description":"","status":"OPEN","priority":"medium","assignee_id":null,"created_at":"2026-12-29T10:00:00Z"}`.

## 6. `PATCH /issues/{id}`

**Призначення:** Редагування та виконавець (FR-03, FR-05, FR-07).

**Вхід:** Path: id. Body: непорожній об’єкт із title, description, priority, assignee_id (усі optional окремо); query немає.

**Успіх:** 200: повна актуальна Issue.

**Помилки:** 422 — валідація за контрактом; 404 — заявки немає; 409 — CLOSED.

Приклад запиту: PATCH /issues/1 `{"priority":"high","assignee_id":2}`.

Приклад відповіді: 200 `{"id":1,"title":"Помилка входу","description":"","status":"OPEN","priority":"high","assignee_id":2,"created_at":"2026-12-29T10:00:00Z"}`.

Приклад помилки: PATCH /issues/1 `{"title":"Нова назва","priority":"urgent"}` → 422 `{"detail":[{"loc":["body","priority"],"msg":"Недопустимий пріоритет","type":"value_error"}]}`.

## 7. `PATCH /issues/{id}/status`

**Призначення:** Зміна стану (FR-04).

**Вхід:** Path: id. Body: лише обов’язкове status; query немає.

**Успіх:** 200: Issue після операції (або без зміни).

**Помилки:** 422 — некоректний вхід; 404 — заявки немає; 409 — заборонений перехід за матрицею.

Приклад запиту: PATCH /issues/1 `{"status":"IN_PROGRESS"}` (початково OPEN).

Приклад відповіді: 200 `{"id":1,"title":"Помилка входу","description":"","status":"IN_PROGRESS","priority":"medium","assignee_id":null,"created_at":"2026-12-29T10:00:00Z"}`.

Приклад помилки: PATCH /issues/1/status `{"status":"OPEN"}` (початково CLOSED) → 409 `{"detail":"Перехід CLOSED → OPEN заборонено"}`.

## 8. `POST /issues/{id}/comments`

**Призначення:** Додавання коментаря (FR-06).

**Вхід:** Path: id. Body: обов’язкові author_id і text; query немає.

**Успіх:** 201: Comment.

**Помилки:** 422 — некоректні дані чи невідомий автор; 404 — заявки немає. CLOSED не є помилкою.

Приклад запиту: POST /issues/1/comments `{"author_id":1,"text":"Проблему перевірено"}`.

Приклад відповіді: 201 `{"id":1,"issue_id":1,"author_id":1,"text":"Проблему перевірено","created_at":"2026-12-29T10:05:00Z"}`.

Приклад помилки: POST /issues/999/comments `{"author_id":1,"text":"Перевірено"}` → 404 `{"detail":"Заявку не знайдено"}`.

## 9. `GET /issues/{id}/comments`

**Призначення:** Перегляд коментарів (FR-06).

**Вхід:** Path: id; query/body немає.

**Успіх:** 200: масив Comment у порядку створення, включно з [].

**Помилки:** 404 — заявки немає; 422 — некоректний id.

Приклад запиту: GET /issues/1/comments.

Приклад відповіді: 200 `[{"id":1,"issue_id":1,"author_id":1,"text":"Проблему перевірено","created_at":"2026-12-29T10:05:00Z"}]`.

<!-- LR4-FR08-v1 -->
## 10. `POST /issues/{id}/triage` (FR-08, ЛР4)

Path: додатний цілий id; тіла й query немає. Для наявної заявки будь-якого стану — HTTP 200, для відсутньої — 404 до провайдера, невалідний id — 422. Формат успіху:

```json
{"issue_id":1,"suggestion":{"category":"frontend","priority":"low","summary":"Іконка зміщена, дії працюють."},"source":"rule_based","fallback_used":true,"error_code":"disabled","needs_review":true,"retrieved_card_ids":[],"latency_ms":0.2}
```

Suggestion: рівно три поля за AC-08-02. Зовнішні метадані визначає застосунок: source=mock/rule_based (llm зарезервовано для необов'язкового адаптера); за успіху провайдера fallback_used=false, error_code=null, за резервної відповіді true та disabled/timeout/unavailable/invalid_output. Час — невід'ємний, виміряний у мс. needs_review завжди true. retrieved_card_ids — тільки передані тексти, не результати автономного пошуку. Дії агента й лічильник спроб є внутрішніми метаданими. Ніяких змін заявки чи коментарів; PATCH залишається окремою дією. Приклади не є фактичними результатами запуску.
