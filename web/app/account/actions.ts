"use server";
import { logout as endSession } from "@/app/login/actions";
export async function logout() {
  await endSession();
}
