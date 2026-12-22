# Архитектура и решения

## Потоки данных

```mermaid
flowchart TD
  Browser[Браузер: React Client Components] -->|public GET| REST[FastAPI REST]
  Browser -->|cookie session, same origin| Next[Next.js 16: Server Components / DAL / Actions / BFF]
  Next -->|Authorization Bearer, сервер-сервер| REST
  Next -->|один запрос Мои курсы| GQL[Strawberry GraphQL]
  REST --> Services[Общие services.py]
  GQL --> Services
  Services --> PG[(PostgreSQL 18)]
  REST -->|request.stream / Range| Disk[(videos volume)]
  REST -->|ticket 30 секунд| WS[WS Hub, один процесс]
  Browser -->|ticket без JWT| WS
  Services -->|после commit| WS
  REST --> AI[Mock / OpenAI SDK + Pydantic]
  AI --> PG
```

JWT15мин хранится только в серверной httpOnly cookie с Secure и SameSite=Lax. Для локальной разработки открывайте именно localhost: браузеры разрешают Secure-cookie на доверенном localhost; обычный HTTP-адрес в локальной сети не подходит. Страницы используют DAL и проверяют реального пользователя через API. Proxy только рано перенаправляет гостя и добавляет CSP. Авторизация в API остаётся обязательной даже при прямом вызове в обход сайта.

## Схема БД

```mermaid
erDiagram
  students ||--o| users : student_id
  students ||--o{ enrollments : student_id
  courses ||--o{ enrollments : course_id_RESTRICT
  courses ||--o{ lessons : course_id_CASCADE
  lessons ||--o{ lesson_progress : lesson_id_CASCADE
  students ||--o{ lesson_progress : student_id_CASCADE
  students ||--o{ favorites : student_id_CASCADE
  courses ||--o{ favorites : course_id_CASCADE
  students ||--o{ reviews : student_id_CASCADE
  courses ||--o{ reviews : course_id_CASCADE
  courses ||--o| course_embeddings : course_id_CASCADE
  lessons {
    int id PK
    string course_id FK
    int position
    string title
    string description
    int duration_seconds
    bool is_preview
    string video_key
    string video_type
    bigint video_size
  }
  lesson_progress {
    int student_id PK,FK
    int lesson_id PK,FK
    timestamp completed_at
  }
  reviews {
    int id PK
    int student_id FK
    string course_id FK
    int rating
    string comment
    bool hidden
  }
  favorites {
    int student_id PK,FK
    string course_id PK,FK
  }
  course_embeddings {
    string course_id PK,FK
    string model
    string content_hash
    float_array embedding
    timestamp updated_at
  }
```

`enrollments` имеет UNIQUE(course_id, student_id); `reviews` — UNIQUE(student_id, course_id); `favorites` и `lesson_progress` — составные PK. Поля видео либо все NULL (черновик), либо все заданы, размер положителен, тип mp4/webm. Порядок и длительность положительны. Имена ограничений — из naming_convention. Миграция 0001 создаёт схему, 0002 добавляет индекс фильтра `courses.is_elective` (API-06), `alembic check` проверяет отсутствие расхождения. `login_attempts` хранит временные попытки входа, `seed_state` предотвращает повторную запись демо-данных.

## Матрица доступа REST (дополняет таблицу 5.1)

Для каждого закрытого маршрута гость получает 401. Чужие объекты — 403 по одному правилу. Драфт урока скрыт 404 от любого не-admin. Методы, не перечисленные ниже, не предоставляются.

