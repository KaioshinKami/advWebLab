# Соответствие ТЗ и подтверждённые проверки

Источник — предоставленное «Техническое задание FINAL PROJECT». Ниже разделены написанный код, выполненная проверка и внешние пункты, требующие реальных действий команды. Выбраны три фишки на3очка для четырёх участников; остальные строки вариантов5.10 не являются обязательным списком всех бонусов.

## Реализация

| Группа | Что сделано | Основные файлы / проверка |
|---|---|---|
| FR-01–02 | REST-каталог, фильтры/пагинация, серверная первая страница, курс, лайк, запись/отмена, guest-next | web/app/courses, components/Catalog.tsx, CourseActions.tsx; check_all.py |
| FR-03–04 | Транзакционная регистрация User+Student, lower-email, Argon2, вход/выход, Secure/httpOnly cookie, safe next, защита DAL, закрытие auth-страниц после входа | api/auth.py, security.py, services.py; web/lib/dal.ts, session.ts, next-path.ts; формы login/register/account |
| FR-05–06 | Мои курсы одним GraphQL с датой/прогрессом, отмена с подтверждением, owner/admin | web/app/my-courses, api/graphql_api.py, services.py; SQL1vs5<=6 |
| FR-07–08 | Admin CRUD в таблице/форме, неизменный slug,409при записях, каскадное удаление; идемпотентный seed12курсов/8студентов/9видео | web/components/AdminCourses.tsx; api/models.py, seed_data.py |
| VID-01–03, SEC-14 | Уроки-драфты, metadata DTO, UUID/temp/atomic upload, проверка сигнатуры и размера, авторизация до body, очистка при ошибке/обрыве | api/videos.py, models.py, services.py; видеоMP4/WebM |
| VID-04–05 | Защищённая выдача видео, Range200/206/416, превью/запись/admin, idempotent progress и nextLessonId | api/videos.py, services.py; HTTP проверки |
| VID-06–07 | Потоковый BFF upload/download, Range headers, таблица уроков и формы, file/pending/error, плеер с prev/next и «Пройден» | web/app/api/catalog/[...path]/route.ts, AdminLessons.tsx, LessonPlayer.tsx |
| UI-01–05 | loading/error/retry/empty/not-found, подписанные поля и ошибки, strictTS, адаптивность, формы помощника | web/app, web/components; build/lint и Lighthouse |
| API-01–03 | Problem Details,422errors, пагинация/X-Total-Count, Alembic upgrade/check | api/problem.py, schemas.py, alembic |
| API-04–06 | Общие сервисы REST/GQL, агрегаты/DataLoader, FK/UNIQUE/CHECK/индексы | api/services.py, graphql_api.py, models.py |
| SEC-01–04 | Проверки ролей/владельца, Argon2id, password15..128, login5/15мин вPG+lock, параметризованный SQL | api/auth.py, security.py, services.py; негативные проверки и SQL injection |
| SEC-05–10 | React escaping, nonceCSP, SameSite/Origin/safeNext, exactCORS, глубина/aliases/limitGQL, секреты толькоENV | web/proxy.ts, BFF, api/graphql_api.py; HTTP/GQL+gitleaks |
| SEC-11–13 | Production без docs/introspection/demo-логинов, безопасный503приDB-down, dependency audits | проверка на отдельной production-test базе, audits |
| RT-01–04 | Все5типов событий после commit,30сone-use ticket, origin, ping/pong,1008/4429, reconnect1..30с иRESTrefetch | api/realtime.py, web/components/LiveCounters.tsx; дваWS-клиента |
| AI-01–04 | Mock по умолчанию, liveSDK, отдельные prompts, Pydantic+IDвалидация, один retry,20с/1500tokens,10/min combined | api/ai.py, prompts; mock+контролируемые проверки отказов live |
| AI-05–07 | PGembeddings model/hash, reindex, cosine threshold0.10, поиск иRAG до4источников, no-hitфиксированныйответ | api/ai.py, reindex.py; check_all.py и3семантических примера вDEMO.md |
| FX-01–02 | Избранное1, отзывы/рейтинг1, похожие курсы1; UI+API+БД+отрицательные тесты | PROPOSAL.md, models.py, services.py, main.py, компоненты |
| DEP-01–04 | Три сервиса, PG18, non-root multi-stage, healthchecks, standalone, volumes и safe.env.example | Dockerfiles, docker-compose.yml; пустая база иdown/up |
| QA-01–04 | Независимый скрипт httpx+websockets, явный PUBLIC, уникальные собственные данные,396проверок | check_all.py, reports/checks.latest.json |
| QA-05 | Workflow сruff/npm/Docker/Alembic/check_all наPR/main | .github/workflows/ci.yml; статус GitHub проверяется отдельно |
| DOC-01–05 | README, PROPOSAL, ARCHITECTURE, DEMO, AI_USE, TEAM, deployment/config, source-use disclosure | docs/; имена предоставлены пользователем |

