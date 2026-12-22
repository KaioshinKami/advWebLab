import hashlib
import json
import logging
import math
import re
import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path

from anthropic import APIConnectionError as AnthropicConnectionError
from anthropic import APIStatusError as AnthropicStatusError
from openai import APIConnectionError as OpenAIConnectionError
from openai import APIStatusError as OpenAIStatusError
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from config import settings
from models import Course, CourseEmbedding, Enrollment
from problem import ServiceError

log = logging.getLogger("catalog")
_requests = defaultdict(deque)
_lock = threading.Lock()
ALIASES = {
    "защита": "security",
    "безопасность": "security",
    "аккаунтов": "security",
    "уязвимости": "security",
    "данных": "database",
    "базы": "database",
    "хранение": "database",
    "sql": "database",
    "postgresql": "database",
    "сайты": "frontend",
    "интерфейсы": "frontend",
    "интерфейс": "frontend",
    "react": "frontend",
    "next": "frontend",
    "сервер": "backend",
    "серверный": "backend",
    "python": "python",
    "питон": "python",
    "нейросети": "ai",
    "искусственный": "ai",
    "интеллект": "ai",
    "llm": "ai",
    "контейнеры": "docker",
    "контейнеризация": "docker",
    "тестирование": "testing",
}


def rate_limit(user_id):
    now = time.monotonic()
    with _lock:
        values = _requests[user_id]
        while values and values[0] <= now - 60:
            values.popleft()
        if len(values) >= 10:
            raise ServiceError("RATE_LIMITED", headers={"Retry-After": str(max(1, math.ceil(60 - now + values[0])))})
        values.append(now)


def mock_vector(value):
    vector = [0.0] * settings.embedding_dimensions
    for word in re.findall(r"[\w]+", value.lower(), flags=re.UNICODE):
        word = ALIASES.get(word, word)
        index = int.from_bytes(hashlib.sha256(word.encode()).digest()[:8], "big") % len(vector)
        vector[index] += 1
    norm = math.sqrt(sum(v * v for v in vector)) or 1
    return [v / norm for v in vector]


def sdk():
    if not settings.openai_api_key:
        raise ServiceError("AI_UNAVAILABLE", "Для live-режима настройте OPENAI_API_KEY на сервере")
    from openai import OpenAI

    return OpenAI(api_key=settings.openai_api_key, timeout=20, max_retries=0)


def anthropic_sdk():
    if not settings.anthropic_api_key:
        raise ServiceError("AI_UNAVAILABLE", "Для Claude настройте ANTHROPIC_API_KEY на сервере")
    from anthropic import Anthropic

    return Anthropic(api_key=settings.anthropic_api_key, timeout=20, max_retries=0)


def require_chat_key():
    if settings.ai_mode != "live":
        return
    if settings.ai_provider == "anthropic":
        if not settings.anthropic_api_key:
            raise ServiceError("AI_UNAVAILABLE", "Для Claude настройте ANTHROPIC_API_KEY на сервере")
    elif not settings.openai_api_key:
        raise ServiceError("AI_UNAVAILABLE", "Для live-режима настройте OPENAI_API_KEY на сервере")


def response_info():
    if settings.ai_mode == "mock":
        return {"mode": "mock", "provider": "mock", "model": "mock-deterministic"}
    model = settings.anthropic_model if settings.ai_provider == "anthropic" else settings.openai_model
    return {"mode": "live", "provider": settings.ai_provider, "model": model}


def local_embeddings():
    # Claude has no embedding API. Its default retrieval remains explicitly local;
    # EMBEDDING_PROVIDER=openai opts into separate real embeddings with its own key.
    return (
        settings.ai_mode == "mock"
        or settings.embedding_provider == "local"
        or (settings.embedding_provider == "auto" and settings.ai_provider == "anthropic")
    )


def vector(value):
    if local_embeddings():
        return mock_vector(value)
    try:
        return (
            sdk()
            .embeddings.create(
                model=settings.openai_embedding_model, input=value, dimensions=settings.embedding_dimensions
            )
            .data[0]
            .embedding
        )
    except ServiceError:
        raise
    except Exception:
        raise ServiceError("AI_UNAVAILABLE", "Сервис AI временно недоступен") from None


def embedding_model():
    return (
        f"mock-bow-{settings.embedding_dimensions}" if local_embeddings() else settings.openai_embedding_model
    )


def update_embedding(db, course):
    content = f"{course.title}\n{course.description}\n{course.level}"
    digest = hashlib.sha256(content.encode()).hexdigest()
    try:
        values = {
            "course_id": course.id,
            "model": embedding_model(),
            "content_hash": digest,
            "embedding": vector(content),
            "updated_at": datetime.now(timezone.utc),
        }
        db.execute(
            insert(CourseEmbedding)
            .values(**values)
            .on_conflict_do_update(index_elements=[CourseEmbedding.course_id], set_=values)
        )
        db.commit()
    except Exception:
        db.rollback()
        log.warning("embedding_update_failed course=%s model=%s", course.id, embedding_model())


def reindex(db):
    rows = db.execute(
        select(Course, CourseEmbedding).outerjoin(CourseEmbedding, CourseEmbedding.course_id == Course.id)
    ).all()
    changed = 0
    for course, emb in rows:
        content = f"{course.title}\n{course.description}\n{course.level}"
        if (
            emb is None
            or emb.model != embedding_model()
            or len(emb.embedding) != settings.embedding_dimensions
            or emb.content_hash != hashlib.sha256(content.encode()).hexdigest()
        ):
            update_embedding(db, course)
            changed += 1
    return changed


