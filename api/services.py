import logging
from pathlib import Path

from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError

from config import settings
from models import Course, Enrollment, Favorite, Lesson, LessonProgress, Review, Student, User
from problem import ServiceError
from realtime import hub
from security import password_hash

log = logging.getLogger("catalog")
CONSTRAINTS = {
    "students_email_key": "EMAIL_TAKEN",
    "users_email_key": "EMAIL_TAKEN",
    "courses_pkey": "COURSE_ID_TAKEN",
    "enrollments_course_id_student_id_key": "ALREADY_ENROLLED",
    "enrollments_student_id_fkey": "STUDENT_NOT_FOUND",
    "enrollments_course_id_fkey": "COURSE_NOT_FOUND",
    "reviews_student_id_course_id_key": "REVIEW_EXISTS",
}


def commit(db, deleting_course=False):
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        constraint = getattr(getattr(exc.orig, "diag", None), "constraint_name", "")
        code = (
            "COURSE_HAS_ENROLLMENTS"
            if deleting_course and constraint == "enrollments_course_id_fkey"
            else CONSTRAINTS.get(constraint, "INVALID_DATA")
        )
        raise ServiceError(code) from None


def can_access_student(user, student_id):
    return user is not None and (user.role == "admin" or user.student_id == student_id)


def check_owner(user, student_id):
    if user is None:
        raise ServiceError("UNAUTHENTICATED")
    if not can_access_student(user, student_id):
        raise ServiceError("FORBIDDEN", "Доступ разрешён только владельцу и администратору")


def register(db, data):
    email = str(data.email).lower()
    student = Student(name=data.name.strip(), email=email)
    try:
        db.add(student)
        db.flush()
        user = User(email=email, password_hash=password_hash.hash(data.password), role="student", student_id=student.id)
        db.add(user)
        commit(db)
        return user
    except IntegrityError as exc:
        db.rollback()
        raise ServiceError("EMAIL_TAKEN") from exc


def student_create(db, data):
    student = Student(name=data.name.strip(), email=str(data.email).lower())
    db.add(student)
    commit(db)
    return student


def get_course(db, course_id):
    course = db.get(Course, course_id)
    if course is None:
        raise ServiceError("COURSE_NOT_FOUND")
    return course


def course_rows(db, ids=None, **filters):
    lessons = (
        select(Lesson.course_id, func.count().label("n"), func.sum(Lesson.duration_seconds).label("seconds"))
        .where(Lesson.video_key.is_not(None))
        .group_by(Lesson.course_id)
        .subquery()
    )
    enrollments = select(Enrollment.course_id, func.count().label("n")).group_by(Enrollment.course_id).subquery()
    reviews = (
        select(Review.course_id, func.avg(Review.rating).label("rating"), func.count().label("n"))
        .where(Review.hidden.is_(False))
        .group_by(Review.course_id)
        .subquery()
    )
    stmt = (
        select(
            Course,
            func.coalesce(lessons.c.n, 0),
            func.coalesce(lessons.c.seconds, 0),
            func.coalesce(enrollments.c.n, 0),
            reviews.c.rating,
            func.coalesce(reviews.c.n, 0),
        )
        .outerjoin(lessons, lessons.c.course_id == Course.id)
        .outerjoin(enrollments, enrollments.c.course_id == Course.id)
        .outerjoin(reviews, reviews.c.course_id == Course.id)
    )
    if ids is not None:
        stmt = stmt.where(Course.id.in_(ids))
    for key in ("level", "is_elective"):
        if filters.get(key) is not None:
            stmt = stmt.where(getattr(Course, key) == filters[key])
    if filters.get("q"):
        stmt = stmt.where(Course.title.ilike("%" + filters["q"] + "%"))
    total = None
    if filters.get("page"):
        total = db.scalar(select(func.count()).select_from(stmt.subquery()))
        stmt = stmt.offset((filters["page"] - 1) * filters["page_size"]).limit(filters["page_size"])
    stmt = (
        stmt.order_by(Course.title, Course.id)
        if filters.get("sort") == "title"
        else stmt.order_by(Course.likes.desc(), Course.id)
    )
    result = []
    for course, n, seconds, enrolled, rating, reviews_n in db.execute(stmt):
        result.append(
            {
                "id": course.id,
                "title": course.title,
                "description": course.description,
                "credits": course.credits,
                "level": course.level,
                "is_elective": course.is_elective,
                "likes": course.likes,
                "lessons_count": n,
                "duration_seconds": seconds,
                "enrolled_count": enrolled,
                "average_rating": float(rating) if rating else None,
                "reviews_count": reviews_n,
            }
        )
    return result, total


def course_out(db, course_id):
    rows, _ = course_rows(db, [course_id])
    if not rows:
        raise ServiceError("COURSE_NOT_FOUND")
    return rows[0]


