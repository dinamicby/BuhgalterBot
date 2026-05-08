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
└── UNIQUE(company_id, unp)

checklist_templates           -- правила формирования чек-листа на каждый месяц
├── id (PK)
├── company_id (FK)
├── kind                      -- specific | count
├── document_type_id (FK)
├── counterparty_id (FK, nullable)   -- обязателен для kind=specific
├── min_count (int, default 1)       -- для kind=count
├── description               -- "акт от арендодателя"
├── active (bool)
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
└── notes (text)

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
```

### 3.2 Ключевые индексы

- `documents (company_id, period)` — самый частый запрос (отчёт за месяц)
- `documents (company_id, counterparty_unp, period)` — поиск по контрагенту
- `documents (extraction_status)` где `extraction_status IN ('pending','manual','failed')` — для очереди ручной обработки
- `checklist_items (company_id, period)`
- `user_company (user_id)` и `(company_id)`

### 3.3 Двухуровневый чек-лист

- `checklist_templates` описывают правило ("каждый месяц от Поставщика А — ТТН-1").
  Заводятся один раз.
- `checklist_items` — материализованный список на конкретный месяц. Генерируется
  лениво при первом запросе чек-листа за период из активных templates.

Это даёт историю: правка template на будущее не ломает чек-листы прошлых месяцев.

### 3.4 Период

Период хранится как `DATE` с днём=1. "Апрель 2026" = `2026-04-01`. Удобно для
работы с date-функциями Postgres (`date_trunc`, `BETWEEN`).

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

Триггер — отправка файла в чат:

```
1. Пользователь шлёт файл.
2. Бот: "Файл принят. К какому месяцу отнести?"
   [ Апрель 2026 (текущий) ]
   [ Март 2026 ] [ Февраль 2026 ]
   [ 📅 Другой месяц… ]
   [ ❌ Отмена ]
3. (если у юзера >1 компании) "К какой компании?"
   [ Ромашка ] [ Лютик ]
4. "✓ Принято. Обрабатываю…" → enqueue process_document(doc_id)
5. После обработки — карточка с реквизитами либо "⚠ Не удалось распознать,
   проверьте вручную".
```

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

aiogram 3 встроенный FSM, storage в Redis. Ключевые состояния:

- `Upload.choosing_period`, `Upload.choosing_company`, `Upload.editing_field`
- `Admin.AddCompany.*` — визард создания компании
- `Admin.AddTemplate.*` — визард шаблона
- `Admin.LinkUser.*` — привязка пользователя
- `Admin.Reminders.*` — настройка расписания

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

**Модель**: `gemini-2.5-flash` (бесплатный тир: ~15 RPM, ~1500 RPD).
Параметризовано в `.env`.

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

```python
def match_checklist_item(doc, period_items):
    # 1. specific: совпадение типа + контрагента (по UNP, fallback fuzzy по name)
    for item in period_items:
        if item.kind == "specific" and item.document_type_id == doc.doc_type_id:
            if (item.counterparty.unp == doc.counterparty_unp
                or fuzz.ratio(item.counterparty.name, doc.counterparty_name) > 90):
                return item
    # 2. count: совпадение типа (с учётом направления)
    for item in period_items:
        if item.kind == "count" and item.document_type_id == doc.doc_type_id:
            return item
    return None
```

Если совпало — `documents.matched_checklist_item_id` ставится,
`checklist_items.fulfilled_count++`, статус пересчитывается (`fulfilled` если
`fulfilled_count >= min_count`, иначе `partial`).

### 5.6 Обработка ошибок

| Случай | Поведение |
|---|---|
| `confidence < 0.7` | `extraction_status=manual`, юзеру карточка с пометкой "⚠ Проверьте реквизиты" |
| Невалидный JSON / Gemini 5xx | arq retry: 3 попытки с бэкоффом 1s/5s/30s. Если все провалились — `failed` |
| Превышен RPM | reschedule через 30s |
| `doc_type=OTHER` | `done`, на чек-лист не сопоставляем, юзер может указать тип вручную |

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

### 6.1 Авторизация

Один долгоживущий OAuth-токен админа. Хранится в `.env`:

```
YADISK_TOKEN=AQAA...
YADISK_BASE_PATH=/BuhgalterBot
```

Получение — одноразовый скрипт `scripts/yadisk_oauth.py`. При запуске бот делает
`yadisk.check_token()`, при протухании — алерт админу в Telegram.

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
- Файлы >20 МБ или `tg_file_id` истёк — `yadisk.publish()` → шлём публичную
  ссылку. Cron-задача очищает публичные ссылки старше 1 часа.

### 6.5 Генерация ZIP

Worker-задача `generate_zip(company_id, period)`:

1. Создаёт `/tmp/export_<uuid>/` локально.
2. Стримит каждый файл с Я.Диска через `yadisk.stream()` → пишет в zip
   (`zipfile.ZIP_STORED` — оригиналы уже сжаты).
3. Генерирует `summary.xlsx` (см. §7) → кладёт в zip.
4. Загружает zip на `/BuhgalterBot/<slug>/_exports/<period>_<timestamp>.zip`.
5. `yadisk.publish()` → шлёт админу публичную ссылку.
6. Удаляет локальный tmp.

Старые экспорты (>7 дней) чистятся cron-задачей.

**Почему всегда через ссылку, а не отправка файла**: лимит Telegram bot API на
отправку — 50 МБ. Реальные экспорты легко превышают. Единый UX для всех размеров.

### 6.6 Лимиты и квота

Бесплатный Я.Диск = 10 ГБ — узкое место (200 PDF/мес × 5 МБ × 5 компаний = 5 ГБ/мес).

- При запуске и раз в сутки — `yadisk.get_disk_info()` → лог + предупреждение
  админу при заполнении >`YADISK_QUOTA_WARN_PERCENT` (дефолт 80).
- В `/admin → ⚙️ Настройки → 💾 Хранилище` — занято/свободно по компаниям.
- При исчерпании — статус документа `failed`, юзеру: "❌ Не хватает места.
  Свяжитесь с администратором" + алерт админу.
- Архивация старых периодов (Phase 2): месяцы старше N (дефолт 12) собираются в
  один ZIP в `/_archive/`, оригиналы удаляются.

### 6.7 Идемпотентность

При arq retry:

- `yadisk.exists()` на финальном пути — если файл уже там, идём сразу к экстракции
  из локального tmp.
- `doc_id` в имени файла гарантирует уникальность; повторный upload в
  `_unprocessed/` перетирает безопасно.

### 6.8 Обработка ошибок Я.Диска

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

Внутри процесса `worker`, через `APScheduler` (AsyncIOScheduler). Один cron-job
ежечасно:

```python
@scheduler.scheduled_job('cron', minute=0)
async def reminders_tick():
    now = datetime.now(MINSK_TZ)
    schedules = await reminders_repo.fetch_due(day=now.day, hour=now.hour)
    for s in schedules:
        await reminders.send_for_company(s.company_id, period=previous_month(now))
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

