# ML Credit Service

Полноценный сервис, в котором пользователи тратят кредиты на запросы к ML-моделям. На борту есть и «классическая» линейная модель из `scikit-learn`, и LLM через [OpenRouter](https://openrouter.ai). Вся внешняя обвязка — JWT, биллинг, асинхронная очередь, аналитика, мониторинг — собрана так, чтобы сервис можно было поднять одной командой.

## Что внутри

- **FastAPI + Swagger** на `/docs` со всеми ручками (auth, users, billing, predictions, admin).
- **PostgreSQL** + **Alembic**: миграции выполняются при старте контейнера API.
- **Redis + Celery**: предсказания исполняются в воркере, API не блокируется на длинных запросах к LLM.
- **scikit-learn**: модель `linear-classifier` работает на случайно сгенерированных весах (учить не нужно).
- **OpenRouter**: модель `openrouter-chat` — обёртка над `chat/completions` любого провайдера, доступного через OpenRouter.
- **Биллинг**: списания идут атомарно (`SELECT … FOR UPDATE`), при ошибке предсказания кредиты автоматически возвращаются.
- **Промокоды (Вариант А)**: одноразовая активация на пользователя, опциональный лимит активаций и срок действия.
- **Streamlit-дашборд**: личный кабинет, история транзакций и предсказаний, админка.
- **Prometheus + Grafana**: HTTP-метрики и преднастроенный дашборд.
- **Тесты на pytest** (юнит-тесты ядра + опциональные интеграционные).

## Быстрый старт

```bash
cp .env.example .env
# подставьте свой SECRET_KEY и (опционально) OPENROUTER_API_KEY
docker compose up --build
```

Что поднимется:

| Сервис      | URL                          | Назначение                              |
|-------------|------------------------------|-----------------------------------------|
| API         | http://localhost:8000/docs   | Swagger / OpenAPI                       |
| Streamlit   | http://localhost:8501        | Дашборд                                 |
| Grafana     | http://localhost:3000        | Логин `admin` / пароль `admin`          |
| Prometheus  | http://localhost:9090        | Сырые метрики                           |
| PostgreSQL  | localhost:5432               | Данные сервиса                          |
| Redis       | localhost:6379               | Брокер Celery                           |

При первом старте автоматически:

- применяются миграции (`alembic upgrade head`);
- создаётся администратор из `ADMIN_EMAIL` / `ADMIN_PASSWORD`;
- создаются две модели: `linear-classifier` (1 кр.) и `openrouter-chat` (5 кр.);
- создаётся промокод `WELCOME100` на 100 кредитов.

## Логика работы

1. Пользователь регистрируется на `/api/v1/auth/register` и получает стартовый бонус (`WELCOME_BONUS_CREDITS`).
2. Логинится через `/api/v1/auth/login` (тело `{email, password}`) → получает пару `access` / `refresh`.
3. Выбирает модель в `/api/v1/ml/models`, отправляет запрос на `/api/v1/ml/predictions` — кредиты сразу списываются, заявка ставится в очередь.
4. Celery-воркер исполняет предсказание. При ошибке кредиты автоматически возвращаются (`prediction_refund`).
5. Результат доступен по `/api/v1/ml/predictions/{id}`. Историю транзакций видно на `/api/v1/billing/transactions`.

Админ через Swagger или Streamlit может: создавать пользователей, выставлять им стартовый баланс, корректировать баланс, выпускать промокоды и подключать новые модели.

## Структура проекта

```
app/
├── api/                # FastAPI-роуты (auth, users, billing, predictions, admin)
├── core/               # security (JWT/bcrypt), общие исключения
├── ml/                 # реализация линейной модели и клиента OpenRouter
├── models/             # ORM-модели SQLAlchemy
├── schemas/            # Pydantic-схемы
├── services/           # бизнес-логика (auth, billing, promocodes, predictions)
├── tasks/              # задачи Celery
├── celery_app.py       # конфиг Celery
├── config.py           # настройки (Pydantic Settings)
├── database.py         # SQLAlchemy engine + session
├── main.py             # FastAPI app + middleware + Prometheus
└── seed.py             # авто-сидер данных при старте
alembic/                # миграции
streamlit_app/          # дашборд
prometheus/, grafana/   # конфиги мониторинга
tests/                  # pytest
```

## Эндпоинты по группам

### `auth`
- `POST /auth/register` — регистрация (стартовый бонус).
- `POST /auth/login` — выдаёт пару access/refresh токенов.
- `POST /auth/refresh` — обмен refresh-токена на новую пару.

### `users`
- `GET /users/me` / `PATCH /users/me` — профиль.

### `billing`
- `GET /billing/balance` — баланс.
- `GET /billing/transactions` — история (с пагинацией).
- `POST /billing/topup` — мок-пополнение (без реального шлюза).
- `POST /billing/redeem` — активация промокода.

### `ml`
- `GET /ml/models` — доступные модели.
- `POST /ml/predictions` — запуск предсказания (ставится в очередь, возвращает `pending`).
- `GET /ml/predictions` / `GET /ml/predictions/{id}` — история / статус.

### `admin` (только для роли `admin`)
- `GET/POST /admin/users`, `PATCH/DELETE /admin/users/{id}` — управление пользователями.
- `POST /admin/users/{id}/balance` — корректировка баланса.
- `GET/POST/PATCH /admin/models` — управление моделями.
- `GET/POST/DELETE /admin/promocodes` — управление промокодами.
- `GET /admin/stats` — сводка по сервису.

## Биллинг и промокоды

- Списание и начисление атомарны: пользователь блокируется через `SELECT ... FOR UPDATE`, баланс пересчитывается, и в одну транзакцию пишется запись в `transactions` со снимком `balance_after`.
- При неуспешном предсказании создаётся обратная транзакция типа `prediction_refund` — баланс восстанавливается.
- Промокод **«Вариант А»**:
  - можно сделать одноразовым на сервис (`max_redemptions=1`) или на пользователя (уникальный индекс `(promocode_id, user_id)`);
  - есть `valid_from` / `valid_until`;
  - при активации создаётся транзакция с типом `promocode`.

## Конфигурация

Всё в `.env`. Существенные переменные:

| Переменная                       | Назначение                                         |
|---------------------------------|----------------------------------------------------|
| `SECRET_KEY`                    | подпись JWT                                       |
| `ACCESS_TOKEN_EXPIRE_MINUTES`   | TTL access-токена                                 |
| `ADMIN_EMAIL` / `ADMIN_PASSWORD`| данные стартового админа                          |
| `ADMIN_INITIAL_BALANCE`         | стартовый баланс админа                           |
| `WELCOME_BONUS_CREDITS`         | бонус новому пользователю                         |
| `OPENROUTER_API_KEY`            | ключ OpenRouter (если пусто — LLM-модель упадёт)  |
| `OPENROUTER_DEFAULT_MODEL`      | модель по умолчанию (см. список на openrouter.ai) |

Секреты в репозиторий не кладём, только `.env.example`.

## Тесты

```bash
docker compose exec api pytest        # юнит-тесты (без БД)
PYTEST_INTEGRATION=1 docker compose exec api pytest  # + интеграционные
```

Покрываются: хеширование паролей, выпуск/декодирование JWT, валидация Pydantic-схем, инференс линейной модели, биллинг (через интеграционные тесты).

## Полезные команды

```bash
# Лог Celery-воркера
docker compose logs -f worker

# Применить миграции вручную
docker compose exec api alembic upgrade head

# Сгенерировать новую миграцию
docker compose exec api alembic revision --autogenerate -m "..."

# Зайти в psql
docker compose exec postgres psql -U mlservice
```

## Что можно улучшить дальше

- Перейти к Варианту Б/В (уровни, кэшбэк, реферальная программа).
- Добавить idempotency-key на платёжных эндпоинтах.
- Хранить веса линейной модели в S3/MinIO, грузить по slug-у.
- Добавить webhook’и о завершении предсказания.

---

Если нужен ключ к OpenRouter, его можно получить на [openrouter.ai/keys](https://openrouter.ai/keys) — даже бесплатных моделей более чем достаточно, чтобы прогнать сценарий end-to-end.