| Маршрут | Гость | Student | Admin |
|---|---|---|---|
| `GET /health`, `POST /auth/register`, `POST /auth/login` | Да | Да | Да |
| `GET /courses`, `/courses/{id}`, `/stats/courses` | Да | Да | Да |
| `GET /courses/{id}/lessons` | Только опубликованные публичные поля | Так же | Включая драфты и метаданные видео |
| `POST /courses/{id}/like` | 401 | Да | Да |
| `POST /courses`, `PUT/DELETE /courses/{id}` | 401 | 403 | Да; удалить с записями нельзя (409) |
| `GET /me` | 401 | Свой аккаунт | Свой аккаунт |
| `POST /students` | 401 | 403 | Да |
| `GET /students/{id}`, `/students/{id}/enrollments` | 401 | Только свой профиль | Любой |
| `GET /enrollments` | 401 | 403 | Да |
| `POST /enrollments` | 401 | studentId из токена, чужой 403 | Любой studentId |
| `DELETE /enrollments/{id}` | 401 | Своя запись | Любая |
| `POST /courses/{id}/lessons`, `PUT/DELETE /lessons/{id}`, `PUT /lessons/{id}/video` | 401 | 403 | Да |
| `GET /lessons/{id}`, `/lessons/{id}/video` | 401 | Превью или записан | Любой, видео драфта 404 |
| `PUT /lessons/{id}/progress` | 401 | Только записан | 403 |
| `GET /courses/{id}/progress` | 401 | Своё; без записи нули | Нули без student-профиля |
| `POST /ws/ticket`, `GET /search`, `POST /ai/recommend`, `/ai/ask` | 401 | Да | Да |
| **FX:** `GET /favorites`, `PUT/DELETE /courses/{id}/favorite` | 401 | Только свой список | 403 |
| **FX:** `GET /courses/{id}/reviews` | Опубликованные | Опубликованные | Все, включая скрытые |
| **FX:** `POST /courses/{id}/reviews` | 401 | Только записан, один отзыв | 403 |
| **FX:** `DELETE /reviews/{id}` | 401 | 403 | Скрыть |
| **FX:** `GET /courses/{id}/similar` | Да | Да | Да |

GraphQL транспорт публичный: `courses`, `course`, `lessons`, `lessonsCount`, `durationSeconds`, `enrolledCount` доступны всем. `me` требует входа. `students`, `enrollments`, `Course.enrollments` только admin; `student(id)`, `Student.email`, `Student.enrollments`, `Enrollment.progress` — владелец/admin на каждом пути. Email nullable. Мутации `enroll` и `likeCourse` вызывают те же сервисы; конфликты возвращаются в типизированных userErrors, отказы доступа — errors. Глубина <=5, aliases<=10, limit1..100; внутренние исключения маскируются.

## Почему выбрано именно так

