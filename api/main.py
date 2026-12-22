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
    AskOut,
    CompletedIn,
    CourseFields,
    CourseIn,
    CourseOut,
    CourseStatOut,
    EnrollmentIn,
    EnrollmentOut,
    FavoriteOut,
    HealthOut,
    LessonAdmin,
    LessonIn,
    LessonPublic,
    ProgressOut,
    RecommendIn,
    RecommendOut,
    RegisterIn,
    ReviewIn,
    ReviewListItem,
    ReviewOut,
    SearchHit,
    SimilarOut,
    StudentIn,
    StudentOut,
    TicketOut,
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
def problems(*codes):
    return {code: {"description": "Problem Details"} for code in codes}


public = APIRouter(responses=problems(500, 503))
private = APIRouter(dependencies=[Depends(get_current_user)], responses=problems(401, 500, 503))


@public.get("/health", summary="Проверка приложения и базы", response_model=HealthOut)
def health():
    with engine.connect() as db:
        db.execute(text("SELECT 1"))
    return {"status": "ok"}


def token_for(user):
    return Token(access_token=create_access_token(user.id), expires_in=settings.access_token_minutes * 60)


@public.post(
    "/auth/register",
    responses=problems(409, 422),
    status_code=201,
    response_model=Token,
    summary="Регистрация и автоматический вход",
)
def register(data: RegisterIn, db: SessionDep):
    return token_for(services.register(db, data))


@public.post("/auth/login", responses=problems(401, 422, 429), response_model=Token, summary="Вход по e-mail и паролю")
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: SessionDep):
    return token_for(authenticate(db, form.username, form.password))


@private.get("/me", response_model=UserOut, summary="Текущий пользователь")
def me(user: CurrentUser):
    return user


@public.get(
    "/courses",
    responses=problems(422),
    response_model=list[CourseOut],
    summary="Каталог с фильтрами, сортировкой и пагинацией",
)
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


@public.get(
    "/courses/{course_id}",
    responses=problems(404, 422),
    response_model=CourseOut,
    summary="Описание курса и публичные счётчики",
)
def course(course_id: str, db: SessionDep):
    return services.course_out(db, course_id)


@private.post(
    "/courses/{course_id}/like", responses=problems(404, 422), response_model=CourseOut, summary="Поставить лайк"
)
def like(course_id: str, db: SessionDep, user: CurrentUser):
    return services.like(db, course_id)


@private.post(
    "/courses",
    responses=problems(403, 409, 422),
    response_model=CourseOut,
    status_code=201,
    summary="Создать курс (admin)",
)
def create_course(data: CourseIn, db: SessionDep, user: AdminUser):
    return services.save_course(db, data)


@private.put(
    "/courses/{course_id}", responses=problems(403, 404, 422), response_model=CourseOut, summary="Изменить курс (admin)"
)
def edit_course(course_id: str, data: CourseFields, db: SessionDep, user: AdminUser):
    return services.save_course(db, data, course_id)


@private.delete(
    "/courses/{course_id}",
    responses=problems(403, 404, 409, 422),
    status_code=204,
    summary="Удалить курс без записей (admin)",
)
def remove_course(course_id: str, db: SessionDep, user: AdminUser):
    services.delete_course(db, course_id)


@private.post(
    "/students",
    responses=problems(403, 409, 422),
    response_model=StudentOut,
    status_code=201,
    summary="Создать профиль студента (admin)",
)
def create_student(data: StudentIn, db: SessionDep, user: AdminUser):
    return services.student_create(db, data)


@private.get(
    "/students/{student_id}",
    responses=problems(403, 404, 422),
    response_model=StudentOut,
    summary="Профиль студента (владелец/admin)",
)
def student(student_id: int, db: SessionDep, user: CurrentUser):
    return services.student_get(db, user, student_id)


@private.get(
    "/students/{student_id}/enrollments",
    responses=problems(403, 404, 422),
    response_model=list[EnrollmentOut],
    summary="Записи студента (владелец/admin)",
)
def student_enrollments(student_id: int, db: SessionDep, user: CurrentUser):
    return services.student_enrollments(db, user, student_id)


@private.get("/enrollments", responses=problems(403), response_model=list[EnrollmentOut], summary="Все записи (admin)")
def enrollments(db: SessionDep, user: AdminUser):
    return db.scalars(select(Enrollment).order_by(Enrollment.id)).all()


@private.post(
    "/enrollments",
    responses=problems(403, 404, 409, 422),
    response_model=EnrollmentOut,
    status_code=201,
    summary="Записать себя или студента (admin) на курс",
)
def enroll(data: EnrollmentIn, db: SessionDep, user: CurrentUser):
    return services.enroll(db, user, data.course_id, data.student_id)


@private.delete(
    "/enrollments/{enrollment_id}",
    responses=problems(403, 404, 422),
    status_code=204,
    summary="Отменить запись (владелец/admin)",
)
def cancel(enrollment_id: int, db: SessionDep, user: CurrentUser):
    services.cancel(db, user, enrollment_id)


@public.get(
    "/courses/{course_id}/lessons",
    responses=problems(401, 404, 422),
    response_model=list[LessonAdmin] | list[LessonPublic],
    summary="Список уроков; черновики видит только admin",
)
def lessons(course_id: str, db: SessionDep, user: OptionalUser):
    return services.lesson_list(db, course_id, user)


@private.post(
    "/courses/{course_id}/lessons",
    responses=problems(403, 404, 422),
    response_model=LessonAdmin,
    status_code=201,
    summary="Создать урок-черновик (admin)",
)
def create_lesson(course_id: str, data: LessonIn, db: SessionDep, user: AdminUser):
    return services.save_lesson(db, data, course_id=course_id)


