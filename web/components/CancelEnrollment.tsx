"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { request } from "@/lib/client";
export default function CancelEnrollment({ id }: { id: number }) {
  const [pending, setPending] = useState(false),
    [error, setError] = useState("");
  const router = useRouter();
  async function cancel() {
    if (!confirm("Отменить запись? Прогресс обучения сохранится.")) return;
    setPending(true);
    try {
      await request(`enrollments/${id}`, "DELETE");
      router.refresh();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setPending(false);
    }
  }
  return (
    <div>
      <button className="button secondary" onClick={cancel} disabled={pending}>
        {pending ? "Отмена…" : "Отменить запись"}
      </button>
      {error && (
        <p role="alert" className="bad">
          {error}
        </p>
      )}
    </div>
  );
}
