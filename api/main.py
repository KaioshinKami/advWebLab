import asyncio
import logging
from contextlib import asynccontextmanager
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, FastAPI, Query, Request, Response, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import func, select, text

import ai
import counter
import services
import videos
from auth import AdminUser, CurrentUser, OptionalUser, SessionDep, authenticate, get_current_user
from config import settings
from db import engine
from graphql_api import router as graphql_router
from models import CourseEmbedding, Enrollment, Favorite, Review
from problem import install
from realtime import hub
from schemas import (
    AskIn,
    CompletedIn,
    CourseFields,
    CourseIn,
    CourseOut,
    EnrollmentIn,
    EnrollmentOut,
    LessonIn,
    ProgressOut,
    RecommendIn,
    RegisterIn,
    ReviewIn,
    StudentIn,
    StudentOut,
    Token,
    UserOut,
)
from security import create_access_token

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


@asynccontextmanager
async def lifespan(app):
    hub.loop = asyncio.get_running_loop()
    yield
    hub.loop = None


development = settings.env != "production"
app = FastAPI(
    title="Course Compass Final API",
    lifespan=lifespan,
    docs_url="/docs" if development else None,
    redoc_url="/redoc" if development else None,
    openapi_url="/openapi.json" if development else None,
)
install(app)
counter.install(app)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Content-Type", "Authorization", "Range"],
    expose_headers=["X-Total-Count", "X-SQL-Queries", "Content-Range", "Accept-Ranges"],
)

# All private routes inherit authentication. Every privilege/owner check remains
# in the service or dedicated dependency as well.
errors = {
    code: {"description": "Problem Details"}
    for code in (401, 403, 404, 405, 409, 413, 415, 416, 422, 429, 500, 502, 503)
}
public = APIRouter(responses=errors)
private = APIRouter(dependencies=[Depends(get_current_user)], responses=errors)


@public.get("/health", summary="Проверка приложения и базы", response_model=dict)
def health():
    with engine.connect() as db:
        db.execute(text("SELECT 1"))
    return {"status": "ok"}


def token_for(user):
    return Token(access_token=create_access_token(user.id), expires_in=settings.access_token_minutes * 60)


@public.post("/auth/register", status_code=201, response_model=Token, summary="Регистрация и автоматический вход")
def register(data: RegisterIn, db: SessionDep):
    return token_for(services.register(db, data))


@public.post("/auth/login", response_model=Token, summary="Вход по e-mail и паролю")
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: SessionDep):
    return token_for(authenticate(db, form.username, form.password))


@private.get("/me", response_model=UserOut, summary="Текущий пользователь")
def me(user: CurrentUser):
    return user


