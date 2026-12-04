import type { Problem } from "@/lib/types";
export class RequestError extends Error {
  fields: Record<string, string>;
  constructor(problem: Problem) {
    super(problem.detail || "Сервис временно недоступен");
    this.fields = Object.fromEntries(
      (problem.errors ?? []).map((e) => [e.field, e.message]),
    );
  }
}
export function handleSessionExpiry(status: number) {
  if (status !== 401) return;
  // A full navigation also discards authenticated RSC data after expiry.
  const login = new URL("/login", window.location.origin);
  login.searchParams.set(
    "next",
    window.location.pathname + window.location.search,
  );
  login.searchParams.set("expired", "1");
  window.location.assign(login.href);
  throw new Error("Сессия истекла");
}
export async function request<T>(
  path: string,
  method = "GET",
  body?: unknown,
): Promise<T> {
  const response = await fetch(`/api/catalog/${path}`, {
    method,
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
    cache: "no-store",
  });
  handleSessionExpiry(response.status);
  if (!response.ok) {
    const error: Problem = await response.json().catch(() => ({}));
    throw new RequestError(error);
  }
  return response.status === 204 ? (undefined as T) : response.json();
}
