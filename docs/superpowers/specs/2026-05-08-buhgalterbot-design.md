# BuhgalterBot — Дизайн-документ

**Дата**: 2026-05-08
**Юрисдикция**: Республика Беларусь
**Статус**: Утверждено пользователем, готово к написанию плана реализации

---

## 1. Цель и контекст

Telegram-бот для одного бухгалтера, обслуживающего несколько белорусских организаций.
Бот собирает первичные документы у клиентов (директоров/менеджеров компаний), хранит
оригиналы на Яндекс.Диске, нейросетью извлекает реквизиты, отслеживает помесячный
чек-лист обязательных документов и напоминает о пробелах. В конце месяца бухгалтер
получает готовый xlsx-сводник и ZIP-архив с оригиналами.

### Целевые пользователи

- **Admin (бухгалтер)** — единственный, идентифицируется по `telegram_id` в `.env`.
  Настраивает компании, чек-листы, контрагентов, привязывает пользователей. Видит
  всё. Имеет доступ к экспорту.
- **User (клиент бухгалтера)** — представитель компании (директор/менеджер). Один
  пользователь может быть привязан к нескольким компаниям. Видит только документы
  привязанных компаний.

### Поддерживаемые типы документов (Беларусь)

ТТН-1, ТН-2, ЭСЧФ входящие, ЭСЧФ исходящие, акт выполненных работ, счёт-фактура,
прочее.

### Поддерживаемые форматы файлов

PDF (текстовый или скан), JPG/PNG/HEIC (фото), DOCX, XLSX, XML (ЭСЧФ из портала
МНС).

---

## 2. Архитектура

### 2.1 Высокоуровневая схема

```
                       ┌─────────────────┐
   Telegram users ───▶ │   bot (aiogram) │
                       └────────┬────────┘
                                │ enqueue
                                ▼
                       ┌─────────────────┐         ┌──────────────┐
                       │   Redis (arq)   │ ──────▶ │  worker(s)   │
                       └─────────────────┘  pull   └──────┬───────┘
                                                          │
              ┌──────────────────────┬────────────────────┤
              ▼                      ▼                    ▼
       ┌────────────┐        ┌──────────────┐     ┌──────────────┐
       │ Postgres   │        │ Yandex.Disk  │     │ Gemini API   │
       │ (metadata) │        │ (originals)  │     │ (extraction) │
       └────────────┘        └──────────────┘     └──────────────┘

                       ┌─────────────────┐
                       │  scheduler      │ — APScheduler внутри worker,
                       │  (reminders)    │   cron-job ежечасно
                       └─────────────────┘
```

### 2.2 Контейнеры (docker-compose)

| Сервис | Что делает | Образ |
|---|---|---|
| `bot` | Принимает сообщения от Telegram, отвечает, ставит задачи в очередь | python:3.12-slim |
| `worker` | Тянет задачи arq: загрузка на Я.Диск, вызов Gemini, генерация xlsx/zip; запускает scheduler | python:3.12-slim |
| `postgres` | Метаданные | postgres:16 |
| `redis` | Очередь задач arq, FSM-storage | redis:7-alpine |
| `migrate` | Однократно — `alembic upgrade head` при деплое | python:3.12-slim |

Бэкап Postgres — `pg_dump` по cron на хосте.

### 2.3 Структура кода

```
buhgalterbot/
├── bot/                    # aiogram-handlers, FSM, клавиатуры
│   ├── handlers/
│   │   ├── start.py        # /start, регистрация, pending
│   │   ├── upload.py       # приём файлов, выбор месяца/компании
│   │   ├── checklist.py    # просмотр чек-листа
│   │   ├── documents.py    # список/просмотр/правка документов
│   │   ├── export.py       # меню экспорта (admin)
│   │   └── admin.py        # админ-меню: компании, шаблоны, пользователи
│   ├── middlewares/        # auth, rate-limit
│   ├── keyboards/          # reply и inline клавиатуры
│   └── fsm.py              # описание состояний
├── worker/
│   ├── tasks/
│   │   ├── upload_to_yadisk.py
│   │   ├── extract.py      # фасад: XML / Gemini
│   │   ├── generate_xlsx.py
│   │   └── generate_zip.py
│   └── scheduler.py        # APScheduler: напоминания, очистка ссылок
├── core/                   # общая бизнес-логика, без знания о Telegram/arq
│   ├── models/             # SQLAlchemy
│   ├── repos/              # доступ к БД
│   ├── services/
│   │   ├── checklist.py    # генерация items, расчёт missing, матчинг
│   │   ├── routing.py      # к какой компании отнести загрузку
│   │   ├── yadisk.py       # фасад над Я.Диск API
│   │   ├── extractor.py    # фасад над Gemini + XML парсером
│   │   └── reminders.py    # формирование и отправка напоминаний
│   └── config.py
├── migrations/             # alembic
├── scripts/
│   └── yadisk_oauth.py     # одноразовое получение токена
├── tests/
└── docker/
    ├── Dockerfile
    └── docker-compose.yml
```

**Принцип границ**: `bot/` и `worker/` — два независимых процесса, общаются только
через Redis (очередь, FSM) и Postgres (данные). `core/` — общая бизнес-логика,
не зависит ни от aiogram, ни от arq, ни от конкретных HTTP-клиентов.

### 2.4 Стек

- **Python 3.12**, async/await
- **aiogram 3** (Telegram bot framework)
- **arq** (Redis-based async task queue)
- **APScheduler** (cron-задачи внутри воркера)
- **SQLAlchemy 2.0** + **asyncpg** + **alembic** (БД и миграции)
- **yadisk-async** (Яндекс.Диск REST API)
- **google-genai** (Gemini SDK)
- **lxml** (XML ЭСЧФ)
- **pdfplumber** (text-layer из PDF), **pypdf** (метаданные)
- **python-docx**, **openpyxl** (Office-форматы)
- **structlog** (структурированные логи в JSON)
- **pytest**, **pytest-asyncio**, **pytest-postgresql** (тесты)

---

## 3. Модель данных (PostgreSQL)

### 3.1 Таблицы

