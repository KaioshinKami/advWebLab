import { redirect } from "next/navigation";
import { getCurrentUser } from "@/lib/dal";
import { safeNext } from "@/lib/next-path";
import AuthForm from "./form";
export default async function Login({
  searchParams,
}: {
  searchParams: Promise<{ next?: string; expired?: string }>;
}) {
  if (await getCurrentUser()) redirect("/my-courses");
  const query = await searchParams;
  return (
    <AuthForm next={safeNext(query.next)} expired={query.expired === "1"} />
  );
}