def like(db, course_id):
    course = db.scalar(update(Course).where(Course.id == course_id).values(likes=Course.likes + 1).returning(Course))
    if course is None:
        raise ServiceError("COURSE_NOT_FOUND")
    commit(db)
    hub.publish({"type": "course.liked", "courseId": course_id, "likes": course.likes})
    return course_out(db, course_id)


def save_course(db, data, course_id=None):
    if course_id is None:
        course = Course(**data.model_dump())
        db.add(course)
    else:
        course = get_course(db, course_id)
        for key, value in data.model_dump().items():
            setattr(course, key, value)
    commit(db)
    from ai import update_embedding

    update_embedding(db, course)
    hub.publish({"type": "course.updated", "courseId": course.id})
    return course_out(db, course.id)


def video_path(key):
    # Keys are generated on the server; never join an arbitrary client filename.
    root = settings.video_dir.resolve()
    path = (root / key).resolve()
    if path.parent != root or Path(key).name != key:
        raise ServiceError("VIDEO_NOT_FOUND")
    return path


def remove_file(key):
    if key:
        video_path(key).unlink(missing_ok=True)


def delete_course(db, course_id):
    course = get_course(db, course_id)
    keys = db.scalars(select(Lesson.video_key).where(Lesson.course_id == course_id)).all()
    db.delete(course)
    commit(db, deleting_course=True)
    for key in keys:
        remove_file(key)
    hub.publish({"type": "course.deleted", "courseId": course_id})


def enrollment_event(db, course_id, kind):
    count = db.scalar(select(func.count()).select_from(Enrollment).where(Enrollment.course_id == course_id))
    hub.publish({"type": kind, "courseId": course_id, "enrolled": count})


def enroll(db, user, course_id, student_id=None):
    if student_id is None:
        student_id = user.student_id
    if student_id is None:
        raise ServiceError("INVALID_DATA", "Выберите студента")
    check_owner(user, student_id)
    get_course(db, course_id)
    if db.get(Student, student_id) is None:
        raise ServiceError("STUDENT_NOT_FOUND")
    enrollment = Enrollment(course_id=course_id, student_id=student_id)
    db.add(enrollment)
    commit(db)
    enrollment_event(db, course_id, "enrollment.created")
    return enrollment


def cancel(db, user, enrollment_id):
    enrollment = db.get(Enrollment, enrollment_id)
    if enrollment is None:
        raise ServiceError("ENROLLMENT_NOT_FOUND")
    check_owner(user, enrollment.student_id)
    course_id = enrollment.course_id
    db.delete(enrollment)
    commit(db)
    enrollment_event(db, course_id, "enrollment.deleted")


def student_get(db, user, student_id):
    check_owner(user, student_id)
    student = db.get(Student, student_id)
    if student is None:
        raise ServiceError("STUDENT_NOT_FOUND")
    return student


def student_enrollments(db, user, student_id):
    student_get(db, user, student_id)
    return db.scalars(select(Enrollment).where(Enrollment.student_id == student_id).order_by(Enrollment.id)).all()


def lesson_out(lesson, admin=False, detail=False):
    data = {
        "id": lesson.id,
        "position": lesson.position,
        "title": lesson.title,
        "durationSeconds": lesson.duration_seconds,
        "isPreview": lesson.is_preview,
    }
    if admin or detail:
        data.update(
            courseId=lesson.course_id,
            description=lesson.description,
            hasVideo=lesson.video_key is not None,
            videoType=lesson.video_type,
            videoSize=lesson.video_size,
        )
    return data


def lesson_list(db, course_id, user=None):
    get_course(db, course_id)
    admin = user is not None and user.role == "admin"
    stmt = select(Lesson).where(Lesson.course_id == course_id)
    if not admin:
        stmt = stmt.where(Lesson.video_key.is_not(None))
    return [lesson_out(row, admin) for row in db.scalars(stmt.order_by(Lesson.position, Lesson.id))]


def lesson_get(db, lesson_id, user, viewing=True):
    lesson = db.get(Lesson, lesson_id)
    if lesson is None or (lesson.video_key is None and user.role != "admin"):
        raise ServiceError("LESSON_NOT_FOUND")
    if user.role != "admin" and viewing and not lesson.is_preview:
        enrolled = db.scalar(
            select(Enrollment.id).where(
                Enrollment.course_id == lesson.course_id, Enrollment.student_id == user.student_id
            )
        )
        if enrolled is None:
            raise ServiceError("FORBIDDEN", "Для просмотра урока запишитесь на курс")
    return lesson


