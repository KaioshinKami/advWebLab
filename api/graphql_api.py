from collections import defaultdict
from datetime import datetime

import strawberry
from graphql import GraphQLError
from sqlalchemy import select
from strawberry.dataloader import DataLoader
from strawberry.extensions import DisableIntrospection, MaskErrors, MaxAliasesLimiter, QueryDepthLimiter
from strawberry.fastapi import BaseContext, GraphQLRouter
from strawberry.permission import BasePermission
from strawberry.types import Info

from auth import OptionalUser, SessionDep
from config import settings
from models import Enrollment, Lesson, LessonProgress, Student
from problem import ServiceError
import services


def limit_check(limit):
    if not 1 <= limit <= 100:
        raise GraphQLError("limit must be between 1 and 100")


class Context(BaseContext):
    def __init__(self, db, user):
        super().__init__()
        self.db, self.user = db, user

        async def courses(keys):
            rows, _ = services.course_rows(db, keys)
            mapping = {r["id"]: CourseType(**r) for r in rows}
            return [mapping.get(str(k)) for k in keys]

        async def students(keys):
            mapping = {
                s.id: StudentType(id=strawberry.ID(str(s.id)), name=s.name, email=s.email)
                for s in db.scalars(select(Student).where(Student.id.in_(keys)))
            }
            return [mapping.get(int(k)) for k in keys]

        def enroll_loader(column):
            async def load(keys):
                grouped = defaultdict(list)
                for row in db.scalars(select(Enrollment).where(column.in_(keys)).order_by(Enrollment.id)):
                    grouped[getattr(row, column.key)].append(enrollment_type(row))
                return [grouped[k] for k in keys]

            return DataLoader(load_fn=load)

        async def lessons(keys):
            grouped = defaultdict(list)
            for row in db.scalars(
                select(Lesson)
                .where(Lesson.course_id.in_(keys), Lesson.video_key.is_not(None))
                .order_by(Lesson.position, Lesson.id)
            ):
                grouped[row.course_id].append(
                    LessonType(
                        id=strawberry.ID(str(row.id)),
                        title=row.title,
                        position=row.position,
                        duration_seconds=row.duration_seconds,
                        is_preview=row.is_preview,
                    )
                )
            return [grouped[k] for k in keys]

        async def progress(keys):
            course_ids = {cid for _, cid in keys}
            student_ids = {sid for sid, _ in keys}
            published = list(
                db.scalars(
                    select(Lesson)
                    .where(Lesson.course_id.in_(course_ids), Lesson.video_key.is_not(None))
                    .order_by(Lesson.position, Lesson.id)
                )
            )
            completed = set(
                db.execute(
                    select(LessonProgress.student_id, LessonProgress.lesson_id).where(
                        LessonProgress.student_id.in_(student_ids),
                        LessonProgress.lesson_id.in_([r.id for r in published]),
                    )
                ).all()
            )
            result = []
            for sid, cid in keys:
                rows = [r for r in published if r.course_id == cid]
                done = [r.id for r in rows if (sid, r.id) in completed]
                next_id = next((r.id for r in rows if r.id not in done), None)
                result.append(
                    ProgressType(
                        completed_lesson_ids=done,
                        completed_lessons=len(done),
                        total_lessons=len(rows),
                        percent=round(100 * len(done) / len(rows)) if rows else 0,
                        next_lesson_id=next_id,
                    )
                )
            return result

        self.courses = DataLoader(load_fn=courses)
        self.students = DataLoader(load_fn=students)
        self.student_enrollments = enroll_loader(Enrollment.student_id)
        self.course_enrollments = enroll_loader(Enrollment.course_id)
        self.lessons = DataLoader(load_fn=lessons)
        self.progress = DataLoader(load_fn=progress)


def get_context(db: SessionDep, user: OptionalUser):
    return Context(db, user)


class Authenticated(BasePermission):
    message = "Authentication required"

    def has_permission(self, source, info, **kwargs):
        return info.context.user is not None


class Admin(BasePermission):
    message = "Admin role required"

    def has_permission(self, source, info, **kwargs):
        user = info.context.user
        return user is not None and user.role == "admin"


class Owner(BasePermission):
    message = "Not allowed to read this field"

    def has_permission(self, source, info, **kwargs):
        return services.can_access_student(info.context.user, int(source.id))


@strawberry.type
class ProgressType:
    completed_lesson_ids: list[int]
    completed_lessons: int
    total_lessons: int
    percent: int
    next_lesson_id: int | None


@strawberry.type(name="Lesson")
class LessonType:
    id: strawberry.ID
    position: int
    title: str
    duration_seconds: int
    is_preview: bool


@strawberry.type(name="Course")
class CourseType:
    id: strawberry.ID
    title: str
    description: str
    credits: int
    level: str
    is_elective: bool
    likes: int
    enrolled_count: int
    lessons_count: int
    duration_seconds: int
    average_rating: float | None
    reviews_count: int

    @strawberry.field
    async def lessons(self, info: Info[Context, None]) -> list[LessonType]:
        return await info.context.lessons.load(str(self.id))

    @strawberry.field(permission_classes=[Admin])
    async def enrollments(self, info: Info[Context, None]) -> list["EnrollmentType"]:
        return await info.context.course_enrollments.load(str(self.id))


@strawberry.type(name="Student")
class StudentType:
    id: strawberry.ID
    name: str
    email: str | None = strawberry.field(permission_classes=[Owner])

    @strawberry.field(permission_classes=[Owner])
    async def enrollments(self, info: Info[Context, None]) -> list["EnrollmentType"]:
        return await info.context.student_enrollments.load(int(self.id))


