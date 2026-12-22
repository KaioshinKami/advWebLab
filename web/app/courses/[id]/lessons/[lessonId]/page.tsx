import Link from "next/link";
import { notFound } from "next/navigation";
import { api, APIError, verifySession } from "@/lib/dal";
import {
  duration,
  type Enrollment,
  type Lesson,
  type Progress,
} from "@/lib/types";
import CourseActions from "@/components/CourseActions";
import LessonPlayer from "@/components/LessonPlayer";
type Props = { params: Promise<{ id: string; lessonId: string }> };
export default async function LessonPage({ params }: Props) {
  const { id, lessonId } = await params;
  const path = `/courses/${id}/lessons/${lessonId}`;
  const user = await verifySession(path);
  let lesson: Lesson;
  try {
    lesson = await api<Lesson>(`/lessons/${lessonId}`, true);
  } catch (error) {
    if (error instanceof APIError && error.status === 404) notFound();
    if (error instanceof APIError && error.status === 403) {
      // 403 относится к курсу урока: для чужого курса в URL запись предлагать нельзя.
      const own = await api<Lesson[]>(`/courses/${id}/lessons`, true).catch(
        (e) => {
          if (e instanceof APIError && e.status === 404) return [];
          throw e;
        },
      );
      if (!own.some((l) => l.id === Number(lessonId))) notFound();
      return (
        <section className="panel">
          <h1>Нужна запись на курс</h1>
          <p className="muted mt-4">
            Запишитесь на курс, чтобы посмотреть этот урок.
          </p>
          <CourseActions courseId={id} user={user} enrollmentId={null} />
          <Link className="link mt-5 inline-block" href={`/courses/${id}`}>
            ← Программа курса
          </Link>
        </section>
      );
    }
    throw error;
  }
  if (lesson.courseId !== id) notFound();
  const [lessons, progress, enrollments] = await Promise.all([
    api<Lesson[]>(`/courses/${id}/lessons`, true),
    api<Progress>(`/courses/${id}/progress`, true),
    user.studentId
      ? api<Enrollment[]>(`/students/${user.studentId}/enrollments`, true)
      : [],
  ]);
  const index = lessons.findIndex((l) => String(l.id) === lessonId),
    previous = lessons[index - 1],
    next = lessons[index + 1];
  return (
    <article>
      <Link className="link" href={`/courses/${id}`}>
        ← Программа курса
      </Link>
      <p className="eyebrow mt-6">
        Урок {lesson.position} · {duration(lesson.durationSeconds)}{" "}
        {lesson.isPreview && "· Превью"}
      </p>
      <h1>{lesson.title}</h1>
      <p className="muted mt-5 whitespace-pre-wrap">{lesson.description}</p>
      {lesson.hasVideo ? (
        <LessonPlayer
          key={lesson.id}
          id={lesson.id}
          completed={progress.completedLessonIds.includes(lesson.id)}
          canComplete={
            user.role === "student" &&
            enrollments.some((e) => e.courseId === id)
          }
        />
      ) : (
        <p className="panel mt-6">Это черновик: видео ещё не загружено.</p>
      )}
      <div className="mt-8 flex flex-wrap justify-between gap-3">
        {previous ? (
          <Link
            className="button secondary"
            href={`/courses/${id}/lessons/${previous.id}`}
          >
            ← {previous.title}
          </Link>
        ) : (
          <span />
        )}
        {next && (
          <Link className="button" href={`/courses/${id}/lessons/${next.id}`}>
            {next.title} →
          </Link>
        )}
      </div>
    </article>
  );
}
