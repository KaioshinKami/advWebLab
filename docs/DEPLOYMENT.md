# Публичный HTTPS (DEP-05)

Публичный адрес — <https://course-compass-web.vercel.app>: отдельная версия для Vercel, отличия описаны в README. Ниже готовая конфигурация полной версии для собственного Linux-сервера; на внешней платформе она не запускалась.

## Нужные ресурсы

Docker Engine + Compose, постоянный диск для PostgreSQL и видео, DNS-имена приложения и API с A/AAAA на сервер. Открыты80/443, PostgreSQL наружу не открывается. В основной compose API/web привязаны к127.0.0.1; Caddy принимает публичный трафик и проксирует внутри сети Compose. Не подключайте docker-compose.local.yml на публичном сервере.

## Окружение

Скопировать `.env.example` в `.env` **на сервере**, затем настроить:

```dotenv
ENV=production
PUBLIC_APP_HOST=courses.your-domain.example
PUBLIC_API_HOST=api.your-domain.example
FRONTEND_ORIGIN=https://courses.your-domain.example
NEXT_PUBLIC_API_URL=https://api.your-domain.example
NEXT_PUBLIC_WS_URL=wss://api.your-domain.example/ws
GRAPHQL_INTROSPECTION=false
AI_MODE=mock
```

Домены `.example` — заполнители; замените реальными своими. `SECRET_KEY` — случайные32+символа из менеджера секретов/`secrets.token_urlsafe(48)`. `POSTGRES_PASSWORD` — отдельный сильный пароль; тот же пароль указать в DATABASE_URL (спецсимволы URL-кодировать). ADMIN_EMAIL и ADMIN_PASSWORD — свои, пароль15–128символов, не совпадает с демонстрационным. Секреты не отправляются в git, NEXT_PUBLIC, Docker build args или снимки экрана. Серверный DATABASE_URL остаётся с hostname `db`, а API_URL для Next — `http://api:8000`.

```bash
docker compose -f docker-compose.yml -f docker-compose.production.yml up --build --wait -d
docker compose -f docker-compose.yml -f docker-compose.production.yml ps
```

Caddy получает сертификаты автоматически после корректного DNS. Смена NEXT_PUBLIC_* требует пересборки web. У Caddy нет малого лимита тела, загрузка идёт потоком; другой внешний балансировщик должен разрешать файл MAX_VIDEO_MB и достаточный таймаут.

Production автоматически создаёт только заданного администратора. На чистой production-базе нет демо-аккаунтов/курсов; добавьте свои курсы и видео через админку. При переводе локальной базы в production seed удаляет только известные демо-аккаунты с совпадающими демо-хешами; автоматический перенос учебной БД на публичный сервер не рекомендуется. Вход с публичными паролями из README должен дать401.

## Приёмка после развёртывания

- HTTPS на приложении и API, HSTS на HTML; CSP nonce, media-src self, cookie Secure/httpOnly/SameSiteLax.
- `/docs`, `/redoc`, `/openapi.json` API дают404; introspection GraphQL отклоняется. Обычный публичный GraphQL-каталог остаётся доступен.
- Своя регистрация, вход/выход, запись, чтение личного курса, Range206, adminupload, событие между двумя окнами.
- БД/видео на месте после `down`/`up`; НЕ применять down-v к рабочим данным.
- Нет опубликованного PG-порта. Снимки/логи не содержат секретов.
- Добавить действительные URL в README и демонстрацию. check_all.py рассчитан на development и не должен обходить production-ограничение OpenAPI.

## Резервная копия и эксплуатация

PG: `docker compose exec -T db pg_dump -U catalog_app course_catalog > backup.sql` (используйте свои имя БД/пользователя). Видео копируются отдельно из тома; для согласованного снимка остановите запись. Резервные копии содержат персональные данные и хеши: хранить вне публичного каталога, доступ ограничить владельцем. Проверить восстановление на отдельной базе. Для двух экземпляров API сначала реализовать общее ticket-хранилище, pub/sub, общий AI-rate-limit и общий видеодиск, как описано в ARCHITECTURE.md.