@private.get(
    "/lessons/{lesson_id}",
    responses=problems(403, 404, 422),
    response_model=LessonAdmin,
    summary="Открыть доступный урок",
)
def lesson(lesson_id: int, db: SessionDep, user: CurrentUser):
    return services.lesson_out(services.lesson_get(db, lesson_id, user), detail=True)


@private.put(
    "/lessons/{lesson_id}",
    responses=problems(403, 404, 422),
    response_model=LessonAdmin,
    summary="Изменить урок (admin)",
)
def edit_lesson(lesson_id: int, data: LessonIn, db: SessionDep, user: AdminUser):
    return services.save_lesson(db, data, lesson_id=lesson_id)


@private.delete(
    "/lessons/{lesson_id}", responses=problems(403, 404, 422), status_code=204, summary="Удалить урок и видео (admin)"
)
def remove_lesson(lesson_id: int, db: SessionDep, user: AdminUser):
    services.delete_lesson(db, lesson_id)


@private.put(
    "/lessons/{lesson_id}/video",
    responses=problems(403, 404, 413, 415, 422),
    response_model=LessonAdmin,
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
    }
    | problems(403, 404, 416, 422),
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
    "/lessons/{lesson_id}/progress",
    responses=problems(403, 404, 422),
    response_model=ProgressOut,
    summary="Отметить или снять прохождение урока",
)
def set_progress(lesson_id: int, data: CompletedIn, db: SessionDep, user: CurrentUser):
    return services.progress_set(db, user, lesson_id, data.completed)


@private.get(
    "/courses/{course_id}/progress",
    responses=problems(404, 422),
    response_model=ProgressOut,
    summary="Мой прогресс по курсу",
)
def progress(course_id: str, db: SessionDep, user: CurrentUser):
    return services.progress_get(db, user, course_id)


@public.get("/stats/courses", response_model=list[CourseStatOut], summary="Обезличенные счётчики записей")
def stats(db: SessionDep):
    return [
        {"courseId": cid, "enrolled": n}
        for cid, n in db.execute(select(Enrollment.course_id, func.count()).group_by(Enrollment.course_id))
    ]


@private.post("/ws/ticket", response_model=TicketOut, summary="Одноразовый билет WebSocket на 30 секунд")
def ticket(user: CurrentUser):
    return hub.ticket(user.id)


@app.websocket("/ws")
async def websocket(ws: WebSocket):
    await hub.connect(ws)


@private.post(
    "/ai/recommend",
    responses=problems(422, 429, 502),
    response_model=RecommendOut,
    summary="Рекомендации из доступного каталога",
)
def recommend(data: RecommendIn, db: SessionDep, user: CurrentUser):
    ai.rate_limit(user.id)
    return ai.recommend(db, user, data.interests)


@private.post(
    "/ai/ask", responses=problems(422, 429, 502), response_model=AskOut, summary="Ответ по каталогу с источниками (RAG)"
)
def ask(data: AskIn, db: SessionDep, user: CurrentUser):
    ai.rate_limit(user.id)
    return ai.ask(db, data.question)


@private.get(
    "/search", responses=problems(422, 429), response_model=list[SearchHit], summary="Поиск по близости эмбеддингов"
)
def search(
    db: SessionDep,
    user: CurrentUser,
    q: str = Query(min_length=2, max_length=200),
    limit: int = Query(default=5, ge=1, le=10),
):
    ai.rate_limit(user.id)
    return ai.search(db, q, limit)


@private.get("/favorites", responses=problems(403), response_model=list[CourseOut], summary="Моё избранное (student)")
def favorites(db: SessionDep, user: CurrentUser):
    services.require_student(user)
    ids = db.scalars(select(Favorite.course_id).where(Favorite.student_id == user.student_id)).all()
    return services.course_rows(db, ids)[0] if ids else []


@private.put(
    "/courses/{course_id}/favorite",
    responses=problems(403, 404, 422),
    response_model=FavoriteOut,
    summary="Добавить курс в своё избранное",
)
def favorite(course_id: str, db: SessionDep, user: CurrentUser):
    return services.favorite_set(db, user, course_id, True)


@private.delete(
    "/courses/{course_id}/favorite",
    responses=problems(403, 404, 422),
    response_model=FavoriteOut,
    summary="Убрать курс из своего избранного",
)
def unfavorite(course_id: str, db: SessionDep, user: CurrentUser):
    return services.favorite_set(db, user, course_id, False)


@public.get(
    "/courses/{course_id}/reviews",
    responses=problems(401, 404, 422),
    response_model=list[ReviewListItem],
    summary="Опубликованные отзывы; admin видит скрытые",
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
    "/courses/{course_id}/reviews",
    responses=problems(403, 404, 409, 422),
    response_model=ReviewOut,
    status_code=201,
    summary="Написать отзыв (записанный student)",
)
def add_review(course_id: str, data: ReviewIn, db: SessionDep, user: CurrentUser):
    return services.review_add(db, user, course_id, data)


@private.delete(
    "/reviews/{review_id}", responses=problems(403, 404, 422), status_code=204, summary="Скрыть отзыв (admin)"
)
def hide_review(review_id: int, db: SessionDep, user: AdminUser):
    services.review_hide(db, review_id)


@public.get(
    "/courses/{course_id}/similar",
    responses=problems(404, 422),
    response_model=list[SimilarOut],
    summary="Похожие курсы без обращения к OpenAI",
)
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