Успешные рекомендации всегда содержат1..5элементов. Если доступных не записанных курсов вообще нет, сервер возвращает понятный422 вместо недействительного ответа с пустым массивом. Live без ключа возвращает503 даже при пустом каталоге.

## Фактическая проверка локальной реализации

- Последний полный прогон: **396 of396 as expected**, код0. Предыдущая версия тестов дважды прошла391/391, в том числе на полностью пустых отдельных томах и MAX_VIDEO_MB=2, как вCI. Проверены401/403/404/405/409/413/415/416/422/429 и Problem Details.
- СвежаяPG18: upgradehead успешен, Alembiccheck не находит изменений. После down/up в тестовом стеке те же12курсов,9уроков,9видео,4записи, сумма лайков78. Демо повторно не добавляются.
- При остановленнойБД `/health` и `/courses` дают безопасный503; после старта снова200. Текущая база лабораторных не использовалась.
- Проверка production и контролируемых отказов live:17успешных утверждений. Docs/redoc/openapi404, introspection закрыта, все4demo-входа401, ENVadminвходит. Отсутствующий ключ503, курс сохраняется при сбоеembeddings, неверныеAI-IDдают502после ровно2попыток. Платные реальные вызовы с действующим ключом **не выполнялись**.
- BFF принимает11МиБ потоком и возвращает200; намеренно оборванная замена оставляет прежнее видео. После тестов только9seed-видео и0`.part`.
- Lighthouse Accessibility: **100/100** на `/courses`, `/courses/modern-frontend`, `/login`. JSONсводка — `docs/evidence/verification.json`.
- В браузере проверены вход, истечение реальной сессии и возврат наnext, мои курсы, Play/перемотка, отметка/снятие «Пройден», избранное, поиск, adminсоздание курса и урока. Снимки — `docs/evidence/*.jpg`.
- Автоматизированный выбор файла через диалог браузера не завершился из-за сбоя инструмента управления браузером. Сам upload/BFF, тип/размер/обрыв/права/Range проверены HTTP; на защите выполнить filechooser-шаг вручную поDEMO.md.
- pip-audit: известных уязвимостей нет. npm audit--omit=dev:0уязвимостей (включая high/critical). Next обновлён до16.5.0. Gitleaks существующей истории:17коммитов,0утечек; новые изменения сканируются перед коммитом.

## Открытые внешние требования

| Пункт | Что осталось |
|---|---|
| DEP-05, публичная частьDOC-01 | Нужны выбранный сервер/домен с постоянными дисками и production-секреты. Caddy/Compose и инструкция подготовлены; localhost не считается публичным HTTPS |
| QA-05 вmain | Дождаться реального зелёного Actions наPR, затем пройти чужое ревью/merge. Локальные результаты не означают зелёныйmain |
| GIT-01/02 | Одобрение реального другого участника, защитаmain, личные PR по этапам и задачи с исполнителями. Историяmain на момент проверки содержит только KaioshinKami; чужие ревью/коммиты не подделывались |
| TEAM | Четыре имени внесены; предложенные области нужно подтвердить внутри команды и связать с настоящими GitHub-аккаунтами/PR |
| Live AI | Для демонстрации успешного платного вызова нужен действующий серверный ключ владельца; локальная защита работает вmock |

Рабочая копия: `course-catalog-team`, origin — существующий `KaioshinKami/advWebLab`, ветка `feat/final-project`. Исходные папки лабораторных `advWebLab` и `coursre-catalog-api` сохранены отдельно с их прежними незакоммиченными изменениями.

Реальный PR: https://github.com/KaioshinKami/advWebLab/pull/1. Успешный полный GitHub-прогон базовой финальной реализации: https://github.com/KaioshinKami/advWebLab/actions/runs/47181140265. Актуальную проверку последнего коммита смотрите в Checks этого PR; после ревью и merge нужно отдельно подтвердить зелёный main.