```
companies
├── id (PK)
├── slug (uniq)               -- для путей на Я.Диске и человекочитаемой адресации
├── name
├── unp                       -- УНП компании, для определения "своя сторона"
└── created_at

users
├── id (PK)
├── telegram_id (uniq)
├── full_name
├── status                    -- pending | active | disabled
└── created_at

user_company                  -- M:N
├── user_id (FK)
├── company_id (FK)
└── PK (user_id, company_id)

document_types                -- справочник, заполняется миграцией
├── id (PK)
├── code                      -- TTN1, TN2, ESCF_IN, ESCF_OUT, AKT_VR, INVOICE, OTHER
├── name_ru                   -- "ТТН-1", "Акт выполненных работ", ...
└── direction                 -- IN | OUT | N/A

counterparties                -- регулярные контрагенты конкретной компании
├── id (PK)
├── company_id (FK)
├── unp                       -- УНП контрагента (9 цифр)
├── name
├── name_normalized           -- нормализованное имя для fuzzy-match (см. §5.5)
├── archived_at (nullable)    -- soft-delete; при NULL — активен
└── UNIQUE(company_id, unp) WHERE archived_at IS NULL  -- partial unique index

checklist_templates           -- правила формирования чек-листа на каждый месяц
├── id (PK)
├── company_id (FK)
├── kind                      -- specific | count
├── document_type_id (FK)
├── counterparty_id (FK, nullable, ON DELETE RESTRICT)  -- обязателен для kind=specific
├── min_count (int, default 1)                          -- для kind=count
├── description               -- "акт от арендодателя"
├── active (bool)             -- false → не материализуем в новые периоды
├── archived_at (nullable)    -- soft-delete; FK ссылки сохраняются
└── created_at

checklist_items               -- развёрнутый чек-лист на конкретный месяц
├── id (PK)
├── company_id (FK)
├── period (DATE)             -- день=1, например 2026-04-01
├── template_id (FK, nullable)
├── kind, document_type_id, counterparty_id, min_count, description
├── status                    -- pending | fulfilled | partial
├── fulfilled_count (int)
└── UNIQUE(company_id, period, template_id)

documents
├── id (PK)
├── company_id (FK)
├── period (DATE)             -- к какому месяцу отнесён (выбор пользователя)
├── uploaded_by_user_id (FK)
├── uploaded_at
├── tg_file_id                -- file_id Telegram, для быстрой повторной отправки
├── tg_file_unique_id         -- уникальный ID файла Telegram (для дедупа)
├── content_sha256            -- хэш контента (дедуп при пересылке между чатами)
├── yadisk_path
├── original_filename, mime_type, size_bytes
│   -- извлечённые поля (NULL до окончания обработки)
├── doc_type_id (FK, nullable)
├── doc_number, doc_date
├── counterparty_unp, counterparty_name
├── total_amount (numeric(15,2)), vat_amount (numeric(15,2))
├── currency                  -- BYN | USD | EUR | RUB | OTHER
├── extraction_status         -- pending | done | failed | manual
├── extraction_raw (jsonb)    -- сырой ответ Gemini для отладки/реэкстракции
├── matched_checklist_item_id (FK, nullable)
├── notes (text)
├── file_missing (bool, default false)  -- файл удалён вручную с Я.Диска (см. §6.7)
└── deleted_at (nullable)     -- soft-delete (см. §3.5)

reminders_schedule
├── company_id (PK, FK)
├── day_of_month              -- 1..28
├── hour                      -- 0..23, локальное время Минск
├── enabled (bool)
└── last_sent_at

reminder_log
├── id (PK)
├── company_id (FK)
├── period (DATE), sent_at, missing_items_count
└── chat_message_ids (jsonb)

audit_log
├── id (PK)
├── actor_user_id, action, entity_type, entity_id
├── details (jsonb), created_at

published_links               -- аудит публичных ссылок Я.Диска (см. §6.5)
├── id (PK)
├── yadisk_path
├── public_url
├── purpose                   -- download | export
├── created_by_user_id (FK)
├── published_at
├── expires_at                -- 1ч для download, 7д для export
└── unpublished_at (nullable)
```

### 3.2 Ключевые индексы

- `documents (company_id, period)` где `deleted_at IS NULL` — самый частый запрос (отчёт за месяц)
- `documents (company_id, counterparty_unp, period)` где `deleted_at IS NULL` — поиск по контрагенту
- `documents (extraction_status)` где `extraction_status IN ('pending','manual','failed')` — для очереди ручной обработки
- **UNIQUE** `documents (company_id, tg_file_unique_id)` где `deleted_at IS NULL` — дедуп пересланных одинаковых файлов (см. §5.6.1)
- **UNIQUE** `documents (company_id, content_sha256)` где `deleted_at IS NULL` — дедуп по содержимому
- `checklist_items (company_id, period)`
- `user_company (user_id)` и `(company_id)`
- `published_links (expires_at)` где `unpublished_at IS NULL` — для cron-очистки

### 3.3 Двухуровневый чек-лист

- `checklist_templates` описывают правило ("каждый месяц от Поставщика А — ТТН-1").
  Заводятся один раз.
- `checklist_items` — материализованный список на конкретный месяц. Генерируется
  лениво при первом запросе чек-листа за период из активных templates.

Это даёт историю: правка template на будущее не ломает чек-листы прошлых месяцев.

### 3.4 Период

Период хранится как `DATE` с днём=1. "Апрель 2026" = `2026-04-01`. Удобно для
работы с date-функциями Postgres (`date_trunc`, `BETWEEN`). Все `timestamptz`
хранятся в UTC, конвертируются в `Europe/Minsk` на границах (UI, scheduler).

### 3.5 Soft-delete и retention

**Закон РБ требует хранить первичные документы 5+ лет** (часть категорий — до
75 лет). Поэтому:

- **`documents`, `counterparties`, `checklist_templates`** удаляются только
  логически (`deleted_at`/`archived_at`).
- Все запросы из репозиториев фильтруют `WHERE deleted_at IS NULL`.
- Hard-delete доступен только админу через явную команду
  `/admin → ⚙️ Настройки → 🗑 Purge` с двойным подтверждением и сроком давности
  не менее 6 лет от `uploaded_at`.
- Файлы на Я.Диске при soft-delete остаются на месте; перемещаются в
  `<slug>/_deleted/<YYYY-MM>/...` для отделения от активных.
- Партнёр может вернуть документ через `/admin → восстановить` пока не прошёл
  hard-purge.

### 3.6 Защита от гонок

- **Materialization `checklist_items`**: оборачиваем в PG advisory lock с ключом
  `hash(company_id, period)`. Внутри — `INSERT ... ON CONFLICT DO NOTHING` по
  `(company_id, period, template_id)`.
- **Инкремент `fulfilled_count`**: только атомарным
  `UPDATE checklist_items SET fulfilled_count = fulfilled_count + 1,
   status = CASE WHEN fulfilled_count + 1 >= min_count THEN 'fulfilled'
                 ELSE 'partial' END
   WHERE id = $1 RETURNING ...`. Никогда не read-modify-write на уровне
  приложения.
- **Worker мутирует `documents`**: `SELECT ... FOR UPDATE` + проверка
  `deleted_at IS NULL`; если строка пропала или удалена — лог + завершение
  без ретрая.

---

## 4. UX через интерактивные меню

### 4.1 Принцип

- **ReplyKeyboard** (внизу чата, всегда виден) — главное меню роли.
- **InlineKeyboard** — навигация внутри раздела, выбор объектов, действия.
- Слэш-команды: только `/start`, `/admin`, `/cancel`.
- Любое действие отменяемо `❌ Отмена` или `⬅ Назад`.

### 4.2 Главное меню пользователя (ReplyKeyboard)

