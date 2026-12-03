"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { request } from "@/lib/client";
export default function FavoriteButton({
  courseId,
  initial = false,
}: {
  courseId: string;
  initial?: boolean;
}) {
  const router = useRouter();
  const [favorite, setFavorite] = useState(initial),
    [pending, setPending] = useState(false),
    [error, setError] = useState("");
  async function toggle() {
    setPending(true);
    setError("");
    try {
      await request(
        `courses/${courseId}/favorite`,
        favorite ? "DELETE" : "PUT",
      );
      setFavorite(!favorite);
      router.refresh();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setPending(false);
    }
  }
  return (
    <div>
      <button
        className="button secondary"
        aria-pressed={favorite}
        onClick={toggle}
        disabled={pending}
        aria-label={favorite ? "Убрать из избранного" : "Добавить в избранное"}
      >
        {favorite ? "★ В избранном" : "☆ В избранное"}
      </button>
      {error && (
        <p role="alert" className="bad mt-2">
          {error}
        </p>
      )}
    </div>
  );
}
