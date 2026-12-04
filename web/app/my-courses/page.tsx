import Link from "next/link";
import { gql, verifySession } from "@/lib/dal";
import type { Course, Progress } from "@/lib/types";
import CancelEnrollment from "@/components/CancelEnrollment";
export const metadata = { title: "Мои курсы" };
export default async function MyCourses() {
  const user = await verifySession("/my-courses");
  if (!user.studentId)
    return (
      <section className="panel">
        <h1>Мои курсы</h1>
        <p className="muted mt-4">
          У администратора нет личного профиля студента. Управляйте курсами и
          записывайте студентов через админку.
        </p>
        <Link href="/admin/courses" className="button mt-5">
          Админка
        </Link>
      </section>
    );
  const result = await gql<{
    student: {
      enrollments: {
        id: string;
        enrolledAt: string;
        course: Course;
        progress: Progress;
      }[];
    };
  }>(
    `query MyCourses($id: ID!) { student(id: $id) { enrollments { id enrolledAt course { id title description level credits isElective likes enrolledCount lessonsCount durationSeconds averageRating reviewsCount } progress { completedLessonIds completedLessons totalLessons percent nextLessonId } } } }`,
    { id: String(user.studentId) },
  );
  const rows = result.student.enrollments;
  return (
    <section>
      <p className="eyebrow">Личное обучение</p>
      <h1>Мои курсы</h1>
      {rows.length ? (
        <div className="mt-8 grid gap-5 sm:grid-cols-2">
          {rows.map((e) => (
            <article key={e.id} className="panel">
              <Link href={`/courses/${e.course.id}`}>
                <h2>{e.course.title}</h2>
              </Link>
              <p className="muted mt-3">
                Запись от {new Date(e.enrolledAt).toLocaleDateString("ru-RU")}
              </p>
              <p className="mt-4">
                Пройдено {e.progress.completedLessons} из{" "}
                {e.progress.totalLessons} · {e.progress.percent}%
              </p>
              <progress
                value={e.progress.percent}
                max={100}
                aria-label={`Прогресс ${e.course.title}`}
                className="mt-2"
              />
              <div className="mt-5 flex flex-wrap gap-3">
                <Link
                  className="button"
                  href={
                    e.progress.nextLessonId
                      ? `/courses/${e.course.id}/lessons/${e.progress.nextLessonId}`
                      : `/courses/${e.course.id}`
                  }
                >
                  {e.progress.percent === 100 ? "Повторить курс" : "Продолжить"}
                </Link>
                <CancelEnrollment id={Number(e.id)} />
              </div>
            </article>
          ))}
        </div>
      ) : (
        <div className="panel mt-7">
          <p>У вас пока нет записей на курсы.</p>
          <Link href="/courses" className="button mt-5">
            Выбрать первый курс
          </Link>
        </div>
      )}
    </section>
  );
}