```
[ 📋 Чек-лист ]   [ 📁 Мои документы ]
[ 🏢 Компания: <name> ]              ← если >1 компании, переключение
[ 📤 Загрузить файл ]                ← подсказка-инструкция
[ ❓ Помощь ]
```

### 4.3 "📋 Чек-лист"

```
📋 ООО Ромашка — апрель 2026

✅ Выполнено (3):
  • ТТН-1 от Поставщика А
  • Акт от ИП Иванов
  • ЭСЧФ исходящие (7/5)

⏳ Не хватает (2):
  • ТТН-1 от Поставщика Б
  • ЭСЧФ входящие — 3/5

[ ⬅ Март ] [ Май ➡ ]
[ 📅 Выбрать месяц ]
[ 🔄 Обновить ]
[ 🏢 Сменить компанию ]    ← если >1 компании
```

### 4.4 "📁 Мои документы"

```
📁 Ромашка — апрель 2026 (12 файлов)

[ ТТН-1 (3) ]   [ Акты (2) ]
[ ЭСЧФ вх (4) ] [ ЭСЧФ исх (3) ]
[ Все ]
[ ⬅ Март ] [ Май ➡ ]
```

→ выбор категории → пагинированный список карточек по 8 на страницу:

```
📄 ТТН-1 № 137 от 12.04.2026
ИП Иванов, 1 500.00 BYN

[ 👁 Посмотреть ] [ ⬇ Скачать ]
[ ✏️ Изменить ]  [ 🗑 Удалить ]
```

### 4.5 Загрузка файла

Триггер — отправка файла в чат.

**Per-user rate limit**: middleware ограничивает до **10 файлов/мин** на
пользователя; при превышении — "⏸ Слишком много файлов подряд. Попробуйте
через минуту."

```
1. Пользователь шлёт файл.

2. Бот скачивает во временный файл, считает SHA-256, проверяет дубликат
   (см. §5.6.1). Если найден — спрашивает "Это дубликат? [ Заменить / Добавить
   как новый / Отмена ]". При выборе "Заменить" — soft-delete старого, новый
   проходит дальше как первичный.

3. Бот: "Файл принят. К какому месяцу отнести?"
   [ Апрель 2026 (текущий) ]
   [ Март 2026 ] [ Февраль 2026 ]
   [ 📅 Другой месяц… ]   ← ведёт в визард с навигацией по году/месяцу
   [ ❌ Отмена ]

4. (если у юзера >1 компании) "К какой компании?"
   [ Ромашка ] [ Лютик ]

5. "✓ Принято. Обрабатываю…" → enqueue process_document(doc_id)

6. После обработки — карточка с реквизитами либо "⚠ Не удалось распознать,
   проверьте вручную".
```

**Период менять после загрузки нельзя** в MVP (требует rematch чек-листа).
Если ошиблись — удалить (soft-delete) и перезалить.

**FSM-состояния всегда имеют TTL = 24 часа** (Redis storage). При истечении —
пользователь начинает с нуля с следующего сообщения.

### 4.6 Главное меню админа (после /admin)

```
[ 🏢 Компании ]      [ 👥 Пользователи ]
[ 📤 Экспорт ]       [ 🔔 Напоминания ]
[ ⚙️ Настройки ]
[ ⬅ В пользовательский режим ]
```

#### "🏢 Компании"

Список компаний → тап → карточка-меню:

```
🏢 ООО Ромашка
УНП: 100123456 · slug: romashka
Документов: 247 · за апрель: 12

[ 📋 Шаблоны чек-листа ]
[ 🤝 Контрагенты ]
[ 👥 Пользователи компании ]
[ ⏰ Расписание напоминаний ]
[ 📤 Экспорт за месяц ]
[ ✏️ Изменить ]   [ 🗑 Удалить ]
```

Создание шаблона — пошаговый визард с inline-кнопками:

```
Шаг 1/4: Тип пункта?         [ Конкретный ] [ Счётчик ]
Шаг 2/4: Тип документа?      [ ТТН-1 ] [ ТН-2 ] ...
Шаг 3/4: Контрагент?         [ из списка ] [ ➕ Новый ]   (только для specific)
Шаг 4/4: Описание (опц.)     → ввод или [ Пропустить ]
```

#### "👥 Пользователи"

Pending-запросы (с красным индикатором) и активные. Тап на pending → выбор компаний
чекбоксами → [ ✓ Подтвердить ] / [ ❌ Отклонить ].

#### "📤 Экспорт"

```
1. Выбор компании
2. Выбор месяца (текущий и последние 12)
3. Формат: [ 📊 XLSX-сводка ] [ 📦 ZIP с оригиналами ]
```

### 4.7 FSM-состояния

aiogram 3 встроенный FSM, storage в Redis. **Все состояния имеют TTL = 24
часа**, обновляется при каждом переходе. Ключевые состояния:

- `Upload.checking_duplicate`, `Upload.choosing_period`, `Upload.choosing_company`,
  `Upload.editing_field`
- `Admin.AddCompany.*` — визард создания компании
- `Admin.AddTemplate.*` — визард шаблона
- `Admin.LinkUser.*` — привязка пользователя
- `Admin.Reminders.*` — настройка расписания
- `Admin.Purge.*` — двойное подтверждение hard-delete (см. §3.5)

Любое состояние сбрасывается `❌ Отмена` или `/cancel`.

### 4.8 Пагинация

`[ ⬅ ] страница 2/5 [ ➡ ]`. Размер страницы — 8 элементов.

---

## 5. Пайплайн извлечения данных

### 5.1 Маршрутизация по типу файла

| MIME / расширение | Handler |
|---|---|
| `text/xml`, `.xml` | `EscfXmlParser` (lxml) |
| `application/pdf` | text-layer (pdfplumber) → если текста мало → `GeminiVision` (PDF native) |
| `image/jpeg`, `image/png`, `.heic` | `GeminiVision` |
| `.docx` | `python-docx` → текст → `GeminiText` |
| `.xlsx` | `openpyxl` → плоский текст → `GeminiText` |
| прочее | status=`failed`, "формат не поддерживается" |

### 5.2 Парсер XML ЭСЧФ

Структурированный формат портала МНС РБ. Извлекаем напрямую через XPath, без LLM,
с `confidence=1.0`. Маппинг:

```
/issuance/general/number          → doc_number
/issuance/general/dateIssuance    → doc_date
/issuance/provider/unp            → supplier_unp
/issuance/provider/name           → supplier_name
/issuance/recipient/unp           → recipient_unp
/issuance/recipient/name          → recipient_name
/issuance/totals/totalCostVat     → total_amount
/issuance/totals/totalVat         → vat_amount
```

Направление (`ESCF_IN` vs `ESCF_OUT`) определяется сравнением `own_unp` со
сторонами. Если XML не соответствует схеме — fallback на `GeminiText`.

### 5.3 Gemini extractor

**Модель**: `gemini-2.5-flash` на **платном тарифе** (Pay-as-you-go).
Параметризовано в `.env`.

