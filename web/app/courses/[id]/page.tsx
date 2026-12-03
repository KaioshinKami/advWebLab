import Link from "next/link";
import { notFound } from "next/navigation";
import { api, getCurrentUser, gql } from "@/lib/dal";
import { getCourse } from "@/lib/courses";
import {
  duration,
  type Course,
  type Enrollment,
  type Lesson,
  type Progress,
  type Review,
} from "@/lib/types";
import CourseActions from "@/components/CourseActions";
import FavoriteButton from "@/components/FavoriteButton";
import LiveCounters from "@/components/LiveCounters";
import Reviews from "@/components/Reviews";
type Props = { params: Promise<{ id: string }> };
export async function generateMetadata({ params }: Props) {
  const c = await getCourse((await params).id);
  return { title: c?.title ?? "Курс не найден", description: c?.description };
}
export default async function CoursePage({ params }: Props) {
  const { id } = await params;
  const course = await getCourse(id);
  if (!course) notFound();
  const user = await getCurrentUser();
  const [
    lessons,
    reviews,
    similar,
    enrollments,
    progress,
    favorites,
    students,
  ] = await Promise.all([
    api<Lesson[]>(`/courses/${id}/lessons`, !!user),
    api<Review[]>(`/courses/${id}/reviews`, !!user),
    api<{ courseId: string; score: number }[]>(`/courses/${id}/similar`),
    user?.studentId
      ? api<Enrollment[]>(`/students/${user.studentId}/enrollments`, true)
      : [],
    user ? api<Progress>(`/courses/${id}/progress`, true) : null,
    user?.role === "student" ? api<Course[]>("/favorites", true) : [],
    user?.role === "admin"
      ? gql<{ students: { id: string; name: string }[] }>(
          "{ students(limit: 100) { id name } }",
        ).then((r) => r.students)
      : [],
  ]);
  const enrollment = enrollments.find((e) => e.courseId === id);
  const nextLesson = progress?.nextLessonId ?? lessons[0]?.id;
  return (
    <article>
      <p className="eyebrow">
        {course.level} · {course.isElective ? "Факультативный" : "Основной"}{" "}
        курс
      </p>
      <h1>{course.title}</h1>
      <p className="muted mt-5 max-w-3xl whitespace-pre-wrap text-lg leading-relaxed">
        {course.description}
      </p>
      <div className="mt-5 flex flex-wrap gap-2">
        <span className="pill">{course.credits} кредитов</span>
        <span className="pill">
          {course.lessonsCount} уроков · {duration(course.durationSeconds)}
        </span>
        <span className="pill">
          ★ {course.averageRating?.toFixed(1) ?? "—"} · {course.reviewsCount}{" "}
          отзывов
        </span>
      </div>
      <LiveCounters course={course} enabled={!!user} />
      <CourseActions
        courseId={id}
        user={user}
        enrollmentId={enrollment?.id ?? null}
        students={students}
      />
      {user?.role === "student" && (
        <div className="mt-4">
          <FavoriteButton
            courseId={id}
            initial={favorites.some((c) => c.id === id)}
          />
        </div>
      )}
      {enrollment && progress && (
        <section className="panel mt-8">
          <h2>Ваш прогресс: {progress.percent}%</h2>
          <progress
            aria-label="Прогресс курса"
            value={progress.percent}
            max={100}
            className="mt-4"
          />
          <p className="muted">
            Пройдено {progress.completedLessons} из {progress.totalLessons}{" "}
            уроков
          </p>
          {nextLesson && (
            <Link
              className="button mt-4"
              href={`/courses/${id}/lessons/${nextLesson}`}
            >
              {progress.completedLessons ? "Продолжить" : "Начать"}
            </Link>
          )}
        </section>
      )}
      <section className="mt-12">
        <h2>Программа курса</h2>
        {lessons.length ? (
          <ol className="mt-4 grid gap-3">
            {lessons.map((l) => {
              const allowed =
                user && (user.role === "admin" || !!enrollment || l.isPreview);
              return (
                <li
                  key={l.id}
                  className="panel flex flex-wrap items-center justify-between gap-3"
                >
                  <div>
                    <p className="font-semibold">
                      {progress?.completedLessonIds.includes(l.id)
                        ? "✓ "
                        : allowed
                          ? ""
                          : "🔒 "}
                      {l.position}. {l.title}
                    </p>
                    <p className="muted mt-1 text-sm">
                      {duration(l.durationSeconds)} {l.isPreview && "· Превью"}{" "}
                      {l.hasVideo === false && "· Черновик — нет видео"}
                    </p>
                  </div>
                  <Link
                    className="link"
                    href={
                      user
                        ? `/courses/${id}/lessons/${l.id}`
                        : `/login?next=${encodeURIComponent(`/courses/${id}/lessons/${l.id}`)}`
                    }
                  >
                    {allowed ? "Открыть урок" : user ? "Нужна запись" : "Войти"}
                  </Link>
                </li>
              );
            })}
          </ol>
        ) : (
          <p className="panel mt-4">Уроки готовятся. Загляните позднее.</p>
        )}
      </section>
      <Reviews
        courseId={id}
        rows={reviews}
        canWrite={!!enrollment && user?.role === "student"}
        admin={user?.role === "admin"}
      />
      <section className="mt-12">
        <h2>Похожие курсы</h2>
        {similar.length ? (
          <div className="mt-4 flex flex-wrap gap-3">
            {similar.map((s) => (
              <Link
                className="button secondary"
                key={s.courseId}
                href={`/courses/${s.courseId}`}
              >
                {s.courseId} →
              </Link>
            ))}
          </div>
        ) : (
          <p className="muted mt-3">Похожие курсы пока не найдены.</p>
        )}
      </section>
    </article>
  );
}
