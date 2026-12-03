import { redirect } from "next/navigation";
import { getCurrentUser } from "@/lib/dal";
import { safeNext } from "@/lib/next-path";
import AuthForm from "@/app/login/form";
export default async function Register({
  searchParams,
}: {
  searchParams: Promise<{ next?: string }>;
}) {
  if (await getCurrentUser()) redirect("/my-courses");
  return <AuthForm register next={safeNext((await searchParams).next)} />;
}