> ⚠ **Бесплатный тариф Gemini не подходит для бухгалтерских документов.**
> По условиям Google, запросы free-tier **могут использоваться для улучшения
> моделей**, что недопустимо для документов с УНП клиентов, контрагентов и
> финансовыми суммами. Платный тариф (Paid) такие данные для обучения не
> использует. При наших объёмах (~1000 запросов/мес × ~5К токенов на ввод) —
> ориентировочная стоимость ≈ $0.50–$1.00/мес.

Альтернативы (если требования к данным ужесточатся): **Vertex AI Gemini**
(управляется через GCP, поддерживает региональное хранение и DPA), или
**self-hosted vision-модель** (Qwen2-VL, Llama-3.2-Vision) на собственном
GPU/Mac.

**Native PDF**: Gemini принимает PDF напрямую (без конвертации в изображения).

**Структурированный ответ через `response_schema`**:

```python
EXTRACTION_SCHEMA = {
  "type": "object",
  "properties": {
    "doc_type":          {"enum": ["TTN1","TN2","ESCF_IN","ESCF_OUT","AKT_VR","INVOICE","OTHER"]},
    "doc_number":        {"type": "string"},
    "doc_date":          {"type": "string", "format": "date"},
    "counterparty_unp":  {"type": "string", "pattern": "^[0-9]{9}$"},
    "counterparty_name": {"type": "string"},
    "own_unp":           {"type": "string", "pattern": "^[0-9]{9}$"},
    "direction":         {"enum": ["IN","OUT","UNKNOWN"]},
    "currency":          {"enum": ["BYN","USD","EUR","RUB","OTHER"]},
    "total_amount":      {"type": "number"},
    "vat_amount":        {"type": "number"},
    "confidence":        {"type": "number", "minimum": 0, "maximum": 1},
    "notes":             {"type": "string"}
  },
  "required": ["doc_type","confidence"]
}
```

**System-prompt** (RU): инструмент извлечения реквизитов из бухгалтерских документов
Беларуси, перечень типов, формат УНП и сумм, требование `confidence < 0.7` при
неоднозначности, "не выдумывай".

**Лимит RPM**: `aiolimiter` оборачивает вызовы.

### 5.4 Определение направления

После экстракции сравниваем `extracted.own_unp` с `company.unp`:

- если совпало — направление выводится из роли в документе ("поставщик"="мы" → OUT,
  "получатель"="мы" → IN);
- если `own_unp` не извлечён — спрашиваем пользователя кнопкой
  ("Это входящий или исходящий?").

### 5.5 Сопоставление с пунктом чек-листа

**Нормализация имён** (применяется в `counterparties.name_normalized` и при
сравнении):

```python
def normalize_name(s: str) -> str:
    s = s.lower().strip()
    # Убираем ОПФ
    for opf in ["ооо", "чуп", "оао", "зао", "уп", "одо", "ип", "пчуп",
                "тооо", "ао", "льтд", "ltd"]:
        s = re.sub(rf"\b{opf}\b", "", s)
    s = re.sub(r"[^\w\s]", " ", s)         # пунктуация → пробел
    s = re.sub(r"\s+", " ", s).strip()
    return s
```

**Алгоритм матчинга** (детерминированный порядок):

```python
def match_checklist_item(doc, period_items):
    # 1. specific с точным совпадением UNP
    for item in sorted(period_items, key=lambda i: i.id):
        if (item.kind == "specific"
            and item.document_type_id == doc.doc_type_id
            and item.counterparty.unp == doc.counterparty_unp):
            return item
    # 2. specific с fuzzy-совпадением имени (если UNP не извлёкся)
    if not doc.counterparty_unp:
        doc_norm = normalize_name(doc.counterparty_name or "")
        for item in sorted(period_items, key=lambda i: i.id):
            if (item.kind == "specific"
                and item.document_type_id == doc.doc_type_id
                and rapidfuzz.fuzz.ratio(item.counterparty.name_normalized,
                                         doc_norm) >= 90):
                return item
    # 3. count: совпадение типа (направление учтено в doc_type_id)
    for item in sorted(period_items, key=lambda i: i.id):
        if item.kind == "count" and item.document_type_id == doc.doc_type_id:
            return item
    return None
```

**Применение результата** (атомарно, без read-modify-write):

```sql
UPDATE checklist_items
SET fulfilled_count = fulfilled_count + 1,
    status = CASE WHEN fulfilled_count + 1 >= min_count THEN 'fulfilled'
                  ELSE 'partial' END
WHERE id = $1
RETURNING fulfilled_count, status;
```

`documents.matched_checklist_item_id` ставится одной транзакцией со SQL выше.
При откате документа (`deleted_at` set) — атомарный декремент.

### 5.6 Обработка ошибок и крайних случаев

| Случай | Поведение |
|---|---|
| `confidence < 0.7` | `extraction_status=manual`, юзеру карточка с пометкой "⚠ Проверьте реквизиты" |
| Невалидный JSON | retry один раз с более строгим промптом ("ответь только валидным JSON по схеме"); если снова — `manual` (raw сохранён в `extraction_raw`) |
| Gemini 5xx / network timeout | arq retry 3× с бэкоффом 1s/5s/30s. После — `failed` + алерт админу |
| Превышен RPM | reschedule через 30s |
| `doc_type=OTHER` | `done`, на чек-лист не сопоставляем, юзер может указать тип вручную |
| Worker не нашёл `documents` row (юзер удалил во время обработки) | лог + завершение без ретрая (см. §3.6) |

#### 5.6.1 Дедупликация загрузок

Перед постановкой задачи бот проверяет:

1. По `(company_id, tg_file_unique_id)` — строгий дедуп Telegram-уровня
   (тот же файл, переслан повторно).
2. По `(company_id, content_sha256)` — дедуп по содержимому (SHA-256 сразу
   после скачивания файла во временный файл, до постановки задачи).

Если найден дубликат:

```
⚠ Похоже, этот файл уже загружался:

 ТТН-1 № 137 от 12.04.2026, ИП Иванов
 Загружен 12.04.2026 пользователем @vasya

 [ Это другой документ — добавить ]
 [ Перезалить (заменить) ]
 [ ❌ Отмена ]
```

Кнопка "Перезалить" — soft-delete старого + новая загрузка. Кнопка
"Это другой" — обходит проверку, но при попытке INSERT с тем же
`content_sha256` — UNIQUE-violation; в этом случае к hash добавляется
случайный suffix `<sha>:dup1`, чтобы пройти UNIQUE (это редкий хвостовой
случай реально иногда нужен — например, два экземпляра одной ТТН с разными
печатями).

### 5.7 Путь файла на Я.Диске

```
/BuhgalterBot/<slug>/<YYYY-MM>/<doc_type_code>/<id>__<doc_number>__<doc_date>__<counterparty>.<ext>
```

Имя санитизируется (убираются `/\:*?<>|`). Пока обработка — файл лежит в
`<YYYY-MM>/_unprocessed/`. Если `extraction_status=manual` — `<YYYY-MM>/_manual/`.
При правке реквизитов пользователем файл перемещается на новый путь
(`yadisk.move`).