@strawberry.type(name="User")
class UserType:
    id: strawberry.ID
    email: str
    role: str
    student_id: int | None


@strawberry.type(name="Enrollment")
class EnrollmentType:
    id: strawberry.ID
    enrolled_at: datetime
    course_id: strawberry.Private[str]
    student_id: strawberry.Private[int]

    @strawberry.field
    async def course(self, info: Info[Context, None]) -> CourseType:
        return await info.context.courses.load(self.course_id)

    @strawberry.field
    async def student(self, info: Info[Context, None]) -> StudentType:
        return await info.context.students.load(self.student_id)

    @strawberry.field(permission_classes=[Authenticated])
    async def progress(self, info: Info[Context, None]) -> ProgressType:
        if not services.can_access_student(info.context.user, self.student_id):
            raise GraphQLError("Not allowed to read this field")
        return await info.context.progress.load((self.student_id, self.course_id))


def enrollment_type(row):
    return EnrollmentType(
        id=strawberry.ID(str(row.id)), enrolled_at=row.enrolled_at, course_id=row.course_id, student_id=row.student_id
    )


@strawberry.type
class Query:
    @strawberry.field
    def courses(self, info: Info[Context, None], limit: int = 20, is_elective: bool | None = None) -> list[CourseType]:
        limit_check(limit)
        rows, _ = services.course_rows(info.context.db, is_elective=is_elective)
        return [CourseType(**r) for r in rows[:limit]]

    @strawberry.field
    def course(self, info: Info[Context, None], id: strawberry.ID) -> CourseType | None:
        rows, _ = services.course_rows(info.context.db, [str(id)])
        return CourseType(**rows[0]) if rows else None

    @strawberry.field(permission_classes=[Authenticated])
    def me(self, info: Info[Context, None]) -> UserType:
        user = info.context.user
        return UserType(id=strawberry.ID(str(user.id)), email=user.email, role=user.role, student_id=user.student_id)

    @strawberry.field(permission_classes=[Admin])
    def students(self, info: Info[Context, None], limit: int = 20) -> list[StudentType]:
        limit_check(limit)
        return [
            StudentType(id=strawberry.ID(str(s.id)), name=s.name, email=s.email)
            for s in info.context.db.scalars(select(Student).order_by(Student.id).limit(limit))
        ]

    @strawberry.field(permission_classes=[Authenticated])
    def student(self, info: Info[Context, None], id: strawberry.ID) -> StudentType | None:
        try:
            student_id = int(id)
        except ValueError:
            raise GraphQLError("Invalid student ID") from None
        if not services.can_access_student(info.context.user, student_id):
            raise GraphQLError("Not allowed to read this student")
        row = info.context.db.get(Student, student_id)
        return StudentType(id=id, name=row.name, email=row.email) if row else None

    @strawberry.field(permission_classes=[Admin])
    def enrollments(self, info: Info[Context, None], limit: int = 20) -> list[EnrollmentType]:
        limit_check(limit)
        return [
            enrollment_type(r) for r in info.context.db.scalars(select(Enrollment).order_by(Enrollment.id).limit(limit))
        ]


@strawberry.type
class UserError:
    code: str
    message: str


@strawberry.type
class EnrollPayload:
    enrollment: EnrollmentType | None
    user_errors: list[UserError]


@strawberry.type
class LikePayload:
    course: CourseType | None
    user_errors: list[UserError]


@strawberry.input
class EnrollInput:
    course_id: strawberry.ID
    student_id: strawberry.ID | None = None


@strawberry.type
class Mutation:
    @strawberry.mutation(permission_classes=[Authenticated])
    def enroll(self, info: Info[Context, None], input: EnrollInput) -> EnrollPayload:
        try:
            sid = int(input.student_id) if input.student_id is not None else None
            result = services.enroll(info.context.db, info.context.user, str(input.course_id), sid)
            return EnrollPayload(enrollment=enrollment_type(result), user_errors=[])
        except ValueError:
            return EnrollPayload(
                enrollment=None, user_errors=[UserError(code="INVALID_DATA", message="Invalid student ID")]
            )
        except ServiceError as exc:
            if exc.code in ("UNAUTHENTICATED", "FORBIDDEN"):
                raise GraphQLError(exc.message) from None
            return EnrollPayload(enrollment=None, user_errors=[UserError(code=exc.code, message=exc.message)])

    @strawberry.mutation(permission_classes=[Authenticated])
    def like_course(self, info: Info[Context, None], course_id: strawberry.ID) -> LikePayload:
        try:
            return LikePayload(course=CourseType(**services.like(info.context.db, str(course_id))), user_errors=[])
        except ServiceError as exc:
            return LikePayload(course=None, user_errors=[UserError(code=exc.code, message=exc.message)])


extensions = [
    QueryDepthLimiter(max_depth=5),
    MaxAliasesLimiter(max_alias_count=10),
    MaskErrors(
        should_mask_error=lambda err: (
            err.original_error is not None and not isinstance(err.original_error, GraphQLError)
        )
    ),
]
if settings.env == "production" or not settings.graphql_introspection:
    extensions.append(DisableIntrospection())
schema = strawberry.Schema(query=Query, mutation=Mutation, extensions=extensions)
router = GraphQLRouter(
    schema, context_getter=get_context, graphql_ide=None if settings.env == "production" else "graphiql"
)