@public.get("/courses", response_model=list[CourseOut], summary="Каталог с фильтрами, сортировкой и пагинацией")
def courses(
    db: SessionDep,
    response: Response,
    level: Literal["beginner", "intermediate", "advanced"] | None = None,
    is_elective: bool | None = None,
    sort: Literal["popular", "title"] = "popular",
    q: str | None = Query(default=None, max_length=200),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    rows, total = services.course_rows(
        db, level=level, is_elective=is_elective, sort=sort, q=q, page=page, page_size=page_size
    )
    response.headers["X-Total-Count"] = str(total)
    return rows


@public.get("/courses/{course_id}", response_model=CourseOut, summary="Описание курса и публичные счётчики")
def course(course_id: str, db: SessionDep):
    return services.course_out(db, course_id)


@private.post("/courses/{course_id}/like", response_model=CourseOut, summary="Поставить лайк")
def like(course_id: str, db: SessionDep, user: CurrentUser):
    return services.like(db, course_id)


@private.post("/courses", response_model=CourseOut, status_code=201, summary="Создать курс (admin)")
def create_course(data: CourseIn, db: SessionDep, user: AdminUser):
    return services.save_course(db, data)


@private.put("/courses/{course_id}", response_model=CourseOut, summary="Изменить курс (admin)")
def edit_course(course_id: str, data: CourseFields, db: SessionDep, user: AdminUser):
    return services.save_course(db, data, course_id)


@private.delete("/courses/{course_id}", status_code=204, summary="Удалить курс без записей (admin)")
def remove_course(course_id: str, db: SessionDep, user: AdminUser):
    services.delete_course(db, course_id)


@private.post("/students", response_model=StudentOut, status_code=201, summary="Создать профиль студента (admin)")
def create_student(data: StudentIn, db: SessionDep, user: AdminUser):
    return services.student_create(db, data)


@private.get("/students/{student_id}", response_model=StudentOut, summary="Профиль студента (владелец/admin)")
def student(student_id: int, db: SessionDep, user: CurrentUser):
    return services.student_get(db, user, student_id)


@private.get(
    "/students/{student_id}/enrollments", response_model=list[EnrollmentOut], summary="Записи студента (владелец/admin)"
)
def student_enrollments(student_id: int, db: SessionDep, user: CurrentUser):
    return services.student_enrollments(db, user, student_id)


@private.get("/enrollments", response_model=list[EnrollmentOut], summary="Все записи (admin)")
def enrollments(db: SessionDep, user: AdminUser):
    return db.scalars(select(Enrollment).order_by(Enrollment.id)).all()


@private.post(
    "/enrollments", response_model=EnrollmentOut, status_code=201, summary="Записать себя или студента (admin) на курс"
)
def enroll(data: EnrollmentIn, db: SessionDep, user: CurrentUser):
    return services.enroll(db, user, data.course_id, data.student_id)


@private.delete("/enrollments/{enrollment_id}", status_code=204, summary="Отменить запись (владелец/admin)")
def cancel(enrollment_id: int, db: SessionDep, user: CurrentUser):
    services.cancel(db, user, enrollment_id)


@public.get(
    "/courses/{course_id}/lessons", response_model=list[dict], summary="Список уроков; черновики видит только admin"
)
def lessons(course_id: str, db: SessionDep, user: OptionalUser):
    return services.lesson_list(db, course_id, user)


@private.post(
    "/courses/{course_id}/lessons", response_model=dict, status_code=201, summary="Создать урок-черновик (admin)"
)
def create_lesson(course_id: str, data: LessonIn, db: SessionDep, user: AdminUser):
    return services.save_lesson(db, data, course_id=course_id)


@private.get("/lessons/{lesson_id}", response_model=dict, summary="Открыть доступный урок")
def lesson(lesson_id: int, db: SessionDep, user: CurrentUser):
    return services.lesson_out(services.lesson_get(db, lesson_id, user), detail=True)


@private.put("/lessons/{lesson_id}", response_model=dict, summary="Изменить урок (admin)")
def edit_lesson(lesson_id: int, data: LessonIn, db: SessionDep, user: AdminUser):
    return services.save_lesson(db, data, lesson_id=lesson_id)


@private.delete("/lessons/{lesson_id}", status_code=204, summary="Удалить урок и видео (admin)")
def remove_lesson(lesson_id: int, db: SessionDep, user: AdminUser):
    services.delete_lesson(db, lesson_id)


@private.put(
    "/lessons/{lesson_id}/video",
    response_model=dict,
    summary="Загрузить MP4/WebM потоком (admin)",
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                kind: {"schema": {"type": "string", "format": "binary"}} for kind in ("video/mp4", "video/webm")
            },
        }
    },
)
async def upload_video(lesson_id: int, request: Request, db: SessionDep, user: AdminUser):
    return await videos.upload(request, db, user, lesson_id)


@private.get(
    "/lessons/{lesson_id}/video",
    response_class=StreamingResponse,
    summary="Видео доступного урока с HTTP Range",
    responses={
        status: {
            "description": "Полный файл" if status == 200 else "Запрошенный диапазон байтов",
            "content": {
                kind: {"schema": {"type": "string", "format": "binary"}} for kind in ("video/mp4", "video/webm")
            },
            "headers": {
                "Accept-Ranges": {"schema": {"type": "string"}},
                "Content-Range": {"schema": {"type": "string"}},
            },
        }
        for status in (200, 206)
    },
    openapi_extra={
        "parameters": [
            {
                "name": "Range",
                "in": "header",
                "required": False,
                "description": "Например bytes=0-99, bytes=100- или bytes=-50",
                "schema": {"type": "string"},
            }
        ]
    },
)
def video(lesson_id: int, request: Request, db: SessionDep, user: CurrentUser):
    return videos.download(db, user, lesson_id, request.headers.get("range"))


@private.put(
    "/lessons/{lesson_id}/progress", response_model=ProgressOut, summary="Отметить или снять прохождение урока"
)
def set_progress(lesson_id: int, data: CompletedIn, db: SessionDep, user: CurrentUser):
    return services.progress_set(db, user, lesson_id, data.completed)


@private.get("/courses/{course_id}/progress", response_model=ProgressOut, summary="Мой прогресс по курсу")
def progress(course_id: str, db: SessionDep, user: CurrentUser):
    return services.progress_get(db, user, course_id)