# Postgres
POSTGRES_DSN=postgresql+asyncpg://buh:pwd@postgres:5432/buh

# Redis
REDIS_URL=redis://redis:6379/0

# Gemini
GEMINI_API_KEY=AIza...
GEMINI_MODEL=gemini-2.5-flash
GEMINI_MAX_RPM=15

# Yandex Disk
YADISK_TOKEN=AQAA...
YADISK_BASE_PATH=/BuhgalterBot
YADISK_QUOTA_WARN_PERCENT=80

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
    env_file: .env
    restart: unless-stopped

  worker:
    build: .
    command: python -m buhgalterbot.worker
    depends_on:
      postgres: { condition: service_healthy }
      redis:    { condition: service_started }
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

### 11.2 Бэкап Postgres (хост-cron)

```cron
0 3 * * *  docker exec buhg-postgres pg_dump -U buh buh | gzip > /backups/buh_$(date +\%F).sql.gz
0 4 * * *  find /backups -mtime +30 -delete
```

### 11.3 Логи

`structlog` → JSON в stdout → `docker logs`. Опционально — `loki` или
`journald rotation`.

### 11.4 Healthcheck бота

- long-polling Telegram = неявный heartbeat;
- `restart: unless-stopped` поднимет упавший процесс;
- активный watchdog: каждые 5 мин bot пишет timestamp в `redis:health:bot`;
  cron на хосте читает и алертит, если timestamp >5 мин назад.

---

## 12. Что вне MVP (Phase 2+)

- Перепарковка документа с одной компании на другую (сейчас — удалить + перезалить).
- Архивация старых периодов в один ZIP при заполнении Я.Диска.
- Версионирование документа (загрузка исправленной версии).
- Выгрузка в 1С / API наружу.
- Уведомления админу о подозрительных дублях (одинаковый номер + контрагент + дата).
- Web-UI / личный кабинет.
- Несколько Я.Дисков (по одному на компанию).
- Несколько админов.
- ZIP-архив "выгрузить только то, чего не хватает у меня сейчас".

---

## 13. Решения, явно зафиксированные в дизайне

| Решение | Альтернатива | Почему так |
|---|---|---|
| Один Я.Диск админа | Я.Диск на компанию | Простота MVP, бухгалтер видит всё в одном месте, может работать через веб-UI Я.Диска параллельно с ботом |
| Период выбирает пользователь при загрузке | Извлекать из документа | Снимает риск ошибок Gemini с датами, упрощает MVP, юзер всегда знает к какому отчётному месяцу относит |
| Два уровня чек-листа (template + items) | Только templates с пересчётом на лету | Даёт историю: правки template на будущее не ломают чек-листы прошлых месяцев |
| Все экспорты — через публичную ссылку Я.Диска | Прямая отправка файла | Telegram bot API лимит 50 МБ; единый UX независимо от размера |
| Период в БД — DATE с днём=1 | Строка `'YYYY-MM'` | Работает с date-функциями Postgres из коробки |
| Native PDF в Gemini | Конвертация в изображения | Бесплатно, точнее (Gemini поддерживает PDF нативно) |
| Single-process bot + worker, общающиеся через Redis | Монолит | arq позволяет масштабировать обработку независимо от приёма сообщений; ретраи Gemini/Я.Диска не блокируют чат |
