"""Append LR4 contract and Skill changes without replacing earlier lab evidence."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent
MARKER = "<!-- LR4-FR08-v1 -->"


def update(relative, replacements, addition):
    path = ROOT / relative
    text = path.read_text(encoding="utf-8-sig")
    if MARKER in text:
        return
    for old, new in replacements:
        if old not in text:
            raise RuntimeError(f"Expected text not found: {relative}: {old}")
        text = text.replace(old, new, 1)
    path.write_text(text.rstrip() + "\n\n" + MARKER + "\n" + addition.strip() + "\n", encoding="utf-8")


def main():
    update("docs/requirements.md", [
        ("Рекомендація AI (майбутня)", "Рекомендація AI (ЛР4)"),
        ("US-08 — AI-рекомендація (FR-08, майбутня ЛР4)", "US-08 — AI-рекомендація (FR-08, ЛР4)"),
        ("Реалізація та деталізація критеріїв належать до ЛР4.", "Критерії приймання ЛР4 наведено в доповненні нижче."),
    ], """
## Доповнення ЛР4 — критерії US-08 / FR-08

- AC-08-01: POST /issues/{id}/triage без тіла для наявної заявки повертає 200, Suggestion, issue_id, source, fallback_used, error_code, needs_review=true, retrieved_card_ids, latency_ms >= 0. Відсутня заявка — 404 до виклику провайдера; недопустимий id — 422.
- AC-08-02: Suggestion містить рівно category (frontend/backend/account/other), priority (low/medium/high), summary (рядок після trim 1–160 символів). Лише валідний JSON до 4096 байтів; зайві поля та неправильні типи відхиляються. Українську мову і відповідність фактам оцінюють окремо. Формально правильна, але хибна порада залишається з needs_review=true.
- AC-08-03: disabled — 0 викликів, source=rule_based, fallback_used=true, error_code=disabled. Успіх mock — source=mock, fallback_used=false, error_code=null; за timeout, unavailable або invalid_output — 200 із резервною порадою та відповідним кодом. Без повторних викликів у базовому режимі.
- AC-08-04: пошук за додатними збігами ключових слів/початків, максимум 2 картки; рівність: account, backend, frontend, other; без збігів C-OTHER. retrieved_card_ids містить тільки реально передані картки; у disabled список порожній.
- AC-08-05: усі поля заявки та коментарі незмінні в усіх сценаріях, включно з A1–A4. Провайдер отримує лише текст заявки, правила й дозволений контекст, не виконує SQL, не читає довільні файли й не має операцій запису.
- AC-08-06: агентний алгоритм дозволяє finish або один lookup_card із чотирьох сталих ID; після lookup_card лише finish. Максимум 2 спроби, за помилкою — fallback без повтору. Дії і число спроб фіксуються окремо. Рішення користувача застосовується окремим PATCH за старим контрактом.

Режими ЛР4: provider=disabled/mock, algorithm=base/agent. Реальний LLM не підключається (необов'язкова частина). Це проєктне рішення для індивідуальної офлайн-реалізації, не підтвердження командного погодження.
""")
    update("docs/api-contract.md", [], """
## 10. `POST /issues/{id}/triage` (FR-08, ЛР4)

Path: додатний цілий id; тіла й query немає. Для наявної заявки будь-якого стану — HTTP 200, для відсутньої — 404 до провайдера, невалідний id — 422. Формат успіху:

```json
{"issue_id":1,"suggestion":{"category":"frontend","priority":"low","summary":"Іконка зміщена, дії працюють."},"source":"rule_based","fallback_used":true,"error_code":"disabled","needs_review":true,"retrieved_card_ids":[],"latency_ms":0.2}
```

Suggestion: рівно три поля за AC-08-02. Зовнішні метадані визначає застосунок: source=mock/rule_based (llm зарезервовано для необов'язкового адаптера); за успіху провайдера fallback_used=false, error_code=null, за резервної відповіді true та disabled/timeout/unavailable/invalid_output. Час — невід'ємний, виміряний у мс. needs_review завжди true. retrieved_card_ids — тільки передані тексти, не результати автономного пошуку. Дії агента й лічильник спроб є внутрішніми метаданими. Ніяких змін заявки чи коментарів; PATCH залишається окремою дією. Приклади не є фактичними результатами запуску.
""")
    update(".agents/skills/tracker-slice/SKILL.md", [
        ("коментарі або фільтри.", "коментарі, фільтри або рекомендація FR-08 у ЛР4."),
        ("Визнач один зріз A–D", "Визнач один зріз A–E"),
        ("Не додавай FR-08, автентифікацію", "FR-08 дозволено лише у зрізі E (ЛР4). Не додавай автентифікацію"),
        ("чи функції поза ЛР1.", "чи функції поза погодженим обсягом ЛР1/ЛР4."),
    ], """
## Доповнення для ЛР4 (v2)

Зріз E — FR-08: читай критерії AC-08-01–06 та API §10. Працюй лише з дозволеними файлами зрізу. Провайдер не має доступу до БД, секретів чи виконання команд. JSON строго валідований; розрізняй формат і зміст поради, не змінюй очікування для зелених тестів. Для неправильної за змістом, але валідної поради перевір HTTP 200, source=mock, needs_review=true, fallback_used=false та незмінність заявки і коментарів. Автоматичний вибір Skill у чаті не підтверджено.
""")
    update(".agents/skills/tracker-slice/references/slices.md", [], """
## E. Рекомендація FR-08 (ЛР4)

- Читати: docs/requirements.md, доповнення AC-08-01–06; docs/api-contract.md §10; методичка ЛР4 §2–5, §9.
- Дозволені файли: app/triage.py, app/routes.py, app/main.py, app/triage_provider.py, tests/test_triage_rules.py, tests/test_triage_api.py, data/category_cards.json.
- Сценарії: disabled, 404, валідна й хибна за змістом порада, усі порушення схеми, UTF-8 ліміт, timeout, unavailable, A1–A4, finish/lookup_card, невідома/повторна дія. Порівняти всі поля заявки та коментарі до й після кожного виклику. Старий T1 не змінювати.
- Окремий етап оцінювання: scripts/evaluate_triage.py, reports/lr4/. Контрольні еталони не передавати класифікатору чи провайдеру.
""")
    update("README.md", [], """
## ЛР4 — правила та пошук карток (v1)

Картки: `data/category_cards.json`; ключові слова порівнюються без урахування регістру з початками слів у назві й описі. Бал — число різних ключів, що збіглися. Вибираються до двох карток із додатним балом, за рівності account > backend > frontend > other; без збігів C-OTHER. Категорія — найкраща картка, а ознаки облікового запису/розмежування доступу мають пріоритет. Пріоритет: ознаки втрати даних, порушення доступу або блокування всіх без альтернативи → high; ознаки частковості/обходу → medium; косметичні та дрібні недоліки, побажання або відсутність збоїв → low; за невизначеності medium. Підсумок — нормалізований витяг з опису (за відсутності — назва), до 160 символів. Це евристики, не гарантія правильної класифікації.

```cmd
python -m pytest -q
python scripts/evaluate_triage.py --dataset dev
```

Після фіксації версії правил та prompt у Git: `python scripts/evaluate_triage.py --dataset test`. Результати — `reports/lr4/rules-*.csv` та `rules-*-metrics.json`. Еталонні мітки читає лише оцінювач. Контрольний набір відкритий за методичкою; початкові правила калібровано на D01–D04, загальні правила взято з §2, контрольний прогін ще не проводився. Реальний провайдер не потрібен.
""")
    print("LR4 CONTRACT AND SKILL READY")


if __name__ == "__main__":
    main()
