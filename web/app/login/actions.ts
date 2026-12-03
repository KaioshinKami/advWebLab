"use server";
import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { API, getCurrentUser } from "@/lib/dal";
import { deleteSession, saveToken } from "@/lib/session";
import { safeNext } from "@/lib/next-path";
import type { Problem } from "@/lib/types";
export type AuthState = {
  error?: string;
  fields?: Record<string, string>;
  email?: string;
  name?: string;
};
export async function authenticate(
  _previous: AuthState,
  form: FormData,
): Promise<AuthState> {
  if (await getCurrentUser()) redirect("/my-courses");
  const email = String(form.get("email") ?? "").trim();
  const password = String(form.get("password") ?? "");
  const name = String(form.get("name") ?? "").trim();
  const register = form.get("register") === "true";
  let response: Response;
  try {
    response = await fetch(`${API}/auth/${register ? "register" : "login"}`, {
      method: "POST",
      cache: "no-store",
      headers: register ? { "Content-Type": "application/json" } : undefined,
      body: register
        ? JSON.stringify({ email, password, name })
        : new URLSearchParams({ username: email, password }),
    });
  } catch {
    return {
      error: "Сервис временно недоступен. Попробуйте позднее.",
      email,
      name,
    };
  }
  if (!response.ok) {
    const problem: Problem = await response.json().catch(() => ({}));
    return {
      error:
        response.status === 401
          ? "Неверный e-mail или пароль"
          : (problem.detail ?? "Не удалось войти"),
      fields: Object.fromEntries(
        (problem.errors ?? []).map((e) => [e.field, e.message]),
      ),
      email,
      name,
    };
  }
  const result = (await response.json()) as {
    access_token: string;
    expires_in: number;
  };
  await saveToken(result.access_token, result.expires_in);
  revalidatePath("/", "layout");
  redirect(safeNext(form.get("next")));
}
export async function logout() {
  await deleteSession();
  revalidatePath("/", "layout");
  redirect("/login");
}