### 5.8 Реэкстракция

`documents.extraction_raw` хранит полный сырой ответ Gemini. Это даёт:

- реэкстракцию при изменении промпта/схемы (по всем `manual` без повторной заливки);
- отладку.

---

## 6. Интеграция с Яндекс.Диском

### 6.1 Авторизация и тариф

Один долгоживущий OAuth-токен админа. Хранится в `.env`:

```
YADISK_TOKEN=AQAA...
YADISK_BASE_PATH=/BuhgalterBot
```

Получение — одноразовый скрипт `scripts/yadisk_oauth.py`. При запуске бот делает
`yadisk.check_token()`, при протухании — алерт админу в Telegram.

> ⚠ **Платный тариф Я.Диска обязателен.** Free 10 ГБ заполняется за 1-2 месяца
> (5 компаний × 200 PDF/мес × 3 МБ = 3 ГБ/мес + рост от ZIP-экспортов).
> Базовое предположение MVP — **Я.Диск 100 ГБ** (~99 RUB/мес). Процедура
> ротации токена и upgrade тарифа — в §11.5.

### 6.2 Сервис-обёртка `core/services/yadisk.py`

Изолирует все операции за одним фасадом:

```python
class YadiskService:
    async def ensure_dir(self, path: str) -> None              # mkdir -p, рекурсивно
    async def upload(self, local_path, remote_path, *, overwrite=False) -> None
    async def download(self, remote_path, local_path) -> None
    async def stream(self, remote_path) -> AsyncIterator[bytes]
    async def move(self, src, dst) -> None
    async def remove(self, path) -> None
    async def exists(self, path) -> bool
    async def publish(self, path) -> str                       # public URL
    async def unpublish(self, path) -> None
    async def info(self, path) -> FileInfo
```

### 6.3 Жизненный цикл файла

1. Юзер шлёт файл → бот скачивает с Telegram во временный `/tmp/<uuid>.<ext>` →
   ставит задачу.
2. `worker.process_document(doc_id)`:
   1. `yadisk.upload(/tmp/..., /BuhgalterBot/<slug>/<period>/_unprocessed/<doc_id>__<orig>.<ext>)`
   2. экстракция (читаем из локального tmp);
   3. `yadisk.move(_unprocessed/..., <type>/<doc_id>__<num>__<date>__<cpty>.<ext>)`;
   4. удаляем tmp;
   5. обновляем `documents.yadisk_path`;
   6. бот шлёт пользователю карточку.
3. Правка реквизитов → `yadisk.move()` на новый путь.

### 6.4 Скачивание для пользователя

- Файлы ≤20 МБ — отправляем через сохранённый `tg_file_id` (моментально, без
  обращения к Я.Диску).
- Файлы >20 МБ или `tg_file_id` истёк — `yadisk.publish()` через сервис
  `PublishedLinksService` (см. §6.5), шлём публичную ссылку с TTL=1 час.

### 6.5 Генерация ZIP и аудит публичных ссылок

Worker-задача `generate_zip(company_id, period)`:

1. Создаёт `/tmp/export_<uuid>/` локально.
2. Стримит каждый файл с Я.Диска через `yadisk.stream()` → пишет в zip
   (`zipfile.ZIP_STORED` — оригиналы уже сжаты).
3. Генерирует `summary.xlsx` (см. §7) → кладёт в zip.
4. Загружает zip на `/BuhgalterBot/<slug>/_exports/<period>_<timestamp>.zip`.
5. `PublishedLinksService.publish()` (см. ниже) → шлёт админу публичную ссылку
   с TTL=7 дней.
6. Удаляет локальный tmp.

#### `PublishedLinksService`

Все публичные ссылки идут через единый фасад, который:

- Зовёт `yadisk.publish(path)`.
- Пишет строку в таблицу `published_links` (`yadisk_path`, `public_url`,
  `purpose`, `published_at`, `expires_at`, `created_by_user_id`).
- Возвращает URL.

Cron-задача в worker раз в 5 минут:
```sql
SELECT * FROM published_links
WHERE unpublished_at IS NULL AND expires_at < now();
```
По каждой строке — `yadisk.unpublish(path)`, проставляет `unpublished_at`.
Это даёт полный аудит: кто, когда, на что и до какого времени дал публичный
доступ.

**Почему всегда через ссылку, а не отправка файла**: лимит Telegram bot API на
отправку — 50 МБ. Реальные экспорты легко превышают. Единый UX для всех размеров.

### 6.6 Лимиты и квота

При платном тарифе 100 ГБ — запас на 1-2 года для типичного бухгалтера. Тем
не менее, мониторим:

- При запуске и раз в час — `yadisk.get_disk_info()` → лог + алерт админу
  при заполнении >`YADISK_QUOTA_WARN_PERCENT` (дефолт 80).
- В `/admin → ⚙️ Настройки → 💾 Хранилище` — занято/свободно по компаниям
  (через обход поддиректорий).
- При исчерпании — статус документа `failed`, юзеру: "❌ Не хватает места.
  Свяжитесь с администратором" + алерт админу.
- Архивация старых периодов (Phase 2): месяцы старше N (дефолт 12) собираются в
  один ZIP в `/_archive/`, оригиналы удаляются (но в БД запись жива согласно
  retention §3.5).

### 6.7 Сверка БД ↔ Я.Диск

Раз в неделю cron-задача `reconcile_yadisk`:

1. Берёт `documents WHERE deleted_at IS NULL AND file_missing = false`.
2. По батчам (100 строк) проверяет `yadisk.exists(yadisk_path)`.
3. Если файл пропал — `file_missing = true`, шлёт алерт админу с перечнем
   потерянных документов.

UI-карточка с `file_missing=true` показывает баннер: "⚠ Оригинал не найден
на Я.Диске. Возможно, файл был удалён вручную через веб-интерфейс."

### 6.8 Идемпотентность

При arq retry:

- `yadisk.exists()` на финальном пути — если файл уже там, идём сразу к экстракции
  из локального tmp.
- `doc_id` в имени файла гарантирует уникальность; повторный upload в
  `_unprocessed/` перетирает безопасно.

### 6.9 Обработка ошибок Я.Диска

| Ошибка | Действие |
|---|---|
| `UnauthorizedError` | алерт админу + `failed`, не ретраим |
| `TooManyRequestsError` | retry через 60s |
| `ServerError` (5xx) / network timeout | retry 3× с бэкоффом 5s/30s/120s |
| `PathExistsError` на финальный путь | `overwrite=True` (после правки) |

---

## 7. Экспорт в XLSX и ZIP

### 7.1 Библиотека

`openpyxl` — pure Python, поддержка форматирования, формул, гиперссылок,
условного форматирования.

### 7.2 Лист 1 — `Документы`

| ID | Тип | № | Дата | Контрагент | УНП | Сумма | НДС | Валюта | Файл (Я.Диск) | Заметки |

