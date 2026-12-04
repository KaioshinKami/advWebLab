"""Idempotent local demo data; production creates only the configured admin."""

import shutil
import uuid
from pathlib import Path

from sqlalchemy import select

from ai import reindex
from config import settings
from db import SessionLocal
from models import Course, Enrollment, Lesson, LessonProgress, SeedState, Student, User
from security import password_hash

DEMO_USERS = [
    ("admin@example.com", "Администратор", "admin-demo-password", "admin"),
    ("aigerim@example.com", "Aigerim Sadykova", "aigerim-demo-pass", "student"),
    ("daniyar@example.com", "Daniyar Bekov", "daniyar-demo-pass", "student"),
    ("asel@example.com", "Asel Omarova", "asel-demo-password", "student"),
]
COURSES = [
    (
        "modern-frontend",
        "Modern Frontend: React & Next.js",
        "Интерфейсы сайтов: React, Next.js, компоненты и доступность. Frontend web applications.",
        "intermediate",
        False,
    ),
    (
        "backend-fastapi",
        "Backend Foundations: FastAPI",
        "Серверные приложения на Python, REST API, FastAPI и проверка данных. Backend APIs.",
        "intermediate",
        False,
    ),
    (
        "databases-postgresql",
        "Relational Databases: PostgreSQL",
        "Хранение данных, SQL, PostgreSQL, индексы и транзакции. Database design.",
        "intermediate",
        False,
    ),
    (
        "api-design",
        "API Design: REST vs GraphQL",
        "Проектирование REST и GraphQL интерфейсов, схемы и версионирование API.",
        "beginner",
        True,
    ),
    (
        "web-security",
        "Web Security Essentials",
        "Защита аккаунтов, JWT, XSS, CSRF и SQL-инъекции. Security for web applications.",
        "advanced",
        False,
    ),
    (
        "ai-integration",
        "AI and LLM Integration",
        "Нейросети в приложениях, AI, эмбеддинги, RAG и проверка ответов моделей.",
        "intermediate",
        True,
    ),
    (
        "docker-devops",
        "Docker and DevOps",
        "Контейнеризация, Docker Compose, CI/CD и развёртывание приложений.",
        "beginner",
        True,
    ),
    (
        "python-basics",
        "Python Fundamentals",
        "Python: функции, коллекции, классы и автоматизация повседневных задач.",
        "beginner",
        False,
    ),
    (
        "typescript",
        "TypeScript for Reliable Interfaces",
        "Типобезопасные frontend интерфейсы, TypeScript, React и формы.",
        "intermediate",
        False,
    ),
    (
        "automated-testing",
        "Automated API Testing",
        "Тестирование API: pytest, httpx, граничные случаи и regression testing.",
        "intermediate",
        True,
    ),
    (
        "advanced-sql",
        "Advanced SQL and Performance",
        "Database performance: SQL, оконные функции, индексы и оптимизация запросов.",
        "advanced",
        True,
    ),
    (
        "accessible-web",
        "Accessible Web Design",
        "Доступные frontend сайты: семантика HTML, фокус, клавиатура и адаптивность.",
        "beginner",
        True,
    ),
]


def seed():
    settings.video_dir.mkdir(parents=True, exist_ok=True)
    with SessionLocal() as db:
        if settings.env == "production":
            if not settings.admin_email or not 15 <= len(settings.admin_password) <= 128:
                raise RuntimeError("Production requires ADMIN_EMAIL and ADMIN_PASSWORD (15–128 characters)")
            if settings.admin_password in {u[2] for u in DEMO_USERS}:
                raise RuntimeError("A public administrator must not use a demo password")
            for email, _, demo_password, _ in DEMO_USERS:
                row = db.scalar(select(User).where(User.email == email))
                if row and password_hash.verify(demo_password, row.password_hash):
                    db.delete(row)
            email = settings.admin_email.strip().lower()
            if db.scalar(select(User.id).where(User.email == email)) is None:
                db.add(User(email=email, role="admin", password_hash=password_hash.hash(settings.admin_password)))
            db.commit()
            return
        if db.get(SeedState, "demo-v1") is not None:
            print("Demo data already initialized; preserving changes")
            return
        for index, (cid, title, description, level, elective) in enumerate(COURSES):
            if db.get(Course, cid) is None:
                db.add(
                    Course(
                        id=cid,
                        title=title,
                        description=description,
                        level=level,
                        credits=4 + index % 2,
                        is_elective=elective,
                        likes=12 - index,
                    )
                )
        db.commit()
        for email, name, password, role in DEMO_USERS:
            if db.scalar(select(User.id).where(User.email == email)) is not None:
                continue
            student = None
            if role == "student":
                student = db.scalar(select(Student).where(Student.email == email))
                if student is None:
                    student = Student(name=name, email=email)
                    db.add(student)
                    db.flush()
            db.add(
                User(
                    email=email,
                    role=role,
                    password_hash=password_hash.hash(password),
                    student_id=student.id if student else None,
                )
            )
        for index in range(4, 9):
            email = f"demo-student-{index}@example.com"
            if db.scalar(select(Student.id).where(Student.email == email)) is None:
                db.add(Student(name=f"Демо-студент {index}", email=email))
        db.commit()
        source = Path(__file__).parent / "seed" / "sample.mp4"
        for course_index, (cid, *_rest) in enumerate(COURSES[:3]):
            for position in range(1, 4):
                existing = db.scalar(select(Lesson).where(Lesson.course_id == cid, Lesson.position == position))
                if existing is not None:
                    continue
                key = str(uuid.uuid5(uuid.NAMESPACE_URL, f"course-compass-demo/{cid}/{position}")) + ".mp4"
                destination = settings.video_dir / key
                if not destination.exists():
                    shutil.copyfile(source, destination)
                db.add(
                    Lesson(
                        course_id=cid,
                        position=position,
                        title=["Знакомство и план курса", "Практика: первый проект", "Итоги и самостоятельная работа"][
                            position - 1
                        ],
                        description="Короткий демонстрационный видеоурок. Для защиты загрузите собственный MP4 или WebM.",
                        duration_seconds=5,
                        is_preview=position == 1,
                        video_key=key,
                        video_type="mp4",
                        video_size=destination.stat().st_size,
                    )
                )
        db.commit()
        for email, cids in [
            ("aigerim@example.com", ["modern-frontend", "databases-postgresql"]),
            ("daniyar@example.com", ["modern-frontend", "backend-fastapi"]),
        ]:
            sid = db.scalar(select(Student.id).where(Student.email == email))
            for cid in cids:
                if (
                    db.scalar(select(Enrollment.id).where(Enrollment.student_id == sid, Enrollment.course_id == cid))
                    is None
                ):
                    db.add(Enrollment(student_id=sid, course_id=cid))
        db.commit()
        sid = db.scalar(select(Student.id).where(Student.email == "aigerim@example.com"))
        lid = db.scalar(select(Lesson.id).where(Lesson.course_id == "modern-frontend", Lesson.position == 1))
        if db.get(LessonProgress, (sid, lid)) is None:
            db.add(LessonProgress(student_id=sid, lesson_id=lid))
            db.commit()
        print("Demo seed ready; embeddings updated:", reindex(db))
        db.add(SeedState(key="demo-v1"))
        db.commit()


if __name__ == "__main__":
    seed()
