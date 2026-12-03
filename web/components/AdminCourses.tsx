"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import type { Course } from "@/lib/types";
import { request, RequestError } from "@/lib/client";
import FieldError from "@/components/FieldError";
export default function AdminCourses({ courses }: { courses: Course[] }) {
  const [editing, setEditing] = useState<Course | null>(null),
    [pending, setPending] = useState(false),
    [error, setError] = useState("");
  const [problem, setProblem] = useState<RequestError | null>(null);
  const router = useRouter();
  async function save(form: FormData) {
    setPending(true);
    setError("");
    setProblem(null);
    const values = {
      title: String(form.get("title")),
      description: String(form.get("description")),
      credits: Number(form.get("credits")),
      level: String(form.get("level")),
      isElective: form.get("isElective") === "on",
    };
    try {
      await request(
        editing ? `courses/${editing.id}` : "courses",
        editing ? "PUT" : "POST",
        editing ? values : { ...values, id: String(form.get("id")) },
      );
      setEditing(null);
      router.refresh();
    } catch (e) {
      setError((e as Error).message);
      setProblem(e instanceof RequestError ? e : null);
    } finally {
      setPending(false);
    }
  }
  async function remove(course: Course) {
    if (!confirm(`Удалить «${course.title}» вместе с уроками и видео?`)) return;
    setPending(true);
    setError("");
    try {
      await request(`courses/${course.id}`, "DELETE");
      router.refresh();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setPending(false);
    }
  }
  return (
    <div className="mt-8 grid items-start gap-6 lg:grid-cols-[1fr_1fr]">
      <section className="panel">
        <h2>{editing ? "Изменить курс" : "Новый курс"}</h2>
        <form
          key={editing?.id ?? "new"}
          action={save}
          className="form-grid mt-5"
        >
          {!editing && (
            <label>
              ID курса
              <input
                className="field"
                name="id"
                pattern="[a-z0-9]+(-[a-z0-9]+)*"
                maxLength={64}
                required
                placeholder="my-new-course"
              />
              <FieldError problem={problem} field="id" />
            </label>
          )}
          <label>
            Название
            <input
              className="field"
              name="title"
              minLength={3}
              maxLength={120}
              defaultValue={editing?.title}
              required
            />
            <FieldError problem={problem} field="title" />
          </label>
          <label>
            Описание
            <textarea
              className="field"
              name="description"
              maxLength={2000}
              defaultValue={editing?.description}
              required
            />
            <FieldError problem={problem} field="description" />
          </label>
          <label>
            Кредиты
            <input
              className="field"
              name="credits"
              type="number"
              min={1}
              defaultValue={editing?.credits ?? 4}
              required
            />
            <FieldError problem={problem} field="credits" />
          </label>
          <label>
            Уровень
            <select
              className="field"
              name="level"
              defaultValue={editing?.level ?? "beginner"}
            >
              <option>beginner</option>
              <option>intermediate</option>
              <option>advanced</option>
            </select>
            <FieldError problem={problem} field="level" />
          </label>
          <label className="flex gap-3">
            <input
              name="isElective"
              type="checkbox"
              defaultChecked={editing?.isElective}
            />
            Факультативный
          </label>
          <div className="flex flex-wrap gap-3">
            <button className="button" disabled={pending}>
              {pending ? "Сохранение…" : "Сохранить"}
            </button>
            {editing && (
              <button
                type="button"
                className="button secondary"
                onClick={() => setEditing(null)}
              >
                Отмена
              </button>
            )}
          </div>
        </form>
        {error && (
          <p role="alert" className="bad mt-4">
            {error}
          </p>
        )}
      </section>
      <section className="panel min-w-0">
        {courses.length ? (
          <table className="w-full table-fixed text-left text-sm">
            <caption className="mb-4 text-left text-lg font-semibold">
              Курсы каталога
            </caption>
            <thead>
              <tr>
                <th className="w-3/5 pb-3">Курс</th>
                <th className="pb-3">Действия</th>
              </tr>
            </thead>
            <tbody>
              {courses.map((c) => (
                <tr key={c.id}>
                  <td className="border-t border-slate-300 py-4 pr-3 align-top break-words dark:border-slate-700">
                    <h2>{c.title}</h2>
                    <p className="muted mt-2">
                      {c.id} · {c.level} · {c.credits} кредитов ·{" "}
                      {c.enrolledCount} записей
                    </p>
                  </td>
                  <td className="border-t border-slate-300 py-4 align-top dark:border-slate-700">
                    <div className="flex flex-col gap-2 [&_.button]:px-2">
                      <button
                        disabled={pending}
                        className="button secondary"
                        onClick={() => {
                          setEditing(c);
                          setError("");
                        }}
                      >
                        Изменить
                      </button>
                      <Link
                        className="button secondary"
                        href={`/admin/courses/${c.id}/lessons`}
                      >
                        Уроки и видео
                      </Link>
                      <button
                        disabled={pending}
                        className="button danger"
                        onClick={() => remove(c)}
                      >
                        Удалить
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <p className="panel">Курсов пока нет. Создайте первый курс.</p>
        )}
      </section>
    </div>
  );
}
