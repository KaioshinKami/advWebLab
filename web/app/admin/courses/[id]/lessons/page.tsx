import Link from "next/link";
import { notFound } from "next/navigation";
import { api, verifySession } from "@/lib/dal";
import { getCourse } from "@/lib/courses";
import type { Lesson } from "@/lib/types";
import AdminLessons from "@/components/AdminLessons";
export default async function Page({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const user = await verifySession(`/admin/courses/${id}/lessons`);
  if (user.role !== "admin")
    return (
      <section className="panel">
        <h1>Недостаточно прав</h1>
      </section>
    );
  const course = await getCourse(id);
  if (!course) notFound();
  const lessons = await api<Lesson[]>(`/courses/${id}/lessons`, true);
  return (
    <section>
      <Link className="link" href="/admin/courses">
        ← Все курсы
      </Link>
      <p className="eyebrow mt-5">Уроки и видео</p>
      <h1>{course.title}</h1>
      <AdminLessons
        courseId={id}
        lessons={lessons}
        maxMB={Number(process.env.MAX_VIDEO_MB ?? 50)}
      />
    </section>
  );
}