@public.get("/stats/courses", response_model=list[dict], summary="Обезличенные счётчики записей")
def stats(db: SessionDep):
    return [
        {"courseId": cid, "enrolled": n}
        for cid, n in db.execute(select(Enrollment.course_id, func.count()).group_by(Enrollment.course_id))
    ]


@private.post("/ws/ticket", response_model=dict, summary="Одноразовый билет WebSocket на 30 секунд")
def ticket(user: CurrentUser):
    return hub.ticket(user.id)


@app.websocket("/ws")
async def websocket(ws: WebSocket):
    await hub.connect(ws)


@private.post("/ai/recommend", response_model=dict, summary="Рекомендации из доступного каталога")
def recommend(data: RecommendIn, db: SessionDep, user: CurrentUser):
    ai.rate_limit(user.id)
    return ai.recommend(db, user, data.interests)


@private.post("/ai/ask", response_model=dict, summary="Ответ по каталогу с источниками (RAG)")
def ask(data: AskIn, db: SessionDep, user: CurrentUser):
    ai.rate_limit(user.id)
    return ai.ask(db, data.question)


@private.get("/search", response_model=list[dict], summary="Поиск по близости эмбеддингов")
def search(
    db: SessionDep,
    user: CurrentUser,
    q: str = Query(min_length=2, max_length=200),
    limit: int = Query(default=5, ge=1, le=10),
):
    ai.rate_limit(user.id)
    return ai.search(db, q, limit)


@private.get("/favorites", response_model=list[CourseOut], summary="Моё избранное (student)")
def favorites(db: SessionDep, user: CurrentUser):
    services.require_student(user)
    ids = db.scalars(select(Favorite.course_id).where(Favorite.student_id == user.student_id)).all()
    return services.course_rows(db, ids)[0] if ids else []


@private.put("/courses/{course_id}/favorite", response_model=dict, summary="Добавить курс в своё избранное")
def favorite(course_id: str, db: SessionDep, user: CurrentUser):
    return services.favorite_set(db, user, course_id, True)


@private.delete("/courses/{course_id}/favorite", response_model=dict, summary="Убрать курс из своего избранного")
def unfavorite(course_id: str, db: SessionDep, user: CurrentUser):
    return services.favorite_set(db, user, course_id, False)


@public.get(
    "/courses/{course_id}/reviews", response_model=list[dict], summary="Опубликованные отзывы; admin видит скрытые"
)
def reviews(course_id: str, db: SessionDep, user: OptionalUser):
    services.get_course(db, course_id)
    stmt = select(Review).where(Review.course_id == course_id).order_by(Review.created_at.desc())
    if user is None or user.role != "admin":
        stmt = stmt.where(Review.hidden.is_(False))
    return [
        {
            "id": r.id,
            "rating": r.rating,
            "comment": r.comment,
            "hidden": r.hidden,
            "createdAt": r.created_at.isoformat(),
        }
        for r in db.scalars(stmt)
    ]


@private.post(
    "/courses/{course_id}/reviews", response_model=dict, status_code=201, summary="Написать отзыв (записанный student)"
)
def add_review(course_id: str, data: ReviewIn, db: SessionDep, user: CurrentUser):
    return services.review_add(db, user, course_id, data)


@private.delete("/reviews/{review_id}", status_code=204, summary="Скрыть отзыв (admin)")
def hide_review(review_id: int, db: SessionDep, user: AdminUser):
    services.review_hide(db, review_id)


@public.get("/courses/{course_id}/similar", response_model=list[dict], summary="Похожие курсы без обращения к OpenAI")
def similar(course_id: str, db: SessionDep, limit: int = Query(default=4, ge=1, le=10)):
    services.get_course(db, course_id)
    source = db.get(CourseEmbedding, course_id)
    if source is None:
        return []
    import math

    norm = math.sqrt(sum(v * v for v in source.embedding)) or 1
    result = []
    for row in db.scalars(
        select(CourseEmbedding).where(CourseEmbedding.course_id != course_id, CourseEmbedding.model == source.model)
    ):
        if len(row.embedding) != len(source.embedding):
            continue
        score = sum(a * b for a, b in zip(source.embedding, row.embedding)) / (
            norm * (math.sqrt(sum(v * v for v in row.embedding)) or 1)
        )
        result.append({"courseId": row.course_id, "score": round(score, 6)})
    return sorted(result, key=lambda r: (-r["score"], r["courseId"]))[:limit]


app.include_router(public)
app.include_router(private)
app.include_router(graphql_router, prefix="/graphql")
