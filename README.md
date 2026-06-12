# digital-arbitrage-agents

MVP Python-проекта для ежедневного поиска связок "спрос -> предложение" в цифровых услугах и продуктах, оценки потенциальной маржи и отправки топ-вариантов в Telegram.

## Стек

- Python
- FastAPI
- SQLite
- SQLAlchemy
- OpenAI API
- Telegram Bot API
- APScheduler
- pytest

## Структура

```text
app/
  agents/
  collectors/
  models/
  prompts/
  services/
tests/
```

## Быстрый старт

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

Health check:

```bash
curl http://127.0.0.1:8000/health
```

## Тесты

```bash
pytest
```

## Что уже есть

- Базовые SQLAlchemy-модели: `DemandItem`, `SupplyItem`, `DealMatch`.
- Заглушки агентов: `DemandAgent`, `SupplyAgent`, `DealAnalyzerAgent`, `SalesAssistantAgent`.
- Сервис планировщика для ежедневного запуска анализа.
- Заглушка Telegram-уведомления.
- Минимальный FastAPI endpoint `/health`.

## Следующие шаги

1. Добавить реальные collectors для источников спроса и предложения.
2. Подключить OpenAI-анализ связок через `DealAnalyzerAgent`.
3. Сохранять результаты в SQLite.
4. Отправлять отранжированный топ связок в Telegram.

