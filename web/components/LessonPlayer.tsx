"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { request } from "@/lib/client";
export default function LessonPlayer({
  id,
  completed,
  canComplete,
}: {
  id: number;
  completed: boolean;
  canComplete: boolean;
}) {
  const [done, setDone] = useState(completed),
    [pending, setPending] = useState(false),
    [error, setError] = useState("");
  const router = useRouter();
  async function toggle() {
    setPending(true);
    setError("");
    try {
      await request(`lessons/${id}/progress`, "PUT", { completed: !done });
      setDone(!done);
      router.refresh();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setPending(false);
    }
  }
  return (
    <>
      <video
        className="mt-7 aspect-video w-full rounded-2xl bg-black"
        controls
        preload="metadata"
        src={`/api/catalog/lessons/${id}/video`}
        onEnded={() => {
          if (canComplete && !done && !pending) toggle();
        }}
        onError={() =>
          setError(
            "Не удалось загрузить видео. Проверьте доступ и попробуйте обновить страницу.",
          )
        }
      >
        Ваш браузер не поддерживает видео.
      </video>
      {error && (
        <p role="alert" className="bad mt-3">
          {error}
        </p>
      )}
      <label className="mt-6 flex items-center gap-3">
        <input
          type="checkbox"
          checked={done}
          disabled={pending || !canComplete}
          onChange={toggle}
          className="size-5"
        />
        Урок пройден
      </label>
      {!canComplete && (
        <p className="muted mt-2">
          Отмечать прогресс может только студент, записанный на курс.
        </p>
      )}
    </>
  );
}