- Шапка: жирный, заливка `#1f4e78`, белый текст, `freeze_panes='A2'`.
- Колонка "Файл": `Hyperlink(public_url, "📎 открыть")` —
  `yadisk.publish()` каждого файла перед экспортом, ссылки `unpublish`-аются
  через 7 дней.
- Автофильтр на всю таблицу.
- Условное форматирование: строки `extraction_status IN (manual, failed)` —
  жёлтый фон.
- Числовые форматы: `#,##0.00` для сумм, `DD.MM.YYYY` для дат.
- Итоги в строке под таблицей: `=SUM(G2:G…)`, `=SUM(H2:H…)`.

### 7.3 Лист 2 — `Чек-лист`

| Пункт | Тип | Контрагент | Требуется | Факт | Статус |

Условное форматирование статусов: ✅ зелёный, ⏳ жёлтый, ❌ красный.

### 7.4 Лист 3 — `Сводка`

```
Компания / УНП / Период / Сгенерировано

Всего документов:    12
  ТТН-1:              3
  Акты ВР:            2
  ЭСЧФ входящие:      4
  ЭСЧФ исходящие:     3

Итого по входящим:   ...   (SUMIFS из листа 1)
Итого НДС вход.:     ...
Итого по исходящим:  ...
Итого НДС исх.:      ...

Чек-лист:  выполнено N/M, частично X/M, не выполнено Y/M
```

### 7.5 Структура ZIP

```
<slug>_<YYYY-MM>.zip
├── summary.xlsx
├── ТТН-1/
│   ├── 137_2026-04-12_ИП_Иванов.pdf
│   └── ...
├── Акт ВР/
├── ЭСЧФ вх/
├── ЭСЧФ исх/
└── _manual/                    ← документы без распознанного типа
```

Внутри ZIP — человекочитаемые имена. На Я.Диске — `<doc_id>__<num>...` (для
уникальности и идемпотентности).

---

## 8. Напоминания

### 8.1 Scheduler

Внутри процесса `worker`, через `APScheduler` (AsyncIOScheduler) в зоне
`Europe/Minsk`. **Включается флагом `SCHEDULER_ENABLED=true` в `.env` —
только в одном worker-контейнере**, чтобы избежать N-кратных напоминаний при
горизонтальном масштабировании.

Дополнительная защита: на входе в каждый job берётся PG advisory lock
с ключом `hash('reminders_tick')`. Если другой воркер уже держит — текущий
тик пропускается.

Cron-задачи:

```python
@scheduler.scheduled_job('cron', minute=0)
async def reminders_tick():
    async with pg_advisory_lock("reminders_tick"):
        now = datetime.now(MINSK_TZ)
        schedules = await reminders_repo.fetch_due(day=now.day, hour=now.hour)
        for s in schedules:
            await reminders.send_for_company(s.company_id,
                                             period=previous_month(now))

@scheduler.scheduled_job('interval', minutes=5)
async def unpublish_expired_links_tick():    # см. §6.5
    ...

@scheduler.scheduled_job('interval', minutes=5)
async def watchdog_tick():                    # см. §11.6
    ...

@scheduler.scheduled_job('cron', day_of_week='sun', hour=3)
async def reconcile_yadisk_tick():            # см. §6.7
    ...
```

### 8.2 Логика `send_for_company`

1. Берёт `checklist_items(company_id, period)`. Если ещё не сгенерированы —
   генерирует из `checklist_templates`.
2. Если все `fulfilled` — ничего не шлёт, пишет в `reminder_log` с
   `missing_items_count=0`.
3. Иначе — рассылает всем привязанным пользователям выкладку как в "📋 Чек-лист"
   с шапкой "🔔 Напоминание: за <месяц> не хватает документов: …".
4. Логирует в `reminder_log`.
5. Идемпотентность: `last_sent_at` обновляется в одной транзакции с проверкой
   "если уже шлали в этом часу — skip" — защита от двойной отправки при
   перезапуске worker.

### 8.3 Дефолты

`day_of_month=5, hour=10, enabled=true` — задаются при создании компании,
правятся через "🏢 Компания → ⏰ Расписание напоминаний".

---

## 9. Конфигурация

`.env` (`.env.example` коммитится):

```
# Telegram
BOT_TOKEN=123:ABC
ADMIN_TG_IDS=12345678
USER_UPLOAD_RATE_LIMIT=10/min       # см. §4.5

# Postgres
POSTGRES_DSN=postgresql+asyncpg://buh:pwd@postgres:5432/buh
PG_POOL_BOT=10
PG_POOL_WORKER=5

# Redis
REDIS_URL=redis://redis:6379/0
FSM_TTL_SECONDS=86400               # 24 часа

# Gemini (Paid tier обязателен — см. §5.3)
GEMINI_API_KEY=AIza...
GEMINI_MODEL=gemini-2.5-flash
GEMINI_MAX_RPM=300                  # paid tier; aiolimiter в worker
GEMINI_MAX_TPM=1000000

# Yandex Disk (платный 100 ГБ — см. §6.1)
YADISK_TOKEN=AQAA...
YADISK_BASE_PATH=/BuhgalterBot
YADISK_QUOTA_WARN_PERCENT=80

# Worker
WORKER_CONCURRENCY=4                # одновременных задач в одном воркере
SCHEDULER_ENABLED=true              # только на ОДНОМ контейнере (см. §8.1)

# Backups (см. §11.4)
BACKUP_AGE_PASSPHRASE_FILE=/run/secrets/backup_passphrase

# Прочее
TZ=Europe/Minsk
LOG_LEVEL=INFO
```

---

## 10. Стратегия тестирования

| Уровень | Что покрывает | Инструмент |
|---|---|---|
| **Unit** | парсер ЭСЧФ XML, нормализация УНП и сумм, `match_checklist_item`, период-парсер, санитизация имён файлов | pytest, фикстуры с эталонами |
| **Repo-level (с БД)** | репозитории, генерация checklist_items, идемпотентность апдейтов | pytest + pytest-postgresql |
| **Service-level** | `YadiskService` — мок HTTP через `aioresponses`; `GeminiExtractor` — мок SDK | pytest-asyncio |
| **Bot handlers (FSM)** | загрузка, выбор месяца, админ-визарды | aiogram-tests или Bot-stub |
| **End-to-end (ручной чек-лист)** | реальные PDF/XML, экспорт ZIP, визуальная проверка XLSX | тестовый бот в Telegram + тестовый Я.Диск |

**Цель покрытия**: ядро (`core/`) — стремимся к 90%. Bot handlers — счастливые
пути и ключевые ошибки.

**Не тестируем в CI**: реальные вызовы Gemini/Yandex API. Под капотом —
мок-фабрики.

---

## 11. Деплой и операции

### 11.1 docker-compose.yml

