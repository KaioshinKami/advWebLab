"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { request } from "@/lib/client";
import type { Enrollment, User } from "@/lib/types";
export default function CourseActions({
  courseId,
  user,
  enrollmentId,
  students = [],
}: {
  courseId: string;
  user: User | null;
  enrollmentId: number | null;
  students?: { id: string; name: string }[];
}) {
  const router = useRouter();
  const [id, setId] = useState(enrollmentId),
    [pending, setPending] = useState(false),
    [message, setMessage] = useState("");
  const [failed, setFailed] = useState(false);
  const admin = user?.role === "admin";
  async function like() {
    setPending(true);
    setMessage("");
    setFailed(false);
    try {
      await request(`courses/${courseId}/like`, "POST");
      window.dispatchEvent(new Event("catalog-update"));
    } catch (e) {
      setFailed(true);
      setMessage((e as Error).message);
    } finally {
      setPending(false);
    }
  }
  async function enroll(form: FormData) {
    if (
      id &&
      !admin &&
      !confirm("Отменить запись на этот курс? Прогресс сохранится.")
    )
      return;
    setPending(true);
    setMessage("");
    setFailed(false);
    try {
      if (id && !admin) {
        await request(`enrollments/${id}`, "DELETE");
        setId(null);
        setMessage("Запись отменена. Прогресс сохранён.");
      } else {
        const row = await request<Enrollment>("enrollments", "POST", {
          courseId,
          ...(admin ? { studentId: Number(form.get("studentId")) } : {}),
        });
        if (!admin) setId(row.id);
        setMessage(
          admin
            ? `Студент №${row.studentId} записан на курс.`
            : "Вы записаны на курс.",
        );
      }
      window.dispatchEvent(new Event("catalog-update"));
      router.refresh();
    } catch (e) {
      setFailed(true);
      setMessage((e as Error).message);
    } finally {
      setPending(false);
    }
  }
  const login = `/login?next=${encodeURIComponent(`/courses/${courseId}`)}`;
  if (!user)
    return (
      <div className="mt-7 flex flex-wrap gap-3">
        <Link href={login} className="button secondary">
          Войти, чтобы поставить лайк
        </Link>
        <Link href={login} className="button">
          Войти, чтобы записаться
        </Link>
      </div>
    );
  return (
    <div className="mt-7">
      <div className="flex flex-wrap items-end gap-3">
        <button className="button secondary" disabled={pending} onClick={like}>
          ♥ Поставить лайк
        </button>
        <form action={enroll} className="flex flex-wrap items-end gap-3">
          {admin && (
            <label>
              Студент
              <select name="studentId" className="field" required>
                {students.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name} · ID {s.id}
                  </option>
                ))}
              </select>
            </label>
          )}
          <button disabled={pending} className="button">
            {pending
              ? "Подождите…"
              : admin
                ? "Записать студента"
                : id
                  ? "Отменить запись"
                  : "Записаться"}
          </button>
        </form>
      </div>
      {message && (
        <p
          role={failed ? "alert" : "status"}
          className={`mt-4 ${failed ? "bad" : ""}`}
        >
          {message}
        </p>
      )}
    </div>
  );
}
