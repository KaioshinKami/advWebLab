import { api, verifySession } from "@/lib/dal";
import type { Course } from "@/lib/types";
import AdminCourses from "@/components/AdminCourses";
export default async function Page() {
  const user = await verifySession("/admin/courses");
  if (user.role !== "admin")
    return (
      <section className="panel">
        <h1>Недостаточно прав</h1>
        <p className="mt-4">Эта страница доступна только администратору.</p>
      </section>
    );
  const courses = await api<Course[]>("/courses?page_size=100", true);
  return (
    <section>
      <p className="eyebrow">Администратор</p>
      <h1>Управление курсами</h1>
      <AdminCourses courses={courses} />
    </section>
  );
}
