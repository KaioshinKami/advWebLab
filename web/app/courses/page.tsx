import { api, getCurrentUser, API } from "@/lib/dal";
import type { Course } from "@/lib/types";
import Catalog from "@/components/Catalog";
export const metadata = { title: "Каталог курсов" };
export default async function Courses() {
  const response = await fetch(`${API}/courses?page_size=6`, {
    cache: "no-store",
  });
  if (!response.ok) throw new Error("Каталог недоступен");
  const courses: Course[] = await response.json();
  const user = await getCurrentUser();
  const favorites =
    user?.role === "student" ? await api<Course[]>("/favorites", true) : [];
  return (
    <section>
      <p className="eyebrow">Каталог</p>
      <h1>Найдите следующий шаг.</h1>
      <p className="muted mb-8 mt-4">
        Видеоуроки, практика и личный прогресс — от первого проекта до уверенных
        навыков.
      </p>
      <Catalog
        initial={courses}
        initialTotal={Number(response.headers.get("X-Total-Count"))}
        favorites={favorites.map((c) => c.id)}
        canFavorite={user?.role === "student"}
      />
    </section>
  );
}