def save_lesson(db, data, course_id=None, lesson_id=None):
    values = data.model_dump()
    if lesson_id is None:
        get_course(db, course_id)
        if values["position"] is None:
            values["position"] = (
                db.scalar(select(func.max(Lesson.position)).where(Lesson.course_id == course_id)) or 0
            ) + 1
        lesson = Lesson(course_id=course_id, **values)
        db.add(lesson)
    else:
        lesson = db.get(Lesson, lesson_id)
        if lesson is None:
            raise ServiceError("LESSON_NOT_FOUND")
        for key, value in values.items():
            if value is not None:
                setattr(lesson, key, value)
    commit(db)
    hub.publish({"type": "course.updated", "courseId": lesson.course_id})
    return lesson_out(lesson, admin=True)


def delete_lesson(db, lesson_id):
    lesson = db.get(Lesson, lesson_id)
    if lesson is None:
        raise ServiceError("LESSON_NOT_FOUND")
    key, course_id = lesson.video_key, lesson.course_id
    db.delete(lesson)
    commit(db)
    remove_file(key)
    hub.publish({"type": "course.updated", "courseId": course_id})


def progress_many(db, student_id, course_ids):
    result = {
        cid: {"completedLessonIds": [], "completedLessons": 0, "totalLessons": 0, "percent": 0, "nextLessonId": None}
        for cid in course_ids
    }
    if student_id is None or not course_ids:
        return result
    rows = db.execute(
        select(Lesson.course_id, Lesson.id, LessonProgress.completed_at)
        .outerjoin(LessonProgress, (LessonProgress.lesson_id == Lesson.id) & (LessonProgress.student_id == student_id))
        .where(Lesson.course_id.in_(course_ids), Lesson.video_key.is_not(None))
        .order_by(Lesson.position, Lesson.id)
    )
    for course_id, lesson_id, completed in rows:
        row = result[course_id]
        row["totalLessons"] += 1
        if completed:
            row["completedLessonIds"].append(lesson_id)
            row["completedLessons"] += 1
        elif row["nextLessonId"] is None:
            row["nextLessonId"] = lesson_id
    for row in result.values():
        row["percent"] = round(100 * row["completedLessons"] / row["totalLessons"]) if row["totalLessons"] else 0
    return result


def progress_get(db, user, course_id):
    get_course(db, course_id)
    enrolled = db.scalar(
        select(Enrollment.id).where(Enrollment.course_id == course_id, Enrollment.student_id == user.student_id)
    )
    if enrolled is None:
        return {"completedLessonIds": [], "completedLessons": 0, "totalLessons": 0, "percent": 0, "nextLessonId": None}
    return progress_many(db, user.student_id, [course_id])[course_id]


def progress_set(db, user, lesson_id, completed):
    lesson = lesson_get(db, lesson_id, user)
    enrolled = db.scalar(
        select(Enrollment.id).where(Enrollment.course_id == lesson.course_id, Enrollment.student_id == user.student_id)
    )
    if user.role != "student" or enrolled is None:
        raise ServiceError("FORBIDDEN", "Прогресс отмечает только записанный студент")
    if completed:
        db.execute(
            insert(LessonProgress).values(student_id=user.student_id, lesson_id=lesson_id).on_conflict_do_nothing()
        )
    else:
        db.execute(
            delete(LessonProgress).where(
                LessonProgress.student_id == user.student_id, LessonProgress.lesson_id == lesson_id
            )
        )
    commit(db)
    return progress_many(db, user.student_id, [lesson.course_id])[lesson.course_id]


def require_student(user):
    if user.role != "student" or user.student_id is None:
        raise ServiceError("FORBIDDEN", "Функция доступна студентам")


def favorite_set(db, user, course_id, enabled):
    require_student(user)
    get_course(db, course_id)
    if enabled:
        db.execute(insert(Favorite).values(student_id=user.student_id, course_id=course_id).on_conflict_do_nothing())
    else:
        db.execute(delete(Favorite).where(Favorite.student_id == user.student_id, Favorite.course_id == course_id))
    commit(db)
    return {"courseId": course_id, "favorite": enabled}


def review_add(db, user, course_id, data):
    require_student(user)
    get_course(db, course_id)
    if (
        db.scalar(
            select(Enrollment.id).where(Enrollment.student_id == user.student_id, Enrollment.course_id == course_id)
        )
        is None
    ):
        raise ServiceError("FORBIDDEN", "Отзыв доступен только записанному студенту")
    review = Review(student_id=user.student_id, course_id=course_id, **data.model_dump())
    db.add(review)
    commit(db)
    hub.publish({"type": "course.updated", "courseId": course_id})
    return {"id": review.id, "rating": review.rating, "comment": review.comment, "hidden": review.hidden}


def review_hide(db, review_id):
    review = db.get(Review, review_id)
    if review is None:
        raise ServiceError("REVIEW_NOT_FOUND")
    review.hidden = True
    commit(db)
    hub.publish({"type": "course.updated", "courseId": review.course_id})