def search(db, query, limit=5, exclude=None, threshold=None):
    query_vector = vector(query)
    model = embedding_model()
    rows = db.execute(
        select(Course.id, Course.title, CourseEmbedding.embedding)
        .join(CourseEmbedding, CourseEmbedding.course_id == Course.id)
        .where(CourseEmbedding.model == model)
    ).all()
    hits = []
    for course_id, title, emb in rows:
        if course_id in (exclude or set()) or len(emb) != len(query_vector):
            continue
        norm = math.sqrt(sum(v * v for v in emb)) or 1
        score = sum(a * b for a, b in zip(query_vector, emb)) / norm
        if score >= (settings.search_min_score if threshold is None else threshold):
            hits.append({"courseId": course_id, "title": title, "score": round(score, 6)})
    return sorted(hits, key=lambda row: (-row["score"], row["courseId"]))[:limit]


class Recommendation(BaseModel):
    courseId: str
    reason: str = Field(min_length=1, max_length=300)


class Recommendations(BaseModel):
    recommendations: list[Recommendation] = Field(min_length=1, max_length=5)


class Answer(BaseModel):
    answer: str = Field(min_length=1, max_length=3000)
    sources: list[str]


def model_response(schema, prompt_file, data, validate=None):
    instructions = (Path(__file__).parent / "prompts" / prompt_file).read_text()
    claude = settings.ai_provider == "anthropic"
    client = anthropic_sdk() if claude else sdk()
    model = settings.anthropic_model if claude else settings.openai_model

    for attempt in range(2):
        started = time.monotonic()
        try:
            if claude:
                result = client.messages.parse(
                    model=model,
                    max_tokens=1500,
                    system=instructions,
                    messages=[{"role": "user", "content": json.dumps(data, ensure_ascii=False)}],
                    output_format=schema,
                )
                parsed = result.parsed_output
                tokens = result.usage.input_tokens + result.usage.output_tokens
            else:
                result = client.responses.parse(
                    model=model,
                    input=[
                        {"role": "system", "content": instructions},
                        {"role": "user", "content": json.dumps(data, ensure_ascii=False)},
                    ],
                    text_format=schema,
                    max_output_tokens=1500,
                )
                parsed = result.output_parsed
                tokens = getattr(result.usage, "total_tokens", 0)
            log.info(
                "ai_call provider=%s model=%s duration_ms=%d tokens=%s",
                settings.ai_provider,
                model,
                int((time.monotonic() - started) * 1000),
                tokens,
            )
            if parsed is not None:
                if validate is not None:
                    validate(parsed)
                return parsed
        except (AnthropicConnectionError, AnthropicStatusError, OpenAIConnectionError, OpenAIStatusError):
            raise ServiceError("AI_UNAVAILABLE", "Сервис AI временно недоступен") from None
        except Exception:
            # Parse/business validation may retry once. Never log provider errors,
            # prompts, API keys, or request payloads.
            pass
        if attempt:
            raise ServiceError("AI_BAD_RESPONSE")
    raise ServiceError("AI_BAD_RESPONSE")


def recommend(db, user, interests):
    require_chat_key()
    excluded = set(db.scalars(select(Enrollment.course_id).where(Enrollment.student_id == user.student_id)))
    courses = db.scalars(select(Course).where(Course.id.not_in(excluded)).order_by(Course.id)).all()
    if not courses:
        raise ServiceError(
            "INVALID_DATA", "Нет доступных курсов для рекомендаций: вы уже записаны на все курсы каталога"
        )
    public = [
        {key: getattr(course, key) for key in ("id", "title", "description", "credits", "level")} for course in courses
    ]
    if settings.ai_mode == "mock":
        scores = {row["courseId"]: row["score"] for row in search(db, interests, 10, exclude=excluded, threshold=0)}
        ranked = sorted(public, key=lambda row: (-scores.get(row["id"], 0), row["id"]))[:5]
        items = [
            {"courseId": c["id"], "reason": f"Подходит по интересам: {c['title']}. Уровень: {c['level']}."}
            for c in ranked
        ]
    else:

        def validate(result):
            ids = [r.courseId for r in result.recommendations]
            if len(set(ids)) != len(ids) or not set(ids) <= {c.id for c in courses}:
                raise ValueError("Invalid recommendation IDs")

        # Parsing and business validation share ONE retry budget (two calls total).
        result = model_response(Recommendations, "advisor.md", {"interests": interests, "courses": public}, validate)
        items = [r.model_dump() for r in result.recommendations]
    return {"recommendations": items, **response_info()}


def ask(db, question):
    require_chat_key()
    hits = search(db, question, 4)
    if not hits:
        return {"answer": "В каталоге нет подходящих курсов", "sources": [], **response_info()}
    if settings.ai_mode == "mock":
        answer = (
            "По вашему вопросу в каталоге есть: "
            + "; ".join(row["title"] for row in hits)
            + ". Откройте курс, чтобы увидеть программу и уроки."
        )
    else:
        courses = db.scalars(select(Course).where(Course.id.in_([h["courseId"] for h in hits]))).all()
        context = [
            {key: getattr(c, key) for key in ("id", "title", "description", "credits", "level")} for c in courses
        ]

        result = model_response(Answer, "catalog.md", {"question": question, "courses": context})
        answer = result.answer
        # AI-07: discard invented source IDs. Retrieval hits remain the authority;
        # model sources cannot add courses or duplicate them in the response.
        hits = [h for h in hits if h["courseId"] in result.sources]
    return {"answer": answer, "sources": hits, **response_info()}
