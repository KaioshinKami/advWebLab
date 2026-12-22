from datetime import datetime
from typing import Annotated, Literal

from email_validator import validate_email
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator
from pydantic.alias_generators import to_camel

Level = Literal["beginner", "intermediate", "advanced"]


def normalize_email(value):
    value = value.strip()
    # The assignment reserves example.test for repeatable integration checks.
    return validate_email(
        value, check_deliverability=False, test_environment=value.lower().endswith("@example.test")
    ).normalized.lower()


EmailAddress = Annotated[str, AfterValidator(normalize_email), Field(json_schema_extra={"format": "email"})]


class CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True, extra="forbid")


class RegisterIn(CamelModel):
    email: EmailAddress
    name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=15, max_length=128)

    @field_validator("name")
    @classmethod
    def trim_name(cls, value):
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Имя должно содержать не меньше двух символов")
        return value


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class UserOut(CamelModel):
    id: int
    email: str
    role: str
    student_id: int | None


class StudentIn(CamelModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailAddress


class StudentOut(StudentIn):
    id: int


class CourseFields(CamelModel):
    title: str = Field(min_length=3, max_length=120)
    description: str = Field(max_length=2000)
    credits: int = Field(gt=0)
    level: Level
    is_elective: bool = False


class CourseIn(CourseFields):
    id: str = Field(max_length=64, pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")


class CourseOut(CourseIn):
    likes: int
    enrolled_count: int = 0
    lessons_count: int = 0
    duration_seconds: int = 0
    average_rating: float | None = None
    reviews_count: int = 0


class EnrollmentIn(CamelModel):
    course_id: str
    student_id: int | None = Field(default=None, gt=0)


class EnrollmentOut(CamelModel):
    id: int
    course_id: str
    student_id: int
    enrolled_at: datetime


class LessonIn(CamelModel):
    title: str = Field(min_length=3, max_length=120)
    description: str = Field(default="", max_length=2000)
    duration_seconds: int = Field(ge=1, le=21600)
    position: int | None = Field(default=None, ge=1)
    is_preview: bool = False


class LessonPublic(CamelModel):
    id: int
    position: int
    title: str
    duration_seconds: int
    is_preview: bool


class LessonAdmin(LessonPublic):
    course_id: str
    description: str
    has_video: bool
    video_type: str | None
    video_size: int | None


class CompletedIn(CamelModel):
    completed: bool


class ProgressOut(CamelModel):
    completed_lesson_ids: list[int]
    completed_lessons: int
    total_lessons: int
    percent: int
    next_lesson_id: int | None


class ReviewIn(CamelModel):
    rating: int = Field(ge=1, le=5)
    comment: str = Field(min_length=1, max_length=1000)


class RecommendIn(CamelModel):
    interests: str = Field(min_length=3, max_length=500)


class AskIn(CamelModel):
    question: str = Field(min_length=3, max_length=500)


class HealthOut(CamelModel):
    status: Literal["ok"]


class CourseStatOut(CamelModel):
    course_id: str
    enrolled: int


class TicketOut(CamelModel):
    ticket: str
    expires_in: int


class FavoriteOut(CamelModel):
    course_id: str
    favorite: bool


class ReviewOut(CamelModel):
    id: int
    rating: int
    comment: str
    hidden: bool


class ReviewListItem(ReviewOut):
    created_at: datetime


class SimilarOut(CamelModel):
    course_id: str
    score: float


class SearchHit(SimilarOut):
    title: str


class RecommendationOut(CamelModel):
    course_id: str
    reason: str


class AIInfo(CamelModel):
    mode: Literal["mock", "live"]
    provider: str
    model: str


class RecommendOut(AIInfo):
    recommendations: list[RecommendationOut]


class AskOut(AIInfo):
    answer: str
    sources: list[SearchHit]