1. **403 для чужого профиля/записи**: единое поведение легко проверить в REST и GraphQL. Альтернатива 404 уменьшает раскрытие существования ID, но ухудшает объяснение ошибки; 404 оставлен для драфтов и отсутствующих объектов.
2. **JWT в BFF/httpOnly cookie**: JavaScript не читает токен, видео идёт через тот же origin. Отвергнут localStorage и Bearer из браузера. Сервер ограничивает Origin мутаций; Next Actions сравнивает Origin с host/forwarded-host перед выполнением. SameSite дополняет, не заменяет эту проверку.
3. **Счётчик входа в PostgreSQL**: rolling15мин и pg_advisory_xact_lock на e-mail, поэтому два API не обходят лимит конкурентными запросами. Отвергнута память процесса для логина. Ограничение только по адресу позволяет атакующему временно блокировать чужой вход; для реального сервиса нужны дополнительные IP/device ограничения и мониторинг.
4. **WS-билет 30с, одноразовый**: API выдаёт билет по JWT через BFF, в URL WebSocket попадает только билет. JWT в query может сохраняться в history/proxy/access logs и живёт дольше. API не пишет URL/билеты в access log. Чужой Origin и повторный/просроченный билет отклоняются; лимит5соединений на пользователя, шестое4429; допустим только ping, <=1КиБ.
5. **Один процесс WebSocket**: in-memory hub и tickets достаточны для Compose. С двумя API клиенты разных процессов перестанут получать общую рассылку, а ticket может попасть не туда. Решение при масштабировании: Redis pub/sub + общее ticket-хранилище с атомарным GETDEL, либо PG LISTEN/NOTIFY для событий и общие одноразовые билеты. Sticky sessions частично помогают, но общей рассылки не заменяют.
6. **float[] в PostgreSQL**: в маленьком каталоге точная cosine similarity в Python проста и проверяема; отдельный векторный сервис не нужен. При большом каталоге — pgvector/HNSW. Hash(model/content) и reindex обновляют устаревшие векторы. Ошибка embeddings не откатывает уже сохранённый курс.
7. **Порог поиска0.10, 256измерений**: выбран на локальных запросах ниже. Нормализованный hashed bag-of-words с небольшим словарём соответствий даёт стабильную демонстрацию без API-ключа. Это ограниченная имитация семантики; live использует настоящую embedding-модель. При смене модели/размерности нужен reindex.
8. **Загрузка отдельным PUT**: тело читается request.stream после admin-проверки, лимит считается по байтам, тип — сигнатура. Multipart целого видео в Server Action отвергнут: ограничения размера и лишнее буферизование. BFF передаёт request.body с duplex half, Proxy исключает /api. Внешний reverse proxy тоже должен пропускать MAX_VIDEO_MB и достаточный таймаут.
9. **Локальные UUID-файлы и Range**: временный .part → atomic rename → commit БД → удаление старого. При отказе/обрыве новый файл удаляется; имя клиента игнорируется. 200/206/416 реализованы явно, BFF переносит Range/Content-Range/Content-Length и поток без arrayBuffer. VIDEO_DIR не static. Два API требуют общий файловый диск или объектное хранилище с такой же авторизацией/Range.
10. **Агрегаты и DataLoader**: каталог считает уроки, длительность, отзывы и записи агрегатами в одном SELECT (плюс COUNT для пагинации). My courses объединяет course/progress без N+1, <=6SQL независимо от1/5записей. Отвергнуты отдельные запросы на каждую карточку.
11. **Один бюджет AI-retry**: SDK max_retries=0, сервер всего2попытки разбора/бизнес-валидации, timeout20с, max_output_tokens1500. Ошибка провайдера503; неверный ответ после повтора502. Модели передаются только публичные поля, prompt хранится отдельно, пользовательский текст — отдельные данные. Комбинированный AI-limit10/мин in-memory подходит только для одного API; при масштабировании переносится в Redis/PG.
12. **Отзывы скрываются**: остаётся запись для модерации, но рейтинг и публичный список исключают hidden. Альтернатива hard-delete убрала бы контекст модерации. Тексты выводит React без dangerouslySetInnerHTML.
13. **Claude отдельно от эмбеддингов**: по запросу владельца добавлен `AI_PROVIDER=anthropic` с официальным SDK Anthropic и structured outputs (`messages.parse` + Pydantic). Системная инструкция передаётся отдельно от пользовательского JSON; схема, существование ID, один повтор, timeout20с и лимит10/мин сохраняются. OpenAI остаётся отдельным провайдером. Anthropic не предоставляет embedding-модель, поэтому для Claude явно выбран `EMBEDDING_PROVIDER=local`: те же локальные hash/bag-of-words-векторы без сетевых вызовов; в БД они по-прежнему помечены `mock-bow-<размерность>`. Это рабочий ограниченный поиск, но не полноценная семантика live-модели и не доказательство выполнения live embeddings из исходного ТЗ. При отдельном OpenAI-ключе можно выбрать `EMBEDDING_PROVIDER=openai` и пересчитать индекс. Подмена Claude-ответов mock при отказе провайдера отвергнута: пользователь получает503.

Проверенные запросы при seed-каталоге (mock): «питон» → Python Fundamentals0.5547 и FastAPI0.223607; «уязвимости» → Web Security0.730297; «контейнеры» → Docker0.707107; «защита аккаунтов» → Web Security0.730297; `zzzzzzzzunmatchedzzzzzzzz` → пусто. Первые три запроса отсутствуют буквальными словами в тексте найденных курсов. Словарь связывает их с python/security/docker; это честное объяснение mock, а не заявка на понимание произвольного языка.

## Границы и незакрытые внешние пункты

- Refresh/revocation и лимит один лайк на пользователя не входят в финальное ядро; logout удаляет cookie. Уже выданный JWT действителен до exp15мин. Старая лабораторная с другими бонусами не перенесена в финал автоматически.
- Один API/один диск; распределённая рассылка, CDN, production-масштабирование не реализованы.
- Файл проверяется по требуемой сигнатуре; полная ffprobe-проверка/транскодирование — отдельная невыбранная фишка.
- Live Claude включается серверным `ANTHROPIC_API_KEY`; фактические результаты проверки записываются в REQUIREMENTS.md. Ключ Claude не заменяет отдельный ключ для настоящих OpenAI embeddings; локальный поиск явно остаётся ограниченной имитацией семантики.
- Общий GitHub-репозиторий — KaioshinKami/advWebLab. Финал влит в main через PR #1, CI на main зелёный (22 декабря 2026), влитые PR есть у всех четырёх участников. Публичный адрес — <https://course-compass-web.vercel.app>; это отдельная версия для Vercel, отличия описаны в README. Задачи с исполнителями (GIT-02) требуют реальных действий команды и не объявлены выполненными.
- Зависимости проверяются pip-audit/npm audit перед сдачей; актуальный результат — в docs/REQUIREMENTS.md. Исключения high/critical не предполагаются.
