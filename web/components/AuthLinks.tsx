import Link from "next/link";
import { getCurrentUser } from "@/lib/dal";
import { logout } from "@/app/login/actions";
export default async function AuthLinks() {
  let user;
  try {
    user = await getCurrentUser();
  } catch {
    return <span className="muted text-sm">Сервис временно недоступен</span>;
  }
  return user ? (
    <>
      <Link href="/account">Аккаунт</Link>
      {user.role === "admin" && <Link href="/admin/courses">Админка</Link>}
      <form action={logout}>
        <button className="link">Выйти</button>
      </form>
    </>
  ) : (
    <>
      <Link href="/login">Войти</Link>
      <Link href="/register">Регистрация</Link>
    </>
  );
}
