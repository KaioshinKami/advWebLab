# Course Compass — final project

[![CI](https://github.com/KaioshinKami/advWebLab/actions/workflows/ci.yml/badge.svg)](https://github.com/KaioshinKami/advWebLab/actions/workflows/ci.yml)

**Публичный адрес:** <https://course-compass-web.vercel.app>

Каталог видеокурсов с регистрацией, записью на курсы, защищённым просмотром видео и личным прогрессом. REST и GraphQL используют общие правила доступа; WebSocket обновляет счётчики, а AI помогает искать курсы и отвечает по каталогу. Дополнительные функции: избранное, отзывы с рейтингом и похожие курсы (3 очка по FX-01).

## Запуск

Нужен запущенный Docker Desktop / Docker Engine с Compose. Из папки репозитория:

```bash
cp .env.example .env
docker compose up --build --wait
docker compose ps
```

Сайт: <http://localhost:3000>, API: <http://localhost:8000>, Swagger (development): <http://localhost:8000/docs>. Текущая локальная конфигурация использует эти же порты **3000 / 8000**. При смене портов одновременно меняйте `WEB_PORT`, `API_PORT`, `FRONTEND_ORIGIN`, `NEXT_PUBLIC_API_URL`, `NEXT_PUBLIC_WS_URL`, затем пересоберите web.

API при старте применяет Alembic и один раз создаёт демо-данные. PostgreSQL и видео хранятся в именованных томах. `docker compose down` сохраняет их; **`down -v` удаляет данные**. В development явное `SECRET_KEY=generate` создаёт случайный JWT-ключ в отдельном постоянном томе. Пустое или отсутствующее значение завершает запуск с ошибкой. В production нужен собственный ключ32+символа; режим generate запрещён.

## Локальные аккаунты

| Роль | E-mail | Пароль |
|---|---|---|
| admin | admin@example.com | admin-demo-password |
| student | aigerim@example.com | aigerim-demo-pass |
| student | daniyar@example.com | daniyar-demo-pass |
| student | asel@example.com | asel-demo-password |

Это публичные **локальные** демо-пароли, не секреты production. Aigerim уже записана на два курса, в Modern Frontend пройден один урок. Asel подходит для показа ограничения доступа до записи. 12 курсов, 8 профилей студентов, 9 коротких MP4 в трёх курсах. В каждом первый урок — превью для вошедших. Для защиты можно загрузить свой MP4/WebM вместо демонстрационного ролика.

## Проверка

```bash
python -m pip install httpx==0.28.1 websockets==17.4
python check_all.py
```

Для проверки используйте `AI_MODE=mock`. Нестандартные порты можно передать через `--api` и `--web`; также поддерживаются `API_URL`, `WEB_URL`, `MAX_VIDEO_MB`. Скрипт создаёт свои уникальные аккаунты `check-…@example.test`, удаляет собственные курсы/видео, сохраняет JSON в `reports/checks.latest.json`; демо-данные не сбрасывает. Он проверяет >50 сценариев ядра и отрицательные сценарии каждой фишки. Тест истечения WS-билета занимает 30 секунд.

```bash
ruff check api check_all.py
cd web
npm ci
npm run lint
npm run build
```

Проверка миграций внутри API: `docker compose exec api python bootstrap.py --check-migrations`. Пересчёт эмбеддингов: `docker compose exec api python bootstrap.py --reindex`. Проверка зависимостей: `pip-audit -r api/requirements.txt` и из `web` — `npm audit --omit=dev`.

## Структура

- `api/` — FastAPI, ORM, Alembic, REST/GraphQL, видео, AI, WebSocket.
- `web/` — Next.js App Router, Server Components, httpOnly-сессия, BFF, интерфейсы студента и администратора.
- `check_all.py` — независимые HTTP/WS-проверки.
- `docs/` — [архитектура](docs/ARCHITECTURE.md), [предложение проекта](docs/PROPOSAL.md), [защита за 7 минут](docs/DEMO.md), [использование AI](docs/AI_USE.md), [команда](docs/TEAM.md), [соответствие требованиям](docs/REQUIREMENTS.md), [публичный запуск](docs/DEPLOYMENT.md).

## AI

По умолчанию `AI_MODE=mock`: ключ, платные запросы и интернет для AI не нужны. Это детерминированный bag-of-words с русско-английскими соответствиями, а не языковая модель. `AI_PROVIDER=openai` сохраняет исходную интеграцию OpenAI; `AI_PROVIDER=anthropic` включает официальный Anthropic SDK для Claude. Ключи читает только API, они не передаются в браузер. Страница `/assistant` показывает фактические mode/provider/model ответа.

Для Claude добавьте в локальный `.env` (сам ключ в git не добавляется):

```dotenv
AI_MODE=live
AI_PROVIDER=anthropic
ANTHROPIC_API_KEY=<ваш серверный ключ>
ANTHROPIC_MODEL=claude-haiku-5-5
EMBEDDING_PROVIDER=local
```

После изменения пересоберите API и web: `docker compose up -d --build --wait api web`. Рекомендации и ответы RAG идут в Claude с проверкой схемы Pydantic, а не имитируются. У Anthropic нет собственной embedding-модели: `EMBEDDING_PROVIDER=local` использует прежние локальные векторы без дополнительных ключей. Это ограниченная имитация семантики, а не настоящие live-эмбеддинги. Для полноценных эмбеддингов можно отдельно задать `EMBEDDING_PROVIDER=openai`, `OPENAI_API_KEY`, `OPENAI_EMBEDDING_MODEL`, затем выполнить `docker compose exec api python bootstrap.py --reindex`. При `EMBEDDING_PROVIDER=auto` mock и Claude используют локальные векторы, OpenAI live — OpenAI embeddings. Отсутствие ключа не мешает запуску; обращение к соответствующей live-модели даёт понятный 503. `check_all.py` запускается в mock, чтобы тесты не зависели от сети и не тратили API-кредиты.

## База в WebStorm

По умолчанию PostgreSQL не публикует порт. Для локального просмотра:

```bash
docker compose -f docker-compose.yml -f docker-compose.local.yml up -d --wait
```

Database → New → Data Source → PostgreSQL: host `127.0.0.1`, port `5434`, database `course_catalog`, user `catalog_app`, password — `POSTGRES_PASSWORD` из вашей `.env`. JDBC: `jdbc:postgresql://127.0.0.1:5434/course_catalog`. Порт привязан только к loopback. Таблицы: `users`, `students`, `courses`, `enrollments`, `lessons`, `lesson_progress`, `course_embeddings`, `favorites`, `reviews`, `login_attempts`, `seed_state`.

## CI и публичная ссылка

Общий репозиторий — [KaioshinKami/advWebLab](https://github.com/KaioshinKami/advWebLab). Финальная реализация влита в `main` через [PR #1](https://github.com/KaioshinKami/advWebLab/pull/1): фронтенд перенесён в `web/`, API добавлен в тот же monorepo. Workflow `.github/workflows/ci.yml`: ruff, npm lint/build, Docker, проверка миграций, HTTP/WS-тесты. Значок выше показывает фактический статус GitHub; локальный успешный прогон не заменяет подтверждения зелёного main.

**Публичный адрес: <https://course-compass-web.vercel.app>**, API: <https://course-compass-api-mu.vercel.app> (production: `/docs`, `/redoc` и `/openapi.json` отвечают 404). Это версия для Vercel с базой PostgreSQL в Neon. У функций Vercel нет постоянного диска, поэтому демо-уроки используют одно встроенное видео, а загружаемые через админку видео до 4 МБ хранятся в базе. Полная версия с загрузкой до 50 МБ запускается через Docker, см. «Запуск»; инструкция для собственного сервера — [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md). Историю командных PR, чужие ревью и личное участие нельзя заменить сгенерированными записями; необходимые реальные действия перечислены в TEAM.md.
