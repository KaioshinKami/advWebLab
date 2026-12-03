# Course Compass — final project

[![CI](https://github.com/KaioshinKami/advWebLab/actions/workflows/ci.yml/badge.svg)](https://github.com/KaioshinKami/advWebLab/actions/workflows/ci.yml)

Каталог видеокурсов с регистрацией, записью на курсы, защищённым просмотром видео и личным прогрессом. REST и GraphQL используют общие правила доступа; WebSocket обновляет счётчики, а AI помогает искать курсы и отвечает по каталогу. Дополнительные функции: избранное, отзывы с рейтингом и похожие курсы (3 очка по FX-01).

## Запуск

Нужен запущенный Docker Desktop / Docker Engine с Compose. Из папки репозитория:

```bash
cp .env.example .env
docker compose up --build --wait
docker compose ps
```

Сайт: <http://localhost:3000>, API: <http://localhost:8000>, Swagger (development): <http://localhost:8000/docs>. В текущей рабочей копии `.env` использует **3001 / 8002**, чтобы не мешать лабораторным: <http://localhost:3001>, <http://localhost:8002/docs>. При смене портов одновременно меняйте `WEB_PORT`, `API_PORT`, `FRONTEND_ORIGIN`, `NEXT_PUBLIC_API_URL`, `NEXT_PUBLIC_WS_URL`, затем пересоберите web.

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

Для текущих портов: `python check_all.py --api http://localhost:8002 --web http://localhost:3001`. Поддерживаются `API_URL`, `WEB_URL`, `MAX_VIDEO_MB`. Скрипт создаёт свои уникальные аккаунты `check-…@example.test`, удаляет собственные курсы/видео, сохраняет JSON в `reports/checks.latest.json`; демо-данные не сбрасывает. Он проверяет >50 сценариев ядра и отрицательные сценарии каждой фишки. Тест истечения WS-билета занимает 30 секунд.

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

По умолчанию `AI_MODE=mock`: ключ, платные запросы и интернет для AI не нужны. Это детерминированный bag-of-words с русско-английскими соответствиями, а не языковая модель. Для live задайте серверные `AI_MODE=live`, `OPENAI_API_KEY`, `OPENAI_MODEL`, `OPENAI_EMBEDDING_MODEL`, затем пересоздайте API и выполните reindex. Размерность одинакова в обоих режимах. Отсутствие ключа не мешает запуску; запрос AI отвечает 503. Реальный платный live-вызов без предоставленного ключа не выполнялся.

## База в WebStorm

По умолчанию PostgreSQL не публикует порт. Для локального просмотра:

```bash
docker compose -f docker-compose.yml -f docker-compose.local.yml up -d --wait
```

Database → New → Data Source → PostgreSQL: host `127.0.0.1`, port `5434`, database `course_catalog`, user `catalog_app`, password — `POSTGRES_PASSWORD` из вашей `.env`. JDBC: `jdbc:postgresql://127.0.0.1:5434/course_catalog`. Порт привязан только к loopback. Таблицы: `users`, `students`, `courses`, `enrollments`, `lessons`, `lesson_progress`, `course_embeddings`, `favorites`, `reviews`, `login_attempts`, `seed_state`.

## CI и публичная ссылка

Общий репозиторий — [KaioshinKami/advWebLab](https://github.com/KaioshinKami/advWebLab). Ветка финальной реализации — `feat/final-project`; она переносит фронтенд в `web/` и добавляет API в тот же monorepo. Workflow `.github/workflows/ci.yml`: ruff, npm lint/build, Docker, проверка миграций, HTTP/WS-тесты. Значок выше показывает фактический статус GitHub; локальный успешный прогон не заменяет подтверждения зелёного main.

**Публичный HTTPS-адрес пока не настроен.** Для DEP-05 нужны выбранные домен/платформа с постоянными дисками и production-секреты. Готовые инструкции — [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md). Историю командных PR, чужие ревью и личное участие нельзя заменить сгенерированными записями; необходимые реальные действия перечислены в TEAM.md.
