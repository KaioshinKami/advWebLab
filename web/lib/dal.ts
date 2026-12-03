import "server-only";
import { cache } from "react";
import { headers } from "next/headers";
import { redirect } from "next/navigation";
import { readToken } from "@/lib/session";
import type { User, Problem } from "@/lib/types";

export const API = process.env.API_URL ?? "http://localhost:8000";
export class APIError extends Error {
  constructor(
    public status: number,
    public problem: Problem,
  ) {
    super(problem.detail ?? `Сервис временно недоступен (${status})`);
  }
}
export async function api<T>(
  path: string,
  authenticated = false,
  init: RequestInit = {},
): Promise<T> {
  const requestHeaders = new Headers(init.headers);
  if (authenticated) {
    const token = await readToken();
    if (token) requestHeaders.set("Authorization", `Bearer ${token}`);
  }
  const response = await fetch(`${API}${path}`, {
    ...init,
    headers: requestHeaders,
    cache: "no-store",
  });
  if (!response.ok) {
    const problem: Problem = await response
      .json()
      .catch(() => ({ detail: "Сервис временно недоступен" }));
    throw new APIError(response.status, problem);
  }
  return response.status === 204
    ? (undefined as T)
    : (response.json() as Promise<T>);
}
export const getCurrentUser = cache(async (): Promise<User | null> => {
  if (!(await readToken())) return null;
  try {
    return await api<User>("/me", true);
  } catch (error) {
    if (error instanceof APIError && error.status === 401) return null;
    throw error;
  }
});
export const verifySession = cache(async (next?: string): Promise<User> => {
  const user = await getCurrentUser();
  if (!user) {
    const path =
      next ?? (await headers()).get("x-current-path") ?? "/my-courses";
    redirect(`/login?next=${encodeURIComponent(path)}&expired=1`);
  }
  return user;
});
export async function gql<T>(
  query: string,
  variables?: Record<string, unknown>,
): Promise<T> {
  const result = await api<{ data?: T; errors?: { message: string }[] }>(
    "/graphql",
    true,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query, variables }),
    },
  );
  if (result.errors?.length || !result.data)
    throw new Error(
      result.errors?.[0]?.message ?? "Не удалось загрузить данные",
    );
  return result.data;
}
