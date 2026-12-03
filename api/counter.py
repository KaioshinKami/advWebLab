from contextvars import ContextVar

from sqlalchemy import event
from sqlalchemy.engine import Engine

current: ContextVar[list[int] | None] = ContextVar("sql_counter", default=None)


@event.listens_for(Engine, "before_cursor_execute")
def before_query(*args):
    box = current.get()
    if box is not None:
        box[0] += 1


def install(app):
    @app.middleware("http")
    async def count(request, call_next):
        box = [0]
        token = current.set(box)
        try:
            response = await call_next(request)
            response.headers["X-SQL-Queries"] = str(box[0])
            return response
        finally:
            current.reset(token)
