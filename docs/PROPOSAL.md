# Предложение: Course Compass

Цель — превратить каталог лабораторных в приложение для обучения: студент выбирает курс, записывается, смотрит видео и отмечает прохождение; администратор управляет содержимым. Рабочие лабораторные сохранены в прежних папках, финальная версия объединена в этом monorepo.

## Выбранные фишки: 3 очка

| Фишка | Зачем | UI / API / БД / права |
|---|---|---|
| Избранное, 1 | Сохранить курс до записи | `/favorites`, кнопки в каталоге и курсе; `GET /favorites`, `PUT/DELETE /courses/{id}/favorite`; `favorites`, PK(student_id, course_id); только свой student |
| Отзывы и рейтинг, 1 | Сравнивать курсы и модерировать обратную связь | Страница курса, средняя оценка в каталоге; `GET/POST /courses/{id}/reviews`, `DELETE /reviews/{id}`; `reviews`, UNIQUE(student_id,course_id), CHECK rating1..5; читать все, писать записанный student, скрывать admin |
| Похожие курсы, 1 | Предложить следующий курс без новых платных вызовов | Блок на странице курса; `GET /courses/{id}/similar?limit=4`; использует `course_embeddings`, FK CASCADE; доступно всем |

Трёх очков достаточно по норме ТЗ для команды из четырёх; для троих норма — два. Другие варианты из таблицы 5.10 не объявляются выполненными.

## Архитектура

```mermaid
flowchart LR
  B[Браузер] -->|HTML, формы, cookie| N[Next.js: DAL / Server Actions / BFF]
  B -->|только публичное чтение| A[FastAPI REST + GraphQL]
  N -->|серверный Bearer JWT| A
  B -->|одноразовый WS ticket| W[WebSocket]
  A --> D[(PostgreSQL 18)]
  A --> V[(videos volume)]
  A --> M[Mock / OpenAI SDK]
```

```mermaid
erDiagram
  STUDENT ||--o| USER : account
  STUDENT ||--o{ ENROLLMENT : enrolls
  COURSE ||--o{ ENROLLMENT : has
  COURSE ||--o{ LESSON : contains
  STUDENT ||--o{ LESSON_PROGRESS : completes
  LESSON ||--o{ LESSON_PROGRESS : progress
  COURSE ||--o| COURSE_EMBEDDING : indexed
  STUDENT ||--o{ FAVORITE : saves
  COURSE ||--o{ FAVORITE : saved
  STUDENT ||--o{ REVIEW : writes
  COURSE ||--o{ REVIEW : receives
```

## План этапов и риски

| Недели по ТЗ | Роль | Результат |
|---|---|---|
| 10 | API / безопасность | Регистрация, JWT, права, Problem Details, тесты |
| 11 | API / инфраструктура + UI | Docker, миграции, каталог, курс, загрузка видео |
| 12 | UI + API | Плеер, прогресс, WebSocket, каркас трёх фишек |
| 13 | AI + QA | Mock/live рекомендации, проверки схемы и лимита |
| 14 | AI + UI + QA | Поиск, RAG, готовые фишки, доступность, документация |
| 15 | Все реальные участники | PR-review, публичный HTTPS, репетиция защиты |

Это план распределения по ролям, **не утверждение о выполненной работе конкретных людей**. Имена и фактические PR заполняются в TEAM.md.

Риски: для двух API нужны общая рассылка/билеты и общий диск; внешняя AI-модель может ошибаться или быть недоступна; прокси может ограничивать размер видео; хостинг без постоянного диска потеряет файлы. На защите mock работает офлайн, размер файла ограничен и проверяется по содержимому, видео и БД лежат в постоянных томах. Для production сохраняются отдельные секреты и отключаются демо-аккаунты.
