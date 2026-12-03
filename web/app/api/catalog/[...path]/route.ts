import { NextRequest } from "next/server";
import { API } from "@/lib/dal";
import { readToken } from "@/lib/session";

export const dynamic = "force-dynamic";
const allowed =
  /^(courses(?:\/[a-z0-9-]+(?:\/(?:like|favorite|reviews|lessons|progress|similar))?)?|lessons\/\d+(?:\/(?:video|progress))?|enrollments(?:\/\d+)?|favorites|reviews\/\d+|ai\/(?:recommend|ask)|search|ws\/ticket)$/;
const problem = (status: number, detail: string) =>
  Response.json(
    { type: "about:blank", title: detail, status, detail },
    {
      status,
      headers: {
        "Content-Type": "application/problem+json",
        "Cache-Control": "no-store",
      },
    },
  );
async function forward(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> },
) {
  const origin = process.env.FRONTEND_ORIGIN ?? "http://localhost:3000";
  if (request.method !== "GET" && request.headers.get("origin") !== origin)
    return problem(403, "Недопустимый Origin");
  const token = await readToken();
  if (!token) return problem(401, "Сессия истекла");
  const path = (await context.params).path.join("/");
  if (!allowed.test(path)) return problem(404, "Маршрут не найден");
  const upstreamHeaders = new Headers({ Authorization: `Bearer ${token}` });
  for (const name of ["content-type", "range", "content-length"]) {
    const value = request.headers.get(name);
    if (value) upstreamHeaders.set(name, value);
  }
  const init: RequestInit & { duplex?: "half" } = {
    method: request.method,
    headers: upstreamHeaders,
    cache: "no-store",
    signal: request.signal,
  };
  if (request.method !== "GET") {
    init.body = request.body;
    init.duplex = "half";
  }
  try {
    const response = await fetch(
      `${API}/${path}${request.nextUrl.search}`,
      init,
    );
    const resultHeaders = new Headers({
      "Cache-Control": "private, no-store",
      "X-Content-Type-Options": "nosniff",
    });
    for (const name of [
      "content-type",
      "content-length",
      "content-range",
      "accept-ranges",
      "retry-after",
      "x-total-count",
      "x-sql-queries",
    ]) {
      const value = response.headers.get(name);
      if (value) resultHeaders.set(name, value);
    }
    return new Response(response.status === 204 ? null : response.body, {
      status: response.status,
      headers: resultHeaders,
    });
  } catch {
    return problem(503, "Сервис временно недоступен. Попробуйте позднее.");
  }
}
export { forward as GET, forward as POST, forward as PUT, forward as DELETE };
