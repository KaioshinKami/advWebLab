import Link from "next/link";
import { api, verifySession } from "@/lib/dal";
import type { Course } from "@/lib/types";
import CourseCard from "@/components/CourseCard";
export default async function Favorites() {
  const user = await verifySession("/favorites");
  if (user.role !== "student")
    return (
      <section className="panel">
        <h1>Избранное</h1>
        <p className="mt-4">Избранное доступно студентам.</p>
      </section>
    );
  const courses = await api<Course[]>("/favorites", true);
  return (
    <section>
      <p className="eyebrow">Сохранено для вас</p>
      <h1>Избранное</h1>
      {courses.length ? (
        <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {courses.map((c) => (
            <CourseCard key={c.id} {...c} favorite canFavorite />
          ))}
        </div>
      ) : (
        <div className="panel mt-7">
          <p>Сохраните интересные курсы, чтобы вернуться к ним позже.</p>
          <Link className="button mt-4" href="/courses">
            Открыть каталог
          </Link>
        </div>
      )}
    </section>
  );
}
