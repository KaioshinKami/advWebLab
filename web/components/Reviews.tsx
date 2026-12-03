"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { request, RequestError } from "@/lib/client";
import FieldError from "@/components/FieldError";
import type { Review } from "@/lib/types";
export default function Reviews({
  courseId,
  rows,
  canWrite,
  admin,
}: {
  courseId: string;
  rows: Review[];
  canWrite: boolean;
  admin: boolean;
}) {
  const router = useRouter();
  const [pending, setPending] = useState(false),
    [error, setError] = useState("");
  const [problem, setProblem] = useState<RequestError | null>(null);
  async function submit(form: FormData) {
    setPending(true);
    setError("");
    setProblem(null);
    try {
      await request(`courses/${courseId}/reviews`, "POST", {
        rating: Number(form.get("rating")),
        comment: String(form.get("comment")),
      });
      router.refresh();
    } catch (e) {
      setError((e as Error).message);
      setProblem(e instanceof RequestError ? e : null);
    } finally {
      setPending(false);
    }
  }
  async function hide(id: number) {
    if (!confirm("Скрыть этот отзыв?")) return;
    setPending(true);
    try {
      await request(`reviews/${id}`, "DELETE");
      router.refresh();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setPending(false);
    }
  }
  return (
    <section className="mt-12">
      <h2>Отзывы</h2>
      {rows.length ? (
        <div className="mt-4 grid gap-3">
          {rows.map((r) => (
            <article key={r.id} className="panel">
              <p>
                ★ {r.rating}/5 {r.hidden && <span className="pill">Скрыт</span>}
              </p>
              <p className="mt-3 whitespace-pre-wrap">{r.comment}</p>
              {admin && !r.hidden && (
                <button
                  className="link mt-3"
                  disabled={pending}
                  onClick={() => hide(r.id)}
                >
                  Скрыть отзыв
                </button>
              )}
            </article>
          ))}
        </div>
      ) : (
        <p className="muted mt-3">Отзывов пока нет.</p>
      )}
      {canWrite && (
        <form action={submit} className="panel form-grid mt-4">
          <h2>Ваш отзыв</h2>
          <label>
            Оценка
            <select name="rating" className="field" required>
              {[5, 4, 3, 2, 1].map((n) => (
                <option key={n} value={n}>
                  {n}
                </option>
              ))}
            </select>
            <FieldError problem={problem} field="rating" />
          </label>
          <label>
            Комментарий
            <textarea
              className="field"
              name="comment"
              minLength={1}
              maxLength={1000}
              required
            />
            <FieldError problem={problem} field="comment" />
          </label>
          <button className="button justify-self-start" disabled={pending}>
            {pending ? "Отправка…" : "Опубликовать"}
          </button>
        </form>
      )}
      {error && (
        <p role="alert" className="bad mt-3">
          {error}
        </p>
      )}
    </section>
  );
}