```yaml
services:
  postgres:
    image: postgres:16
    env_file: .env
    volumes: [pg_data:/var/lib/postgresql/data]
    healthcheck: { test: ["CMD","pg_isready"], interval: 10s }

  redis:
    image: redis:7-alpine
    volumes: [redis_data:/data]

  bot:
    build: .
    command: python -m buhgalterbot.bot
    depends_on:
      postgres: { condition: service_healthy }
      redis:    { condition: service_started }
      migrate:  { condition: service_completed_successfully }
    env_file: .env
    restart: unless-stopped

  worker:
    build: .
    command: python -m buhgalterbot.worker
    environment:
      SCHEDULER_ENABLED: "true"          # ровно один контейнер с этим флагом
    depends_on:
      postgres: { condition: service_healthy }
      redis:    { condition: service_started }
      migrate:  { condition: service_completed_successfully }
    env_file: .env
    restart: unless-stopped

  migrate:
    build: .
    command: alembic upgrade head
    depends_on:
      postgres: { condition: service_healthy }
    env_file: .env
    restart: "no"

volumes: { pg_data: {}, redis_data: {} }
```

### 11.2 Шифрованный бэкап Postgres (хост-cron)

```cron
0 3 * * *  /opt/buhgalterbot/backup.sh
0 4 * * *  find /backups -mtime +30 -delete
```

`backup.sh`:
```sh
#!/bin/sh
set -euo pipefail
PASS=$(cat /etc/buhgalterbot/backup_passphrase)
docker exec buhg-postgres pg_dump -U buh buh \
  | gzip \
  | age -p -i <(echo "$PASS") \
  > /backups/buh_$(date +%F).sql.gz.age
```

Passphrase хранится отдельно от `.env` (другой файл, другие права). Пароль
выдаётся бухгалтеру в офлайне; копия — на бумаге в сейфе. Без пароля бэкап
бесполезен — это критично для compliance.

### 11.3 Логи

`structlog` → JSON в stdout → `docker logs`. Ротация — встроенная Docker
(`max-size: 100m, max-file: 5` в `daemon.json`). Опционально — `loki` или
`journald rotation`.

### 11.4 Healthcheck бота

- long-polling Telegram = неявный heartbeat;
- `restart: unless-stopped` поднимет упавший процесс;
- активный watchdog: каждые 5 мин bot пишет timestamp в `redis:health:bot`;
  cron на хосте читает и алертит, если timestamp >5 мин назад.

### 11.5 Bootstrap (первый запуск)

Чёткий порядок при развёртывании на свежем VPS:

