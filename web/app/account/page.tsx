import Link from "next/link";
import { verifySession } from "@/lib/dal";
import { logout } from "@/app/login/actions";
export default async function Account() {
  const user = await verifySession("/account");
  return (
    <section className="panel max-w-xl">
      <p className="eyebrow">Аккаунт</p>
      <h1>Ваш профиль</h1>
      <p className="mt-4">{user.email}</p>
      <p className="muted">Роль: {user.role}</p>
      <div className="mt-6 flex flex-wrap gap-3">
        <Link href="/my-courses" className="button secondary">
          Мои курсы
        </Link>
        {user.role === "admin" && (
          <Link href="/admin/courses" className="button secondary">
            Управление курсами
          </Link>
        )}
        <form action={logout}>
          <button className="button">Выйти</button>
        </form>
      </div>
    </section>
  );
}
