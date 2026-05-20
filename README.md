# Shop API — Домашнее задание 05

REST API онлайн-магазина (вариант 2, Ozon-like) с реализацией кеширования и rate limiting.

## Стек

- **FastAPI** — async REST API
- **PostgreSQL** — основная БД (SQLAlchemy async)
- **Redis** — кеш + rate limiting

## Запуск

```bash
docker compose up --build
```

API доступен на `http://localhost:8000`  
Swagger UI: `http://localhost:8000/docs`

## API Endpoints

### Users
| Метод | URL | Описание |
|---|---|---|
| POST | `/api/v1/users/` | Создание пользователя |
| GET | `/api/v1/users/by-login/{login}` | Поиск по логину (кеш 120с) |
| GET | `/api/v1/users/search?name=...` | Поиск по маске имени (кеш + rate limit) |

### Products
| Метод | URL | Описание |
|---|---|---|
| POST | `/api/v1/products/` | Создание товара |
| GET | `/api/v1/products/` | Список товаров (кеш 300с + rate limit) |
| GET | `/api/v1/products/{id}` | Товар по ID (кеш 60с) |
| PUT | `/api/v1/products/{id}` | Обновление товара (инвалидация кеша) |

### Cart
| Метод | URL | Описание |
|---|---|---|
| POST | `/api/v1/cart/{user_id}/items` | Добавить товар в корзину (rate limit) |
| GET | `/api/v1/cart/{user_id}` | Получить корзину (кеш 30с) |
| DELETE | `/api/v1/cart/{user_id}/items/{product_id}` | Удалить из корзины |

### Metrics
| Метод | URL | Описание |
|---|---|---|
| GET | `/api/v1/metrics/cache` | Статистика кеша (hit/miss rate) |
| GET | `/api/v1/metrics/redis-info` | Информация о Redis |

## Реализованные оптимизации

### Кеширование (Cache-Aside)
- Список товаров кешируется на 5 минут — самый hot path
- Профили пользователей — 2 минуты
- Корзина — 30 секунд (динамична)
- При изменении данных кеш инвалидируется явно

### Rate Limiting (Token Bucket, Redis Lua)
- Поиск пользователей: 30 req/min
- Список товаров: 60 req/min  
- Добавление в корзину: 20 req/min
- Ответ 429 с заголовками `X-RateLimit-*` и `Retry-After`

### Мониторинг
Эффективность кеша: `GET /api/v1/metrics/cache` → hit rate в %.

## Структура проекта

```
shop_api/
├── app/
│   ├── main.py              # FastAPI app, lifespan
│   ├── config.py            # Настройки (TTL, лимиты)
│   ├── database.py          # SQLAlchemy async engine
│   ├── redis_client.py      # Redis connection
│   ├── models/
│   │   ├── models.py        # ORM модели
│   │   └── schemas.py       # Pydantic схемы
│   ├── routers/
│   │   ├── users.py
│   │   ├── products.py
│   │   ├── cart.py
│   │   └── metrics.py
│   ├── services/
│   │   └── cache.py         # Cache-Aside helpers
│   └── middleware/
│       └── rate_limiter.py  # Token Bucket (Lua + Redis)
├── performance_design.md    # Стратегия кеширования и rate limiting
├── requirements.txt
├── Dockerfile
└── docker-compose.yaml
```
