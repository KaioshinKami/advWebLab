import logging
from http import HTTPStatus

from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError, SQLAlchemyError
from starlette.exceptions import HTTPException

log = logging.getLogger("catalog")

PROBLEMS = {
    "UNAUTHENTICATED": (401, "Not authenticated"),
    "FORBIDDEN": (403, "Forbidden"),
    "COURSE_NOT_FOUND": (404, "Course not found"),
    "STUDENT_NOT_FOUND": (404, "Student not found"),
    "ENROLLMENT_NOT_FOUND": (404, "Enrollment not found"),
    "LESSON_NOT_FOUND": (404, "Lesson not found"),
    "VIDEO_NOT_FOUND": (404, "Video not found"),
    "REVIEW_NOT_FOUND": (404, "Review not found"),
    "EMAIL_TAKEN": (409, "Email already in use"),
    "COURSE_ID_TAKEN": (409, "Course id already in use"),
    "ALREADY_ENROLLED": (409, "Already enrolled"),
    "COURSE_HAS_ENROLLMENTS": (409, "Course has enrollments"),
    "REVIEW_EXISTS": (409, "Review already exists"),
    "INVALID_DATA": (422, "Invalid data"),
    "VIDEO_TOO_LARGE": (413, "Video too large"),
    "UNSUPPORTED_VIDEO_TYPE": (415, "Unsupported video type"),
    "RANGE_NOT_SATISFIABLE": (416, "Range not satisfiable"),
    "RATE_LIMITED": (429, "Rate limited"),
    "AI_UNAVAILABLE": (503, "AI unavailable"),
    "AI_BAD_RESPONSE": (502, "AI returned an invalid response"),
}


class ServiceError(Exception):
    def __init__(self, code, message=None, headers=None):
        self.code = code
        self.message = message or PROBLEMS[code][1]
        self.headers = headers or {}


def response(request, status, code, detail, headers=None, **extra):
    return JSONResponse(
        {
            "type": "https://example.com/problems/" + code.lower().replace("_", "-"),
            "title": HTTPStatus(status).phrase,
            "status": status,
            "detail": detail,
            "instance": request.url.path,
            **extra,
        },
        status_code=status,
        media_type="application/problem+json",
        headers=headers,
    )


def install(app):
    @app.exception_handler(ServiceError)
    async def service_error(request, exc):
        status, _ = PROBLEMS[exc.code]
        if status in (401, 403, 429):
            log.warning(
                "access_refused status=%s user=%s path=%s",
                status,
                getattr(request.state, "user_id", "anonymous"),
                request.url.path,
            )
        headers = {**exc.headers}
        if status == 401:
            headers["WWW-Authenticate"] = "Bearer"
        extra = {"errors": [{"field": "request", "message": exc.message}]} if status == 422 else {}
        return response(request, status, exc.code, exc.message, headers, **extra)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        errors = [
            {"field": ".".join(str(p) for p in e["loc"] if p not in ("body", "query")), "message": e["msg"]}
            for e in exc.errors()
        ]
        return response(request, 422, "VALIDATION_ERROR", "Проверьте поля запроса", errors=errors)

    @app.exception_handler(HTTPException)
    async def http_error(request, exc):
        return response(request, exc.status_code, "HTTP_" + str(exc.status_code), str(exc.detail), exc.headers)

    @app.exception_handler(OperationalError)
    async def database_error(request, exc):
        log.error("database_unavailable path=%s", request.url.path)
        return response(request, 503, "DATABASE_UNAVAILABLE", "База данных временно недоступна")

    @app.exception_handler(SQLAlchemyError)
    async def sql_error(request, exc):
        log.error("database_failure path=%s", request.url.path)
        return response(request, 500, "INTERNAL_ERROR", "Не удалось выполнить операцию")

    @app.exception_handler(Exception)
    async def unexpected_error(request, exc):
        log.error("unexpected_failure kind=%s path=%s", type(exc).__name__, request.url.path)
        return response(request, 500, "INTERNAL_ERROR", "Внутренняя ошибка сервера")
