"use client";
import { useRouter } from "next/navigation";
import { Fragment, useState } from "react";
import type { Lesson } from "@/lib/types";
import { duration } from "@/lib/types";
import { request, RequestError, handleSessionExpiry } from "@/lib/client";
import FieldError from "@/components/FieldError";
export default function AdminLessons({
  courseId,
  lessons,
  maxMB,
}: {
  courseId: string;
  lessons: Lesson[];
  maxMB: number;
}) {
  const [editing, setEditing] = useState<Lesson | null>(null),
    [pending, setPending] = useState(false),
    [error, setError] = useState("");
  const [problem, setProblem] = useState<RequestError | null>(null);
  const router = useRouter();
  async function save(form: FormData) {
    setPending(true);
    setError("");
    setProblem(null);
    const position = String(form.get("position"));
    const body = {
      title: String(form.get("title")),
      description: String(form.get("description")),
      position: position ? Number(position) : null,
      durationSeconds:
        Number(form.get("minutes")) * 60 + Number(form.get("seconds")),
      isPreview: form.get("isPreview") === "on",
    };
    try {
      await request(
        editing ? `lessons/${editing.id}` : `courses/${courseId}/lessons`,
        editing ? "PUT" : "POST",
        body,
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
  async function remove(lesson: Lesson) {
    if (!confirm(`Удалить урок «${lesson.title}» и его видео?`)) return;
    setPending(true);
    try {
      await request(`lessons/${lesson.id}`, "DELETE");
      router.refresh();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setPending(false);
    }
  }
  return (
    <div className="mt-7 grid items-start gap-5 lg:grid-cols-2">
      <section className="panel">
        <h2>{editing ? "Изменить урок" : "Новый урок"}</h2>
        <form
          key={editing?.id ?? "new"}
          action={save}
          className="form-grid mt-4"
        >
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
              defaultValue={editing?.description ?? ""}
            />
            <FieldError problem={problem} field="description" />
          </label>
          <label>
            Порядок
            <input
              className="field"
              name="position"
              type="number"
              min={1}
              defaultValue={editing?.position}
              placeholder="Последним, если не задан"
            />
            <FieldError problem={problem} field="position" />
          </label>
          <div className="grid grid-cols-2 gap-3">
            <label>
              Минуты
              <input
                className="field"
                name="minutes"
                type="number"
                min={0}
                max={360}
                defaultValue={
                  editing ? Math.floor(editing.durationSeconds / 60) : 0
                }
                required
              />
              <FieldError problem={problem} field="durationSeconds" />
            </label>
            <label>
              Секунды
              <input
                className="field"
                name="seconds"
                type="number"
                min={0}
                max={59}
                defaultValue={editing ? editing.durationSeconds % 60 : 5}
                required
              />
            </label>
          </div>
          <label className="flex gap-3">
            <input
              type="checkbox"
              name="isPreview"
              defaultChecked={editing?.isPreview}
            />
            Превью для вошедших пользователей
          </label>
          <div className="flex flex-wrap gap-3">
            <button disabled={pending} className="button">
              {pending ? "Сохранение…" : "Сохранить урок"}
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
        <p className="muted mt-4 text-sm">
          Сначала сохраните урок, затем загрузите видео. Форматы MP4/WebM, до{" "}
          {maxMB} МБ. Урок без видео — черновик.
        </p>
        {error && (
          <p role="alert" className="bad mt-3">
            {error}
          </p>
        )}
      </section>
      <section className="panel min-w-0">
        {lessons.length ? (
          <table className="w-full table-fixed text-left text-sm">
            <caption className="mb-4 text-left text-lg font-semibold">
              Уроки курса
            </caption>
            <thead>
              <tr>
                <th className="w-3/5 pb-3">Урок и видео</th>
                <th className="pb-3">Действия</th>
              </tr>
            </thead>
            <tbody>
              {lessons.map((lesson) => (
                <Fragment key={lesson.id}>
                  <tr>
                    <td className="border-t border-slate-300 py-4 pr-3 align-top break-words dark:border-slate-700">
                      <h2>
                        {lesson.position}. {lesson.title}
                      </h2>
                      <p className="muted mt-2">
                        {duration(lesson.durationSeconds)} ·{" "}
                        {lesson.isPreview ? "Превью" : "По записи"} ·{" "}
                        {lesson.hasVideo
                          ? `${lesson.videoType?.toUpperCase()} · ${((lesson.videoSize ?? 0) / 1024).toFixed(1)} КиБ`
                          : "Нет видео — черновик"}
                      </p>
                    </td>
                    <td className="border-t border-slate-300 py-4 align-top dark:border-slate-700">
                      <div className="flex flex-col gap-2 [&_.button]:px-2">
                        <button
                          disabled={pending}
                          className="button secondary"
                          onClick={() => setEditing(lesson)}
                        >
                          Изменить
                        </button>
                        <button
                          disabled={pending}
                          className="button danger"
                          onClick={() => remove(lesson)}
                        >
                          Удалить
                        </button>
                      </div>
                    </td>
                  </tr>
                  <tr>
                    <td colSpan={2} className="pb-6">
                      <VideoUpload lesson={lesson} maxMB={maxMB} />
                    </td>
                  </tr>
                </Fragment>
              ))}
            </tbody>
          </table>
        ) : (
          <p className="panel">Уроков пока нет. Создайте первый урок.</p>
        )}
      </section>
    </div>
  );
}
function VideoUpload({ lesson, maxMB }: { lesson: Lesson; maxMB: number }) {
  const [file, setFile] = useState<File | null>(null),
    [pending, setPending] = useState(false),
    [error, setError] = useState("");
  const router = useRouter();
  async function upload() {
    if (!file) return;
    if (file.size > maxMB * 1024 * 1024) {
      setError(`Файл больше ${maxMB} МБ`);
      return;
    }
    setPending(true);
    setError("");
    try {
      const result = await fetch(`/api/catalog/lessons/${lesson.id}/video`, {
        method: "PUT",
        headers: { "Content-Type": file.type || "application/octet-stream" },
        body: file,
      });
      handleSessionExpiry(result.status);
      if (!result.ok) {
        const problem = await result.json();
        throw new Error(problem.detail ?? "Не удалось загрузить видео");
      }
      setFile(null);
      router.refresh();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setPending(false);
    }
  }
  return (
    <div className="mt-5 border-t border-slate-200 pt-4 dark:border-slate-700">
      <label>
        Видеофайл для урока {lesson.position}
        <input
          className="field"
          type="file"
          accept="video/mp4,video/webm,.mp4,.webm"
          disabled={pending}
          onChange={(e) => setFile(e.target.files?.[0] ?? null)}
        />
      </label>
      <button
        className="button mt-3"
        disabled={pending || !file}
        onClick={upload}
      >
        {pending
          ? "Загрузка…"
          : lesson.hasVideo
            ? "Заменить видео"
            : "Загрузить видео"}
      </button>
      {pending && <progress aria-label="Загрузка видео" className="mt-3" />}
      {error && (
        <p role="alert" className="bad mt-3">
          {error}
        </p>
      )}
    </div>
  );
}
