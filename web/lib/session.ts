import "server-only";
import { cookies } from "next/headers";

export async function readToken() {
  return (await cookies()).get("session")?.value;
}
export async function saveToken(token: string, seconds = 900) {
  (await cookies()).set("session", token, {
    httpOnly: true,
    secure: true,
    sameSite: "lax",
    path: "/",
    maxAge: Math.min(seconds, 900),
  });
}
export async function deleteSession() {
  (await cookies()).delete("session");
}