1. **Установить Docker Compose**, склонировать репозиторий.
2. **Подготовить секреты**:
   - `BOT_TOKEN` — у [@BotFather](https://t.me/BotFather);
   - `GEMINI_API_KEY` — в Google AI Studio, **переключить проект на Paid tier**;
   - `YADISK_TOKEN` — оплатить Я.Диск 100 ГБ, запустить
     `python scripts/yadisk_oauth.py` локально, получить токен;
   - `BACKUP_PASSPHRASE` — сгенерировать случайную фразу, положить в
     `/etc/buhgalterbot/backup_passphrase` с правами 600, **записать в
     надёжное хранилище**.
3. **Создать `.env`** на основе `.env.example`. Указать `ADMIN_TG_IDS` —
   ваш Telegram ID (узнать у @userinfobot).
4. `docker compose up -d` — поднимаются все сервисы; `migrate` запускает
   alembic, который создаёт схему и сидит `document_types` (TTN1, TN2,
   ESCF_IN, ESCF_OUT, AKT_VR, INVOICE, OTHER).
5. **`python scripts/bootstrap.py`** (одноразово):
   - проверяет `BOT_TOKEN`, `GEMINI_API_KEY`, `YADISK_TOKEN`;
   - создаёт корневую папку на Я.Диске `/BuhgalterBot/`;
   - выводит ID админа из `ADMIN_TG_IDS` для проверки.
6. Открыть чат с ботом, `/start` → `/admin` → создать первую компанию,
   шаблоны чек-листа, расписание напоминаний.
7. Раздать ссылку на бота клиентам — они делают `/start`, появляются
   pending-запросы в `/admin → 👥 Пользователи` → админ привязывает.

### 11.6 Watchdog и алерты

В worker (рядом с reminders) cron-задача каждые 5 минут проверяет:

| Метрика | Источник | Порог алерта |
|---|---|---|
| Длина очереди arq | `redis LLEN arq:queue:default` | >100 заданий |
| Failed-документов за 24ч | `count documents WHERE extraction_status='failed' AND uploaded_at > now() - '24h'` | >10 |
| Я.Диск свободно | `yadisk.get_disk_info()` | <`(100 - YADISK_QUOTA_WARN_PERCENT)%` |
| Heartbeat бота | `redis GET health:bot` | старше 5 мин |
| Просроченные publish-ссылки | `count published_links WHERE expires_at < now() - '15min' AND unpublished_at IS NULL` | >0 |

Алерт — личным сообщением в чат админа от бота, с текстом и предложением
действий ("очистить очередь", "посмотреть failed-документы", и т.д.).

### 11.7 Ротация секретов

Каждый секрет имеет процедуру:

- **`BOT_TOKEN`**: новый токен у BotFather → `.env` → `docker compose up -d
  --no-deps bot`. Старые `tg_file_id` остаются валидны (привязаны к user-bot
  паре, а не к токену).
- **`GEMINI_API_KEY`**: revoke старого в AI Studio → новый → `.env` →
  `docker compose up -d --no-deps worker`.
- **`YADISK_TOKEN`** (срок ~1 год): `python scripts/yadisk_oauth.py` →
  `.env` → `docker compose up -d --no-deps bot worker`. Аутентификация
  inline в боте: при ошибке `UnauthorizedError` бот шлёт админу алерт
  "токен Я.Диска протух, выполните: …".
- **`BACKUP_PASSPHRASE`**: смена требует расшифровки старых бэкапов и
  перешифровки. Документируется отдельной runbook.

### 11.8 Политика миграций

- Каждая миграция реализует `upgrade()` **и** `downgrade()`.
- Перед prod: накатываем на staging-БД, восстановленную из последнего
  бэкапа prod (`age -d ... | gunzip | psql`). Запускаем тесты.
- Перед prod-миграцией — обязательный бэкап (`docker exec migrate ...
  backup.sh manual`).
- Деструктивные миграции (`DROP COLUMN`, `DROP TABLE`) — не выполняются
  автоматически; требуют ручного `alembic upgrade <rev>` после ревью.

---

## 12. Что вне MVP (Phase 2+)

- **Изменение периода документа** после загрузки (требует rematch чек-листа).
- Перепарковка документа с одной компании на другую.
- Архивация старых периодов в один ZIP при заполнении Я.Диска.
- Версионирование документа (загрузка исправленной версии).
- Выгрузка в 1С / API наружу.
- Уведомления админу о дублях по реквизитам (одинаковый номер+контрагент+дата
  в разных файлах) — сейчас дедуп только по содержимому.
- Web-UI / личный кабинет.
- Несколько Я.Дисков (по одному на компанию).
- Несколько админов и 2FA.
- Distributed rate-limiter для Gemini (нужен только при горизонтальном
  масштабировании worker).
- **Client-side шифрование файлов** перед загрузкой на Я.Диск (DEK в Postgres,
  KEK в .env / HSM).
- **Distributed tracing** (OpenTelemetry) — пока хватает structlog.
- ZIP-архив "выгрузить только то, чего не хватает у меня сейчас".
- Auto-archive `pending` пользователей через 30 дней.

---

## 13. Решения, явно зафиксированные в дизайне

| Решение | Альтернатива | Почему так |
|---|---|---|
| Один Я.Диск админа, **платный 100 ГБ** | Я.Диск на компанию или free 10 ГБ | Простота MVP; бухгалтер видит всё в одном месте; free-тариф не справится по объёму |
| **Gemini Paid tier** (не Free) | Free tier | Free использует данные для обучения — недопустимо для бух. документов клиентов |
| Период выбирает пользователь при загрузке | Извлекать из документа | Снимает риск ошибок Gemini с датами; **в MVP период не меняется** (rematch чек-листа дороже простоты) |
| Два уровня чек-листа (template + items) | Только templates с пересчётом на лету | Даёт историю: правки template на будущее не ломают чек-листы прошлых месяцев |
| Все экспорты — через публичную ссылку Я.Диска с TTL | Прямая отправка файла | Telegram bot API лимит 50 МБ; единый UX; ссылки логируются в `published_links` |
| Период в БД — DATE с днём=1 | Строка `'YYYY-MM'` | Работает с date-функциями Postgres из коробки |
| Native PDF в Gemini | Конвертация в изображения | Точнее, Gemini поддерживает PDF нативно |
| Bot + worker через Redis | Монолит | arq позволяет масштабировать обработку независимо; ретраи не блокируют чат |
| **Soft-delete для документов** | Hard-delete | Закон РБ требует хранения 5+ лет; hard-delete только через админ-purge с давностью |
| **Атомарный SQL-инкремент** `fulfilled_count` | Read-modify-write | Защита от lost-update при конкурентных загрузках |
| **Advisory lock + ON CONFLICT** для materialization | Простой INSERT | Защита от гонок при первом обращении к новому периоду |
| **Один scheduler-контейнер** (`SCHEDULER_ENABLED`) | Scheduler в каждом worker | Иначе N-кратные напоминания; дополнительный страховочный advisory lock в каждом job |
| **Дедуп через `tg_file_unique_id` + SHA-256** | Без дедупа | Защита от случайных повторных загрузок и удвоения счётчиков чек-листа |
| **FSM TTL = 24h** | Без TTL | Stale-состояния при возврате через дни путают пользователя |
| **Шифрованные бэкапы (`age`)** | gzip | PII внутри; пароль хранится отдельно от .env, копия в офлайне |
| **Per-user upload rate-limit** 10/min | Без ограничения | Защита от DoS и от переполнения Gemini RPM одним пользователем |

---

## 14. Архитектурный аудит — резюме (2026-05-08)

После первого варианта дизайна проведён системный аудит по 10 категориям
(concurrency, integrity, security/privacy, reliability, scale, UX edge cases,
operations, cost, vendor lock-in, compliance). Найдено **9 критических** и
**14 серьёзных** проблем. Все они закрыты в этом документе. Список ниже —
для трассируемости при ревью и реализации.

### Критические (закрыты)

| # | Проблема | Раздел с фиксом |
|---|---|---|
| C1 | Free Gemini обучается на наших данных | §5.3 — Paid tier обязателен |
| C2 | Я.Диск 10 ГБ free заполняется за 1-2 мес | §6.1 — платный 100 ГБ |
| C3 | Lost-update на `fulfilled_count` | §3.6, §5.5 — атомарный SQL |
| C4 | Гонка при materialization checklist_items | §3.6 — advisory lock + ON CONFLICT |
| C5 | Hard-delete нарушает закон о хранении первички 5+ лет | §3.5 — soft-delete + admin purge |
| C6 | Scheduler в нескольких воркерах = N напоминаний | §8.1 — `SCHEDULER_ENABLED` + advisory lock |
| C7 | Дубликаты раздувают счётчики чек-листа | §5.6.1 — дедуп по `tg_file_unique_id` и SHA-256 |
| C8 | Stale FSM-состояния | §4.5, §4.7 — TTL 24h в Redis |
| C9 | Worker пишет в удалённый юзером doc-row | §3.6 — `SELECT FOR UPDATE` + проверка |

### Серьёзные (закрыты)

| # | Проблема | Раздел с фиксом |
|---|---|---|
| H1 | Изменение периода требует rematch | §4.5, §12 — отложено в Phase 2 |
| H2 | Удаление контрагента ломает FK | §3.1 — `ON DELETE RESTRICT`, soft-archive |
| H3 | Публичные ссылки без аудита | §6.5 — таблица `published_links` + cron unpublish |
| H4 | RPM Gemini при горизонтальном масштабе | §11 — single worker container в MVP |
| H5 | Бэкапы без шифрования | §11.2 — `age`-шифрование, ключ в офлайне |
| H6 | Нет early-warning | §11.6 — watchdog с алертом в Telegram |
| H7 | Нет bootstrap-процедуры | §11.5 — пошаговый bootstrap |
| H8 | Ротация токенов недокументирована | §11.7 — runbook на каждый секрет |
| H9 | Поведение при отключении шаблона | §3.5, §3.6 — `pending` чистится, остальное сохраняется |
| H10 | Безопасность миграций | §11.8 — staging-rehearsal, обязательный downgrade |
| H11 | Порядок ответов на batch-загрузку | принято как ограничение MVP, имя файла на карточке |
| H12 | DoS массовой загрузкой | §4.5 — rate-limit 10/min |
| H13 | Файл удалён вручную с Я.Диска | §6.7 — еженедельная сверка, флаг `file_missing` |
| H14 | Fuzzy-match имён ОПФ-чувствителен | §5.5 — нормализация имён + `rapidfuzz` |

### Средние (применены частично)

Включены в спеку: `PG_POOL_*`, явная политика «PDF text-layer < 100 chars →
vision», `timestamptz` UTC + Europe/Minsk на границах, нормализация имён,
year-navigation в period-picker, документирован TTL/cleanup на pending-юзеров.

Отложено в Phase 2: client-side AES-шифрование файлов на Я.Диске; OpenTelemetry;
distributed rate-limiter Gemini.

### Compliance (зафиксировано как требование к развёртыванию)

- **DPA** между бухгалтером (контролёр данных) и его клиентами (субъекты данных)
  — юридический документ, технически вне scope бота. **Без DPA эксплуатация бота
  с клиентскими данными незаконна** в РБ.
- **Хранение паролей и токенов**: пароль шифрования бэкапов хранится в офлайне
  (бумага в сейфе), отдельно от `.env`. Без этого пароля бэкапы бесполезны —
  это критично для compliance, см. §11.2.
