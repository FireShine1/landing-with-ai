# Developer Landing — Backend API

Бэкенд лендинга разработчика: форма обратной связи с email-уведомлениями, AI-анализ обращений,
rate limiting, БД для заявок/метрик и файловое логирование запросов.

Задеплоеный проект можно найти по [ссылке](https://landing-with-ai-production.up.railway.app)

## 1. Как запустить проект

### Запуск локально

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows; source .venv/bin/activate — Linux/Mac
pip install -r requirements.txt
copy .env.example .env        # Linux/Mac: cp .env.example .env
uvicorn app.main:app --reload
```

- Лендинг — http://localhost:8000/
- Swagger — http://localhost:8000/docs
- Health — http://localhost:8000/api/health, метрики — http://localhost:8000/api/metrics

### Переменные окружения (`.env`)

| Группа | Переменные | Назначение |
|---|---|---|
| OpenAI | `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `OPENAI_MODEL` | ключ, эндпоинт (по умолчанию — OpenRouter), модель для анализа обращений |
| Email | `RESEND_API_KEY`, `OWNER_EMAIL`, `FROM_EMAIL` | отправка писем через Resend HTTP API (не SMTP — см. ниже, почему), куда падают уведомления, от чьего имени уходят |
| БД | `DATABASE_URL` | по умолчанию SQLite (`sqlite:///./data/app.db`), на проде — Postgres |
| CORS | `CORS_ORIGINS` | allowlist доменов через запятую |
| Rate limit | `RATE_LIMIT` | напр. `5/10minutes` |
| Прочее | `LOG_LEVEL`, `ENVIRONMENT` | уровень логов, окружение |

Все поля описаны с примерами в [.env.example](.env.example).

### Тесты

```bash
pytest
```

### Деплой (Render / Railway и подобные PaaS)

[Procfile](Procfile) описывает команду запуска:

```
web: uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 4
```

Шаги:

1. Запушить репозиторий, подключить его в Render/Railway.
2. Завести бесплатную БД на [Neon](https://neon.tech) (Postgres, бессрочный free-тир — в отличие
   от встроенного Render Postgres, который на free-плане удаляется через 30 дней) и скопировать
   connection string.
3. Задать переменные окружения из `.env.example` в панели хостинга: `OPENAI_API_KEY`, `OPENAI_BASE_URL`,
   `OPENAI_MODEL`, `RESEND_API_KEY`, `OWNER_EMAIL`, `FROM_EMAIL`, `CORS_ORIGINS` (реальный домен фронтенда) и
   **`DATABASE_URL` = connection string от Neon** (вместо локального `sqlite:///./data/app.db`).
4. Указать команду запуска = содержимое `Procfile` (Railway делает это само; в Render — Start Command).

**Почему email через Resend HTTP API, а не SMTP:** и Railway, и Render блокируют исходящие
соединения на SMTP-порты (25/465/587) на бесплатных тарифах — это защита от спам-абьюза, а не баг
конфигурации. Ни увеличение таймаутов, ни смена хостинга в рамках free-тира это не обходят —
единственный рабочий вариант с бесплатного PaaS — отправка через HTTPS API транзакционного сервиса
(Resend/SendGrid/Mailgun).

**Почему обязательно внешняя БД, а не локальный SQLite-файл:** `data/` пишется на диск процесса,
а на бесплатных тарифах PaaS файловая система эфемерна — любые файлы (включая SQLite и `app.log`)
стираются при каждом редеплое/рестарте. Локально SQLite ничего не стоит и не требует настройки;
на проде реальную персистентность обращений/метрик даёт только внешняя управляемая БД (Neon).
Файл `app.log` при этом всё равно будет теряться между деплоями — это некритично, это просто
операционные логи, а не бизнес-данные.

## 2. Стек технологий

**Backend**
- Python 3.12, **FastAPI** + Uvicorn (ASGI)
- Pydantic v2 / pydantic-settings — валидация запросов и конфиг из `.env`
- SQLAlchemy — ORM, SQLite (dev) / PostgreSQL (prod)
- httpx — отправка почты через Resend HTTP API (raw SMTP заблокирован на бесплатных PaaS)
- slowapi — rate limiting
- pytest + httpx — тесты

**AI**
- OpenAI Python SDK (async), подключён к **OpenRouter** (`OPENAI_BASE_URL`) — доступ к бесплатной
  модели `openai/gpt-oss-20b:free` без затрат на инференс

## 3. Архитектура

```
app/
├── main.py               # FastAPI app, CORS, rate limit, роуты, Swagger, init_db()
├── config.py              # Settings из .env (pydantic-settings)
├── database/                # пакет доступа к данным
│   ├── session.py             # SQLAlchemy engine/session, Base, init_db()
│   └── models.py               # ORM-модель ContactSubmission
├── api/                     # HTTP-роуты (contact, health, metrics)
│   ├── contact.py             # POST /api/contact
│   ├── health.py               # GET /api/health
│   └── metrics.py              # GET /api/metrics
├── schemas/contact.py          # Pydantic-модели запроса/ответа + валидация
├── services/
│   ├── ai_service.py            # вызов OpenAI + fallback
│   ├── email_service.py         # отправка писем владельцу и пользователю
│   └── storage_service.py       # запись обращений и агрегация метрик через SQLAlchemy
├── core/
│   ├── logging_config.py        # RotatingFileHandler в data/logs/app.log
│   ├── exceptions.py             # кастомные исключения + глобальные обработчики
│   └── rate_limit.py              # конфигурация slowapi
└── middleware/logging_middleware.py  # лог каждого HTTP-запроса

frontend/   # статический лендинг (index.html, style.css, script.js)
data/       # app.log, локальная SQLite-БД
tests/      # pytest, AI/email замоканы, БД — временный SQLite на тест
```

**Паттерны:**
- **Слоистая архитектура**: `api/` (HTTP) → `services/` (бизнес-логика) → `database/` (доступ к
  данным). Роуты не знают, как считается AI-анализ или пишутся метрики.
- **Dependency injection через FastAPI**: `Request` и rate-limiter инжектятся в хендлеры декоратором,
  без глобального состояния в коде роутов.
- **Fallback / graceful degradation**: AI и email — каждый обёрнут так, что сбой одного не валит запрос
  целиком (см. разделы 4–5).
- **Settings как синглтон** (`app/config.py`): один объект `settings`, инициализированный один раз из
  `.env`/окружения, импортируется везде явно — без скрытых глобалов.

**Почему такой стек:**

FastAPI выбран как основной вариант из требований ТЗ. По сравнению с Django/Flask он даёт валидацию
(Pydantic), автогенерацию Swagger/OpenAPI и async из коробки без дополнительных библиотек — для
сервиса из нескольких эндпоинтов это минимальный по объёму кода вариант с максимумом того, что
требует ТЗ (Swagger, валидация, обработка ошибок).
- *Django* добавил бы ORM/admin/миграции, которые здесь не нужны — оверинжиниринг для одной формы.
- *Flask* потребовал бы отдельно подключать валидацию, Swagger и async-поддержку — то, что в FastAPI
  уже встроено.

SQLite/Postgres через один и тот же SQLAlchemy-код — переключение окружения (dev/prod) одной
переменной (`DATABASE_URL`), без раздвоения логики хранения. Миграции через Alembic сознательно не
подключены — для одной таблицы это избыточно, `Base.metadata.create_all()` при старте достаточно.

## 4. Реализация API

| Метод | Путь | Описание | Успех | Ошибки |
|---|---|---|---|---|
| POST | `/api/contact` | Приём заявки: валидация, AI-анализ, письма, запись в БД | `201` | `422` валидация, `429` rate limit, `502` не отправилась почта |
| GET | `/api/health` | Статус сервиса + доступность OpenAI/Resend | `200` | — |
| GET | `/api/metrics` | Агрегированная статистика обращений | `200` | — |

**Пример запроса:**

```bash
curl -X POST http://localhost:8000/api/contact \
  -H "Content-Type: application/json" \
  -d '{"name":"John Doe","phone":"+1 202-555-0134","email":"john@example.com","comment":"Interested in discussing a backend project."}'
```

**Успешный ответ (`201`):**

```json
{
  "success": true,
  "message": "Your message has been sent successfully.",
  "submitted_at": "2026-07-22T10:00:00Z",
  "analysis": {
    "sentiment": "positive",
    "category": "collaboration",
    "priority": "high",
    "ai_available": true
  }
}
```

**Валидация (`422`)** — Pydantic в [schemas/contact.py](app/schemas/contact.py): имя (2–100 симв.),
телефон (regex, 7–20 симв.), email (`EmailStr`), комментарий (5–2000 симв.). Ответ:

```json
{ "detail": "Validation failed", "errors": [{"loc": ["body","email"], "msg": "value is not a valid email address", ...}] }
```

**Обработка ошибок** — глобальные хендлеры в [core/exceptions.py](app/core/exceptions.py):
`RequestValidationError → 422`, кастомный `EmailDeliveryError → 502` (заявка при этом уже в БД —
письмо не отправилось, но лид не теряется), `RateLimitExceeded → 429`, любое необработанное
исключение → `500` с логированием полного traceback на сервере и generic-сообщением наружу.

**Безопасность:**
- HTML в письмах экранируется (`html.escape`) — исключает инъекцию через поля формы.
- CORS настроен через явный allowlist origin (`CORS_ORIGINS`), а не `*`.
- Секреты (Resend-ключ, OpenAI-ключ) — только в `.env`, не в коде и не в репозитории.

## 5. AI-интеграция

**Что и зачем**: перед отправкой писем комментарий из формы прогоняется через LLM
([services/ai_service.py](app/services/ai_service.py)) и классифицируется на:
- `sentiment` — тональность (positive / neutral / negative)
- `category` — тип обращения (vacancy / collaboration / question / feedback / spam / other)
- `priority` — приоритет для владельца (low / medium / high)

Результат уходит в письмо владельцу (сразу видно приоритет) и в `/api/metrics` (разбивка по
категориям/тональности).

**Промпт** (`SYSTEM_PROMPT`, system-сообщение, температура `0`, ответ форсирован в JSON через
`response_format={"type": "json_object"}`):

```
You classify contact-form messages sent to a software developer's personal website.
Respond with strict JSON only, matching this schema:
{"sentiment": "positive|neutral|negative",
 "category": "vacancy|collaboration|question|feedback|spam|other",
 "priority": "low|medium|high"}.
No explanations, no markdown, JSON only.
```
Комментарий пользователя передаётся отдельным `user`-сообщением.

**Fallback**: если `OPENAI_API_KEY` не задан, провайдер недоступен, ответ не парсится как JSON или
превышен таймаут (10 сек) — исключение перехватывается (`OpenAIError`, `JSONDecodeError`, `KeyError`,
`TimeoutError`), возвращается нейтральный дефолт (`sentiment=unknown`, `category=uncategorized`,
`priority=medium`, `ai_available=false`). Обращение всё равно обрабатывается, письма уходят — AI
никогда не блокирует основной сценарий.

Клиент создан с `max_retries=0` — у бесплатных (`:free`) моделей OpenRouter общая перегруженная
очередь на всех пользователей, и при 429 SDK по умолчанию сам ждёт `Retry-After` (может быть десятки
секунд) перед повтором. Без `max_retries=0` это блокирует весь запрос формы на 30–90+ секунд вместо
быстрого перехода на fallback.

## 6. Что сделано с помощью AI

При создании проекта использовался Claude Code. AI использовался в основном для получения быстрой
справки и сравнительных характеристик (сравнение фреймворков, актуальные условия бесплатных хостингов/БД
на момент разработки), на основе чего вручную принимались архитектурные решения и определялись
используемые технологии.
Так же были сгенерированы некоторые сервисы - `storage_service.py`, `logging_middleware.py` и др.
Сгенерированное AI вручную исправлять не пришлось, т.к. генерировались отдельные файлы по строгому ТЗ.

## 7. Хранение данных

| Что | Как | Где |
|---|---|---|
| Логи запросов | `logging` + `RotatingFileHandler` (5 МБ × 3 файла), middleware логирует метод/путь/статус/время каждого запроса | `data/logs/app.log` |
| Rate limiting | `slowapi`, in-memory счётчик по IP, лимит из `RATE_LIMIT` (`.env`) | в памяти процесса — сбрасывается при рестарте, это ожидаемо и не критично для формы обратной связи |
| Заявки и статистика | SQLAlchemy, таблица `contact_submissions`; `/api/metrics` — `GROUP BY` по `sentiment`/`category` вместо ручного подсчёта | SQLite (`data/app.db`) локально, Postgres (Neon) на проде — см. раздел «Деплой» в п. 1 |

Локально всё поднимается без внешних сервисов (SQLite-файл создаётся сам при старте). На бесплатном
PaaS-хостинге файловая система эфемерна — SQLite-файл и логи стираются при редеплое, поэтому для
прода нужна внешняя БД (`DATABASE_URL` → Postgres, см. п. 1).
