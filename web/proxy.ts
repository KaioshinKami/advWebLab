import { NextRequest, NextResponse } from "next/server";

export function proxy(request: NextRequest) {
  const nonce = Buffer.from(crypto.randomUUID()).toString("base64");
  const isDev = process.env.NODE_ENV === "development";
  const publicAPI = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
  const ws = process.env.NEXT_PUBLIC_WS_URL ?? "ws://localhost:8000/ws";
  const csp = `default-src 'self'; script-src 'self' 'nonce-${nonce}' 'strict-dynamic'${isDev ? " 'unsafe-eval'" : ""}; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self'; media-src 'self'; connect-src 'self' ${publicAPI} ${ws}; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'`;
  const headers = new Headers(request.headers);
  headers.set("x-nonce", nonce);
  headers.set(
    "x-current-path",
    request.nextUrl.pathname + request.nextUrl.search,
  );
  headers.set("Content-Security-Policy", csp);
  const protectedPath =
    /^\/(?:account|my-courses|my-courses-rest|favorites|assistant|admin)(?:\/|$)/.test(
      request.nextUrl.pathname,
    ) || /^\/courses\/[^/]+\/lessons\//.test(request.nextUrl.pathname);
  let response: NextResponse;
  if (protectedPath && !request.cookies.get("session")?.value) {
    const login = new URL("/login", request.url);
    login.searchParams.set(
      "next",
      request.nextUrl.pathname + request.nextUrl.search,
    );
    login.searchParams.set("expired", "1");
    response = NextResponse.redirect(login);
  } else response = NextResponse.next({ request: { headers } });
  response.headers.set("Content-Security-Policy", csp);
  response.headers.set("X-Content-Type-Options", "nosniff");
  response.headers.set("Referrer-Policy", "strict-origin-when-cross-origin");
  if (process.env.APP_ENV === "production")
    response.headers.set(
      "Strict-Transport-Security",
      "max-age=31536000; includeSubDomains",
    );
  return response;
}
export const config = {
  matcher: [
    "/((?!api|_next/static|_next/image|favicon.ico|.*\\.(?:svg|png|jpg|ico)$).*)",
  ],
};
